#!/usr/bin/env python3
"""Build animated SVG panels + README + local preview from profile.json.

Stdlib only. SVGs use SMIL animation so they play inside GitHub <img> tags.
Usage: python3 scripts/build_panels.py [profile.json] [out_dir]
"""
import html
import json
import os
import sys
import textwrap

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CFG_PATH = sys.argv[1] if len(sys.argv) > 1 else os.path.join(ROOT, "profile.json")
OUT = sys.argv[2] if len(sys.argv) > 2 else ROOT

with open(CFG_PATH) as f:
    C = json.load(f)

ACCENT = C.get("accent", "#34d399")
INK = "#0d1117"
INK2 = "#151a21"
TEXT = "#f2f4f6"
MUTED = "#9aa4b2"
LINE = "#262e38"
FONT = "'Segoe UI', Helvetica, Arial, sans-serif"
MONO = "'SFMono-Regular', Consolas, 'Liberation Mono', monospace"
W = 880


def esc(s):
    return html.escape(str(s), quote=True)


def panel_open(w, h, radius=16):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{w}" height="{h}" '
        f'viewBox="0 0 {w} {h}" role="img">'
        f"<defs>"
        f'<linearGradient id="bg" x1="0" y1="0" x2="1" y2="1">'
        f'<stop offset="0" stop-color="{INK2}"/><stop offset="1" stop-color="{INK}"/>'
        f"</linearGradient>"
        f'<linearGradient id="shine" x1="0" y1="0" x2="1" y2="0">'
        f'<stop offset="0" stop-color="{TEXT}"/>'
        f'<stop offset="0.45" stop-color="{TEXT}"/>'
        f'<stop offset="0.55" stop-color="{ACCENT}"/>'
        f'<stop offset="0.65" stop-color="{TEXT}"/>'
        f'<stop offset="1" stop-color="{TEXT}"/>'
        f'<animate attributeName="x1" values="-1;1" dur="5s" repeatCount="indefinite"/>'
        f'<animate attributeName="x2" values="0;2" dur="5s" repeatCount="indefinite"/>'
        f"</linearGradient>"
        f"</defs>"
        f'<rect x="0.5" y="0.5" width="{w-1}" height="{h-1}" rx="{radius}" '
        f'fill="url(#bg)" stroke="{LINE}"/>'
    )


def sweep(w, y=0, dur="6s"):
    """A light segment running along the top edge."""
    return (
        f'<rect x="-160" y="{y}" width="160" height="2" rx="1" fill="{ACCENT}" opacity="0.85">'
        f'<animate attributeName="x" values="-160;{w}" dur="{dur}" repeatCount="indefinite"/>'
        f"</rect>"
    )


def rotator(items, x, y, size, color, weight="600", slot=3.2):
    """Texts that fade in/out one at a time."""
    total = slot * len(items)
    out = []
    for i, item in enumerate(items):
        begin = i * slot
        if i == 0:  # first line visible immediately, no blank start
            values = "1;1;0;0;1"
            keys = (f"0;{(slot-0.35)/total:.3f};{slot/total:.3f};"
                    f"{(total-0.35)/total:.3f};1")
            base_opacity = "1"
        else:
            values = "0;1;1;0;0"
            keys = (f"0;{0.35/total:.3f};{(slot-0.35)/total:.3f};"
                    f"{slot/total:.3f};1")
            base_opacity = "0"
        out.append(
            f'<text x="{x}" y="{y}" font-family="{FONT}" font-size="{size}" '
            f'font-weight="{weight}" fill="{color}" opacity="{base_opacity}">{esc(item)}'
            f'<animate attributeName="opacity" '
            f'values="{values}" keyTimes="{keys}" dur="{total}s" '
            f'begin="{begin}s" repeatCount="indefinite"/>'
            f"</text>"
        )
    return "".join(out)


def chips(items, x, y, size=13):
    out, cx = [], x
    for item in items:
        w = int(len(item) * (size * 0.58)) + 26
        out.append(
            f'<rect x="{cx}" y="{y}" width="{w}" height="30" rx="15" fill="none" stroke="{LINE}"/>'
            f'<circle cx="{cx+14}" cy="{y+15}" r="3.5" fill="{ACCENT}">'
            f'<animate attributeName="opacity" values="1;0.3;1" dur="2.4s" '
            f'begin="{len(out)*0.4}s" repeatCount="indefinite"/></circle>'
            f'<text x="{cx+24}" y="{y+20}" font-family="{FONT}" font-size="{size}" '
            f'fill="{MUTED}">{esc(item)}</text>'
        )
        cx += w + 10
    return "".join(out)


def hero():
    h = 248
    s = [panel_open(W, h), sweep(W)]
    s.append(
        f'<circle cx="52" cy="52" r="5" fill="{ACCENT}">'
        f'<animate attributeName="opacity" values="1;0.25;1" dur="1.8s" repeatCount="indefinite"/></circle>'
        f'<text x="68" y="57" font-family="{MONO}" font-size="13" letter-spacing="2" '
        f'fill="{MUTED}">{esc(C["label"])}</text>'
    )
    s.append(
        f'<text x="48" y="122" font-family="{FONT}" font-size="56" font-weight="700" '
        f'fill="url(#shine)">{esc(C["name"])}</text>'
    )
    s.append(rotator(C["roles"], 50, 158, 21, ACCENT))
    s.append(chips(C["chips"], 48, 186))
    # terminal card on the right
    tx, ty, tw, th = 596, 64, 236, 132
    s.append(
        f'<rect x="{tx}" y="{ty}" width="{tw}" height="{th}" rx="12" fill="#0a0e13" stroke="{LINE}"/>'
        f'<circle cx="{tx+18}" cy="{ty+18}" r="5" fill="#3a434f"/>'
        f'<circle cx="{tx+36}" cy="{ty+18}" r="5" fill="#3a434f"/>'
        f'<circle cx="{tx+54}" cy="{ty+18}" r="5" fill="{ACCENT}"/>'
        f'<text x="{tx+18}" y="{ty+52}" font-family="{MONO}" font-size="14" fill="{MUTED}">'
        f'<tspan fill="{ACCENT}">$</tspan> whoami</text>'
        f'<text x="{tx+18}" y="{ty+78}" font-family="{MONO}" font-size="14" fill="{TEXT}">'
        f'ai-engineer</text>'
        f'<text x="{tx+18}" y="{ty+104}" font-family="{MONO}" font-size="14" fill="{MUTED}">'
        f'status: <tspan fill="{ACCENT}">shipping</tspan></text>'
        f'<rect x="{tx+150}" y="{ty+92}" width="9" height="16" fill="{ACCENT}">'
        f'<animate attributeName="opacity" values="1;0;1" dur="1.1s" repeatCount="indefinite"/></rect>'
        # 3-node mark in the terminal header, dots orbiting it
        f'<g><circle cx="{tx+196}" cy="{ty+14}" r="3.5" fill="{TEXT}"/>'
        f'<circle cx="{tx+184}" cy="{ty+24}" r="2.6" fill="{ACCENT}"/>'
        f'<circle cx="{tx+208}" cy="{ty+24}" r="2.6" fill="{ACCENT}"/>'
        f'<path d="M{tx+196} {ty+14} L{tx+184} {ty+24} M{tx+196} {ty+14} '
        f'L{tx+208} {ty+24}" stroke="{LINE}" stroke-width="1.4"/></g>'
        f'<g><animateTransform attributeName="transform" type="rotate" '
        f'from="0 {tx+196} {ty+19}" to="360 {tx+196} {ty+19}" dur="9s" '
        f'repeatCount="indefinite"/>'
        f'<circle cx="{tx+218}" cy="{ty+19}" r="2.2" fill="{ACCENT}"/></g>'
    )
    s.append("</svg>")
    return "".join(s)


def about():
    h = 196
    s = [panel_open(W, h)]
    s.append(
        f'<text x="48" y="46" font-family="{MONO}" font-size="13" letter-spacing="3" '
        f'fill="{ACCENT}">ABOUT</text>'
    )
    s.append(rotator(C["headlines"], 48, 84, 24, TEXT, weight="700", slot=3.6))
    lines = textwrap.wrap(C["about"], width=104)
    for i, line in enumerate(lines[:3]):
        s.append(
            f'<text x="48" y="{116 + i*22}" font-family="{FONT}" font-size="15" '
            f'fill="{MUTED}">{esc(line)}</text>'
        )
    s.append(
        f'<text x="48" y="{116 + len(lines[:3])*22 + 6}" font-family="{MONO}" '
        f'font-size="13" fill="{ACCENT}">{esc(C["now"])}</text>'
    )
    s.append("</svg>")
    return "".join(s)


def link_button(link):
    w, h = 140, 66
    s = [panel_open(w, h, radius=12)]
    s.append(
        f'<circle cx="20" cy="24" r="4" fill="{ACCENT}">'
        f'<animate attributeName="opacity" values="1;0.3;1" dur="2.6s" repeatCount="indefinite"/></circle>'
        f'<text x="32" y="29" font-family="{FONT}" font-size="{13.5 if len(link["label"]) > 9 else 15}" font-weight="700" '
        f'fill="{TEXT}">{esc(link["label"])}</text>'
        f'<text x="20" y="50" font-family="{MONO}" font-size="11.5" fill="{MUTED}">'
        f'{esc(link["handle"])}</text>'
        f'<text x="{w-24}" y="30" font-family="{FONT}" font-size="15" fill="{ACCENT}">&#8599;</text>'
    )
    s.append("</svg>")
    return "".join(s)


def project_card(p, idx):
    w, h = 432, 158
    s = [panel_open(w, h, radius=14), sweep(w, dur=f"{5 + idx}s")]
    s.append(
        f'<text x="26" y="44" font-family="{FONT}" font-size="22" font-weight="700" '
        f'fill="{TEXT}">{esc(p["title"])}</text>'
        f'<text x="{w-26}" y="44" text-anchor="end" font-family="{MONO}" font-size="12" '
        f'fill="{MUTED}">Henilll/{esc(p["repo"])}</text>'
    )
    for i, line in enumerate(textwrap.wrap(p["description"], width=56)[:3]):
        s.append(
            f'<text x="26" y="{72 + i*20}" font-family="{FONT}" font-size="14.5" '
            f'fill="{MUTED}">{esc(line)}</text>'
        )
    s.append(
        f'<circle cx="32" cy="{h-28}" r="6" fill="{p["language_color"]}"/>'
        f'<text x="46" y="{h-23}" font-family="{FONT}" font-size="13.5" fill="{TEXT}">'
        f'{esc(p["language"])}</text>'
    )
    cx = 150
    for tag in p["tags"]:
        tw = int(len(tag) * 7.6) + 20
        s.append(
            f'<rect x="{cx}" y="{h-42}" width="{tw}" height="26" rx="13" fill="none" stroke="{LINE}"/>'
            f'<text x="{cx + tw/2}" y="{h-24}" text-anchor="middle" font-family="{MONO}" '
            f'font-size="11.5" fill="{MUTED}">{esc(tag)}</text>'
        )
        cx += tw + 8
    s.append("</svg>")
    return "".join(s)


def tools():
    h = 148
    s = [panel_open(W, h)]
    s.append(
        f'<text x="48" y="44" font-family="{MONO}" font-size="13" letter-spacing="3" '
        f'fill="{ACCENT}">TOOLS I BUILD WITH</text>'
    )
    per_row = 6
    for i, tool in enumerate(C["tools"][:12]):
        col, row = i % per_row, i // per_row
        x = 48 + col * 132
        y = 62 + row * 40
        s.append(
            f'<rect x="{x}" y="{y}" width="120" height="32" rx="9" fill="#0a0e13" stroke="{LINE}"/>'
            f'<circle cx="{x+16}" cy="{y+16}" r="3.5" fill="{ACCENT}">'
            f'<animate attributeName="opacity" values="0.35;1;0.35" dur="3s" '
            f'begin="{i*0.25}s" repeatCount="indefinite"/></circle>'
            f'<text x="{x+28}" y="{y+21}" font-family="{FONT}" font-size="14" '
            f'fill="{TEXT}">{esc(tool)}</text>'
        )
    s.append("</svg>")
    return "".join(s)


def section_title(text):
    return (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{W}" height="44" '
        f'viewBox="0 0 {W} 44" role="img">'
        f'<text x="4" y="30" font-family="{MONO}" font-size="14" letter-spacing="3" '
        f'fill="{MUTED}">{esc(text)}</text>'
        f'<rect x="{30 + len(text)*11}" y="24" width="120" height="2" fill="{ACCENT}" opacity="0.7">'
        f'<animate attributeName="width" values="40;160;40" dur="4s" repeatCount="indefinite"/></rect>'
        f"</svg>"
    )


def write(path, content):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w") as f:
        f.write(content)
    print("wrote", os.path.relpath(path, OUT), len(content), "bytes")


def main():
    assets = os.path.join(OUT, "assets")
    write(os.path.join(assets, "hero.svg"), hero())
    write(os.path.join(assets, "about.svg"), about())
    write(os.path.join(assets, "tools.svg"), tools())
    write(os.path.join(assets, "title-work.svg"), section_title("FEATURED WORK"))
    write(os.path.join(assets, "title-city.svg"), section_title("CONTRIBUTION CITY - LAST 12 MONTHS"))
    write(os.path.join(assets, "title-fish.svg"), section_title("THE FISH EATS ONLY MY EMPTY DAYS"))
    for link in C["links"]:
        name = link["label"].lower().replace(" ", "-")
        write(os.path.join(assets, f"link-{name}.svg"), link_button(link))
    for i, p in enumerate(C["projects"]):
        write(os.path.join(assets, f"project-{p['repo'].lower()}.svg"), project_card(p, i))

    links_md = "\n".join(
        f'  <a href="{l["url"]}"><img src="assets/link-{l["label"].lower()}.svg" '
        f'alt="{esc(l["label"])}" width="140"/></a>'
        for l in C["links"]
    )
    cards = C["projects"]
    rows = []
    for i in range(0, len(cards), 2):
        cells = "".join(
            f'<td><a href="{p["url"]}"><img src="assets/project-{p["repo"].lower()}.svg" '
            f'alt="{esc(p["title"])}" width="432"/></a></td>'
            for p in cards[i:i+2]
        )
        rows.append(f"<tr>{cells}</tr>")
    readme = f"""<p align="center">
  <img src="assets/hero.svg" alt="{esc(C['name'])} - AI Engineer" width="880"/>
</p>

<p align="center">
{links_md}
</p>

<p align="center">
  <img src="assets/about.svg" alt="About {esc(C['name'])}" width="880"/>
</p>

<p align="center">
  <img src="assets/title-work.svg" alt="Featured work" width="880"/>
</p>

<table align="center">
{chr(10).join(rows)}
</table>

<p align="center">
  <img src="assets/tools.svg" alt="Tools" width="880"/>
</p>

<p align="center">
  <img src="assets/title-city.svg" alt="Contribution city" width="880"/>
  <img src="profile/city-3d.svg" alt="3D city of my contributions" width="880"/>
</p>

<p align="center">
  <img src="assets/title-fish.svg" alt="Fish tank" width="880"/>
  <img src="profile/fish.svg" alt="A fish eating my empty days" width="880"/>
</p>

<p align="center">
  <sub>Panels, city and fish are animated SVGs generated from real GitHub data. A GitHub Action redraws the city and fish every morning.</sub>
</p>
"""
    write(os.path.join(OUT, "README.md"), readme)

    preview = f"""<!DOCTYPE html>
<html lang="en"><head><meta charset="utf-8"/>
<meta name="viewport" content="width=device-width, initial-scale=1"/>
<title>{esc(C['name'])} - GitHub profile preview</title>
<style>
  body {{ margin:0; background:#0d1117; color:#e6edf3;
         font-family:'Segoe UI',Helvetica,Arial,sans-serif; }}
  .bar {{ border-bottom:1px solid #21262d; padding:14px 24px; font-weight:700; }}
  .bar span {{ color:#9aa4b2; font-weight:400; }}
  .wrap {{ max-width:920px; margin:0 auto; padding:28px 16px 60px; }}
  .head {{ display:flex; gap:24px; align-items:center; margin-bottom:24px; }}
  .avatar {{ width:96px; height:96px; border-radius:50%;
             background:linear-gradient(135deg,#151a21,#0d1117);
             border:2px solid {ACCENT}; display:flex; align-items:center;
             justify-content:center; font-size:34px; font-weight:700; color:{ACCENT}; }}
  .head h1 {{ margin:0; font-size:28px; }} .head p {{ margin:6px 0 0; color:#9aa4b2; }}
  img {{ max-width:100%; height:auto; display:block; margin:0 auto; }}
  .links {{ display:flex; flex-wrap:wrap; gap:8px; justify-content:center; margin:14px 0; }}
  .links img {{ width:140px; }}
  .cards {{ display:grid; grid-template-columns:1fr 1fr; gap:10px; margin:10px 0; }}
  @media (max-width:640px) {{ .cards {{ grid-template-columns:1fr; }} }}
  .note {{ color:#9aa4b2; text-align:center; font-size:13px; margin-top:22px; }}
</style></head><body>
<div class="bar">GitHub <span>/ {esc(C['username'])} - local preview, nothing pushed yet</span></div>
<div class="wrap">
  <div class="head"><div class="avatar">H</div>
    <div><h1>{esc(C['name'])}</h1>
    <p>{esc(C['username'])} - Ahmedabad, India</p>
    <p>AI/ML Engineer | Founder, Ragora AI - 250+ users | RAG, LangGraph, MCP, FastAPI</p></div>
  </div>
  <img src="../assets/hero.svg" alt="hero"/>
  <div class="links">
    {''.join(f'<a href="{l["url"]}"><img src="../assets/link-{l["label"].lower()}.svg" alt="{esc(l["label"])}"/></a>' for l in C['links'])}
  </div>
  <img src="../assets/about.svg" alt="about"/>
  <img src="../assets/title-work.svg" alt="Featured work"/>
  <div class="cards">
    {''.join(f'<a href="{p["url"]}"><img src="../assets/project-{p["repo"].lower()}.svg" alt="{esc(p["title"])}"/></a>' for p in C['projects'])}
  </div>
  <img src="../assets/tools.svg" alt="tools"/>
  <img src="../assets/title-city.svg" alt="Contribution city"/>
  <img src="../profile/city-3d.svg" alt="3D contribution city"/>
  <img src="../assets/title-fish.svg" alt="Fish tank"/>
  <img src="../profile/fish.svg" alt="Fish eating empty days"/>
  <p class="note">Preview only. The city and fish use real contribution data and redraw daily after push.</p>
</div></body></html>
"""
    write(os.path.join(OUT, "preview", "index.html"), preview)


if __name__ == "__main__":
    main()
