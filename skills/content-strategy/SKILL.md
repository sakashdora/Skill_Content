---
name: content-strategy
description: Rank audience-specific concepts and select an execution plan.
---

# Strategy

Inspect candidate ideas and their individual scores. Select a format that fits both the objective and available material.

## Execution

From the repository root, run `python content.py skill examples/workshop strategy`. Replace `examples/workshop` with the creator's project directory. The CLI resolves dependencies and reads project.json. Dependencies are profile, research, expertise, assets. Configuration and inputs used here include topic, platform, format, objective, duration.

## Output and validation

The command returns structured JSON. Consult [the manifest](manifest.json) for required output fields. The checkpoint records the stage directory and SHA-256 digest of every emitted file. In a fresh project, resolve a reported input or media failure and use the same command to resume. Inspect the latest event with `python content.py status examples/workshop`.

## Tools and tests

Use Python 3.11+ and FFmpeg with ffprobe for the full demonstration. Read [the operating guide](../../README.md) and [the stage reference](../../docs/creative.md) for stage-specific requirements. Run `python -m unittest discover -s tests -p test_runtime.py -v` to exercise this skill's contract against real demo inputs.
