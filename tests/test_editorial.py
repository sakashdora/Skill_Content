import contextlib
import io
import json
import shutil
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from studio.cli import ROOT, initialize, main
from studio.editorial import plan
from studio.reference_notes import inspect
from studio.storage import read, write


class EditorialWorkflow(unittest.TestCase):
    def setUp(self):
        tmp=tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.p=Path(tmp.name)/"channel"
        initialize(self.p,"Harbor studies")
        shutil.copytree(ROOT/"examples/workshop/inputs",self.p/"inputs",dirs_exist_ok=True)
        self.cfg=read(ROOT/"examples/workshop/project.json")
        write(self.p/"project.json",self.cfg)

    def command(self,*args):
        with contextlib.redirect_stdout(io.StringIO()) as output:
            self.assertEqual(main([args[0],str(self.p),*args[1:]]),0)
        return json.loads(output.getvalue())

    def test_daywise_deliverables(self):
        result=self.command("produce","--days","2")
        data=read(Path(result["data"]))
        self.assertEqual([d["day"] for d in data["days"]],[1,2])
        self.assertEqual(len(set(result["topics"])),2)
        for day in data["days"]:
            self.assertTrue(day["research"])
            self.assertGreaterEqual(len(day["hooks"]),2)
            self.assertEqual(day["scenes"][0]["spoken"],day["selected_hook"])
            self.assertTrue(day["storyline"] and day["posting"]["tags"] and day["design"]["composition"])
            self.assertEqual(day["scenes"][-1]["end"], self.cfg["duration"])
        self.assertEqual({f.suffix for f in (self.p/"plans").rglob("*") if f.is_file()},{".md",".json"})
        self.assertFalse((self.p/"work").exists())
        self.assertEqual(self.command("plan","--start-day","2","--days","1")["topics"],result["topics"][1:])

    def test_next_refreshes_and_excludes_previous(self):
        a=self.command("next")
        self.cfg["preferences"]["avoid"]=["thumbnail"]
        write(self.p/"project.json",self.cfg)
        b=self.command("next")
        self.assertEqual(b["days"],[2])
        self.assertNotIn(b["topics"][0],a["topics"])
        self.assertNotIn("thumbnail",b["topics"][0].lower())

    def test_manifest_has_only_editorial_skills(self):
        catalog=read(ROOT/"skills/manifest.json")
        self.assertEqual(set(catalog),{"orchestrator","profile","research","strategy","hooks","script","direction","copy"})
        for row in catalog.values():
            self.assertTrue((ROOT/"skills"/row["instructions"]).is_file())
        with contextlib.redirect_stderr(io.StringIO()),self.assertRaises(SystemExit):
            main(["render",str(self.p)])

    def test_rejects_unknown_source(self):
        write(self.p/"inputs/topics.json",[{"topic":"Study","source_ids":["missing"]}])
        with self.assertRaisesRegex(ValueError,"evidence"):
            plan(self.p,self.cfg,1,1)

    def test_reference_transcript_without_decoder(self):
        f=self.p/"references"/"demo.mp4"
        f.touch()
        f.with_suffix(".vtt").write_text("WEBVTT\n\n00:00:00.000 --> 00:00:02.000\nWhere would you start?\n")
        with patch("studio.reference_notes.shutil.which",return_value=None):
            report=inspect(self.p,self.cfg)[0]
        self.assertIn("question",report["observations"][0])
        self.assertIn("limitation",report)
        self.assertEqual(f.stat().st_size,0)

    def test_reference_sampling_and_change_detection(self):
        (self.p/"references"/"example.mp4").touch()
        probe=json.dumps({"format":{"duration":"10"},"streams":[{"width":720,"height":1280}]}).encode()
        frame=bytes([30,40,50])*576
        with patch("studio.reference_notes.shutil.which",return_value="installed"), \
             patch("studio.reference_notes.subprocess.check_output",side_effect=[probe,frame,frame,frame,frame]), \
             patch("studio.reference_notes.subprocess.run") as cuts:
            cuts.return_value.stdout=b"frame:0 pts:30 pts_time:1.25"
            r=inspect(self.p,self.cfg)[0]
        self.assertEqual(r["visual_change_times"],[1.25])
        self.assertEqual([f["second"] for f in r["frames"]],[.3,3.2,6.2,9.0])

    def test_hinglish_copy(self):
        self.cfg["language"]="hinglish"
        write(self.p/"inputs/topics.json",[{"topic":"Sketchbook exercises","pillar":"Framing studies",
            "source_ids":["thumbnail-exercise"],"hooks":[{"category":"demonstration","line":"Pehla nishaan dekho.","payoff":"Do sketch compare karo."},
            {"category":"question-based","line":"Pehle kya banaoge?","payoff":"Do sketch compare karo."}],
            "steps":[{"spoken":"Do chhote box banao.","text":"Do box"}],"cta":"Kaunsa box chuna?","caption":"Dono sketches compare karo."}])
        day=read(Path(plan(self.p,self.cfg,1,1)["data"]))["days"][0]
        self.assertEqual(day["posting"]["message"],"Dono sketches compare karo.")
        self.assertIn("Do chhote box banao.",[s["spoken"] for s in day["scenes"]])
