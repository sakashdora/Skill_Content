"""Regenerate skill manifests and documentation from the executable DAG."""
import json
from pathlib import Path
import sys
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0,str(ROOT))
from studio.catalog import STAGES
from studio.contracts import FIELDS
from studio.storage import write

GUIDES = {
"profile":("profile_url, profile_feed, creator, niche, audience","Place channel exports in inputs/profile.json. Inspect provenance and missing observations before relying on engagement comparisons."),
"research":("research_feeds, research_window_days","Supply inputs/sources.json or HTTPS feeds. Treat headlines as leads. Require source IDs for factual script claims."),
"expertise":("inputs/brief.json, inputs/knowledge","Keep conflicting or unsupported claims out of the script. Label approved first-party excerpts in the source register."),
"strategy":("topic, platform, format, objective, duration","Inspect candidate ideas and their individual scores. Select a format that fits both the objective and available material."),
"hooks":("inputs/brief.json hooks, payoff","Compare variants for each concept against its demonstrated payoff. Supply a custom hook for familiar phrasing or a specific visual opening."),
"script":("language, duration, mode, providers.script","Use supplied timed scenes in edit-only mode or a timed recording in audio-first mode. Review source IDs and speaking pace."),
"direction":("folders.references, font, brand_colors","Inspect frame samples and reference notes. Record original compositions and shot requirements alongside the script."),
"assets":("folders, rights_file, analyze_media, whisper_model","Add a rights entry for each source chosen for production. Match recordings with same-stem timed transcripts or configure a local ASR model."),
"visuals":("brand_colors, providers.visuals","Select cleared source visuals using shot tags. Preserve generative provenance and save new media in the assigned stage directory."),
"motion":("fps, aspect_ratio, width, height","Check every scene boundary in integer frames against measured audio. Inspect the editable timeline before rendering."),
"edit":("render_threads, editing_intensity, footage_dim, burn_captions","Inspect the cover and preview. Check the stream geometry and actual decoded frame count against the timeline."),
"audio":("voice_file, music_file, sfx_file, sfx_at, tts, voice","Choose authorized tracks. Use the measured recording or synthesized cue duration for timing. Inspect the PCM mix and its source list."),
"captions":("language, caption_size, burn_captions","Compare SRT and VTT with the timed recording. Retain supplied word timestamps. Correct the transcript if it disagrees with the speaker."),
"qa":("quality_threshold, quality_weights, required_reviews","Read issues by severity and timestamp. A source-linked factual claim requires a reviewer attestation bound to this exact preview."),
"revision":("max_revisions, quality_threshold","Apply the returned rerun stage and configuration change through the orchestrator. Escalate remaining issues with the recorded corrections."),
"approval":("required_reviews, export_formats, export_ratios","Inspect the review page, media and evidence. Only the user can submit a decision using the current package digest."),
"export":("output_directory, export_formats, export_ratios","Use an approved package. Verify its hashes, produce immutable delivery files and inspect the resulting archive manifest."),
"performance":("inputs/performance.json","Load authorized post metrics. Compare rates only with a meaningful denominator and carry hypotheses into the next brief."),
}
all_skills = {}
def add(name, desc, deps, settings, workflow, command, output, group):
    folder = ROOT / "skills" / ("content-"+name)
    folder.mkdir(parents=True,exist_ok=True)
    contract = {"name":"content-"+name,"description":desc,"stage":name,"dependencies":list(deps),
                "settings":settings.split(", "),"command":command,"output_schema":output}
    write(folder/"manifest.json",contract)
    page = f"""---
name: content-{name}
description: {desc}
---

# {name.title()}

{workflow}

## Execution

From the repository root, run `{command}`. Replace `examples/workshop` with the creator's project directory. The CLI resolves dependencies and reads project.json. Dependencies are {", ".join(deps) or "the initialized project and its authorized inputs"}. Configuration and inputs used here include {settings}.

## Output and validation

The command returns structured JSON. Consult [the manifest](manifest.json) for required output fields. The checkpoint records the stage directory and SHA-256 digest of every emitted file. In a fresh project, resolve a reported input or media failure and use the same command to resume. Inspect the latest event with `python content.py status examples/workshop`.

## Tools and tests

Use Python 3.11+ and FFmpeg with ffprobe for the full demonstration. Read [the operating guide](../../README.md) and [the stage reference](../../docs/{group}.md) for stage-specific requirements. Run `python -m unittest discover -s tests -p test_runtime.py -v` to exercise this skill's contract against real demo inputs.
"""
    (folder/"SKILL.md").write_text(page,encoding="utf-8")
    all_skills[name] = contract
def schema(name,fields):
    return {"title":name,"type":"object","properties":{k:{"type":t} for k,t in fields.items()},"required":list(fields)}
add("orchestrator","Coordinate local content production, versioned checkpoints and human decisions.",(),"mode, budget_usd, max_revisions","Initialize a project, run production and follow the returned status to the next human decision. Resume failed stages after correcting their inputs.","python content.py produce examples/workshop",schema("Review status",{"status":"string"}),"architecture")
for name,stage in STAGES.items():
    settings,workflow = GUIDES[name]
    add(name,stage.purpose,stage.deps,settings,workflow,"python content.py skill examples/workshop "+name,
        schema(name,FIELDS[name]),{"creative":"creative","media":"media","quality":"quality"}[stage.module])
write(ROOT/"schemas"/"stages.json",{"$schema":"https://json-schema.org/draft/2020-12/schema","$defs":{k:v["output_schema"] for k,v in all_skills.items()}})
write(ROOT/"skills"/"manifest.json",all_skills)
