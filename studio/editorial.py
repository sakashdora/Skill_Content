"""Day-wise editorial planning. All public artifacts are text."""
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
import re
from uuid import uuid4

from . import creative
from .intelligence import document, profile, research, table
from .reference_notes import inspect, visual_brief
from .storage import inside, write


def intake(project, cfg):
    with ThreadPoolExecutor(max_workers=3) as team:
        jobs = [team.submit(fn,project,cfg) for fn in (profile,research,inspect)]
        return [j.result() for j in jobs]


def words(text):
    return set(re.findall(r"[^\W_]+",str(text).casefold()))


def candidates(project, cfg, creator, evidence):
    prefs = cfg.get("preferences", {})
    interests = prefs.get("include", []) or creator["brand"].get("pillars", []) or [cfg.get("topic","")]
    excludes = prefs.get("avoid", [])
    if any(not isinstance(v,list) or not all(isinstance(x,str) for x in v) for v in (interests,excludes)):
        raise ValueError("Preferences include and avoid must be lists of strings")
    cards = list(table(document(project,"topics",[]),"topics"))
    original = document(project,"brief",{})
    if original.get("topic"):
        cards.append(original)
    by_id = {s["id"]:s for s in evidence["sources"]}
    for lead in evidence["opportunities"]:
        s = by_id[lead["source_id"]]
        if s["confidence"] == "discovery":
            continue
        cards.append({"topic":lead["text"],"source_ids":[s["id"]],"pillar":s.get("pillar",""),
                      "message":s.get("approved_excerpt","")})
    for term in [cfg.get("topic"), *interests]:
        if term:
            cards.append({"topic":term})
    if cfg.get("language","en").lower().startswith("en"):
        for term in dict.fromkeys([cfg.get("topic"), *interests]):
            if term:
                cards.append({"topic":f"Two ways to approach {term}", "pillar":term,
                    "problem":"What should you compare when both options seem reasonable?",
                    "steps":[{"spoken":f"For {term}, write down two approaches you could try. Choose one thing you care about before you test either one.",
                              "text":"Choose one criterion","visual":"Label two choices and write a single criterion underneath."},
                             {"spoken":"Try both on the same small example. Keep the one that meets your criterion and show the detail that decided it.",
                              "text":"Test the same example","visual":"Point to the decisive detail in the two results."}],
                    "cta":"Which option would you keep, and why?"})
    seen, ranked = set(), []
    prior_posts = {str(p.get("title","")).casefold() for p in creator["observations"].get("posts",[])}
    for card in cards:
        topic = card.get("topic","").strip()
        key = " ".join(topic.casefold().split())
        text = " ".join(str(card.get(k,"")) for k in ("topic","pillar","title","message"))
        if not key or key in seen or key in prior_posts or any(words(x) and words(x)<=words(text) for x in excludes):
            continue
        seen.add(key)
        ids = card.get("source_ids",[])
        if not isinstance(ids,list) or any(s not in by_id or by_id[s]["confidence"]=="discovery" for s in ids):
            raise ValueError(f"Check evidence IDs for {topic}; feed headlines require verification")
        matches = [x for x in interests if words(x)&words(text)]
        if card.get("steps") or card.get("claims"):
            substance = 3
        else:
            substance = 0
        ranked.append((len(matches)*4 + min(len(ids),2)*2 + substance, card,
                       {"matched_preferences":matches,"source_ids":ids,"audience":creator["brand"].get("audience") or cfg.get("audience")}))
    return sorted(ranked,key=lambda row:-row[0])


def daily(project, cfg, creator, evidence, refs, card, rationale, day):
    by_id = {s["id"]:s for s in evidence["sources"]}
    topic = card["topic"]
    language = cfg.get("language","en").lower()
    brief = dict(card)
    if language.split("-")[0] != "en" and not (brief.get("hooks") and brief.get("steps") and brief.get("cta") and brief.get("caption")):
        raise ValueError(f"Add hooks, steps, CTA and post copy in {language} to the topic card for {topic}, or run the writing skill in your assistant.")
    ids = rationale["source_ids"]
    if not brief.get("steps") and not brief.get("claims"):
        takeaway = brief.get("message") or next((by_id[s].get("approved_excerpt") for s in ids if by_id[s].get("approved_excerpt")),None)
        if takeaway:
            brief["steps"] = [{"spoken":takeaway,"source_ids":ids,"text":topic}]
        else:
            brief["steps"] = [{"spoken":f"Pick one example of {topic} from your own work. Mark the detail you would change first.",
                               "text":"Start with one example","visual":"Show the original and mark one detail."},
                              {"spoken":"Try that change once. Put both versions side by side and point to the difference you can actually see.",
                               "text":"Compare the two versions","visual":"Reveal the revised example beside the original."}]
    claims = brief.get("claims",[])
    for claim in claims:
        if not claim.get("source_ids") or any(s not in by_id or by_id[s]["confidence"]=="discovery" for s in claim["source_ids"]):
            raise ValueError(f"Source required for claim in {topic}")
    local = dict(cfg, topic=topic)
    knowledge = {"brief":brief,"claims":claims,"source_ids":list(by_id)}
    context = {"profile":creator,"expertise":knowledge,"research":evidence}
    strategy = creative.strategy(local,context)
    context["strategy"] = strategy
    hooks = creative.hooks(context)
    if len(brief.get("hooks",[]))>=2 or language.split("-")[0] != "en":
        allowed = {h["line"] for h in brief["hooks"]}
        options = [h for h in hooks["variations"] if h["line"] in allowed]
        if len(options)<2:
            raise ValueError(f"Supply two hook choices in {language} for {topic}")
        hooks = {"selected":options[0],"variations":options}
    context["hooks"] = hooks
    script = creative.script(local,context)
    sources = list(dict.fromkeys([*ids,*script["source_ids"]]))
    if any(by_id[s]["confidence"] == "discovery" for s in sources):
        raise ValueError(f"Verify discovery-only evidence before using it for {topic}")
    design = visual_brief(topic,refs,creator["brand"],brief,day)
    selected = hooks["selected"]["line"]
    options = list(dict.fromkeys([selected,*[h["line"] for h in hooks["variations"]]]))
    spoken = [s["spoken"] for s in script["scenes"]]
    platform = cfg.get("platform","auto")
    if platform.lower() in {"youtube","youtube shorts"}:
        default_copy = f"{script['title']}\n\n{spoken[1]} {spoken[-1]}"
    elif platform.lower()=="linkedin":
        default_copy = f"{brief.get('problem') or topic}\n\n{spoken[-2]}\n\n{spoken[-1]}"
    else:
        default_copy = f"{selected}\n\n{spoken[-2]} {spoken[-1]}"
    caption = brief.get("caption") or default_copy
    storyline = brief.get("storyline") or [f"{s['role'].title()} â€” {s['text']}" for s in script["scenes"]]
    if isinstance(storyline,str):
        storyline = [storyline]
    if not isinstance(storyline,list) or not all(isinstance(line,str) for line in storyline):
        raise ValueError(f"Invalid storyline in {topic}")
    return {"day":day,"topic":topic,"fit":rationale,"angle":strategy["selected"]["angle"],"research":[by_id[s] for s in sources],
            "research_status":"sourced" if sources else "creative exercise from creator preferences",
            "hooks":options,"selected_hook":selected,"storyline":storyline,"scenes":script["scenes"],"design":design,
            "posting":{"platform":platform,"message":caption,"tags":script["hashtags"],"cta":spoken[-1]}}


def markdown(plan):
    lines=["# Creator content calendar","",f"**Creator** Â· {plan['creator']}",""]
    for d in plan["days"]:
        lines += [f"## Day {d['day']} Â· {d['topic']}","",f"**Audience** Â· {d['fit']['audience'] or 'General'}",
                  f"**Preference match** Â· {', '.join(d['fit']['matched_preferences']) or 'Creator brief'}",
                  f"**Angle** Â· {d['angle']}","","### Research", "",d["research_status"]]
        for s in d["research"]:
            lines += [f"- {s['title']} ({s['id']}) Â· {s.get('date') or 'undated'} Â· {s.get('url') or s.get('path') or 'creator-supplied'}",s.get("notes","")]
        lines += ["","### Hook options","",*[f"- {h}" for h in d["hooks"]],"",f"**Selected opening** Â· {d['selected_hook']}",
                  "","### Storyline","",*d["storyline"],"","### Complete spoken script","",
                  " ".join(s["spoken"] for s in d["scenes"]),"","### Scene plan",""]
        for s in d["scenes"]:
            lines += [f"- **{s['start']:.1f}â€“{s['end']:.1f}s** Â· {s['spoken']}",f"  Screen text: {s['text']} | Visual: {s['visual']}"]
        design=d["design"]
        lines += ["","### Original design and style","", *design["reference_observations"],design["composition"],design["color"],
                  design["typography"],design["pacing"],"","### Post copy","",d["posting"]["platform"],"",
                  d["posting"]["message"],""," ".join(d["posting"]["tags"]),""]
    lines += ["## Reference review",""]
    for ref in plan["references"]:
        lines += [f"- {ref['file']} Â· {ref.get('duration','unknown')} seconds",
                  *ref["observations"]," ".join(f"{f['second']:g}s {f['mean_color']}" for f in ref["frames"]),
                  ref.get("limitation","")]
    if not plan["references"]:
        lines += ["No reference video supplied. Design directions use the creator brief."]
    if plan["research_issues"]:
        lines += ["","## Research gaps","",*plan["research_issues"]]
    return "\n".join(lines)+"\n"


def plan(project, cfg, start, count, previous=None):
    if not 1<=start<=366 or not 1<=count<=366:
        raise ValueError("Day number and number of days must be between 1 and 366")
    creator,evidence,refs = intake(project,cfg)
    ranked = candidates(project,cfg,creator,evidence)
    offset = start-1
    if previous is not None:
        used = {s.casefold() for s in previous}
        ranked = [r for r in ranked if r[1]["topic"].strip().casefold() not in used]
        offset = 0
    if len(ranked)<offset+count:
        raise ValueError(f"Found {len(ranked)} distinct eligible topics. Add more researched topic cards or content preferences for the requested days.")
    days=[daily(project,cfg,creator,evidence,refs,card,why,i)
          for i,(_,card,why) in enumerate(ranked[offset:offset+count],start)]
    result={"creator":creator["brand"].get("creator","Creator"),"references":refs,"research_date":evidence["retrieved_on"],
            "research_issues":evidence["issues"],"discovery_leads":[s for s in evidence["sources"] if s["confidence"]=="discovery"],
            "days":days}
    folder=inside(project,"plans")/uuid4().hex[:12]
    folder.mkdir(parents=True)
    write(folder/"calendar.json",result)
    (folder/"calendar.md").write_text(markdown(result),encoding="utf-8")
    return {"calendar":str(folder/"calendar.md"),"data":str(folder/"calendar.json"),"days":[d["day"] for d in days],
            "topics":[d["topic"] for d in days]}
