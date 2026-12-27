---
name: content-orchestrator
description: Coordinate local content production, versioned checkpoints and human decisions.
---

# Orchestrator

Initialize a project, run production and follow the returned status to the next human decision. Resume failed stages after correcting their inputs.

## Execution

From the repository root, run `python content.py produce examples/workshop`. Replace `examples/workshop` with the creator's project directory. The CLI resolves dependencies and reads project.json. Dependencies are the initialized project and its authorized inputs. Configuration and inputs used here include mode, budget_usd, max_revisions.

## Output and validation

The command returns structured JSON. Consult [the manifest](manifest.json) for required output fields. The checkpoint records the stage directory and SHA-256 digest of every emitted file. In a fresh project, resolve a reported input or media failure and use the same command to resume. Inspect the latest event with `python content.py status examples/workshop`.

## Tools and tests

Use Python 3.11+ and FFmpeg with ffprobe for the full demonstration. Read [the operating guide](../../README.md) and [the stage reference](../../docs/architecture.md) for stage-specific requirements. Run `python -m unittest discover -s tests -p test_runtime.py -v` to exercise this skill's contract against real demo inputs.
