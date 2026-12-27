import contextlib
import io
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest
from unittest.mock import patch

from studio.catalog import STAGES
from studio.cli import initialize, ROOT
from studio.contracts import validate
from studio.engine import Engine
from studio.providers import Providers
from studio.storage import config_for, file_hash, locked, read, write


class RuntimeTests(unittest.TestCase):
    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.p = Path(self.temp.name)/"demo"
        initialize(self.p,"Frame a window")
        cfg = read(self.p/"project.json")
        cfg.update(width=180,height=320,duration=2,fps=12,audience="Sketchbook artists")
        write(self.p/"project.json",cfg)
        shutil.copy(ROOT/"examples/workshop/inputs/brief.json",self.p/"inputs/brief.json")

    def test_all_skills_resume_and_approval_binding(self):
        engine = Engine(self.p)
        package = engine.produce()
        self.assertEqual(package["status"],"awaiting_approval")
        self.assertTrue((self.p/package["review_page"]).is_file())
        self.assertEqual(Engine(self.p).produce()["package_sha256"],package["package_sha256"])
        self.assertEqual(engine.state["events"],Engine(self.p).state["events"])
        with self.assertRaisesRegex(ValueError,"approval"):
            Engine(self.p).produce("export")
        engine.decide("revise",package["package_sha256"],"Shorten the last line.")
        self.assertEqual(Engine(self.p).produce()["status"],"revise")
        brief = read(self.p/"inputs/brief.json")
        brief["cta"] = "Which frame?"
        write(self.p/"inputs/brief.json",brief)
        engine = Engine(self.p)
        with self.assertRaisesRegex(ValueError,"changed"):
            engine.decide("approve",package["package_sha256"],"")
        revised = engine.produce()
        self.assertTrue(revised["eligible"], read(self.p/revised["files"]["quality"])["issues"])
        engine.decide("approve",revised["package_sha256"],"Simulated test decision")
        archive = Engine(self.p).produce("export")
        for item in archive["outputs"].values():
            self.assertEqual(file_hash(self.p/item["path"]),item["sha256"])
        self.assertTrue((self.p/archive["archive"]).is_file())
        self.assertEqual(Engine(self.p).produce("export"),archive)
        engine = Engine(self.p)
        engine.produce("performance")
        for stage in STAGES:
            record = engine.state["stages"][stage]
            result = read(self.p/record["dir"]/"result.json")
            validate(stage,result)
            manifest = read(ROOT/"skills"/("content-"+stage)/"manifest.json")
            self.assertEqual(set(manifest["output_schema"]["required"]) - set(result),set())
        preview = self.p/revised["files"]["preview"]
        preview.write_bytes(b"damaged")
        with self.assertRaisesRegex(ValueError,"approval"):
            Engine(self.p).produce("export")
        self.assertTrue((self.p/archive["archive"]).is_file())

    def test_assisted_and_manual(self):
        cfg = read(self.p/"project.json")
        cfg["mode"] = "assisted"
        write(self.p/"project.json",cfg)
        engine = Engine(self.p)
        for stage in ["strategy","script","direction"]:
            result = engine.produce()
            self.assertEqual(result["stage"],stage)
            engine.state["milestones"][stage] = result["token"]
            engine.save()
        self.assertEqual(engine.produce()["status"],"awaiting_approval")
        cfg["mode"] = "manual"
        write(self.p/"project.json",cfg)
        with self.assertRaisesRegex(ValueError,"manual"):
            Engine(self.p).produce()
        self.assertIn("brand",Engine(self.p).produce("profile"))

    def test_budget_precharge_and_fallback(self):
        script = Path(self.temp.name)/"provider.py"
        script.write_text('import json,sys\nr=json.load(sys.stdin)\nprint(json.dumps({"stage":r["stage"]}))\n')
        registry = Path(self.temp.name)/"providers.json"
        write(registry,{"unavailable":{"argv":["no-such-studio-binary"],"stages":["script"]},
                        "local":{"argv":[sys.executable,str(script)],"stages":["script"],"max_cost_usd":0.5}})
        cfg = {"providers":{"script":["unavailable","local"]},"budget_usd":0.5}
        with patch.dict(os.environ,{"STUDIO_PROVIDER_REGISTRY":str(registry)}):
            providers = Providers(self.p,cfg)
            self.assertEqual(providers.call("script",{},self.p),{"stage":"script"})
            with self.assertRaisesRegex(ValueError,"budget"):
                Providers(self.p,cfg).call("script",{},self.p)
        self.assertEqual(len(read(self.p/".studio/costs.json")),1)

    def test_project_isolation(self):
        cfg = read(self.p/"project.json")
        cfg["output_directory"] = "raw"
        write(self.p/"project.json",cfg)
        with self.assertRaisesRegex(ValueError,"separate"):
            config_for(self.p)
        with locked(self.p):
            with self.assertRaisesRegex(ValueError,"Another process"):
                with locked(self.p):
                    pass
