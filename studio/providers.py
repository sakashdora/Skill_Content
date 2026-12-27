"""Trusted, operator-installed JSON process adapters. No shell interpolation."""
import json
import os
import re
from pathlib import Path
import shutil
import subprocess
import threading
import time
from decimal import Decimal

from .storage import read, write


class Providers:
    def __init__(self, project, config):
        self.project = project
        self.config = config
        path = os.environ.get("STUDIO_PROVIDER_REGISTRY")
        self.registry = read(Path(path)) if path else {}
        self.lock = threading.Lock()
        self.ledger = project / ".studio" / "costs.json"
        self.calls = read(self.ledger) if self.ledger.exists() else []
        self.last = {call["provider"]:call["time"] for call in self.calls}

    def health(self, name):
        p = self.registry[name]
        argv = p.get("argv")
        if not isinstance(argv, list) or not argv or not all(isinstance(a, str) for a in argv):
            raise ValueError(f"Invalid command for provider {name}")
        secrets = p.get("env", [])
        return {"executable": bool(shutil.which(argv[0])), "credentials_present": all(bool(os.getenv(k)) for k in secrets),
                "stages": p.get("stages", [])}

    def call(self, stage, inputs, output):
        names = self.config.get("providers", {}).get(stage, [])
        if isinstance(names, str):
            names = [names]
        if not names:
            return None
        if stage not in {"script","hooks","strategy","visuals","audio","captions","direction","research","profile"}:
            raise ValueError(f"Provider substitution is unavailable for {stage}")
        for name in names:
            if not isinstance(name,str) or not re.fullmatch(r"[a-zA-Z0-9_-]+",name):
                raise ValueError("Invalid provider name")
            if name not in self.registry:
                raise ValueError(f"Unknown provider {name}")
            p = self.registry[name]
            health = self.health(name)
            if not health["executable"] or not health["credentials_present"] or stage not in health["stages"]:
                continue
            charge = Decimal(str(p["max_cost_usd"]))
            if not charge.is_finite() or charge < 0:
                raise ValueError("Provider requires a nonnegative per-attempt cost ceiling")
            for attempt in range(min(3, max(1, int(p.get("attempts", 1))))):
                with self.lock:
                    reserved = sum(Decimal(str(x["reserved_usd"])) for x in self.calls)
                    if reserved + charge > Decimal(str(self.config.get("budget_usd", 0))):
                        raise ValueError("Project provider budget exhausted")
                    interval = max(0, float(p.get("min_interval", 0)))
                    time.sleep(max(0, self.last.get(name, 0) + interval - time.time()))
                    self.last[name] = time.time()
                    self.calls.append({"stage":stage, "provider":name,"reserved_usd":str(charge),"time":time.time()})
                    write(self.ledger, self.calls)
                destination = output / f"adapter-{name}-{attempt}"
                destination.mkdir()
                request = {"version":1, "stage":stage, "config":self.config, "inputs":inputs,
                           "project":str(self.project), "output":str(destination)}
                env = {k:v for k,v in os.environ.items() if k.upper() in {"PATH","SYSTEMROOT","TEMP","TMP","HOME","USERPROFILE","LANG","WINDIR"} or k in p.get("env", [])}
                try:
                    response = subprocess.run(p["argv"], input=json.dumps(request), stdout=subprocess.PIPE,
                                              stderr=subprocess.DEVNULL, encoding="utf-8", shell=False, env=env,
                                              cwd=self.project, timeout=int(p.get("timeout", 180)), check=True)
                    value = json.loads(response.stdout)
                    if isinstance(value, dict):
                        return value
                except (subprocess.SubprocessError, OSError, ValueError):
                    pass
        raise ValueError(f"No configured provider completed {stage}. Check adapter health, credentials and output contract.")
