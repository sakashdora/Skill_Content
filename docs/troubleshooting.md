# Troubleshooting

| Symptom | How to proceed |
|---|---|
| Python opens the Microsoft Store | Use content.ps1 on Windows. It looks for an installed interpreter, the Codex bundled runtime or the py launcher. |
| Setup reports a missing encoder or subtitle filter | Install a full FFmpeg build including libx264, AAC, PNG and libass. Restart the shell after installing and run doctor. |
| Profile has no posts or metrics | Supply an authorized export in inputs/profile.json or a supported public feed. Evidence gaps are recorded in the report. |
| No topic or usable evidence | Add topic or inputs/brief.json and supply steps or source-linked claims. Correct unknown or conflicting claim IDs before rendering. |
| A selected asset is missing | Check its project-relative path, folder, tags, format and rights ledger. A specific requested voice must be authorized and have timed text. |
| Local speech or ASR unavailable | Choose an installed stock voice or supply a cleared WAV and a same-stem SRT, VTT or timed JSON transcript. An optional Whisper installation needs local model files. |
| Provider failed | Run doctor, verify the trusted registry argv, environment variable names, fixed maximum call cost and output contract. Provider stderr is suppressed to avoid exposing credentials. Test the adapter with a non-sensitive fixture. |
| Quality review is blocked | Inspect quality.json issues and review_template. Resolve the actual defect or attest after inspecting the identified evidence, then resume. |
| Approval token is stale | Reopen the currently generated review page. Record a decision for its package_sha256. Source and media changes can produce new version IDs. |
| Another process holds the project | Let the running command complete, or terminate that specific process. The OS releases its lock at exit. Resume with the same command. |
| Interrupted render or export | Run resume, then export if approval still applies. The scheduler revalidates completed versions. A hidden pending export is an incomplete attempt. |
| Captions or headlines are clipped | Shorten the supplied copy or revise caption_size, font, duration or aspect ratio. Check the rendered preview at delivery size. |
| Project state after a machine move | Keep sources and work directories together. Paths are project-relative. Install the same font, codecs and optional models for matching new renders. |
