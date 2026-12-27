import json
import shutil
import tempfile
import unittest
import wave
from pathlib import Path

from studio import media


@unittest.skipUnless(shutil.which("ffmpeg") and shutil.which("ffprobe"), "FFmpeg required")
class MediaWorkflow(unittest.TestCase):
    def test_render_with_recorded_timing_and_cleared_image(self):
        with tempfile.TemporaryDirectory(prefix="studio-media ") as tmp:
            root = Path(tmp)
            for name in ["raw/footage","raw/audio","inputs"]:
                (root/name).mkdir(parents=True)
            pic = root/"raw/footage/a slide.png"
            media.ff("-f","lavfi","-i","color=c=blue:s=96x96","-frames:v","1","-threads","1",pic)
            video = root/"raw/footage/clip.mp4"
            media.ff("-f","lavfi","-i","color=c=green:s=96x96:r=10:d=2","-c:v","libx264",video)
            wav = root/"raw/audio/voice.wav"
            with wave.open(str(wav),"wb") as file:
                file.setparams((1,2,16000,0,"NONE","none"))
                file.writeframes(b"\0\0"*32000)
            (wav.with_suffix(".srt")).write_text("1\n00:00:00,000 --> 00:00:02,000\nOne line of text.\n",encoding="utf8")
            media.dump(root/"inputs/rights.json",{k:{"authorized":True,"license":"Owned"} for k in
                                                  ["raw/footage/a slide.png","raw/footage/clip.mp4","raw/audio/voice.wav"]})
            media.dump(root/"inputs/edit.json",{"scenes":{
                "1":{"asset":"raw/footage/a slide.png","lower_third":"Detail","shape":"diamond"},
                "2":{"asset":"raw/footage/clip.mp4","in":.25,"speed":1.2,"zoom":1.1,"key_color":"#008000",
                     "bars":[{"label":"Sample","percent":50}]}}})
            media.dump(root/"inputs/translations.json",{"es":["Una línea de texto."]})
            cfg = {"width":160,"height":160,"aspect_ratio":"1:1","fps":10,"creator":"Workshop"}
            stages = {"script":{"format":"carousel","duration":2,
                                "scenes":[{"start":0,"end":1,"spoken":"One line","text":"Start here"},
                                          {"start":1,"end":2,"spoken":"of text.","text":"Finish here"}]},
                      "direction":{"palette":["#121820","#FFCC77"]}}
            for stage in ["assets","visuals","audio","motion","captions","edit"]:
                stages[stage] = media.run(stage,root,cfg,stages,root/"outputs"/stage)
            edit = stages["edit"]
            info = media.probe(root/edit["preview"])
            self.assertEqual([s["codec_type"] for s in info["streams"]],["video","audio"])
            self.assertEqual(edit["frames"],20)
            self.assertEqual(len(edit["slides"]),2)
            self.assertEqual(set(edit["used_assets"]),{"raw/footage/a slide.png","raw/footage/clip.mp4","raw/audio/voice.wav"})
            self.assertTrue((root/stages["captions"]["vtt"]).read_text().startswith("WEBVTT"))
            translated = stages["captions"]["translations"]["es"]
            self.assertIn("Una línea",(root/translated["srt"]).read_text(encoding="utf8"))
            self.assertTrue((root/edit["cover"]).is_file())

    def test_no_voice_and_original_graphic(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            data = {"assets":{"items":[]},"script":{"duration":1,"scenes":[{"start":0,"end":1,
                                                                            "spoken":"Hi","text":"Hi"}]}}
            for stage in ("visuals","audio","motion","captions","edit"):
                data[stage] = media.run(stage,p,{"width":128,"height":128,"fps":10},data,p/stage)
            self.assertFalse(data["audio"]["has_audio"])
            self.assertFalse(data["visuals"]["scenes"][0]["original"])
            self.assertEqual(len(media.probe(p/data["edit"]["preview"])["streams"]),1)


class MediaValidation(unittest.TestCase):
    def test_escape_and_caption_overlap(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            with self.assertRaises(ValueError):
                media.inside(p,"../outside")
            path = p/"bad.json"
            media.dump(path,{"segments":[{"start":0,"end":1,"text":"first"},{"start":.5,"end":2,"text":"second"}]})
            with self.assertRaises(ValueError):
                media.transcript(path,2)

@unittest.skipUnless(shutil.which("espeak-ng") or shutil.which("espeak") or
                     __import__("os").environ.get("STUDIO_TEST_SAPI") == "1",
                     "requires an installed voice accessible to this process")
class InstalledVoice(unittest.TestCase):
    def test_stock_speech(self):
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp)
            script = {"duration":1, "scenes":[{"spoken":"Fold the paper in half."}]}
            result = media.run("audio",p,{"tts":True,"language":"en"},{"assets":{"items":[]},"script":script},p/"out")
            self.assertEqual(result["source"],"local-tts")
            self.assertGreater(result["duration"],.5)
            self.assertEqual(len(result["cues"]),1)
            self.assertTrue((p/result["path"]).is_file())
