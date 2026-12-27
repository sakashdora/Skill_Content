import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys

from .catalog import STAGES
from .engine import Engine
from .providers import Providers
from .storage import config_for, inside, locked, read, write

ROOT = Path(__file__).resolve().parent.parent


def initialize(project, topic=None):
    project.mkdir(parents=True, exist_ok=True)
    path = inside(project, "project.json")
    with locked(project):
        if not path.exists():
            cfg = read(ROOT / "templates/project.json")
            if topic:
                cfg["topic"] = topic
            write(path, cfg)
        cfg = config_for(project)
        for folder in {"inputs","references","raw/footage","raw/audio","work","exports", *cfg.get("folders", {}).values()}:
            inside(project, folder).mkdir(parents=True, exist_ok=True)
    return {"project":str(project),"configuration":str(path)}


def health(project):
    ff = {}
    for name in ("ffmpeg","ffprobe"):
        exe = shutil.which(name)
        ff[name] = subprocess.check_output([exe,"-version"], text=True).splitlines()[0] if exe else None
    render = {}
    if ff["ffmpeg"]:
        for arg, required in [("-encoders",["libx264","aac","png"]),("-filters",["subtitles","drawbox","loudnorm"])]:
            listing = subprocess.check_output(["ffmpeg","-hide_banner",arg], text=True, stderr=subprocess.DEVNULL)
            for capability in required:
                render[capability] = any(len(line.split()) > 1 and line.split()[1] == capability for line in listing.splitlines())
    providers = Providers(project, config_for(project))
    names = {n for val in providers.config.get("providers",{}).values() for n in ([val] if isinstance(val,str) else val)}
    status = {n:providers.health(n) if n in providers.registry else {"missing":True} for n in names}
    return {"python":sys.version.split()[0],**ff,"renderer":render,"providers":status,
            "ready":all(ff.values()) and all(render.values()) and all(v.get("executable") and v.get("credentials_present") for v in status.values())}


def install_media():
    if shutil.which("ffmpeg") and shutil.which("ffprobe"):
        return
    managers = [("brew", ["install","ffmpeg"]),("winget", ["install","--id","Gyan.FFmpeg","--exact"]),
                ("apt-get", ["install","-y","ffmpeg"]),("dnf", ["install","-y","ffmpeg"])]
    for manager,args in managers:
        if shutil.which(manager):
            subprocess.run([manager,*args], check=True)
            return
    raise ValueError("Install FFmpeg and ffprobe with your OS package manager and rerun setup")


ALIASES = {"profile":"profile","ideas":"strategy","script":"script","assets":"assets","render":"edit","check":"qa",
           "revise":"revision","export":"export","learn":"performance"}


def main(argv=None):
    parser = argparse.ArgumentParser(description="Local content production studio")
    commands = parser.add_subparsers(dest="command",required=True)
    for name in ["setup","init","doctor","produce","resume","skill","milestone","approve","request-revisions","reject","status","batch",*ALIASES]:
        p = commands.add_parser(name)
        if name == "batch":
            p.add_argument("projects", nargs="+",type=Path)
            continue
        p.add_argument("project",type=Path)
        if name in {"setup","init"}:
            p.add_argument("--topic")
        if name == "setup":
            p.add_argument("--check-only",action="store_true",help="Skip system package installation")
        if name == "skill":
            p.add_argument("stage",choices=list(STAGES))
        if name == "milestone":
            p.add_argument("stage",choices=["strategy","script","direction"])
            p.add_argument("token")
        if name in {"approve","reject","request-revisions"}:
            p.add_argument("package_sha256")
            p.add_argument("--note",default="")
    args = parser.parse_args(argv)
    command = args.command
    if command == "batch":
        failures = False
        outcomes = []
        for path in args.projects:
            try:
                with locked(path.resolve()):
                    engine = Engine(path.resolve())
                    if engine.config.get("mode") == "batch":
                        outcome = engine.produce("approval")
                    else:
                        outcome = engine.produce()
                outcomes.append({"project":str(path), "result":outcome})
            except Exception as e:
                outcomes.append({"project":str(path),"error":str(e)})
                failures = True
        print(json.dumps(outcomes,indent=2,ensure_ascii=True))
        return int(failures)
    project = args.project.resolve()
    if command in {"init","setup"}:
        result = initialize(project,args.topic)
        if command == "setup":
            if not args.check_only:
                install_media()
            result.update(health(project))
    elif command == "doctor":
        result = health(project)
    else:
        if not project.is_dir():
            raise ValueError("Initialize the project first")
        with locked(project):
            engine = Engine(project)
            if command == "milestone":
                engine.run_to(args.stage)
                if engine.state["stages"][args.stage]["id"] != args.token:
                    raise ValueError("Milestone has changed. Review the current version.")
                engine.state["milestones"][args.stage] = args.token
                engine.event("milestone_approved",stage=args.stage,token=args.token)
                result = {"accepted":args.stage}
            elif command in {"approve","reject","request-revisions"}:
                decision = {"approve":"approve","request-revisions":"revise","reject":"reject"}[command]
                result = engine.decide(decision,args.package_sha256,args.note)
            elif command == "status":
                result = engine.state
            else:
                target = args.stage if command == "skill" else ALIASES.get(command)
                result = engine.produce(target)
    print(json.dumps(result, indent=2, ensure_ascii=True))
    return int(result.get("ready") is False)


def entry():
    try:
        return main()
    except (ValueError, TypeError, KeyError, OSError, RuntimeError, subprocess.SubprocessError) as e:
        print(f"Studio: {e}", file=sys.stderr)
        return 1
