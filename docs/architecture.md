# Architecture and execution

The runtime uses Python 3.11+, the standard library, FFmpeg and FFprobe. It runs on a single workstation without a database server, web server or model account. A project-scoped OS lock prevents concurrent writers. Different projects use separate locks and can run concurrently. Linux and macOS use flock, while Windows uses a byte-range file lock that releases when the process exits.

```text
profile ─┐
research → expertise ─┬→ strategy → hooks → script → direction
assets ───────────────┘                      ├→ audio        │
                                             └────────→ visuals
                                         audio + visuals → motion → captions
                                                     └───────────→ edit
edit + evidence → QA → bounded revision → review package → human decision → export
authorized metrics → performance → next strategy
```

The executable graph and output contracts are in studio/catalog.py and studio/contracts.py. A stage receives config, the transitive dependency results, an absolute project directory and a unique output directory. Results use project-relative paths. The orchestrator runs ready stages in parallel, commits individual successes after a parallel wave, and records failures without storing provider secrets. Edit-only mode imports the timed script and bypasses idea and hook generation. The master orchestrator and eighteen stages each have their own skill manifest.

## State and recovery

A stage version lives under work/STAGE/ID. Source inputs, configuration, runtime code, provider configuration, and dependency version IDs determine cache keys. Completed outputs are hashed before reuse. A changed input can invalidate multiple stages. Feed-dependent research is refreshed daily when run. The optional human QA annotation invalidates its review branch. State and history are stored in .studio/state.json using atomic file replacement. Interrupted or failed attempts can leave unreferenced artifact directories for diagnosis. Final exports are promoted from a temporary sibling directory after verification. Original and earlier delivery files are preserved.

The approval command rechecks the current package, its eligibility and the digest the human reviewed. Export verifies that decision and all reviewed file hashes. The decision log records the local command, package and time. The trust model is a workstation controlled by the operator. Files and locks provide concurrency control and change detection. Production deployments with mutually untrusted users require authenticated identities, service isolation, signed audit records and access-controlled storage.

## Operating boundaries

A process adapter receives the data needed to do its job and inherits only named environment variables plus a small OS environment. The registry is operator-controlled code configuration. A provider is responsible for enforcing its registered cost ceiling against its service. Media and scripts should be reviewed by humans when interpretation or rights require judgment. The deterministic baseline builds content from a supplied brief, documented evidence, assets and templates. Its quality scores indicate which configured checks passed. Neither the offline planner nor a provider can predict audience performance.
