"""Build a portable, read-only review page with local links."""
from html import escape
import os
from urllib.parse import quote
from .storage import inside


def make_page(project, out, package, inputs):
    def url(label):
        path = inside(project, package["files"][label])
        return quote(os.path.relpath(path,out).replace(os.sep,"/"),safe="/.")
    script = inputs["script"]
    status = "Ready for human review" if package["eligible"] else "Corrections required"
    issues = "".join("<li>"+escape(i["message"])+" "+escape(i["correction"])+"</li>" for i in inputs["qa"]["issues"])
    rows = "".join(f'<tr><td>{s["start"]:.1f}–{s["end"]:.1f}s</td><td>{escape(s["spoken"])}</td></tr>' for s in script["scenes"])
    files = "".join(f'<li><a href="{url(label)}">{escape(label.title())}</a></li>' for label in package["files"])
    title = escape(script["title"])
    track = f'<track kind="captions" label="Captions" src="{url("vtt")}">' if "vtt" in package["files"] else ""
    page = f"""<!doctype html><html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width">
<title>{title} | Production review</title><style>
*{{box-sizing:border-box}} body{{margin:0;background:#f5f3ed;color:#20313a;font:17px/1.5 system-ui,sans-serif}}
main{{max-width:1120px;margin:auto;padding:clamp(20px,5vw,70px)}}h1{{font:normal clamp(2.5rem,6vw,4.8rem)/1.05 Georgia;margin:.22em 0}}
header{{border-bottom:1px solid #aab5ad;padding-bottom:18px}}section{{margin:2rem 0}}.grid{{display:grid;grid-template-columns:minmax(240px,0.85fr) 1.2fr;gap:4vw}}
video{{width:100%;max-height:74vh;background:#12262e;border-radius:4px}}h2{{font-size:1.1rem}}td{{padding:.7em .5em;border-bottom:1px solid #bdc2b9;vertical-align:top}}
td:first-child{{white-space:nowrap;font-variant-numeric:tabular-nums}}a{{color:#255c65}}ul.files{{columns:3}}
@media(max-width:650px){{.grid{{display:block}}ul.files{{columns:2}}}}</style>
<main><header><p>Production review</p><h1>{title}</h1><p>{status} · Automated QA {package["score"]:g}/100</p></header>
<div class="grid"><section><video controls preload="metadata" poster="{url("cover")}" src="{url("preview")}">{track}</video></section>
<section><h2>Production script</h2><table>{rows}</table><h2>Review findings</h2>
{("<ul>"+issues+"</ul>") if issues else "<p>All configured automated checks passed.</p>"}
<p>Review the preview, evidence and usage rights before recording a decision in the studio CLI.</p></section></div>
<section><h2>Review files</h2><ul class="files">{files}</ul></section></main></html>"""
    path = out / "review.html"
    path.write_text(page,encoding="utf-8")
    return path.relative_to(project).as_posix()
