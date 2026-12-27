"""Local, optional Stable Diffusion adapter for the studio visuals stage."""
import contextlib
import hashlib
import json
import math
import os
from pathlib import Path
import sys

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from studio.media import geometry, palette


def load_model(folder, device):
    os.environ["HF_HUB_OFFLINE"] = "1"
    os.environ["HF_HUB_DISABLE_TELEMETRY"] = "1"
    import torch
    from diffusers import StableDiffusionPipeline

    if device == "auto":
        device = "cuda" if torch.cuda.is_available() else "cpu"
    if device == "cuda" and not torch.cuda.is_available():
        raise ValueError("CUDA was requested but is unavailable.")
    dtype = torch.float16 if device == "cuda" else torch.float32
    pipe = StableDiffusionPipeline.from_pretrained(str(folder), local_files_only=True,
                                                   use_safetensors=True, torch_dtype=dtype)
    pipe.to(device)
    pipe.set_progress_bar_config(disable=True)

    def render(prompt, seed, width, height, steps, guidance):
        generator = torch.Generator(device="cpu").manual_seed(seed)
        with torch.inference_mode():
            result = pipe(prompt=prompt, generator=generator, width=width, height=height,
                          num_inference_steps=steps, guidance_scale=guidance)
        if result.nsfw_content_detected and any(result.nsfw_content_detected):
            raise ValueError("The model flagged a generated scene for review.")
        return result.images[0]
    return render


def generate(request, load=load_model):
    if request.get("version") != 1 or request.get("stage") != "visuals":
        raise ValueError("Expected a version 1 visuals request.")
    cfg, inputs = request["config"], request["inputs"]
    project, out = Path(request["project"]).resolve(), Path(request["output"]).resolve()
    out.relative_to(project / "work" / "visuals")
    if not out.is_dir() or any(out.iterdir()):
        raise ValueError("Expected an empty, allocated visuals adapter directory.")
    model_name = os.environ.get("STUDIO_IMAGE_MODEL_DIR", "")
    model = Path(model_name)
    if not model.is_absolute() or not (model / "model_index.json").is_file():
        raise ValueError("STUDIO_IMAGE_MODEL_DIR must name an installed local Diffusers snapshot.")
    index = json.loads((model / "model_index.json").read_text(encoding="utf-8"))
    if index.get("_class_name") != "StableDiffusionPipeline":
        raise ValueError("This adapter supports StableDiffusionPipeline snapshots.")
    license_note = cfg.get("image_model_license")
    revision = cfg.get("image_model_revision")
    if not all(isinstance(value,str) and value.strip() for value in (license_note, revision)):
        raise ValueError("Record the model revision and applicable license in project.json.")
    device = cfg.get("image_device", "auto")
    steps = cfg.get("image_steps", 25)
    seed = cfg.get("image_seed", 1)
    guidance = cfg.get("image_guidance", 7.5)
    if (device not in {"auto", "cpu", "cuda"} or type(steps) is not int or not 1 <= steps <= 100
        or type(seed) is not int or not 0 <= seed <= 2**32-1 or type(guidance) not in (int,float)
        or not math.isfinite(guidance) or not 0 <= guidance <= 25):
        raise ValueError("Invalid image_device, image_steps, image_seed, or image_guidance.")
    scenes = inputs["script"]["scenes"]
    if not isinstance(scenes,list) or not scenes:
        raise ValueError("Expected at least one scripted scene.")
    w,h,_ = geometry(cfg)
    # Stay close to the model's native area while matching the delivery aspect ratio.
    scale = min(768/max(w,h), 512/math.sqrt(w*h))
    width,height = (max(64, round(n*scale/8)*8) for n in (w,h))
    colors = palette(cfg, inputs)
    render = load(model.resolve(),device)
    selected = []
    for i,scene in enumerate(scenes, start=1):
        visual = scene.get("visual") or scene.get("text")
        if not isinstance(visual,str) or not visual.strip():
            raise ValueError(f"Scene {i} needs a visual description.")
        prompt = f"{visual.strip()}. {cfg.get('visual_style','Editorial photography')}. Palette {', '.join(colors)}. Unlettered background with space for overlaid titles."
        scene_seed = (seed+i-1) % 2**32
        img = render(prompt, scene_seed, width, height, steps, guidance)
        if img.size != (width,height):
            raise ValueError("Generated image dimensions differ from the requested dimensions.")
        target = out / f"image-{i:03}.png"
        with target.open("xb") as stream:
            img.convert("RGB").save(stream, format="PNG")
        selected.append({"path":target.relative_to(project).as_posix(),"kind":"image","original":False,
                         "in":0,"seed":scene_seed,"prompt":prompt,"sha256":hashlib.sha256(target.read_bytes()).hexdigest(),
                         "model_revision":revision,"model_license":license_note})
    return {"scenes":selected,"palette":colors,"usage":{}, "generation":{"model":model.name,
             "revision":revision,"license":license_note,"width":width,"height":height,"steps":steps,
             "guidance":guidance, "device_preference":device}}


if __name__ == "__main__":
    request = json.load(sys.stdin)
    with contextlib.redirect_stdout(sys.stderr):
        result = generate(request)
    json.dump(result,sys.stdout,ensure_ascii=True,allow_nan=False)
