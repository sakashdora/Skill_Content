"""Create the demo's voice recording once using an installed stock Windows voice."""
from pathlib import Path
import json
import subprocess
import tempfile
import wave

project = Path(__file__).resolve().parent
folder = project/"raw"/"audio"
folder.mkdir(parents=True,exist_ok=True)
target = folder/"narration.wav"
if target.exists():
    raise SystemExit("Demo recording already exists")
brief = json.loads((project/"inputs/brief.json").read_text())
lines = [brief["hooks"][0]["line"], *(s["spoken"] for s in brief["steps"]), brief["cta"]]
cues = []
with tempfile.TemporaryDirectory() as scratch:
    scratch = Path(scratch)
    with wave.open(str(scratch/"complete.wav"),"wb") as mix:
        frames = 0
        for index,line in enumerate(lines):
            text = scratch/"sentence.txt"
            wav = scratch/f"{index}.wav"
            text.write_text(line,encoding="utf-8")
            subprocess.run(["powershell","-NoProfile","-File",str(project.parents[1]/"studio/speak.ps1"),
                "-TextFile",str(text),"-WaveFile",str(wav),"-Language","en-US"],check=True)
            with wave.open(str(wav),"rb") as piece:
                if not index:
                    mix.setparams(piece.getparams())
                hz = piece.getframerate()
                start = frames/hz
                mix.writeframes(piece.readframes(piece.getnframes()))
                frames += piece.getnframes()
                cues.append({"start":start,"end":frames/hz,"text":line})
    with target.open("xb") as output:
        output.write((scratch/"complete.wav").read_bytes())
(folder/"narration.json").write_text(json.dumps(cues,indent=2),encoding="utf-8")
