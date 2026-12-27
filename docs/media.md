# Media production

Place original footage or artwork in raw/footage, recordings in raw/audio and reference-only files in references. Set folders in project.json to use alternative paths. Register each production asset under its project-relative path in inputs/rights.json. Include authorized=true, a license description, a kind (image, video, voice, music or sfx) and descriptive tags. Reference files inform direction. The project preserves originals.

The assets stage extracts stream metadata with ffprobe, hashes duplicates, flags shot boundaries and detects silence. It supports recorded speech via a matching JSON, SRT or VTT sidecar. JSON segments contain numeric start/end seconds, text, and optional timestamped words. Optional faster-whisper uses an installed local model when whisper_model is configured. Stock Windows System.Speech and espeak-ng are available for requested speech synthesis when installed and accessible. Select tts=true and optionally voice and language. Linux/macOS hosts can use supplied recordings for identical playback. Voice cloning is outside the built-in workflow.

## Render controls

Set aspect_ratio to 9:16, 16:9, 1:1 or 4:5. Width/height can override the preview size. fps controls the integer-frame timeline. The composer emits editable JSON and per-scene ASS overlays. Titles rise into place, captions track the measured cues and optional shapes and charts animate independently. For supplied media, footage_dim controls the dark overlay from 0 to 1. On-screen type and caption color contrast should be inspected at delivery size. Match the selected font family to an installed font.

An approved voice recording drives the mix length. Speech cleanup uses high-pass filtering, denoising, compression and loudness normalization. Optional explicitly selected music_file is ducked beneath speech; sfx_file is positioned at sfx_at seconds. Supply authorized local audio in the rights ledger. There is no soundtrack requirement for a silent visual.

Use inputs/edit.json for per-scene settings when supported by the installed renderer (see studio/media.py visuals). A numbered scene can select a cleared asset path, source in-point, speed, zoom, key_color, animated shape, lower_third or up to three labeled percentage bars. Cut timing, overlays and cue files remain available in work. Rendering produces H.264 MP4 and cover PNG. Static and carousel formats also produce per-scene PNG slides. Delivery can re-encode the reviewed preview as VP9 WebM, PCM WAV, ProRes or padded platform ratios. A ProRes delivery transcode retains the quality present in the approved preview.

## Optional generative images

Install a device-appropriate PyTorch build and adapters/diffusers-requirements.txt in a separate environment. Register adapters/diffusers_visuals.py with that environment's interpreter, stage visuals, and the environment variable STUDIO_IMAGE_MODEL_DIR. Point it at an authorized local StableDiffusionPipeline snapshot with safetensors weights. Configure image_model_license and image_model_revision, then select the registered adapter in providers.visuals. Generated PNGs carry scene prompts, seeds, license notes and hashes. Its interface is fixture-tested; no model weights are distributed. Vision interpretation, text-to-video inference, automatic subject tracking and advanced transitions require a separate capable integration or supplied assets.
