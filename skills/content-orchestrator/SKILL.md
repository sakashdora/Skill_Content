---
name: content-orchestrator
description: Coordinate an editorial team to research day-wise topics and deliver finished scripts, style briefs, captions and tags.
---

# Orchestrator

Start with the creator’s existing posts, audience, platform, language, tone, content pillars, topics to avoid and requested day count. Reuse supplied preferences. Default to two days when the user says Day 1 and Day 2. Use the seven specialist instructions in the sibling skill folders. Independent research and reference review can run concurrently. When separate agents are available, assign them those roles; a single assistant can perform the same handoffs.

Find distinct topics before scripting. Use live browsing when freshness matters and open primary sources. Research each selected topic individually. Record title, URL or first-party identifier, date, a precise evidence note and source ID in inputs/sources.json. Match examples to the audience. If essential evidence is inaccessible, use a supported angle or ask for the material.

The reference analyst reviews supplied videos, records observations with timestamps, and gives the writer an original treatment. The writer and copy editor then complete each topic card in inputs/topics.json in the creator’s language. Use the example project for the exact data shape. Each card needs topic, pillar, source_ids when factual, at least two hooks with category/line/payoff, steps with spoken/text/visual, a concrete CTA, caption, hashtag_topics, storyline and visual_direction. Confirm the chosen hook’s promise is delivered. Read the spoken copy aloud against target duration and trim it if necessary.

Run `python content.py plan PROJECT --days N`, inspect the actual calendar, and return the Markdown path and a short day-by-day index. If the creator asks for the next daily installment, run `python content.py next PROJECT`. Keep the delivered output to text. This skill ends with the posting message; it never renders, exports, uploads, or posts media.
