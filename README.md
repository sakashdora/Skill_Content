# Content Studio

Content Studio turns a creator brief, evidence and authorized media into a timed script, editable timeline, rendered preview and review package. It runs locally. The primary command stops at a human decision. The included **One harbor, two frames** project contains original illustrations, a stock-voice narration and its timed transcript.

## Run the demonstration

Use a shell in the repository directory. Windows PowerShell can use the bundled launcher.

```powershell
.\content.ps1 setup examples/workshop
.\content.ps1 produce examples/workshop
```

On macOS and Linux use `python3 content.py` in place of `.\content.ps1`. Python 3.11 or later is the launch prerequisite. Setup checks FFmpeg, FFprobe and required filters, initializes folders and configuration, and invokes the available system package manager to install missing media binaries. Installing system packages may require a privileged terminal. Use `setup PROJECT --check-only` to initialize and diagnose without installing system packages. The baseline uses the Python standard library. Optional models have separate environments.

Open the **review_page** path printed in the JSON result, relative to the project. It includes the preview, subtitles, script, quality findings, asset records and research. Each production run can be resumed with the same command.

## Start a production

```powershell
.\content.ps1 setup projects/study --topic "How we arranged the workshop display"
.\content.ps1 produce projects/study
```

For an informed first draft, fill in audience, creator and platform in project.json, then supply observations or steps in inputs/brief.json. Add dated sources to inputs/sources.json, profile exports to inputs/profile.json, and rights records for material you intend to use. The demonstration shows working inputs. A topic alone produces a conservative editorial exercise. For source-led narration, supply approved claims or configure a writing provider. A local recording needs a matching timed transcript or locally installed speech recognition model.

| Command after the launcher | Result |
|---|---|
| init PROJECT --topic TEXT | Create project structure and starter configuration |
| doctor PROJECT | Check runtime, encoders, filters and configured providers |
| produce PROJECT / resume PROJECT | Build through the configured stopping point |
| profile / ideas / script / assets PROJECT | Execute the requested production stage with its prerequisites |
| render / check / revise PROJECT | Render the preview, inspect QA, or apply bounded repairs |
| skill PROJECT STAGE | Run any individual stage and its prerequisites |
| milestone PROJECT STAGE TOKEN | Accept the displayed assisted-mode milestone |
| approve PROJECT DIGEST | Record explicit approval of this specific eligible package |
| request-revisions PROJECT DIGEST --note TEXT | Record what needs to change before the next version |
| reject PROJECT DIGEST --note TEXT | Record a rejection |
| export PROJECT | Verify the decision and write a versioned delivery archive |
| learn PROJECT | Analyze supplied performance data |
| batch PROJECT1 PROJECT2 | Run independent projects and report each result |
| status PROJECT | Inspect checkpoint directories, decisions and execution history |

`DIGEST` is the current package_sha256. Review the actual files before entering an approval. Human revision notes appear in version history. Revise the affected brief, recipe or assets, then run produce. Required review annotations and critical QA findings block approval. Publishing recommendations and approved deliverables are local files.

## Modes and formats

Set mode in project.json. Automatic runs through review. Assisted pauses for version-specific strategy, script and direction decisions. Manual runs named skills. Script-only ends with a script. Edit-only consumes inputs/script.json. Audio-first follows a cleared recording and its timed text. Faceless uses graphics or licensed footage. Batch accepts multiple isolated project paths.

Use format=auto or set a content style such as reel, tiktok, youtube-short, youtube-long, explainer, faceless, podcast-clip, static or carousel. Video styles share the editor and adapt through the brief, source media, length, ratio and shot recipe. Static and carousel formats additionally produce PNGs. Set 9:16, 1:1, 4:5 or 16:9 explicitly for the destination. Review platform requirements before release.

## Reference

- [Executable skill library](skills/manifest.json) and [agent guide](AGENTS.md)
- [Configuration template](templates/project.json), [project schema](schemas/project.json), [stage schemas](schemas/stages.json)
- [Architecture and workflow](docs/architecture.md)
- [Research, creative planning and performance](docs/creative.md)
- [Media production and motion graphics](docs/media.md)
- [Quality scoring, revisions and release](docs/quality.md)
- [Provider contracts and budgets](docs/providers.md)
- [Capabilities and credentials](docs/capabilities.md)
- [Troubleshooting](docs/troubleshooting.md)
- [Implementation and validation report](docs/implementation-report.md)

Run the automated suite with `python -m unittest discover -s tests -v`. The suite uses temporary projects and simulates approval only for release tests.

## License

Content Studio is licensed under the [Apache License, Version 2.0](LICENSE). See [NOTICE](NOTICE) for attribution details.

The bundled demonstration assets in `examples/workshop/` are original sample materials (see [examples/workshop/inputs/rights.json](examples/workshop/inputs/rights.json)). Optional third-party tools, codecs, model weights, and external providers (such as FFmpeg, Diffusers, or hosted APIs) remain subject to their own licenses.
