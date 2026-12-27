---
name: content-script
description: Write or import a timed production script with evidence and visual instructions.
---

# Script

Use supplied timed scenes in edit-only mode or a timed recording in audio-first mode. Review source IDs and speaking pace.

## Execution

From the repository root, run `python content.py skill examples/workshop script`. Replace `examples/workshop` with the creator's project directory. The CLI resolves dependencies and reads project.json. Dependencies are hooks, strategy, expertise, assets. Configuration and inputs used here include language, duration, mode, providers.script.

## Output and validation

The command returns structured JSON. Consult [the manifest](manifest.json) for required output fields. The checkpoint records the stage directory and SHA-256 digest of every emitted file. In a fresh project, resolve a reported input or media failure and use the same command to resume. Inspect the latest event with `python content.py status examples/workshop`.

## Tools and tests

Use Python 3.11+ and FFmpeg with ffprobe for the full demonstration. Read [the operating guide](../../README.md) and [the stage reference](../../docs/creative.md) for stage-specific requirements. Run `python -m unittest discover -s tests -p test_runtime.py -v` to exercise this skill's contract against real demo inputs.
