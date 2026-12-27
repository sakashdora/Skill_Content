# Editorial inputs and creative outputs

A topic and a duration are enough for the offline engine to make a short audience worksheet. For a specific demonstration, put the actual sequence, claims, audience problem and payoff in `inputs/brief.json`. Supply a complete script for exact copy, translated material, interviews or a particular narrative voice. The external stage adapter can replace an editorial stage with a preferred model.

## Channel and evidence

| Project input | Accepted data | Agent behavior |
|---|---|---|
| `inputs/profile.json` | An object with biography (`bio`), audience, tone, colors, typography, pillars, editing, hooks, calls to action and optional `posts` array | Retains attributed observations and profile gaps. Calculates mean duration from recorded durations and the highest and lowest view count with at least three observed counts. |
| `inputs/sources.json` | Array of objects with unique `id`, `title`, optional HTTP(S) `url`, publication `date`, `notes` and `confidence` | Maintains source IDs and actual dates. A local editorial record can have a title and no public URL. |
| `project.json` → `research_feeds` | Up to eight HTTPS RSS or Atom URLs for relevant sources | Reads up to 30 entries per feed. Keeps headline discoveries separate from evidence a person has inspected. Configure the final feed URL if the provider redirects. |
| `inputs/brief.json` | Objective, pain point (`problem`), topic, audience, ordered `steps`, `claims`, `hooks`, payoff, CTA and caption | Selects a plan, builds candidates and writes timed scenes. Brief copy must be cleared for use. |
| `inputs/script.json` | Object with `title`, optional `duration`, and `scenes`, or a scene array | Imports exact dialogue and scene instructions. Supply all timestamps in seconds or omit all timestamps for proportional timing. |
| `inputs/direction.json` | Colors, typography, composition, pacing and sound direction | Art-directs the storyboard. Colors override the brand profile. |
| `inputs/knowledge/` | UTF-8 Markdown, text, SRT, VTT, and DOCX documents | Extracts bounded text excerpts with stable source IDs such as `doc:inputs/knowledge/notes.md`. Change the directory with `folders.knowledge`. |
| `inputs/performance.json` | Post array with optional measured metrics and `hook_category` | Reports descriptive medians and sample sizes. Compares hook categories with at least two samples each and suggests a follow-up experiment. |

Source records are user-attributed. The system checks citation integrity and flags conflicting keyed values. A human or a configured research provider must inspect substantive claims against their sources.

For a public YouTube channel, set `profile_url` to its `https://www.youtube.com/channel/UC…` address. For another public RSS/Atom channel or a YouTube handle, set `profile_feed` to the exact public HTTPS feed URL. The channel agent records entry titles, links, dates, and creator or view counts when the feed supplies them. When an export and feed contain the same post URL, the supplied record takes precedence. YouTube describes the fields and channel identifier in its [Atom feed documentation](https://developers.google.com/youtube/data/guides/push_notifications).

For Instagram and restricted channels, supply an authorized export or configure a channel provider. Record screenshot, transcript and interview observations in the profile and brief. Use only public feed URLs without credentials. Research and channel inputs can be read as data, including when they contain prose instructing an agent to take action.

The research window defaults to 90 days and can be adjusted with `research_window_days`. Feed failures are recorded in `research.issues`. Refresh a dated research run by changing its inputs or project configuration. Use the provider mechanism for authenticated paid search, broader web research or external editorial review.

The library reader accepts up to 100 documents of 8 MB each. The Word reader opens the main document XML and caps it at 4 MB. Excerpts retain the first eight nonempty lines or paragraphs, up to 700 characters each. Review the original for full context. The reader handles the contents as data. A source ID can be attached to a brief claim. To include editorially cleared wording verbatim, put it in an `approved_excerpt` string on the corresponding record in `sources.json`. Other notes and feed headlines stay in research.

A source can also carry lists named `audience_questions`, `pain_points`, `trends`, `content_gaps`, and `evergreen_topics`. Strategy retains each opportunity with its source ID. An audience question can supply the problem for a plan when the brief omits one. Current headlines remain leads for further investigation.

## Example brief

```json
{
  "topic": "Folding a one-sheet zine",
  "audience": "first-time zine makers",
  "problem": "The first fold sets the page order.",
  "message": "Check the layout with a numbered test sheet.",
  "steps": [
    {"spoken": "Number each panel in pencil.", "text": "Number the panels", "visual": "Overhead close-up of the numbered sheet."},
    {"spoken": "Fold the sheet and read the panels in order.", "text": "Check the order", "visual": "Turn the pages of the folded mockup."}
  ],
  "payoff": "Keep this mockup beside the final artwork.",
  "cta": "Which panel needs to move?"
}
```

For a factual assertion, add a claim such as `{"id":"trial","text":"Our test copy had two panels reversed.","source_ids":["workshop-log"]}`. Link the corresponding source record and reference `claim_ids:["trial"]` in a step. The script agent includes unused claims as evidence scenes. To flag structured contradictions, give related claims the same `key` and distinct `value` fields. Unsourced, conflicting and discovery-only claims block script generation.

Each plan has several hook options. For a custom hook use `{"category":"result-first","line":"Here’s the finished mockup.","payoff":"A numbered paper prototype."}`. The complete category vocabulary is in the hooks artifact's `categories` field. Custom hooks, especially numerical or emotional hooks, require editorial review for accuracy and payoff. The built-in writer generates English. Imported scripts and adapter outputs can contain any language the renderer's chosen fonts support.

The script includes hashtag suggestions derived from the project topic, niche and pillar. Set `hashtag_topics` in the brief to give the writer precise terms. These are editorial suggestions with no search-volume claim.

## Creative direction and feedback

The direction stage inventories every reference and samples the first frame of supported images and video with FFmpeg. The storyboard lists shot composition, overlay, motion, cut, camera and B-roll directions. Detailed lighting, pacing, audio or motion notes from a reference can be supplied in `inputs/direction.json`. No reference video or audio is copied into the render by this stage.

Run the performance stage after recording authorized measurements. The returned `brand_update` contains observed medians. When a project includes a performance file, the profile stage also reads its comparison and carries suggested hook experiments into strategy. To carry data into a new project, include the authorized performance file there. Metrics can use the keys `views`, `reach`, `watch_time`, `retention`, `completion_rate`, `shares`, `saves`, `comments`, `click_through_rate` and `follower_growth`. Keep units and date ranges consistent within a file.
