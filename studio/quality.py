"""Independent media inspection, source tracing, review packages and approved export."""
from __future__ import annotations

import hashlib
import json
import math
import re
import shutil
import subprocess
from zipfile import ZIP_DEFLATED, ZIP_STORED, ZipFile
import tempfile
from datetime import datetime, timezone
from pathlib import Path
from fractions import Fraction
from .storage import file_hash as _digest, inside as _local

WEIGHTS = {"hook": 8, "narrative": 8, "audience": 6, "brand": 7, "editing": 8,
           "motion": 5, "evidence": 12, "rights": 10, "timing": 8, "captions": 8,
           "audio": 6, "format": 6, "integrity": 8}
FORMATS = {"mp4", "webm", "master", "audio"}
RATIOS = {"9:16": (1080, 1920), "1:1": (1080, 1080),
          "4:5": (1080, 1350), "16:9": (1920, 1080)}


def _canonical(value):
    return json.dumps(value, sort_keys=True, ensure_ascii=False,
                      separators=(",", ":"), allow_nan=False).encode("utf-8")


def _write(project, out, name, value):
    path = out / name
    # An unpublished stage directory belongs to this invocation.
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
                    encoding="utf-8")
    return path.resolve().relative_to(project.resolve()).as_posix()


def _tool(name, *args):
    exe = shutil.which(name)
    if not exe:
        raise ValueError(f"Install {name} and add it to PATH to inspect or export media.")
    result = subprocess.run([exe, *map(str, args)], stdin=subprocess.DEVNULL,
                            capture_output=True, timeout=1800)
    if result.returncode:
        raise ValueError(f"{name} failed: " + result.stderr.decode("utf-8", "replace")[-900:])
    return result.stdout


def _inspect(path, decode=True):
    info = json.loads(_tool("ffprobe", "-v", "error", "-protocol_whitelist", "file,pipe", "-show_streams", "-show_format",
                            "-of", "json", path))
    if decode:
        _tool("ffmpeg", "-nostdin", "-v", "error", "-xerror", "-protocol_whitelist", "file,pipe", "-i", path, "-map", "0:v?",
              "-map", "0:a?", "-f", "null", "-")
    return info


def _levels(path):
    result = subprocess.run([shutil.which("ffmpeg"), "-nostdin", "-hide_banner", "-nostats",
                             "-protocol_whitelist", "file,pipe", "-i", str(path), "-map", "0:a:0",
                             "-vn", "-af", "volumedetect", "-f", "null", "-"],
                            stdin=subprocess.DEVNULL, capture_output=True, timeout=1800)
    if result.returncode:
        raise ValueError("Could not measure the encoded audio.")
    values = dict(re.findall(r"(mean_volume|max_volume): ([-.\d]+) dB",
                             result.stderr.decode("utf8", "replace")))
    if not values:
        raise ValueError("Audio analysis produced no signal measurements.")
    return {k:float(v) for k,v in values.items()}


def _human_review(project, config, fingerprint, required):
    if not required:
        return []
    path = _local(project, config.get("quality_review", "inputs/quality-review.json"))
    if not path.exists():
        return sorted(required)
    review = json.loads(path.read_text(encoding="utf-8-sig"))
    if (review.get("fingerprint") != fingerprint or
            not str(review.get("reviewer", "")).strip()):
        return sorted(required)
    return sorted(check for check in required if review.get("checks", {}).get(check) is not True)


def _caption_cues(path):
    blocks = re.split(r"\n\s*\n", path.read_text(encoding="utf-8-sig").strip())
    result = []
    for block in blocks:
        if not block.strip():
            continue
        lines = block.splitlines()
        if lines and lines[0].startswith("WEBVTT"):
            continue
        index = next((i for i, line in enumerate(lines) if "-->" in line), None)
        if index is None:
            raise ValueError("Missing cue timestamps")
        times = []
        for part in lines[index].split("-->"):
            match = re.fullmatch(r"(\d+):([0-5]\d):([0-5]\d)[.,](\d{3})", part.strip())
            if not match:
                raise ValueError("Invalid cue timestamp")
            h, m, s, ms = map(int, match.groups())
            times.append(3600*h + 60*m + s + ms/1000)
        if len(times) != 2:
            raise ValueError("Expected one interval per cue")
        result.append((*times, " ".join(" ".join(lines[index+1:]).split())))
    return result


def _review(project, config, data, out):
    issues = []
    checks = dict.fromkeys(WEIGHTS, True)
    def issue(category, code, message, correction, severity="critical", start=None):
        checks[category] = False
        issues.append(dict(category=category, code=code, severity=severity, message=message,
                           correction=correction, start_seconds=start))

    edit, audio, captions = (data.get(k, {}) for k in ("edit", "audio", "captions"))
    scenes = data.get("script", {}).get("scenes", [])
    sources = {s["id"]: s for s in data.get("research", {}).get("sources", [])}
    claims = {c["id"]: c for c in data.get("expertise", {}).get("claims", [])}
    items = {a["path"]: a for a in data.get("assets", {}).get("items", [])}
    if not scenes:
        issue("narrative", "empty_script", "The production script has no scenes.", "Supply a timed script.")
    elif not any(str(s.get("spoken") or s.get("text") or "").strip() for s in scenes):
        issue("narrative", "empty_copy", "Scenes contain no dialogue or visible copy.", "Revise the script.")
    if not data.get("hooks", {}).get("selected", {}).get("line") and not (
            scenes and str(scenes[0].get("text") or scenes[0].get("spoken") or "").strip()):
        issue("hook", "missing_hook", "No opening copy was supplied.", "Set a clear opening line.", "major")
    if not (data.get("strategy", {}).get("selected", {}).get("audience") or config.get("audience")):
        issue("audience", "audience_unspecified", "The intended audience is missing.", "Set the audience.", "minor")
    if not (data.get("direction", {}).get("palette") or config.get("brand_colors")):
        issue("brand", "palette_unspecified", "No color palette is recorded.", "Record the palette.", "minor")
    if not data.get("motion", {}).get("scenes"):
        issue("motion", "missing_composition", "No scene compositions are documented.",
              "Supply the editable motion plan.", "major")

    used = edit.get("used_assets", [])
    for name in used:
        item = items.get(name, {})
        try:
            p = _local(project, name)
            valid = p.is_file() and item.get("sha256") == _digest(p)
        except (ValueError, OSError):
            valid = False
        if not valid or not item.get("authorized") or not item.get("license"):
            issue("rights", "unverified_asset", f"Use or identity of {name} is unverified.",
                  "Record usage rights in the asset manifest or replace the asset.")

    required = set(config.get("required_reviews", []))
    generated = data.get("visuals", {})
    if generated.get("generation"):
        for shot in generated["scenes"]:
            artifact = _local(project,shot["path"])
            if not (shot.get("model_license") and shot.get("model_revision") and artifact.is_file()
                    and _digest(artifact) == shot.get("sha256")):
                issue("rights","generated_provenance","Generated media provenance is incomplete.",
                      "Record its model revision, applicable license and artifact digest.")
            if shot.get("reference_original"):
                source = items.get(shot.get("reference"),{})
                if not source.get("authorized") or source.get("sha256") != shot.get("reference_sha256"):
                    issue("rights","generated_reference","A generation reference has unverified rights.",
                          "Choose an authorized source and regenerate the shot.")
        required.add("generated_asset_license")
    for scene in scenes:
        refs = set(scene.get("source_ids", []))
        for cid in scene.get("claim_ids", []):
            required.add("factual_accuracy")
            if cid not in claims:
                issue("evidence", "unknown_claim", f"Scene references unknown claim {cid}.",
                      "Link the scene to an approved claim.", start=scene.get("start"))
            else:
                refs.update(claims[cid].get("source_ids", []))
                if not claims[cid].get("source_ids") and not scene.get("source_ids"):
                    issue("evidence", "unsupported_claim", f"Claim {cid} lacks a source.",
                          "Supply a traceable source.", start=scene.get("start"))
        if refs:
            required.add("factual_accuracy")
        for ref in refs:
            if ref not in sources:
                issue("evidence", "unknown_source", f"Source {ref} is missing from the research register.",
                      "Correct the source references.", start=scene.get("start"))
    if data.get("expertise", {}).get("conflicts"):
        required.add("conflicting_claims")

    media = {}
    levels = {}
    preview_hash = None
    duration = float(edit.get("duration", 0) or 0)
    rate = float(edit.get("fps", 30) or 30)
    tolerance = max(0.075, 2 / max(rate, 1))
    try:
        preview = _local(project, edit.get("preview"))
        preview_hash = _digest(preview)
        media = _inspect(preview)
        video = next(stream for stream in media["streams"] if stream["codec_type"] == "video")
        if (video["width"], video["height"]) != (edit.get("width"), edit.get("height")):
            issue("format", "dimensions", "Encoded dimensions differ from the edit plan.",
                  "Render with the planned dimensions.")
        aspect = config.get("aspect_ratio", "")
        if aspect in RATIOS:
            w, h = RATIOS[aspect]
            if abs(video["width"]/video["height"] - w/h) > 0.01:
                issue("format", "aspect_ratio", "Encoded aspect ratio differs from the brief.",
                      "Render using the configured aspect ratio.")
        still = preview.suffix.lower() in {".png", ".jpg", ".jpeg", ".webp"}
        if not still:
            measured = float(media["format"]["duration"])
            frame_rate = float(Fraction(video["avg_frame_rate"]))
            if abs(frame_rate-rate) > 0.01:
                issue("editing", "frame_rate", "Encoded frame rate differs from the approved timeline.",
                      "Render at the planned frame rate.")
            frames = data.get("motion", {}).get("scenes", [])
            if frames and "start_frame" in frames[0]:
                cursor = 0
                for scene in frames:
                    if scene["start_frame"] != cursor or scene["end_frame"] <= cursor:
                        issue("editing", "frame_gap", "A scene has an empty or noncontiguous frame range.",
                              "Rebuild the motion timeline.", start=cursor/rate)
                        break
                    cursor = scene["end_frame"]
                if abs(cursor/rate - measured) > tolerance:
                    issue("editing", "timeline_end", "Last planned frame differs from the encoded end.",
                          "Conform and render the complete timeline.")
            if abs(measured - duration) > tolerance:
                issue("timing", "duration", f"Encoded duration {measured:g}s differs from plan {duration:g}s.",
                      "Conform the timeline and render again.")
            duration = measured
            encoded_audio = any(s["codec_type"] == "audio" for s in media["streams"])
            if encoded_audio:
                levels = _levels(preview)
                if levels["max_volume"] < -80 and audio.get("has_audio"):
                    issue("audio", "silent_mix", "The requested mix contains no audible signal.",
                          "Inspect the original recording and mix settings.")
                elif levels["max_volume"] < -40 and audio.get("has_audio"):
                    issue("audio", "quiet_mix", "The peak of the requested mix is below -40 dBFS.",
                          "Listen to the preview and adjust the gain if needed.", "major")
            elif audio.get("has_audio"):
                issue("audio", "missing_audio", "The expected audio stream is absent.", "Restore the mix.")
        if edit.get("cover"):
            _inspect(_local(project, edit["cover"]))
    except (ValueError, OSError, StopIteration, KeyError, ZeroDivisionError, subprocess.TimeoutExpired) as exc:
        issue("integrity", "decode_failure", f"Media inspection failed: {exc}",
              "Check the renderer and source files, then render again.")

    cues = captions.get("cues", [])
    last = 0.0
    if audio.get("has_audio") and not cues and any(s.get("spoken") for s in scenes):
        issue("captions", "missing_captions", "Spoken content has no caption cues.", "Supply timed captions.")
    for cue in cues:
        start, end = float(cue["start"]), float(cue["end"])
        if not (math.isfinite(start) and math.isfinite(end) and last - 0.002 <= start < end
                and end <= duration + tolerance and str(cue.get("text", "")).strip()):
            issue("captions", "cue_timing", "Caption is empty, overlapping, or outside the preview.",
                  "Retime cues against the supplied recording.", start=start if math.isfinite(start) else None)
        last = end
    for fmt in ("srt", "vtt"):
        if not cues and not captions.get(fmt):
            continue
        try:
            expected = [(float(c["start"]), float(c["end"]), " ".join(c["text"].split())) for c in cues]
            actual = _caption_cues(_local(project, captions.get(fmt)))
            if len(expected) != len(actual) or any(abs(a-d)>0.002 or abs(b-e)>0.002 or c!=f
                    for (a,b,c),(d,e,f) in zip(expected, actual)):
                raise ValueError("Encoded cues differ from the caption plan")
        except (ValueError, OSError) as exc:
            issue("captions", "caption_sidecar", f"{fmt.upper()} validation failed: {exc}",
                  "Regenerate the subtitle files from the timed caption plan.")

    # Bind editorial attestations to the actual preview, sources, claims, rights, and cue contents.
    translations = captions.get("translations",{})
    for lang,track in translations.items():
        required.add("caption_translation_" + lang)
        for fmt in ("srt","vtt"):
            actual = _caption_cues(_local(project,track[fmt]))
            if len(actual) != len(cues) or any(abs(a-c["start"])>.002 or abs(b-c["end"])>.002 or not text.strip()
                    for (a,b,text),c in zip(actual,cues)):
                issue("captions","translated_timing",f"Timing differs in {lang}.","Regenerate translated captions.")
    fingerprint = hashlib.sha256(_canonical({"preview":preview_hash, "script":scenes, "claims":claims,
             "translations":{lang:t["cues"] for lang,t in translations.items()}, "generation":generated.get("generation"),
             "sources":sources, "used_assets":[items.get(n) for n in used], "cues":cues})).hexdigest()
    missing = _human_review(project, config, fingerprint, required)
    for review in missing:
        issue("evidence", "human_review", f"An independent reviewer must check {review}.",
              f"Inspect the preview and evidence, then attest to {review} for this fingerprint.")
    weights = {**WEIGHTS, **config.get("quality_weights", {})}
    if set(weights) != set(WEIGHTS) or any(type(n) not in (int,float) or not math.isfinite(n) or n < 0
                    for n in weights.values()) or abs(sum(weights.values()) - 100) > 1e-6:
        raise ValueError("quality_weights must contain known, nonnegative weights totaling 100.")
    threshold = float(config.get("quality_threshold", 80))
    if not 0 <= threshold <= 100:
        raise ValueError("quality_threshold must be within 0..100.")
    score = sum(weights[k] for k, ok in checks.items() if ok)
    report = {"score":score, "threshold":threshold, "checks":checks, "weights":weights,
              "passed":score >= threshold and not any(i["severity"]=="critical" for i in issues),
              "issues":issues, "review_fingerprint":fingerprint, "required_reviews":sorted(required),
              "missing_reviews":missing, "review_template":{"fingerprint":fingerprint,"reviewer":"",
                    "checks":{k:False for k in sorted(required)}}, "preview_sha256":preview_hash,
              "streams":media.get("streams", []), "audio_levels_dbfs":levels,
              "scope":"Structural checks and full decode. Final human review covers editorial merit, readability, audio mix and synchronization."}
    return {**report, "report":_write(project,out,"quality.json",report)}

def _revision(project, config, data, out):
    qa = data["qa"]
    action, target, overrides = "accept", None, {}
    fixes = []
    if not qa["passed"]:
        correctable = {"caption_sidecar":"captions", "palette_unspecified":"direction",
                       "duration":"edit", "dimensions":"edit", "missing_audio":"edit"}
        problems = [i for i in qa["issues"] if i["severity"] in {"critical", "major", "minor"}]
        codes = {i["code"] for i in problems}
        if codes and codes <= correctable.keys():
            sequence = ("direction", "captions", "edit")
            target = next(stage for stage in sequence if stage in {correctable[k] for k in codes})
            if "palette_unspecified" in codes:
                overrides["brand_colors"] = ["#162131", "#F5F7FA", "#83DBC9"]
            action = "rerun"
        else:
            action = "escalate"
        fixes = [i["correction"] for i in problems]
    result = {"action":action, "rerun_from":target, "overrides":overrides, "changes":fixes,
              "quality_report":qa["report"]}
    return {**result, "log":_write(project,out,"revision.json",result)}


def _package(project, config, data, out):
    qa, edit = data["qa"], data["edit"]
    files = {"quality":qa["report"]}
    for label in ("preview","cover"):
        if edit.get(label):
            files[label] = edit[label]
    if "preview" not in files:
        raise ValueError("A preview is required for a review package.")
    for n, path in enumerate(edit.get("slides", []), start=1):
        files[f"slide-{n:03}"] = path
    for label in ("srt", "vtt"):
        if data.get("captions", {}).get(label):
            files[label] = data["captions"][label]
        for lang,track in data.get("captions",{}).get("translations",{}).items():
            files[label+"-"+lang] = track[label]
    if data.get("motion", {}).get("timeline"):
        files["timeline"] = data["motion"]["timeline"]
    for name in ("script","research","direction","strategy","hooks","assets","visuals","motion","edit","revision"):
        files[name] = _write(project,out,name + ".json",data.get(name,{}))
    if data.get("_history"):
        files["history"] = _write(project,out,"history.json",data["_history"])
    selected = data.get("strategy", {}).get("selected", {})
    title = selected.get("title") or config.get("title") or config.get("creator") or "Production"
    script = data["script"]
    caption = script.get("caption") or " ".join(filter(None, [title,selected.get("cta")]))
    copy = {"caption":caption, "hashtags":script.get("hashtags", []),
            "platform":config.get("platform",""), "aspect_ratio":config.get("aspect_ratio",""),
            "publishing_recommendation":"Review the cover crop and closed captions in the platform preview before scheduling."}
    files["publishing"] = _write(project,out,"publishing.json",copy)
    # Keep a portable working set with the approved timeline, overlays and selected media.
    selected_paths = set(edit.get("used_assets",[]))
    for shot in data.get("visuals",{}).get("scenes",[]):
        selected_paths.add(shot["path"])
        if shot.get("reference"):
            selected_paths.add(shot["reference"])
    for name in (data.get("audio",{}).get("path"), data.get("motion",{}).get("timeline")):
        if name:
            selected_paths.add(name)
    preview_dir = _local(project,edit["preview"]).parent
    selected_paths.update(f.relative_to(project).as_posix() for f in preview_dir.glob("scene-*.ass"))
    bundle = out/"editable.zip"
    with ZipFile(bundle,"x",allowZip64=True) as archive:
        archive.writestr("production.json",_canonical({"configuration":config,"script":script,
            "visuals":data.get("visuals",{}),"audio":data.get("audio",{}),"captions":data.get("captions",{}),
            "timeline":data.get("motion",{}),"assets":data.get("assets",{})}),compress_type=ZIP_DEFLATED)
        for name in sorted(selected_paths):
            file = _local(project,name)
            if file.is_file():
                archive.write(file,file.relative_to(project).as_posix(),compress_type=ZIP_STORED)
            elif qa["passed"]:
                raise ValueError(f"Editable media is missing: {name}")
    files["editable"] = bundle.relative_to(project).as_posix()
    hashes = {label:_digest(_local(project,path)) for label,path in files.items()}
    if hashes["preview"] != qa["preview_sha256"]:
        raise ValueError("Preview changed since inspection. Run quality review again.")
    metadata = {"schema":1,"eligible":bool(qa["passed"]), "files":files, "sha256":hashes,
                "formats":config.get("export_formats",["mp4"]),
                "ratios":config.get("export_ratios",[]), "score":qa["score"],
                "has_audio":any(s["codec_type"]=="audio" for s in qa.get("streams",[])),
                "review_fingerprint":qa["review_fingerprint"]}
    if not set(metadata["formats"]) <= FORMATS or not set(metadata["ratios"]) <= RATIOS.keys():
        raise ValueError("Unknown export_formats or export_ratios value.")
    if "audio" in metadata["formats"] and not metadata["has_audio"]:
        raise ValueError("Audio-only export requires a preview containing audio.")
    package = _write(project,out,"review-package.json",metadata)
    return {**metadata, "package":package,"package_sha256":_digest(_local(project,package))}


def _export(project, data, out):
    if any(out.iterdir()):
        raise ValueError("Export requires a fresh directory to preserve existing deliverables.")
    with tempfile.TemporaryDirectory(dir=out, prefix=".preparing-") as temporary:
        staged = Path(temporary) / "deliverables"
        staged.mkdir()
        final = out / "deliverables"
        archive = _export_files(project, data, staged, final)
        staged.rename(final)
        return archive


def _export_files(project, data, out, final):
    approval, decision = data["approval"], data.get("_decision", {})
    manifest_file = _local(project,approval["package"])
    digest = _digest(manifest_file)
    if decision.get("decision") != "approve" or decision.get("package_sha256") != digest:
        raise ValueError("Explicit approval of this exact review package is required.")
    package = json.loads(manifest_file.read_text(encoding="utf-8"))
    if not package.get("eligible"):
        raise ValueError("The review package has unresolved quality issues.")
    if out.exists() and any(out.iterdir()):
        raise ValueError("Export requires a fresh directory to preserve existing deliverables.")
    paths = {k:_local(project,v) for k,v in package["files"].items()}
    for name,path in paths.items():
        if _digest(path) != package["sha256"][name]:
            raise ValueError(f"Reviewed file {name} has changed. Generate a new review package.")
    outputs = {}
    def record(name,path):
        outputs[name] = {"path":(final/path.name).relative_to(project.resolve()).as_posix(),
                         "sha256":_digest(path), "bytes":path.stat().st_size}
    for name, path in paths.items():
        if not re.fullmatch(r"[a-zA-Z0-9_-]+", name):
            raise ValueError("Invalid review package file label.")
        copy = out / (name + path.suffix)
        with path.open("rb") as src, copy.open("xb") as dst:
            shutil.copyfileobj(src,dst)
        if _digest(copy) != package["sha256"][name]:
            raise ValueError("Source changed during export.")
        record(name,copy)
    source = out / ("preview"+paths["preview"].suffix)
    info = _inspect(source)
    src_video = next(s for s in info["streams"] if s["codec_type"]=="video")
    source_duration = float(info["format"].get("duration", 0))
    def encode(label, filename, options, dimensions=None, audio_only=False):
        target = out / filename
        _tool("ffmpeg","-nostdin","-v","error","-n","-i",source,*options,target)
        result = _inspect(target)
        videos = [s for s in result["streams"] if s["codec_type"]=="video"]
        audios = [s for s in result["streams"] if s["codec_type"]=="audio"]
        if audio_only:
            if not audios or videos:
                raise ValueError(f"Invalid audio export {filename}.")
        else:
            size = dimensions or (src_video["width"], src_video["height"])
            if not videos or (videos[0]["width"], videos[0]["height"]) != size:
                raise ValueError(f"Unexpected export dimensions in {filename}.")
            expected_codec = {"webm":"vp9","master":"prores"}.get(label,"h264")
            if videos[0]["codec_name"] != expected_codec or (package["has_audio"] and not audios):
                raise ValueError(f"Unexpected export streams in {filename}.")
        if abs(float(result["format"]["duration"]) - source_duration) > 0.2:
            raise ValueError(f"Unexpected export duration in {filename}.")
        record(label,target)
    for fmt in package["formats"]:
        if fmt == "webm":
            encode("webm","video.webm",["-c:v","libvpx-vp9","-crf","30","-b:v","0","-c:a","libopus"])
        elif fmt == "master":
            encode("master","master.mov",["-c:v","prores_ks","-profile:v","3","-pix_fmt","yuv422p10le","-c:a","pcm_s24le"])
        elif fmt == "audio":
            encode("audio","audio.wav",["-vn","-c:a","pcm_s24le"],audio_only=True)
        elif fmt == "mp4" and source.suffix.lower() != ".mp4":
            encode("mp4","video.mp4",["-c:v","libx264","-pix_fmt","yuv420p","-c:a","aac","-movflags","+faststart"])
    for ratio in package["ratios"]:
        w,h = RATIOS[ratio]
        key = ratio.replace(":","x")
        vf = f"scale={w}:{h}:force_original_aspect_ratio=decrease:force_divisible_by=2,pad={w}:{h}:(ow-iw)/2:(oh-ih)/2,setsar=1"
        encode(key,key+".mp4",["-vf",vf,"-c:v","libx264","-pix_fmt","yuv420p","-c:a","aac","-movflags","+faststart"],(w,h))
    archive = {"package_sha256":digest, "decision":decision, "outputs":outputs,
               "exported_at":datetime.now(timezone.utc).isoformat()}
    _write(project,out,"archive.json",archive)
    return {**archive,"archive":(final/"archive.json").relative_to(project).as_posix()}


def run(stage, project: Path, config: dict, inputs: dict, out: Path) -> dict:
    project, out = Path(project).resolve(), Path(out).resolve()
    out.relative_to(project)
    out.mkdir(parents=True,exist_ok=True)
    if stage == "qa":
        return _review(project,config,inputs,out)
    if stage == "revision":
        return _revision(project,config,inputs,out)
    if stage == "approval":
        return _package(project,config,inputs,out)
    if stage == "export":
        return _export(project,inputs,out)
    raise ValueError(f"Unknown quality skill: {stage}")
