---
name: content-export
description: Verify the recorded decision and archive the approved media and supporting files.
---

# Export

Use an approved package. Verify its hashes, produce immutable delivery files and inspect the resulting archive manifest.

## Execution

From the repository root, run `python content.py skill examples/workshop export`. Replace `examples/workshop` with the creator's project directory. The CLI resolves dependencies and reads project.json. Dependencies are approval. Configuration and inputs used here include output_directory, export_formats, export_ratios.

## Output and validation

The command returns structured JSON. Consult [the manifest](manifest.json) for required output fields. The checkpoint records the stage directory and SHA-256 digest of every emitted file. In a fresh project, resolve a reported input or media failure and use the same command to resume. Inspect the latest event with `python content.py status examples/workshop`.

## Tools and tests

Use Python 3.11+ and FFmpeg with ffprobe for the full demonstration. Read [the operating guide](../../README.md) and [the stage reference](../../docs/quality.md) for stage-specific requirements. Run `python -m unittest discover -s tests -p test_runtime.py -v` to exercise this skill's contract against real demo inputs.
