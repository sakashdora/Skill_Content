---
name: content-edit
description: Assemble and render the preview, cover and format-specific media.
---

# Edit

Inspect the cover and preview. Check the stream geometry and actual decoded frame count against the timeline.

## Execution

From the repository root, run `python content.py skill examples/workshop edit`. Replace `examples/workshop` with the creator's project directory. The CLI resolves dependencies and reads project.json. Dependencies are audio, visuals, motion, captions, script. Configuration and inputs used here include render_threads, editing_intensity, footage_dim, burn_captions.

## Output and validation

The command returns structured JSON. Consult [the manifest](manifest.json) for required output fields. The checkpoint records the stage directory and SHA-256 digest of every emitted file. In a fresh project, resolve a reported input or media failure and use the same command to resume. Inspect the latest event with `python content.py status examples/workshop`.

## Tools and tests

Use Python 3.11+ and FFmpeg with ffprobe for the full demonstration. Read [the operating guide](../../README.md) and [the stage reference](../../docs/media.md) for stage-specific requirements. Run `python -m unittest discover -s tests -p test_runtime.py -v` to exercise this skill's contract against real demo inputs.
