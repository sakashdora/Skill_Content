---
name: content-approval
description: Assemble a fingerprinted review package for an explicit human decision.
---

# Approval

Inspect the review page, media and evidence. Only the user can submit a decision using the current package digest.

## Execution

From the repository root, run `python content.py skill examples/workshop approval`. Replace `examples/workshop` with the creator's project directory. The CLI resolves dependencies and reads project.json. Dependencies are revision. Configuration and inputs used here include required_reviews, export_formats, export_ratios.

## Output and validation

The command returns structured JSON. Consult [the manifest](manifest.json) for required output fields. The checkpoint records the stage directory and SHA-256 digest of every emitted file. In a fresh project, resolve a reported input or media failure and use the same command to resume. Inspect the latest event with `python content.py status examples/workshop`.

## Tools and tests

Use Python 3.11+ and FFmpeg with ffprobe for the full demonstration. Read [the operating guide](../../README.md) and [the stage reference](../../docs/quality.md) for stage-specific requirements. Run `python -m unittest discover -s tests -p test_runtime.py -v` to exercise this skill's contract against real demo inputs.
