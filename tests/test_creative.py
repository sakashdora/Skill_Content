import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import patch
from zipfile import ZipFile

from studio.creative import run
from studio.intelligence import read_feed


class CreativeStages(unittest.TestCase):
    def setUp(self):
        self.temp = TemporaryDirectory()
        self.addCleanup(self.temp.cleanup)
        self.root = Path(self.temp.name)
        (self.root / "inputs").mkdir()
        self.cfg = {"topic": "Editing a field recording", "duration": 18, "brand_colors": ["#142638"]}
        self.results = {"assets": {"items": []}}

    def put(self, name, data):
        (self.root / "inputs" / (name + ".json")).write_text(json.dumps(data))

    def stages(self, *names):
        for name in names:
            self.results[name] = run(name, self.root, self.cfg, self.results, self.root / "work" / name)
        return self.results[names[-1]]

    def test_evidence_to_shots(self):
        self.put("sources", [{"id": "manual", "title": "Workshop notes", "notes": "Field recording edit log."}])
        self.put("profile", {"bio": "Workshop facilitator", "audience": "sound editors",
                             "posts": [{"views": 18}, {"views": 90}, {"views": 14}]})
        self.put("brief", {"claims": [{"id": "test", "text": "Our first take had a clipped ending.", "source_ids": ["manual"]}],
                           "steps": [{"text": "Listen to the tail", "spoken": "Listen to the tail of our first take."}]})
        self.stages("profile", "research", "expertise", "strategy", "hooks", "script", "direction")
        self.assertEqual(self.results["script"]["source_ids"], ["manual"])
        self.assertEqual(self.results["script"]["scenes"][-1]["end"], 18)
        self.assertEqual(self.results["direction"]["palette"], self.cfg["brand_colors"])
        self.assertEqual(self.results["profile"]["observations"]["views_comparison"]["highest"]["views"], 90)
        self.assertTrue((self.root / self.results["script"]["artifact"]).is_file())
        self.assertEqual(len(self.results["hooks"]["by_concept"]), 3)

    def test_evidence_block(self):
        self.put("brief", {"claims": [{"text": "Disputed number", "source_ids": ["ghost"]}]})
        self.stages("profile", "research", "expertise", "strategy", "hooks")
        with self.assertRaisesRegex(ValueError, "unsourced claim"):
            self.stages("script")

    def test_local_knowledge_and_approved_source_copy(self):
        library = self.root / "inputs" / "knowledge"
        library.mkdir()
        (library / "transcript.vtt").write_text("WEBVTT\n\n00:00:00.000 --> 00:00:02.000\nMark the cut.\n")
        with ZipFile(library / "notes.docx", "w") as doc:
            doc.writestr("word/document.xml", '<w:document xmlns:w="http://schemas.openxmlformats.org/wordprocessingml/2006/main">'
                         '<w:body><w:p><w:r><w:t>Shot log entry</w:t></w:r></w:p></w:body></w:document>')
        self.put("sources", [{"id": "log", "title": "Editor's log", "approved_excerpt": "Close the clip on room tone.",
                              "audience_questions": ["Where should the cut land?"]}])
        self.put("brief", {"hashtag_topics": ["Sound editing", "Room tone"]})
        self.stages("profile", "research", "expertise", "strategy", "hooks", "script")
        excerpts = {m["source_id"]: m["excerpts"] for m in self.results["expertise"]["materials"]}
        self.assertEqual(excerpts["doc:inputs/knowledge/transcript.vtt"], ["Mark the cut."])
        self.assertEqual(excerpts["doc:inputs/knowledge/notes.docx"], ["Shot log entry"])
        self.assertEqual(self.results["strategy"]["selected"]["pain_point"], "Where should the cut land?")
        self.assertEqual(self.results["script"]["source_ids"], ["log"])
        self.assertEqual(self.results["script"]["hashtags"], ["#SoundEditing", "#RoomTone"])

    def test_edit_only_timing(self):
        self.cfg["mode"] = "edit-only"
        self.put("script", {"title": "Audio edit", "duration": 9, "scenes": [{"spoken": "Start here", "start": 1, "end": 5}]})
        script = self.stages("research", "expertise", "script")
        self.assertEqual((script["duration"], script["scenes"][0]["start"]), (9, 1))
        self.put("script", {"scenes": [{"spoken": "Start here", "start": 5, "end": 4}]})
        with self.assertRaisesRegex(ValueError, "timestamps"):
            self.stages("script")

    def test_performance_retains_denominators(self):
        self.put("performance", [{"hook_category": k, "views": v} for k, v in
                                 [("a", 10), ("a", 30), ("b", 5), ("b", 6)]])
        stats = self.stages("profile", "performance")
        self.assertEqual(stats["metrics"]["views"], {"median": 8, "sample_size": 4})
        self.assertEqual(len(stats["recommendations"]), 1)
        self.assertEqual(self.results["profile"]["learning"], stats["recommendations"])

    @patch("studio.intelligence.read_feed")
    def test_youtube_channel_reads_public_feed_and_merges_export(self, reader):
        self.cfg["profile_url"] = "https://www.youtube.com/channel/UC" + "x"*22
        reader.return_value = [{"title": "A", "url": "https://example.org/a", "creator": "Mica", "views": 15},
                               {"title": "B", "url": "https://example.org/b", "creator": "Mica", "views": 50}]
        self.put("profile", {"posts": [{"title": "A", "url": "https://example.org/a", "views": 12}]})
        report = self.stages("profile")
        self.assertEqual(report["post_count"], 2)
        self.assertEqual(report["brand"]["creator"], "Mica")
        self.assertIn("channel_id=UC", reader.call_args.args[0])

    def test_audio_first_preserves_gaps(self):
        self.cfg["mode"] = "audio-first"
        self.results["assets"]["items"] = [{"kind": "voice", "authorized": True, "path": "raw/audio/original.wav",
                                           "metadata": {"format": {"duration": "15.0"}},
                                           "transcript": [{"text": "Hello", "start": 2, "end": 4},
                                                          {"text": "Again", "start": 10, "end": 11}]}]
        script = self.stages("profile", "research", "expertise", "strategy", "hooks", "script")
        self.assertEqual(script["duration"], 15)
        self.assertEqual(script["scenes"][1]["start"], 10)

    @patch("studio.intelligence.build_opener")
    def test_feed_headlines_remain_discovery(self, opener):
        opener.return_value.open.return_value.__enter__.return_value.read.return_value = (
            b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>New reference</title>'
            b'<link href="https://example.org/article"/><published>2024-01-01</published></entry></feed>')
        rows = read_feed("https://example.org/atom")
        self.assertEqual(rows[0]["confidence"], "discovery")
        self.assertEqual(rows[0]["url"], "https://example.org/article")


if __name__ == "__main__":
    unittest.main()
