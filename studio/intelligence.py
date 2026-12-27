"""Local channel observations, dated editorial evidence and performance summaries."""
import json
import math
import re
import time
from collections import Counter
from datetime import date, datetime, timezone
from email.utils import parsedate_to_datetime
from statistics import median
from urllib.error import HTTPError, URLError
from urllib.parse import urlsplit
from urllib.request import HTTPRedirectHandler, Request, build_opener
from xml.etree import ElementTree
from zipfile import BadZipFile, ZipFile

from .storage import inside


def document(project, name, default):
    path = inside(project, f"inputs/{name}.json")
    if not path.exists():
        return default
    if path.stat().st_size > 8_000_000:
        raise ValueError(f"inputs/{name}.json exceeds 8 MB")
    return json.loads(path.read_text(encoding="utf-8-sig"))


def table(value, name):
    if isinstance(value, dict):
        value = value.get(name, [])
    if not isinstance(value, list) or any(not isinstance(row, dict) for row in value):
        raise ValueError(f"{name} must be an array of objects")
    return value


def number(value):
    return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value) and value >= 0


def profile(project, cfg):
    data = document(project, "profile", {})
    if not isinstance(data, dict):
        raise ValueError("inputs/profile.json must be an object")
    posts = list(table(data.get("posts", []), "posts"))
    address = cfg.get("profile_url") or cfg.get("instagram_url") or ""
    feed = cfg.get("profile_feed")
    parts = urlsplit(address)
    if not feed and parts.hostname in ("youtube.com", "www.youtube.com"):
        match = re.fullmatch(r"/channel/(UC[A-Za-z0-9_-]{22})/?", parts.path)
        if match:
            feed = "https://www.youtube.com/feeds/videos.xml?channel_id=" + match[1]
    provenance, issues = [], []
    if data:
        provenance.append("inputs/profile.json")
    if feed:
        try:
            rows = read_feed(feed)
            known = {r.get("url") for r in posts}
            for row in rows:
                if row["url"] not in known:
                    posts.append({k: row[k] for k in ("title", "url", "date", "creator", "views") if k in row})
                    known.add(row["url"])
            provenance.append(feed)
        except (ValueError, OSError, ElementTree.ParseError) as exc:
            issues.append(f"Channel feed unavailable ({type(exc).__name__}); supply inputs/profile.json")
    elif address and not data:
        issues.append("Supply an authorized profile export or configure profile_feed for this channel")
    verified = {k: v for k, v in data.items() if k != "posts"}
    durations = [p["duration"] for p in posts if number(p.get("duration"))]
    if durations:
        verified["mean_duration_seconds"] = round(sum(durations) / len(durations), 2)
    views = sorted((p for p in posts if number(p.get("views"))), key=lambda p: p["views"])
    patterns = Counter(str(p["format"]) for p in posts if p.get("format"))
    if patterns:
        verified["observed_formats"] = dict(patterns)
    for field in ("pillar", "hook_category", "cta"):
        observed = Counter(str(p[field]) for p in posts if p.get(field))
        if observed:
            verified[field + "_counts"] = dict(observed)
    if posts:
        verified["posts"] = posts
    if not verified.get("creator"):
        authors = {p["creator"] for p in posts if p.get("creator")}
        if len(authors) == 1:
            verified["creator"] = next(iter(authors))
    if len(views) >= 3:
        verified["views_comparison"] = {metric: {k: row[k] for k in ("title", "views") if k in row}
                                        for metric, row in (("highest", views[-1]), ("lowest", views[0]))}
    brand = {k: data.get(k, cfg.get(k)) for k in
             ("creator", "niche", "audience", "language", "tone", "colors", "fonts", "pillars", "cta")
             if data.get(k, cfg.get(k))}
    if verified.get("creator"):
        brand["creator"] = verified["creator"]
    previous = performance(project, {})
    return {"observations": verified, "brand": brand, "assumptions": [], "issues": issues,
            "provenance": provenance, "learning": previous["recommendations"],
            "post_count": len(posts), "profile_url": address or None,
            "coverage": "authorized feed/export" if provenance else "creator configuration only",
            "gaps": [k for k in ("bio", "audience", "pillars", "tone", "colors", "editing", "hooks", "cta")
                     if not data.get(k)]}


class ExactFeedURL(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise ValueError("Feed redirected; configure its final HTTPS URL")


def http_url(value, secure=False):
    parts = urlsplit(value)
    return bool(parts.hostname and parts.scheme in (("https",) if secure else ("https", "http"))
                and not parts.username and not parts.password)


def day(value):
    if not value:
        return None
    try:
        return date.fromisoformat(value[:10])
    except (TypeError, ValueError):
        try:
            return parsedate_to_datetime(value).date()
        except (TypeError, ValueError, OverflowError):
            return None


def read_feed(url):
    if not http_url(url, secure=True):
        raise ValueError("Research feed requires a credential-free HTTPS URL")
    opener = build_opener(ExactFeedURL())
    request = Request(url, headers={"User-Agent": "ContentStudio/1 research-feed-reader"})
    for attempt in range(2):
        try:
            with opener.open(request, timeout=8) as response:
                payload = response.read(2_000_001)
            break
        except HTTPError as exc:
            if exc.code not in (500, 502, 503, 504) or attempt:
                raise
        except URLError:
            if attempt:
                raise
        time.sleep(1)
    if len(payload) > 2_000_000 or b"<!DOCTYPE" in payload.upper() or b"<!ENTITY" in payload.upper():
        raise ValueError("Unsupported or oversized feed")
    root = ElementTree.fromstring(payload)
    rows = []
    for item in (n for n in root.iter() if n.tag.split("}")[-1] in {"entry", "item"}):
        fields = {}
        for child in item:
            tag = child.tag.split("}")[-1]
            if tag == "link" and child.get("rel", "alternate") != "alternate":
                continue
            fields[tag] = child.get("href") or " ".join(child.itertext()).strip()
        if fields.get("title") and http_url(fields.get("link", "")):
            row = {"title": fields["title"][:400], "url": fields["link"],
                         "date": fields.get("published") or fields.get("pubDate") or fields.get("updated"),
                         "notes": "Feed headline only; inspect the publication before making factual claims.",
                         "confidence": "discovery", "feed": url}
            for node in item.iter():
                if node.tag.split("}")[-1] == "statistics" and node.get("views", "").isdecimal():
                    row["views"] = int(node.get("views"))
                if node.tag.split("}")[-1] == "author":
                    name = next((v.text for v in node if v.tag.split("}")[-1] == "name"), None)
                    if name:
                        row["creator"] = name
            rows.append(row)
        if len(rows) == 30:
            break
    return rows


def library_sources(project, cfg):
    """Read text without rendering documents, resolving links or loading macros."""
    folder = inside(project, cfg.get("folders", {}).get("knowledge", "inputs/knowledge"))
    if not folder.is_dir():
        return []
    sources = []
    for path in sorted(folder.rglob("*")):
        if not path.is_file() or path.suffix.lower() not in {".txt", ".md", ".srt", ".vtt", ".docx"}:
            continue
        relative = path.relative_to(project).as_posix()
        inside(project, relative)
        if len(sources) >= 100 or path.stat().st_size > 8_000_000:
            raise ValueError("Knowledge intake supports at most 100 documents, each up to 8 MB")
        if path.suffix.lower() == ".docx":
            try:
                with ZipFile(path) as package:
                    item = package.getinfo("word/document.xml")
                    if item.file_size > 4_000_000:
                        raise ValueError(f"Document XML too large: {relative}")
                    with package.open(item) as stream:
                        xml = stream.read(4_000_001)
                if len(xml) > 4_000_000 or b"<!DOCTYPE" in xml.upper() or b"<!ENTITY" in xml.upper():
                    raise ValueError(f"Unsupported document XML: {relative}")
                root = ElementTree.fromstring(xml)
                ns = "{http://schemas.openxmlformats.org/wordprocessingml/2006/main}"
                lines = ["".join(t.text or "" for t in p.iter(ns + "t")) for p in root.iter(ns + "p")]
            except (BadZipFile, KeyError, ElementTree.ParseError) as exc:
                raise ValueError(f"Unreadable DOCX: {relative}") from exc
        else:
            lines = path.read_text(encoding="utf-8-sig").splitlines()
        if path.suffix.lower() in {".srt", ".vtt"}:
            lines = [line for line in lines if "-->" not in line and not line.isdecimal() and line != "WEBVTT"]
        excerpts = [line.strip()[:700] for line in lines if line.strip()][:8]
        sources.append({"id": "doc:" + relative, "title": path.stem, "path": relative,
                        "notes": "Local source supplied for editorial consideration.", "excerpts": excerpts,
                        "confidence": "supplied document"})
    return sources


def research(project, cfg):
    sources = table(document(project, "sources", []), "sources")
    sources.extend(library_sources(project, cfg))
    issues = []
    urls = cfg.get("research_feeds", [])
    if not isinstance(urls, list) or len(urls) > 8:
        raise ValueError("research_feeds must contain at most eight URLs")
    for url in dict.fromkeys(urls):
        try:
            sources.extend(read_feed(url))
        except (OSError, ValueError, ElementTree.ParseError) as exc:
            issues.append(f"Feed unavailable ({urlsplit(url).hostname}): {type(exc).__name__}")
    normalized, ids, seen_urls = [], set(), set()
    today = datetime.now(timezone.utc).date()
    for row in sources:
        url = row.get("url", "")
        if url and not http_url(url):
            raise ValueError("Source URLs must use HTTP(S) without embedded credentials")
        if not str(row.get("title", "")).strip():
            raise ValueError("Every source needs a title")
        if row.get("feed") and url in seen_urls:
            continue
        sid = row.get("id", f"source-{len(normalized) + 1}")
        if not isinstance(sid, str) or not sid or sid in ids:
            raise ValueError(f"Invalid or duplicate source id: {sid}")
        published = day(row.get("date"))
        age = (today - published).days if published else None
        if age is not None and age < 0:
            issues.append(f"{sid} has a future publication date")
        normalized.append({**row, "id": sid, "url": url or None,
                           "date": str(published) if published else None, "notes": row.get("notes", ""),
                           "confidence": row.get("confidence", "user-supplied"),
                           "current": age is not None and 0 <= age <= cfg.get("research_window_days", 90)})
        ids.add(sid)
        seen_urls.add(url)
    if not normalized:
        issues.append("No source records supplied or retrieved")
    opportunities = []
    for s in normalized:
        for field in ("audience_questions", "pain_points", "trends", "content_gaps", "evergreen_topics"):
            rows = s.get(field, [])
            if not isinstance(rows, list) or any(not isinstance(v, str) for v in rows):
                raise ValueError(f"{s['id']}.{field} must be a list of strings")
            opportunities.extend({"type": field, "text": v, "source_id": s["id"], "current": s["current"]}
                                 for v in rows if v.strip())
        if s.get("feed") and s["current"]:
            opportunities.append({"type": "headlines_to_investigate", "text": s["title"], "source_id": s["id"], "current": True})
    return {"sources": normalized, "retrieved_on": str(today), "issues": issues, "opportunities": opportunities,
            "discovery": [s["id"] for s in normalized if s["current"]],
            "coverage": "configured feeds and supplied evidence" if urls else "supplied evidence"}


def expertise(project, inputs):
    brief = document(project, "brief", {})
    if not isinstance(brief, dict):
        raise ValueError("inputs/brief.json must be an object")
    sources = {s["id"]: s for s in inputs.get("research", {}).get("sources", [])}
    claims, missing, conflicts, ids = [], [], [], set()
    keyed = {}
    authored = list(table(brief.get("claims", []), "claims"))
    for sid, source in sources.items():
        if source.get("approved_excerpt"):
            approved = source["approved_excerpt"]
            if not isinstance(approved, str) or not approved.strip() or source.get("confidence") == "discovery":
                raise ValueError(f"Invalid approved_excerpt in source {sid}")
            authored.append({"id": "excerpt:" + sid, "text": approved, "source_ids": [sid]})
    for i, row in enumerate(authored, 1):
        cid, line = row.get("id", f"claim-{i}"), row.get("text", "").strip()
        if not line or not isinstance(cid, str) or not cid or cid in ids:
            raise ValueError("Claims require distinct ids and nonempty text")
        ids.add(cid)
        cited = row.get("source_ids", [])
        if not isinstance(cited, list) or not cited or any(s not in sources or sources[s].get("confidence") == "discovery" for s in cited):
            missing.append(cid)
        if "key" in row and "value" in row:
            key = str(row["key"])
            if key in keyed and keyed[key][1] != row["value"]:
                conflicts.append([keyed[key][0], cid])
            keyed[key] = (cid, row["value"])
        claims.append({**row, "id": cid, "text": line, "source_ids": cited})
    return {"brief": brief, "claims": claims, "conflicts": conflicts, "missing_evidence": missing,
            "materials": [{"source_id": s["id"], "path": s["path"], "excerpts": s["excerpts"]}
                          for s in sources.values() if "excerpts" in s and "path" in s],
            "source_ids": list(sources)}


METRICS = ("views", "reach", "watch_time", "retention", "completion_rate", "shares", "saves", "comments",
           "click_through_rate", "follower_growth")


def performance(project, inputs):
    records = table(document(project, "performance", []), "posts")
    summary = {}
    for key in METRICS:
        observed = [r[key] for r in records if number(r.get(key)) or
                    (key == "follower_growth" and isinstance(r.get(key), int))]
        if observed:
            summary[key] = {"median": median(observed), "sample_size": len(observed)}
    groups = {}
    for r in records:
        if r.get("hook_category") and number(r.get("views")):
            groups.setdefault(r["hook_category"], []).append(r["views"])
    comparable = sorted(((median(values), key, len(values)) for key, values in groups.items()
                         if len(values) >= 2), reverse=True)
    recommendations = []
    if len(comparable) >= 2:
        recommendations.append(f"Test {comparable[0][1]} against {comparable[-1][1]} on comparable topics; "
                               "the supplied samples differ in median views.")
    return {"post_count": len(records), "metrics": summary, "hook_comparisons":
            [{"category": k, "median_views": v, "sample_size": n} for v, k, n in comparable],
            "recommendations": recommendations, "brand_update": {**inputs.get("profile", {}).get("brand", {}),
                                                                "observed_performance": summary},
            "status": "analyzed" if records else "awaiting authorized analytics"}
