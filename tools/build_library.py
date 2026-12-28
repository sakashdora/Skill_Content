"""Publish the editorial skill catalog from the maintained skill instructions."""
import json
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TEAM = {
    "orchestrator": ("Coordinate a day-wise research and script calendar.",["profile","research","strategy","hooks","script","direction","copy"]),
    "profile": ("Identify audience, tone, languages, recurring pillars and exclusions.",[]),
    "research": ("Find topic-specific evidence and audience questions.",["profile"]),
    "strategy": ("Rank distinct daily topics against creator preferences and prior posts.",["profile","research"]),
    "hooks": ("Write distinct opening options and choose a promise the script fulfills.",["strategy"]),
    "script": ("Write the complete speakable script and scene-by-scene storyline.",["hooks","research"]),
    "direction": ("Study authorized reference videos and propose original design and style.",["strategy"]),
    "copy": ("Write platform-specific posting messages, calls to action and relevant tags.",["script","profile"]),
}

def main():
    manifest = {}
    for name,(description,deps) in TEAM.items():
        folder=ROOT/"skills"/("content-"+name)
        assert (folder/"SKILL.md").is_file(),folder
        item={"name":"content-"+name,"description":description,"dependencies":deps,"instructions":f"content-{name}/SKILL.md"}
        (folder/"manifest.json").write_text(json.dumps(item,indent=2)+"\n",encoding="utf-8")
        manifest[name]=item
    (ROOT/"skills/manifest.json").write_text(json.dumps(manifest,indent=2)+"\n",encoding="utf-8")

if __name__=="__main__":
    main()
