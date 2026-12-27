"""Dependency scheduling, atomic checkpoints and content-bound human decisions."""
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timezone
import importlib
from pathlib import Path
import uuid

from .catalog import STAGES
from .contracts import validate
from .providers import Providers
from .review import make_page
from .storage import config_for, digest, file_hash, inside, inventory, read, write


def now():
    return datetime.now(timezone.utc).isoformat()


class Engine:
    """Use inside a project-level OS lock. Only the scheduler commits checkpoints."""
    def __init__(self, project):
        self.root = project.resolve()
        self.config = config_for(project)
        self.state_path = inside(project, ".studio/state.json")
        self.state = read(self.state_path) if self.state_path.exists() else {"stages":{}, "events":[], "milestones":{}}
        self.providers = Providers(project, self.config)
        self.deps = {k:v.deps for k,v in STAGES.items()}
        if self.config.get("mode") == "edit-only":
            if not inside(project, "inputs/script.json").is_file():
                raise ValueError("Edit-only mode requires inputs/script.json")
            self.deps["script"] = ("assets","profile","expertise")
        self.hashes = self.sources()
        review = self.config.get("quality_review", "inputs/quality-review.json")
        self.review_hash = self.hashes.pop(review, None)
        version = {p.name:file_hash(p) for p in Path(__file__).parent.glob("*.py")}
        self.base = digest([self.config, self.hashes, version, self.providers.registry])
        if self.state.get("base") != self.base:
            self.state.update(base=self.base, overrides={}, attempts=0)
        self.effective = dict(self.config, **self.state.get("overrides", {}))
        self.results = {}

    def sources(self):
        names = {"inputs","references","raw", *self.config.get("folders", {}).values()}
        result = {}
        for name in sorted(names):
            p = inside(self.root, name)
            if p == self.root or p.parts[len(self.root.parts)] in {"work","exports",".studio"}:
                raise ValueError("Input directories must be separate from production output")
            if p.exists():
                for f,h in inventory(p).items():
                    result[(p / f).relative_to(self.root).as_posix()] = h
        for name in (self.config.get("quality_review", "inputs/quality-review.json"),
                     self.config.get("rights_file", "inputs/rights.json"),
                     self.config.get("edit_recipe", "inputs/edit.json")):
            path = inside(self.root,name)
            if path.exists():
                result[name] = file_hash(path)
        return result

    def save(self):
        write(self.state_path, self.state)

    def event(self, action, **fields):
        self.state["events"].append({"time":now(), "action":action, **fields})
        self.save()

    def closure(self, name):
        ordered = {}
        def visit(n):
            for dep in self.deps[n]:
                if dep not in ordered:
                    visit(dep)
            ordered[n] = True
        visit(name)
        return list(ordered)

    def prepare(self, stage):
        parents = self.closure(stage)[:-1]
        inputs = {n:self.results[n] for n in parents}
        extra = []
        if stage == "qa":
            extra.append(self.review_hash)
        if (stage == "research" and self.config.get("research_feeds")) or (stage == "profile" and
                (self.config.get("profile_feed") or self.config.get("profile_url"))):
            extra.append(now()[:10])
        if stage == "approval":
            history = [e for e in self.state["events"] if e["action"] == "automatic_revision" or
                       (e["action"] == "human_decision" and e["decision"] == "revise"
                        and e.get("edit_id") != self.state["stages"]["edit"]["id"])]
            inputs["_history"] = history
            extra.append(history)
        if stage == "export":
            decision = self.state.get("decision", {})
            expected = file_hash(inside(self.root, inputs["approval"]["package"]))
            if decision.get("decision") != "approve" or decision.get("package_sha256") != expected or not inputs["approval"]["eligible"]:
                raise ValueError("Export requires explicit approval of this eligible review package")
            inputs["_decision"] = decision
            extra.append(decision)
        key = digest([stage,self.base,self.effective,extra,[self.state["stages"][n]["id"] for n in parents]])
        old = self.state["stages"].get(stage, {})
        if old.get("key") == key:
            folder = inside(self.root, old["dir"])
            if folder.is_dir() and inventory(folder) == old["files"]:
                self.results[stage] = read(folder / "result.json")
                return None
        section = self.config.get("output_directory","exports") if stage == "export" else "work"
        serial = uuid.uuid4().hex[:12]
        out = inside(self.root, f"{section}/{stage}/{serial}")
        if stage == "export":
            out.parent.mkdir(parents=True,exist_ok=True)
        else:
            out.mkdir(parents=True)
        self.event("started", stage=stage, directory=out.relative_to(self.root).as_posix())
        return key, inputs, out, serial

    def execute(self, stage, args):
        key, inputs, out, serial = args
        cfg = self.effective.copy()
        if "format" in self.results.get("strategy", {}) and cfg.get("format","auto") == "auto":
            cfg["format"] = self.results["strategy"]["format"]
        value = self.providers.call(stage, inputs, out)
        if value is None:
            module = importlib.import_module("." + STAGES[stage].module, __package__)
            value = module.run(stage, self.root, cfg, inputs, out)
        validate(stage,value)
        if stage == "approval":
            value["review_page"] = make_page(self.root,out,value,inputs)
        write(out / "result.json", value)
        return value, {"key":key,"id":serial,"dir":out.relative_to(self.root).as_posix(),"files":inventory(out)}

    def run_to(self, target):
        pending = [s for s in self.closure(target) if s not in self.results]
        with ThreadPoolExecutor(max_workers=3) as pool:
            while pending:
                ready = [s for s in pending if all(p in self.results for p in self.deps[s])]
                jobs = {}
                for s in ready:
                    args = self.prepare(s)
                    if args:
                        jobs[s] = pool.submit(self.execute, s, args)
                errors = []
                for s,future in jobs.items():
                    try:
                        value, record = future.result()
                        self.results[s] = value
                        self.state["stages"][s] = record
                        self.event("completed", stage=s, directory=record["dir"])
                    except Exception as e:
                        self.event("failed", stage=s, error_type=type(e).__name__)
                        errors.append(e)
                if errors:
                    raise errors[0]
                pending = [s for s in pending if s not in ready]
        return self.results[target]

    def produce(self, target=None):
        mode = self.config.get("mode","automatic")
        if not target and mode in {"manual","batch"}:
            raise ValueError("Use skill STAGE in manual mode or batch PROJECT... for independent projects")
        target = target or ("script" if mode == "script-only" else "approval")
        if mode == "assisted" and target != "performance":
            for s in ("strategy","script","direction"):
                if s in self.closure(target) and target != s:
                    self.run_to(s)
                    token = self.state["stages"][s]["id"]
                    if self.state["milestones"].get(s) != token:
                        return {"status":"milestone_review","stage":s,"token":token,"directory":self.state["stages"][s]["dir"]}
        if target not in {"approval","export","revision"}:
            return self.run_to(target)
        while True:
            rev = self.run_to("revision")
            overrides = rev.get("overrides", {})
            if rev["action"] != "rerun" or self.state.get("attempts",0) >= self.config.get("max_revisions",2):
                break
            stage = rev.get("rerun_from")
            if stage not in self.closure("qa")[:-1]:
                break
            self.state["stages"].pop(stage,None)
            self.state["overrides"].update(overrides)
            self.effective.update(overrides)
            self.state["attempts"] += 1
            self.event("automatic_revision", changes=rev.get("changes", []))
            self.results.clear()
        if target == "revision":
            return rev
        package = self.run_to("approval")
        if target == "export":
            return self.run_to("export")
        token = file_hash(inside(self.root, package["package"]))
        if self.state.get("active_package") != token:
            self.state["active_package"] = token
            self.save()
        decision = self.state.get("decision", {})
        status = decision.get("decision") if decision.get("package_sha256") == token else None
        return {"status":status or ("awaiting_approval" if package["eligible"] else "needs_correction"),
                "package_sha256":token, **package}

    def decide(self, decision, token, note):
        package = self.produce("approval")
        if token != package.get("package_sha256"):
            raise ValueError("The reviewed package has changed or a milestone is pending. Open the current package.")
        if decision == "approve" and not package["eligible"]:
            raise ValueError("Resolve QA blockers before approving")
        if decision == "revise" and not note.strip():
            raise ValueError("Describe the requested revisions with --note")
        event = {"decision":decision,"package_sha256":token,"note":note,"time":now(),
                 "edit_id":self.state["stages"]["edit"]["id"]}
        self.state["decision"] = event
        self.event("human_decision", **event)
        return event
