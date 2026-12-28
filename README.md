# Creator research and script team

Plan the next posts for a creator. Each day gets a distinct topic, research notes and sources, several hook options, a selected opening, a complete spoken script, a timed scene plan, an original visual style, a posting message, CTA and hashtags. The deliverables are Markdown and JSON.

## Use with your assistant

Open this repository and ask:

> Use skills/content-orchestrator/SKILL.md. Plan Day 1 through Day 5 for my beginner photography Instagram account. Write in Hinglish. I like practical phone-camera demos and want to avoid gear reviews. Study the video in my project's references folder. Give me the full script, visual direction and caption for each day.

The assistant researches the topics and writes day-specific cards in your requested language. The CLI assembles them into the calendar. The offline path uses creator-supplied briefs, source records and optional configured feeds. On a blank brief it can suggest original practice exercises. Live trend research uses browsing or configured feeds. A feed headline is a research lead until its underlying claims are verified.

## Try the two-day example

From the repository root in PowerShell:

```powershell
.\content.ps1 plan examples/workshop --days 2
```

Open the printed `calendar.md` path. The JSON file alongside it contains the same plan, structured source records, reference observations and research gaps. Files are versioned under the project’s `plans/` folder.

## Start your own project

```powershell
.\content.ps1 setup projects/my-channel --topic "Phone photography"
.\content.ps1 plan projects/my-channel --days 2
.\content.ps1 next projects/my-channel
```

On macOS/Linux use `python3 content.py` as the launcher. Python 3.11+ is sufficient for the text workflow.

| Input | What to put there |
|---|---|
| project.json | Creator, audience, platform, language, duration, days, and preferences.include / preferences.avoid |
| inputs/profile.json | Authorized profile bio, posts, audience, tone and content pillars |
| inputs/sources.json | Evidence with a unique id, title, URL or first-party source description, date when known and notes. Add audience_questions or evergreen_topics for discovery. |
| inputs/topics.json | One card per possible topic. See [the sample cards](examples/workshop/inputs/topics.json) for hooks, payoff, research IDs, steps, style and post copy. |
| inputs/brief.json | A single existing creator brief is also accepted as a candidate. |
| references/ | Authorized reference videos and optional same-stem .vtt, .srt or .txt transcripts. FFmpeg/ffprobe are optional for read-only local frame sampling. |

`plan --start-day N --days K` selects a range from the currently ranked calendar. `next` maintains a separate daily series, refreshes the research inputs, and excludes topics already delivered by earlier `next` runs. Run it when you want the next entry. No background schedule is installed.

For non-English standalone runs, supply hooks, dialogue, CTA and caption in the selected language. Ask the assistant to write these for you when invoking the skill. If the requested range exceeds the eligible topic pool, add more researched cards. Original scripts and posting messages stay local.

[Team instructions](AGENTS.md) · [Orchestrator skill](skills/content-orchestrator/SKILL.md) · [Team manifest](skills/manifest.json)
