"""Evidence-led creative stages. Inputs and returned artifacts use project-relative paths."""
import math
import re
from .intelligence import number, table


def content_format(cfg, brief):
    requested = cfg.get("format", "auto").lower()
    if requested != "auto":
        return {"static post": "static", "static-post": "static", "social media carousel": "carousel"}.get(requested, requested)
    platform = cfg.get("platform", "auto").lower()
    if platform in ("linkedin", "pinterest") and len(brief.get("steps", [])) > 1:
        return "carousel"
    if platform == "youtube":
        return "youtube-long" if cfg.get("duration", 20) > 180 else "youtube-short"
    if platform in ("instagram", "tiktok"):
        return "reel" if platform == "instagram" else "tiktok"
    if cfg.get("objective") in ("announce", "announcement") and not brief.get("steps"):
        return "static"
    return "explainer"


def strategy(cfg, inputs):
    brief = inputs["expertise"]["brief"]
    brand = inputs["profile"]["brand"]
    topic = brief.get("topic") or cfg.get("topic") or cfg.get("niche")
    if not topic:
        topic = brief.get("title") or next(iter(brand.get("pillars", [])), None)
    if not isinstance(topic, str) or not topic.strip():
        raise ValueError("Supply a topic or content pillar for the plan")
    topic = topic.strip()
    steps = table(brief.get("steps", []), "steps")
    claims = inputs["expertise"]["claims"]
    audience = brief.get("audience") or brand.get("audience") or cfg.get("audience") or "interested newcomers"
    fmt = content_format(cfg, brief)
    objective = brief.get("objective") or cfg.get("objective") or "educate"
    candidates = [
        ("walkthrough", brief.get("title") or f"{topic}: a walkthrough", "Show the work in sequence.",
         5 if steps else 2, "demonstration"),
        ("explainer", f"Understanding {topic}", "Connect a question to the evidence.",
         5 if claims else 2, "question-based"),
        ("worksheet", f"A starting point for {topic}", "Give the audience a question they can apply to their own situation.",
         3, "problem-solution")]
    questions = [o for o in inputs["research"].get("opportunities", []) if o["type"] == "audience_questions"]
    plans = []
    for style, title, angle, fit, hook in candidates:
        scores = {"relevance": 4 if brief.get("audience") or brand.get("audience") else 2,
                  "originality": 4 if steps and style == "walkthrough" else 2,
                  "timeliness": 3 if inputs["research"].get("discovery") else 1,
                  "audience_value": fit, "brand_alignment": 4 if brief.get("pillar") in brand.get("pillars", []) else 3,
                  "engagement_potential": fit}
        plans.append({"id": style, "title": title, "topic": topic, "objective": objective, "audience": audience,
                      "pain_point": brief.get("problem") or (questions[0]["text"] if questions else f"Choosing a starting point for {topic}"),
                      "pillar": brief.get("pillar", topic), "format": fmt, "message": brief.get("message", topic),
                      "angle": angle, "duration": cfg.get("duration", 20), "hook_strategy": hook,
                      "structure": style, "visual_direction": brief.get("visual_direction", "One idea per scene"),
                      "cta": brief.get("cta") or brand.get("cta") or f"What would you try first?",
                      "complexity": "medium" if len(steps) > 4 else "low", "scores": scores,
                      "score": sum(scores.values())})
    plans.sort(key=lambda p: -p["score"])
    return {"ideas": plans, "selected": plans[0], "format": fmt,
            "research_leads": inputs["research"].get("opportunities", []),
            "suggested_experiments": inputs["profile"].get("learning", []),
            "ranking_basis": "Editorial heuristics, 1–5 per criterion"}


HOOKS = ("curiosity gap", "pattern interruption", "mistake-based", "result-first", "before-and-after",
         "contrarian", "data and statistics", "rapid-fire list", "visual transformation", "storytelling",
         "problem-solution", "demonstration", "question-based", "emotional", "unexpected revelation")


def hooks(inputs):
    brief = inputs["expertise"]["brief"]
    groups = {}
    for plan in inputs["strategy"]["ideas"]:
        topic = plan["topic"]
        steps = brief.get("steps", [])
        payoff = brief.get("payoff") or plan["message"]
        choices = [("question-based", f"Where would you start with {topic}?", payoff),
                   ("problem-solution", plan["pain_point"].rstrip(".?") + "?", payoff)]
        if steps:
            choices.append(("demonstration", f"Let’s walk through {topic}.", payoff))
        if len(steps) >= 2:
            choices.append(("rapid-fire list", f"{topic} in {len(steps)} steps.", payoff))
        variants = []
        for h in table(brief.get("hooks", []), "hooks"):
            if h.get("category") not in HOOKS or not h.get("line") or not h.get("payoff"):
                raise ValueError("Custom hooks need category, line, and payoff; see skills/content-hooks/SKILL.md")
            variants.append((h["category"], h["line"], h["payoff"], True))
        variants.extend((*h, False) for h in choices)
        results = []
        for category, line, promised, custom in variants:
            words = len(line.split())
            scores = {"attention": 4 if custom or category == "rapid-fire list" else 3,
                      "clarity": 5 if words <= 14 else 3, "relevance": 4 if custom or topic.lower() in line.lower() else 3,
                      "originality": 4 if custom else 2, "emotion": 3 if category in ("emotional", "storytelling") else 2,
                      "visual_execution": 5 if steps and category in ("rapid-fire list", "demonstration") else 3,
                      "payoff_alignment": 5 if category == plan["hook_strategy"] or promised == payoff else 3}
            results.append({"line": line, "payoff": promised, "category": category, "scores": scores, "score": sum(scores.values())})
        groups[plan["id"]] = sorted(results, key=lambda r: -r["score"])
    chosen = groups[inputs["strategy"]["selected"]["id"]]
    return {"by_concept": groups, "variations": chosen, "selected": chosen[0], "categories": HOOKS}


def timed(rows, total):
    weights = [max(2, len(str(row.get("spoken") or row.get("text", "")).split())) for row in rows]
    weight_sum, elapsed, result = sum(weights), 0, []
    for row, weight in zip(rows, weights):
        start = round(total * elapsed / weight_sum, 4)
        elapsed += weight
        result.append({**row, "start": start, "end": round(total * elapsed / weight_sum, 4)})
    return result


def script(cfg, inputs):
    knowledge = inputs["expertise"]
    brief = knowledge["brief"]
    plan = inputs["strategy"]["selected"]
    title = plan["title"]
    claims = {c["id"]: c for c in knowledge.get("claims", [])}
    total = float(plan["duration"])
    hook = inputs["hooks"]["selected"]
    rows = [{"spoken": hook["line"], "text": brief.get("opening_text", hook["line"]), "role": "hook"}]
    if brief.get("problem"):
        rows.append({"spoken": brief["problem"], "role": "context"})
    rows.extend({**step, "role": "demonstration"} for step in table(brief.get("steps", []), "steps"))
    used = {c for row in rows for c in row.get("claim_ids", [])}
    rows.extend({"spoken": c["text"], "claim_ids": [c["id"]], "role": "evidence"}
                for c in claims.values() if c["id"] not in used)
    if not claims and not brief.get("steps"):
        rows.extend([{"spoken": f"Write down one question about {plan['topic']} that matters to you.", "role": "prompt"},
                     {"spoken": "What evidence would help you answer it?", "role": "reflection"}])
    if brief.get("payoff"):
        rows.append({"spoken": brief["payoff"], "role": "payoff"})
    rows.append({"spoken": plan["cta"], "role": "cta"})
    rows = timed(rows, total)
    if not rows or not math.isfinite(total) or total <= 0:
        raise ValueError("Production script needs scenes and a positive finite duration")
    scenes, previous, warnings = [], 0.0, []
    unsupported = set(knowledge.get("missing_evidence", [])) | {id_ for pair in knowledge.get("conflicts", []) for id_ in pair}
    for i, row in enumerate(rows, 1):
        start, end = row["start"], row["end"]
        if not number(start) or not number(end) or not previous <= start < end <= total + 0.001:
            raise ValueError(f"Scene {i} has invalid or overlapping timestamps")
        previous = end
        spoken = str(row.get("spoken", row.get("text", row.get("on_screen", "")))).strip()
        caption = str(row.get("text") or row.get("on_screen") or spoken).strip()
        if not caption:
            raise ValueError(f"Scene {i} needs dialogue or visible text")
        claim_ids = row.get("claim_ids", [])
        if any(cid not in claims or cid in unsupported for cid in claim_ids):
            raise ValueError(f"Scene {i} has an unknown, disputed, or unsourced claim; correct inputs/brief.json and inputs/sources.json")
        sources = sorted(set(row.get("source_ids", [])) | {s for cid in claim_ids for s in claims[cid]["source_ids"]})
        if any(s not in knowledge.get("source_ids", []) for s in sources):
            raise ValueError(f"Scene {i} cites an unknown source")
        if spoken and len(spoken.split()) / (end - start) > 3.4:
            warnings.append(f"Scene {i}: check reading or speaking pace")
        scene = {"number": i, "role": row.get("role", "body"), "start": start, "end": end, "spoken": spoken,
                 "text": caption, "on_screen": caption, "claim_ids": claim_ids, "source_ids": sources,
                 "visual": row.get("visual", f"Present the words “{caption}” against the brand field."),
                 "b_roll": row.get("b_roll", ""), "camera": row.get("camera", "locked frame"),
                 "motion": row.get("motion", "short text reveal"), "transition": row.get("transition", "cut"),
                 "sfx": row.get("sfx", ""), "music": row.get("music", ""), "emphasis": row.get("emphasis", ""),
                 "words": row.get("words", [])}
        scenes.append(scene)
    terms = brief.get("hashtag_topics") or [brief.get("pillar"), cfg.get("niche"), brief.get("topic") or cfg.get("topic")]
    if not isinstance(terms, list):
        raise ValueError("hashtag_topics must be a list")
    hashtags = []
    for term in terms:
        words = re.findall(r"[^\W_]+", str(term or ""), re.UNICODE)
        if words:
            tag = "#" + "".join(w[:1].upper() + w[1:] for w in words[:5])[:50]
            if tag not in hashtags:
                hashtags.append(tag)
    return {"title": title, "duration": total, "format": plan["format"], "language": cfg.get("language", "en"),
            "hashtags": hashtags[:8],
            "scenes": scenes, "warnings": warnings, "caption": brief.get("caption", f"{title}. {plan['cta']}"),
            "source_ids": sorted({s for sc in scenes for s in sc["source_ids"]})}
