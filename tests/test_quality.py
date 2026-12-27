import copy
import hashlib
import json
import shutil
import subprocess
import tempfile
import unittest
from pathlib import Path

from studio.quality import run


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg required")
class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.addCleanup(self.tmp.cleanup)
        self.root = Path(self.tmp.name)
        subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=s=128x128:r=12:d=1",
                        "-f", "lavfi", "-i", "sine=duration=1", "-c:v", "libx264", "-c:a","aac",
                        "-shortest", str(self.root/"test.mp4")], check=True)
        for fmt, body in (("srt","1\n00:00:00,000 --> 00:00:01,000\nLook here\n"),
                          ("vtt","WEBVTT\n\n00:00:00.000 --> 00:00:01.000\nLook here\n")):
            (self.root/f"cue.{fmt}").write_text(body,encoding="utf-8")
        self.data = {"edit":{"preview":"test.mp4","width":128,"height":128,"fps":12,
                              "duration":1,"used_assets":[]},
                     "audio":{"has_audio":True}, "script":{"scenes":[{"text":"Look here","start":0}]},
                     "strategy":{"selected":{"audience":"Designers","title":"Look here"}},
                     "direction":{"palette":["#111111","#ffffff"]}, "motion":{"scenes":[{}]},
                     "captions":{"srt":"cue.srt","vtt":"cue.vtt","cues":[{"start":0,"end":1,"text":"Look here"}]}}
        self.cfg = {"aspect_ratio":"1:1"}

    def stage(self, name):
        self.data[name] = run(name,self.root,self.cfg,self.data,self.root/name)
        return self.data[name]

    def package(self):
        for name in ("qa","revision","approval"):
            self.stage(name)

    def approve(self):
        self.data["_decision"] = {"decision":"approve","package_sha256":self.data["approval"]["package_sha256"]}

    def test_exports_validate_and_preserve(self):
        self.cfg["export_formats"] = ["mp4","webm","audio","master"]
        self.package()
        self.assertTrue(self.data["qa"]["passed"])
        self.assertEqual(100,self.data["qa"]["score"])
        self.assertEqual("accept",self.data["revision"]["action"])
        with self.assertRaisesRegex(ValueError,"Explicit approval"):
            self.stage("export")
        self.approve()
        export = self.stage("export")
        self.assertTrue((self.root/export["archive"]).is_file())
        for name in ("preview","webm","master","audio","srt","vtt","publishing"):
            item = export["outputs"][name]
            self.assertEqual(item["sha256"], hashlib.sha256((self.root/item["path"]).read_bytes()).hexdigest())
        with self.assertRaisesRegex(ValueError,"fresh directory"):
            self.stage("export")

    def test_fingerprint_and_rights(self):
        self.data["script"]["scenes"][0].update(claim_ids=["p1"],source_ids=["source"])
        self.data["research"] = {"sources":[{"id":"source","notes":"Original field notes"}]}
        self.data["expertise"] = {"claims":[{"id":"p1","text":"An observation","source_ids":["source"]}]}
        self.data["edit"]["used_assets"] = ["original.png"]
        self.cfg["quality_review"] = "review.json"
        first = self.stage("qa")
        self.assertEqual({"unverified_asset","human_review"},{i["code"] for i in first["issues"]})
        self.data["edit"]["used_assets"].clear()
        updated = self.stage("qa")
        verdict = copy.deepcopy(updated["review_template"])
        verdict.update(reviewer="Test reviewer",checks={"factual_accuracy":True})
        (self.root/"review.json").write_text(json.dumps(verdict),encoding="utf8")
        self.assertTrue(self.stage("qa")["passed"])
        self.data["research"]["sources"][0]["notes"] = "Revised source."
        self.assertFalse(self.stage("qa")["passed"])

    def test_changed_support_file_blocks_release(self):
        self.package()
        self.approve()
        (self.root/"cue.srt").write_text("changed",encoding="utf-8")
        with self.assertRaisesRegex(ValueError,"has changed"):
            self.stage("export")
        self.assertFalse(any((self.root/"export").iterdir()))

    def test_damage_is_reported(self):
        (self.root/"test.mp4").write_bytes(b"broken")
        self.assertFalse(self.stage("qa")["passed"])
        self.assertEqual("escalate",self.stage("revision")["action"])

    def test_caption_repair(self):
        (self.root/"cue.vtt").write_text("broken",encoding="utf-8")
        self.assertFalse(self.stage("qa")["passed"])
        self.assertEqual("captions",self.stage("revision")["rerun_from"])
