"""Animate cleared project stills using a locally installed SVD Diffusers snapshot."""
import contextlib
import json
import os
from pathlib import Path
import shutil
import subprocess
import sys
import tempfile

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from studio.media import visuals
from studio.storage import file_hash, inside


def generate(request):
    if request.get("version") != 1 or request.get("stage") != "visuals":
        raise ValueError("Expected a visuals stage request")
    project = Path(request["project"]).resolve()
    out = Path(request["output"]).resolve()
    out.relative_to(project/"work"/"visuals")
    cfg = request["config"]
    model = Path(os.environ["STUDIO_VIDEO_MODEL_DIR"])
    license_note, revision = cfg["video_model_license"], cfg["video_model_revision"]
    if not model.is_absolute() or not license_note or not revision:
        raise ValueError("Provide a licensed local video model and revision")
    if json.loads((model/"model_index.json").read_text())["_class_name"] != "StableVideoDiffusionPipeline":
        raise ValueError("A StableVideoDiffusionPipeline snapshot is required")
    os.environ["HF_HUB_OFFLINE"] = "1"
    import torch
    from diffusers import StableVideoDiffusionPipeline
    from PIL import Image, ImageOps
    from contextlib import ExitStack

    inputs = request["inputs"].copy()
    inputs["assets"] = {"items":[a for a in inputs["assets"]["items"] if a["kind"] == "image"]}
    selection = visuals(project,cfg,inputs,out)
    gpu = torch.cuda.is_available()
    pipe = StableVideoDiffusionPipeline.from_pretrained(str(model),local_files_only=True,
                torch_dtype=torch.float16 if gpu else torch.float32,use_safetensors=True)
    pipe.to("cuda" if gpu else "cpu")
    count = int(cfg.get("video_frames",14))
    rate = int(cfg.get("video_fps",7))
    if not 2 <= count <= 25 or not 1 <= rate <= 30:
        raise ValueError("video_frames must be 2..25 and video_fps 1..30")
    for index,scene in enumerate(selection["scenes"]):
        reference = inside(project,scene["path"])
        with Image.open(reference) as img:
            initial = ImageOps.fit(img.convert("RGB"),(1024,576))
        seed = int(cfg.get("video_seed",1))+index
        with torch.inference_mode():
            frames = pipe(initial,width=1024,height=576,num_frames=count,fps=rate,decode_chunk_size=2,
                          generator=torch.Generator("cpu").manual_seed(seed)).frames[0]
        if len(frames) != count:
            raise ValueError("Video model returned an unexpected frame count")
        video = out/f"generated-{index+1:03}.mp4"
        with tempfile.TemporaryDirectory(dir=out) as scratch:
            for n,frame in enumerate(frames):
                frame.save(Path(scratch)/f"{n:04}.png")
            subprocess.run(["ffmpeg","-nostdin","-v","error","-n","-framerate",str(rate),"-i",
                str(Path(scratch)/"%04d.png"),"-c:v","libx264","-pix_fmt","yuv420p",str(video)],check=True)
        scene.update(reference=scene["path"],reference_sha256=file_hash(reference),
                     reference_original=scene["original"],path=video.relative_to(project).as_posix(),
                     original=False,kind="video",seed=seed,sha256=file_hash(video),
                     model_revision=revision,model_license=license_note)
    selection["generation"] = {"model":model.name,"revision":revision,"license":license_note,"frames":count,"fps":rate}
    return selection


if __name__ == "__main__":
    request = json.load(sys.stdin)
    with contextlib.redirect_stdout(sys.stderr):
        result = generate(request)
    json.dump(result,sys.stdout)
