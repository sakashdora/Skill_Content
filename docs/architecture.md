# Editorial workflow

The orchestrator coordinates profile, research, strategy, hook writing, scriptwriting, reference direction and posting copy. Each specialist has its own instructions in skills/. Their handoff is a researched topic card in inputs/topics.json. The assistant uses its available research and video-understanding tools to author these cards.

The local CLI concurrently inspects authorized profile data, source records/feeds and references. It ranks distinct topics by preference fit and evidence, assembles the daily spoken scripts, and writes a versioned Markdown calendar with structured JSON. A project lock protects the next-day topic history. Reference analysis can decode sampled frames into memory using FFmpeg and read time-coded transcripts. User- or agent-authored viewing notes supply semantic observations. All public CLI commands produce text.

See [usage and inputs](../README.md) and the [sample topic cards](../examples/workshop/inputs/topics.json).
