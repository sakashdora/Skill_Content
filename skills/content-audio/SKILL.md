---
name: content-audio
description: Prepare synchronized audio from authorized recordings or configured voice synthesis.
---

# Audio

Choose authorized tracks. Use the measured recording or synthesized cue duration for timing. Inspect the PCM mix and its source list.

## Execution

From the repository root, run `python content.py skill examples/workshop audio`. Replace `examples/workshop` with the creator's project directory. The CLI resolves dependencies and reads project.json. Dependencies are assets, script. Configuration and inputs used here include voice_file, music_file, sfx_file, sfx_at, tts, voice.

## Output and validation

The command returns structured JSON. Consult [the manifest](manifest.json) for required output fields. The checkpoint records the stage directory and SHA-256 digest of every emitted file. In a fresh project, resolve a reported input or media failure and use the same command to resume. Inspect the latest event with `python content.py status examples/workshop`.

## Tools and tests

Use Python 3.11+ and FFmpeg with ffprobe for the full demonstration. Read [the operating guide](../../README.md) and [the stage reference](../../docs/media.md) for stage-specific requirements. Run `python -m unittest discover -s tests -p test_runtime.py -v` to exercise this skill's contract against real demo inputs.
