# Quality review and delivery

The QA stage reads the rendered preview and cover with FFprobe, then decodes all video frames and audio samples with FFmpeg. It compares the stream dimensions, aspect ratio, frame rate, duration and audio presence with the edit plan. It examines frame continuity, parses the SRT and VTT files independently, compares their text and times with the cue list and checks the hashes and recorded permissions for used originals. A licensed original can remain in the library without contributing to a particular release.

## Interpreting the score

| Dimension | Points | What the automatic check establishes |
| --- | ---: | --- |
| Hook | 8 | Opening copy exists |
| Narrative | 8 | Script contains scenes and spoken or visible copy |
| Audience | 6 | A target audience is recorded |
| Brand | 7 | Creative direction records a palette |
| Editing | 8 | Frame ranges agree with the encoded timeline |
| Motion | 5 | An editable scene plan exists |
| Evidence | 12 | Claim and source IDs resolve and required attestations are current |
| Rights | 10 | Used originals match the rights manifest and have a recorded license |
| Timing | 8 | Duration agrees with the plan within two frames or 75 ms |
| Captions | 8 | Both subtitle formats reproduce the planned cues and fit the preview |
| Audio | 6 | An expected audio stream exists and its measured peak is audible |
| Format | 6 | Output geometry matches the planned presentation |
| Integrity | 8 | Media can be read and decoded |

Each failed dimension loses its weight once. Adjust weights with `quality_weights` using the keys in the report. The weights must total 100. `quality_threshold` defaults to 80. Any critical issue blocks approval independently of the score. Subjective storytelling, ethics, consent, originality, readability, observed synchronization, listening quality and editorial payoff require people to inspect the package. A score measures release checks, and does not estimate engagement.

## Factual review

Scene claims and source references require a reviewer to inspect the cited evidence and confirm that it supports the spoken and visible copy. Conflicting expertise requires an additional check. Add mandatory checks through `required_reviews`, for example `["consent","brand_safety"]`. For a sensitive topic or a script imported from a partner, include the applicable checks in the project brief.

Open the paths recorded in the package's `files` object. Use the QA report's `review_template` to create `inputs/quality-review.json` after reviewing the actual preview, script, sources, asset rights and caption files. Set `reviewer` to your name and set each completed check to true. Keep the exact fingerprint in the report. Rerun production. A change to the preview, cues, source register, script, claims or used assets invalidates this attestation. Project operators control the local workspace. The attestation records their decision and does not authenticate their identity against a third-party service.

## Corrections and final review

Each finding contains a severity, a correction and a start time when attributable to a scene. The revision stage proposes a bounded rebuild for regenerable captions, media or palette defects. Missing rights, changed originals, unresolved sources and matters of judgment require an editor. The package retains the review report, editable plan, evidence, rights inventory, caption files, preview, cover, publish copy and revision record. Use the primary CLI for requesting changes, recording a rejection or approving the specific package.

## Export options

Set `export_formats` before rendering your review package. The approved preview is copied byte-for-byte. Additional requested deliverables can include a VP9/Opus WebM (`webm`), ProRes 422 HQ MOV (`master`), and a PCM WAV (`audio`) when the preview includes audio. Audio includes any music and effects in the approved mix. The ProRes file is a transcode of the reviewed preview and retains its source quality. The final archive includes the editable timeline so an editor can render again against the original inputs.

Use `export_ratios` with any of `9:16`, `1:1`, `4:5` or `16:9` to create additional H.264 MP4 files. These renditions scale and pad the approved picture to preserve captions and framing. A newly cropped composition requires a new edit and review. The original project keeps any source footage, audio, fonts and assets referenced by the timeline.

Export verifies the package digest against the recorded decision and checks the full hash of every reviewed file. Each transcode is decoded again and checked for codec, frame dimensions, audio presence and duration. The archive includes actual output hashes, sizes and relative paths. A fresh output directory preserves prior approved versions. A failed transcode discards the temporary delivery files.

