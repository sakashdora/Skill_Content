# Implementation and validation report

## Delivered

A local Python CLI coordinates eighteen production stages and the master orchestration skill. The repository includes nineteen independently discoverable skill folders, manifests, schemas, a project template, stage adapters, an editable FFmpeg/ASS timeline, a rendered demonstration, tests and operating documentation. The runtime uses versioned files and an OS lock per project. This keeps the default installation independent of any hosted model, server or database.

## Demonstration

Run `produce examples/workshop` with the launcher below and open the returned `review_page` inside the project directory. **One harbor, two frames** uses original artwork and a stock Windows voice recording with timed transcript. Four scenes show a wide harbor composition and a crop around the sail. During validation, FFprobe measured 540 × 960, H.264, 329 frames at 24 fps, 13.708333 seconds and stereo AAC. The configured structural QA score was 100/100. Production stopped for human approval. Resume returned the same digest and added zero execution events. The learning stage reported zero supplied posts.

The demonstration has no live channel, paid API dependency or trend claim. For a separate live integration check, the research adapter retrieved and parsed eleven entries from the public USGS hourly Atom feed. A NASA RSS request encountered the parser's unsupported-or-oversized-feed guard. YouTube channel intake was checked with an Atom fixture.

## Verification

The full Windows suite ran on Python 3.12.14 and FFmpeg/FFprobe 9.1. **23 tests passed** with native Windows stock speech enabled. All 19 skill entry points passed the skill-creator frontmatter validator. The test suite exercised:

- Evidence intake, local documents, cited claims, unsupported-claim rejection, channel data, hook selection, idea rankings and performance denominators.
- Real video encodes, supplied images and voice, original graphic fallback, chroma key, shot speed, zoom, chart overlays, carousel PNGs, subtitle exports, a translated subtitle, stock TTS and timing.
- All stage output contracts, resume without recomputation, milestone pauses, simulated revision and approval, immutable archives, project isolation, budget reservations and provider fallback.
- Actual WebM/VP9, ProRes and WAV transcodes alongside MP4, stale approval and factual review detection, missing rights, damaged media and caption repair.
- Local diffusion image adapter validation and PNG output with a fixture renderer.

Visual inspection of the first demo exposed excessive darkening of the source illustration. The revised version uses an explicit source brightness treatment and a text shadow. Regression testing caught a timing error when concatenating very short shots and an invalid final archive path. Both were corrected before the passing test run.

## Commands

From the repository root on Windows:

```powershell
.\content.ps1 setup examples/workshop
.\content.ps1 produce examples/workshop
.\content.ps1 resume examples/workshop
.\content.ps1 check examples/workshop
.\content.ps1 learn examples/workshop
```

After reviewing the generated preview, replace PACKAGE_DIGEST with the value of package_sha256 from that run.

```powershell
.\content.ps1 approve examples/workshop PACKAGE_DIGEST
.\content.ps1 export examples/workshop
```

A new version has a different digest. Use the digest printed by produce for that version. On macOS/Linux use `python3 content.py` as the launcher. Run `python -m unittest discover -s tests -v` for the suite. On Windows set `$env:STUDIO_TEST_SAPI = '1'` to include the installed-voice test. The demo ships with its recording and illustrations, so normal production does not depend on creating them again.

## Credentials, integrations and remaining scope

The demo and baseline workflow use no credentials. A hosted chat endpoint may need STUDIO_CHAT_KEY along with its URL and model identifier. Optional image and image-to-video inference need operator-installed, licensed local weights and compatible ML environments. Live LLM calls, model inference and optional Whisper inference were not exercised. Platform-account posting, private Instagram analytics, automatic rotoscoping, sophisticated tracking and distributed multi-tenant access controls require external integrations. The included ProRes master is derived from the reviewed H.264 picture. The editable bundle includes the selected inputs and timeline for further editing.

The engine and CLI have been executed on Windows. macOS/Linux and specific production deployment environments require qualification. An editorial reviewer should assess unsupported factual claims, creative quality, accessibility in the destination app, rights, and consent before release. The automated score covers the configured checks.

See the [capability matrix](capabilities.md), [provider guide](providers.md) and [troubleshooting reference](troubleshooting.md) for configuration and operating boundaries.
