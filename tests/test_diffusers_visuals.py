import hashlib
import json
import os
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

from adapters.diffusers_visuals import generate

try:
    from PIL import Image
except ImportError:
    Image = None


class VisualProviderTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.model = self.root / "model"
        self.model.mkdir()
        (self.model/"model_index.json").write_text(json.dumps({"_class_name":"StableDiffusionPipeline"}))
        env = patch.dict(os.environ, {"STUDIO_IMAGE_MODEL_DIR":str(self.model)})
        env.start()
        self.addCleanup(env.stop)
        self.out = self.root/"work/visuals/version/adapter"
        self.out.mkdir(parents=True)
        self.request = {"version":1,"stage":"visuals","project":str(self.root),"output":str(self.out),
                        "config":{"image_model_revision":"fixture-v1","image_model_license":"Fixture"},
                        "inputs":{"direction":{"palette":["#111111","#ffffff"]},
                                  "script":{"scenes":[{"visual":"A feather"},{"visual":"Tree bark"}]}}}

    def test_requires_trusted_model_and_stage_directory(self):
        self.request["output"] = str(self.model)
        with self.assertRaises(ValueError):
            generate(self.request)
        self.request["output"] = str(self.out)
        self.request["config"].pop("image_model_license")
        with self.assertRaisesRegex(ValueError,"license"):
            generate(self.request)

    @unittest.skipUnless(Image is not None,"Pillow required to validate PNG output")
    def test_contract_with_injected_renderer(self):
        calls = []
        def load(folder,device):
            self.assertEqual(self.model,folder)
            def render(prompt,seed,w,h,steps,guidance):
                calls.append((prompt,seed))
                return Image.new("RGB",(w,h),(16,32,48))
            return render
        result = generate(self.request,load=load)
        self.assertEqual([1,2],[seed for _,seed in calls])
        self.assertEqual(["#111111","#ffffff"],result["palette"])
        for item in result["scenes"]:
            path = self.root/item["path"]
            with Image.open(path) as img:
                self.assertEqual("PNG",img.format)
                self.assertEqual((result["generation"]["width"],result["generation"]["height"]),img.size)
                img.verify()
            self.assertEqual(hashlib.sha256(path.read_bytes()).hexdigest(),item["sha256"])
            self.assertFalse(item["original"])
        with self.assertRaisesRegex(ValueError,"empty"):
            generate(self.request,load=load)
