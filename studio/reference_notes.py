"""Read-only video reference analysis. Frames exist only in memory."""
import json
import re
import shutil
import subprocess
from pathlib import Path
from statistics import mean

from .storage import inside

VIDEO = {".mp4", ".mov", ".mkv", ".avi", ".webm", ".m4v"}


def inspect(project, cfg):
    folder = inside(project, cfg.get("folders", {}).get("references", "references"))
    reports = []
    for video in sorted(folder.rglob("*")):
        if not video.is_file() or video.suffix.lower() not in VIDEO:
            continue
        name = video.relative_to(project).as_posix()
        inside(project, name)
        report = {"file": name, "frames": [], "observations": []}
        for ext in (".vtt", ".srt", ".txt"):
            path = video.with_suffix(ext)
            if path.is_file():
                inside(project, path.relative_to(project).as_posix())
                with path.open(encoding="utf-8-sig",errors="replace") as stream:
                    report["transcript_excerpt"] = stream.read(3500)
                lines = [s.strip() for s in report["transcript_excerpt"].splitlines() if s.strip()
                         and "-->" not in s and not s.strip().isdigit() and s.strip()!="WEBVTT"]
                if lines:
                    form = "a question" if "?" in lines[0] else "a statement"
                    report["observations"].append(f"The supplied transcript opens with {form}.")
                break
        reports.append(report)
        if not shutil.which("ffprobe") or not shutil.which("ffmpeg"):
            report["limitation"] = "Frame inspection unavailable. Supply time-coded viewing notes or use a video-capable assistant."
            continue
        try:
            common = ["-v","error","-protocol_whitelist","file,pipe"]
            meta = json.loads(subprocess.check_output(["ffprobe",*common,"-select_streams","v:0",
                "-show_entries","stream=width,height:format=duration","-of","json",str(video)],timeout=20,stderr=subprocess.DEVNULL))
            duration = float(meta["format"]["duration"])
            stream = meta["streams"][0]
            report.update(duration=duration, width=stream["width"], height=stream["height"])
            for part in (.03,.32,.62,.90):
                t = round(duration * part, 3)
                raw = subprocess.check_output(["ffmpeg","-nostdin",*common,"-ss",str(t),"-i",str(video),
                      "-frames:v","1","-vf","scale=24:24","-pix_fmt","rgb24","-f","rawvideo","pipe:1"],
                      timeout=20,stderr=subprocess.DEVNULL)
                if len(raw) != 24*24*3:
                    continue
                rgb = [round(mean(raw[i::3])) for i in range(3)]
                report["frames"].append({"second":t,"mean_rgb":rgb,"mean_color":"#%02X%02X%02X"%tuple(rgb)})
            if report["frames"]:
                report["observations"].append("Sampled frame-average colors at the recorded timestamps.")
            window = min(duration,45)
            changes = subprocess.run(["ffmpeg","-nostdin",*common,"-i",str(video),"-t",str(window),"-an",
                "-vf","scale=160:-2,select=gt(scene\\,0.35),metadata=print:file=-","-f","null","-"],
                capture_output=True,timeout=30,check=True)
            cuts = [float(n) for n in re.findall(rb"pts_time:([\d.]+)",changes.stdout)]
            report["visual_change_times"] = cuts
            report["observations"].append(f"{len(cuts)} large visual changes detected in the first {window:g}s (approximate).")
            if not report["frames"]:
                report["limitation"] = "No frame samples decoded."
        except (OSError, ValueError, KeyError, IndexError, subprocess.SubprocessError):
            report["limitation"] = "Incomplete decode. Use the transcript or time-coded viewing notes."
    return reports


def visual_brief(topic, refs, brand, card, day):
    obs = card.get("reference_observations", [])
    if not isinstance(obs,list) or any(not isinstance(v,str) for v in obs):
        raise ValueError("reference_observations must be a list of attributed viewing notes")
    frames = [f for ref in refs for f in ref["frames"]]
    if frames:
        brightness = mean(mean(f["mean_rgb"]) for f in frames)
        contrast = ("Use a pale paper field and dark ink for the explanatory panels." if brightness < 128 else
                    "Use a deep ink field with light labels for the explanatory panels.")
    else:
        contrast = "Use the creator’s palette, a plain field and one high-contrast accent."
    proposals = [
        "Open on the finished example, then pull back to reveal the decision that produced it.",
        "Hold a matched pair side by side. Reveal one difference at a time with a short label.",
        "Use an overhead working view. Pause on each decision and end on a clean before-and-after."
    ]
    changes = sum(len(r.get("visual_change_times",[])) for r in refs)
    pace = ("Use a held comparison after the opening to give the viewer a pause between changes." if changes >= 3
            else "Hold the key example through its explanation. Cut when the idea changes.")
    return {"reference_observations":obs,"composition":card.get("visual_direction") or proposals[(day-1)%len(proposals)],
            "color":contrast,"palette":brand.get("colors",[]),"typography":"One display weight for the opening; short sentence-case labels for each beat.",
            "pacing":card.get("pacing",pace),
            "subject":topic}
