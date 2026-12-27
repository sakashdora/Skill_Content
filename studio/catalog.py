"""Machine-readable contracts shared by the scheduler, CLI and skill library."""
from dataclasses import dataclass


@dataclass(frozen=True)
class Skill:
    module: str
    deps: tuple
    requires: tuple
    purpose: str


def stage(module, deps, requires, purpose):
    return Skill(module, tuple(deps.split()), tuple(requires.split()), purpose)


STAGES = {
    "profile": stage("creative", "", "", "Extract creator observations, audience signals and unknowns from authorized channel data."),
    "assets": stage("media", "", "", "Inventory source files, inspect media streams and record rights and duplicates."),
    "research": stage("creative", "", "", "Collect attributable evidence and distinguish dated observations from editorial ideas."),
    "expertise": stage("creative", "research", "", "Reconcile supplied expertise and connect claims to supporting evidence."),
    "strategy": stage("creative", "profile research expertise assets", "", "Rank audience-specific concepts and select an execution plan."),
    "hooks": stage("creative", "strategy expertise", "", "Compare opening lines against the promised payoff."),
    "script": stage("creative", "hooks strategy expertise assets", "scenes duration", "Write or import a timed production script with evidence and visual instructions."),
    "direction": stage("creative", "script profile assets", "shots", "Translate the script and reference materials into a storyboard and shot list."),
    "visuals": stage("media", "assets script direction", "", "Select cleared visuals and generate original scene graphics."),
    "audio": stage("media", "assets script", "has_audio duration", "Prepare synchronized audio from authorized recordings or configured voice synthesis."),
    "motion": stage("media", "script direction visuals audio", "", "Build an editable frame-based motion composition."),
    "captions": stage("media", "audio motion script", "srt vtt", "Time accessibility cues and produce subtitle sidecars."),
    "edit": stage("media", "audio visuals motion captions script", "preview cover", "Assemble and render the preview, cover and format-specific media."),
    "qa": stage("quality", "edit direction research", "passed score issues report", "Inspect the actual media and evidence and score release readiness."),
    "revision": stage("quality", "qa", "action", "Translate review findings into bounded corrections or a human decision."),
    "approval": stage("quality", "revision", "package eligible", "Assemble a fingerprinted review package for an explicit human decision."),
    "export": stage("quality", "approval", "", "Verify the recorded decision and archive the approved media and supporting files."),
    "performance": stage("creative", "profile", "", "Summarize supplied performance observations for the next editorial cycle."),
}
