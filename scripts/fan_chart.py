"""Generate a standalone fan-chart HTML file for one person.

Usage: python scripts/fan_chart.py data/lovecky.json P0247 outputs/fan_P0247.html [--generations 6]
Same layout and colours as the "two-way-fan" view in the web app. Each label shows the name,
then "* birth date place" and "† death date place" lines.
"""
import argparse
import json
import re
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from app.genealogy_core import display_name  # noqa: E402


def clean(value):
    # Estimated dates carry their reasoning in brackets; keep the labels short.
    return re.sub(r"\s*\([^)]*\)", "", value or "").strip()


def life_lines(p):
    """One line per event: '* date place' and '† date place' (whatever is known)."""
    lines = []
    for mark, date_key, place_key in (("*", "birth_date", "birth_place"), ("†", "death_date", "death_place")):
        place = re.sub(r",?\s+no\.\s*\d+\w*$", "", clean(p.get(place_key)))  # house numbers stay in the data
        text = " ".join(x for x in (clean(p.get(date_key)), place) if x)
        if text:
            lines.append(f"{mark} {text}")
    return lines


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("data")
    ap.add_argument("person_id")
    ap.add_argument("out")
    ap.add_argument("--generations", type=int, default=6)
    a = ap.parse_args()

    data = json.loads(Path(a.data).read_text(encoding="utf-8"))
    by_id = {p["id"]: p for p in data["people"]}
    people = {}
    for p in data["people"]:
        people[p["id"]] = {
            "label": display_name(p, by_id), "life": life_lines(p), "confidence": p.get("confidence", ""),
            "father_id": p.get("father") or "", "mother_id": p.get("mother") or "",
        }
    if a.person_id not in people:
        raise SystemExit(f"{a.person_id} not found")
    root = people[a.person_id]
    html = TEMPLATE.replace("__DATA__", json.dumps(people, ensure_ascii=False)) \
        .replace("__ROOT__", a.person_id).replace("__GENS__", str(a.generations)) \
        .replace("__TITLE__", root["label"]) \
        .replace("__DATE__", __import__("datetime").date.today().strftime("%-d. %-m. %Y"))
    Path(a.out).write_text(html, encoding="utf-8")
    print(f"wrote {a.out}")


TEMPLATE = r"""<!doctype html>
<html lang="cs"><head><meta charset="utf-8">
<title>Vějíř předků – __TITLE__</title>
<style>
  /* A2 portrait sheet, 420 x 594 mm. White paper, so no bleed is needed. */
  @page{size:420mm 594mm;margin:0}
  html,body{margin:0;background:#fff;font-family:"Noto Serif",Georgia,serif;color:#2e2414;
    -webkit-print-color-adjust:exact;print-color-adjust:exact}
  .sheet{width:420mm;height:594mm;box-sizing:border-box;padding:28mm 10mm 22mm;
    display:flex;flex-direction:column;align-items:center;justify-content:space-between;overflow:hidden}
  header{text-align:center}
  h1{margin:0;font-size:30pt;font-weight:700;letter-spacing:.01em}
  header p{margin:4mm 0 0;color:#5b4a33;font-size:14pt}
  svg{width:400mm;height:400mm;display:block}
  footer{color:#8a7a62;font-size:10pt}
  .fan-slot path{stroke:#fff;stroke-width:1.5}
  .fan-slot.fan-empty path{stroke:#d9c9ad;stroke-dasharray:4 3;stroke-width:1}
  .fan-slot text{fill:#2e2414} .fan-name{font-weight:700} .fan-dates{font-weight:400;fill:#5b4a33}
  @media screen{body{background:#e9e6e0;padding:10mm 0} .sheet{margin:0 auto;background:#fff;box-shadow:0 2px 12px rgba(0,0,0,.15)}}
</style></head><body>
<div class="sheet">
<header><h1>Vějíř předků</h1><p>__TITLE__ · __GENS__ generací</p></header>
<svg id="fan"></svg>
<footer>Rodokmen sestaven __DATE__</footer>
</div>
<script>
const PEOPLE = __DATA__, ROOT = "__ROOT__", GENS = __GENS__;
const cfg = { sweep: 360, ringWidth: 95, showEmpty: true };
const COLORS = ["#d9a25b", "#c97b6a", "#5f9c95", "#6f8fb8"];
const NS = "http://www.w3.org/2000/svg", svg = document.getElementById("fan");
const el = (n, at = {}, p = null) => { const e = document.createElementNS(NS, n); for (const k in at) e.setAttribute(k, at[k]); if (p) p.appendChild(e); return e; };
const polar = (r, d) => { const a = d * Math.PI / 180; return { x: r * Math.cos(a), y: r * Math.sin(a) }; };
const lineSpan = (g, lg) => g < lg ? 2 ** (lg - g) : 1;
function tint(hex, t) { const v = parseInt(hex.slice(1), 16), m = c => Math.round(c + (255 - c) * t); return `rgb(${m(v >> 16)},${m((v >> 8) & 255)},${m(v & 255)})`; }
function lineColor(s) {
  const cs = Array.from({ length: s.span }, (_, k) => COLORS[(s.line * s.span + k) % 4]);
  if (cs.length === 1) return cs[0];
  const ch = sh => Math.round(cs.reduce((a, h) => a + ((parseInt(h.slice(1), 16) >> sh) & 255), 0) / cs.length);
  return "#" + [16, 8, 0].map(sh => ch(sh).toString(16).padStart(2, "0")).join("");
}
function fill(s) { if (!s.known) return "#faf6ee"; if (s.gen === 0) return "#fff2cc"; return tint(lineColor(s), Math.min(0.12 * (s.gen - 1), 0.66)); }
function wedge(i, o, a, b) {
  const lo = Math.min(a, b), hi = Math.max(a, b);
  if (hi - lo >= 359.999 && i <= 0) return `M${o} 0 A${o} ${o} 0 1 1 ${-o} 0 A${o} ${o} 0 1 1 ${o} 0 Z`;
  const L = hi - lo > 180 ? 1 : 0, p1 = polar(o, lo), p2 = polar(o, hi), p3 = polar(i, hi), p4 = polar(i, lo);
  return `M${p1.x} ${p1.y} A${o} ${o} 0 ${L} 1 ${p2.x} ${p2.y} L${p3.x} ${p3.y} A${i} ${i} 0 ${L} 0 ${p4.x} ${p4.y} Z`;
}
function readable(d) { let r = ((d % 360) + 540) % 360 - 180; if (r > 90) r -= 180; if (r < -90) r += 180; return r; }
const ctx = document.createElement("canvas").getContext("2d");
function fitLabel(groups, length, thick, maxF, minF = 5) {
  const lh = 1.12, w = (t, s, b) => { ctx.font = `${b ? 700 : 400} ${s}px "Noto Serif"`; return ctx.measureText(t).width; };
  const wrap = s => { const out = []; for (const g of groups) { let cur = ""; for (const wd of g.words) { const c = cur ? cur + " " + wd : wd; if (cur && w(c, s, g.bold) > length) { out.push({ text: cur, ...g }); cur = wd; } else cur = c; } if (cur) out.push({ text: cur, ...g }); } return out; };
  for (let s = maxF; s >= minF; s -= 0.25) { const ls = wrap(s); if (ls.length * s * lh <= thick && ls.every(l => w(l.text, s, l.bold) <= length)) return { size: s, lines: ls, lh }; }
  const cap = Math.max(1, Math.floor(thick / (minF * lh)));
  return { size: minF, lines: wrap(minF).slice(0, cap).map(l => { let t = l.text; while (t.length > 1 && w(t, minF, l.bold) > length) t = t.slice(0, -2) + "…"; return { ...l, text: t }; }), lh };
}
// slots
const slots = [], lineGen = 2;
(function walk(pid, gen, a, b, line) {
  const p = PEOPLE[pid];
  slots.push({ p, gen, a, b, line, span: lineSpan(gen, lineGen), known: true });
  if (gen >= GENS) return;
  const mid = (a + b) / 2;
  [[p.father_id, a, mid, 0], [p.mother_id, mid, b, 1]].forEach(([id, s, e, side]) => {
    const nl = gen < lineGen ? line * 2 + side : line;
    if (id && PEOPLE[id]) walk(id, gen + 1, s, e, nl);
    else if (cfg.showEmpty) slots.push({ gen: gen + 1, a: s, b: e, line: nl, span: lineSpan(gen + 1, lineGen), known: false });
  });
})(ROOT, 0, 270 - cfg.sweep / 2, 270 + cfg.sweep / 2, 0);
// render
const centre = 112, rootG = el("g", {}, svg);
for (const s of slots) {
  const inner = s.gen === 0 ? 0 : centre + (s.gen - 1) * cfg.ringWidth, outer = s.gen === 0 ? centre : inner + cfg.ringWidth;
  const g = el("g", { class: "fan-slot" + (s.known ? "" : " fan-empty") }, rootG);
  el("path", { d: wedge(inner, outer, s.a, s.b), fill: fill(s) }, g);
  if (!s.known) continue;
  el("title", {}, g).textContent = [s.p.label, ...s.p.life, s.p.confidence].filter(Boolean).join(" · ");
  const mid = (s.a + s.b) / 2, span = Math.abs(s.b - s.a) * Math.PI / 180;
  let anchor, rot, length, thick;
  if (s.gen === 0) { anchor = { x: 0, y: 0 }; rot = 0; length = centre * 1.55; thick = centre * 1.3; }
  else {
    const r = (inner + outer) / 2, arc = r * span, tan = s.gen <= 2 && arc > cfg.ringWidth;
    anchor = polar(r, mid); rot = tan ? readable(mid + 90) : readable(mid);
    length = tan ? arc * 0.88 : cfg.ringWidth - 12;
    thick = tan ? cfg.ringWidth - 12 : (inner + cfg.ringWidth * 0.2) * span * 0.88;
  }
  if (length < 14 || thick < 5) continue;
  const groups = [{ words: s.p.label.split(/\s+/), cls: "fan-name", bold: true }];
  for (const line of s.p.life) groups.push({ words: line.split(/\s+/), cls: "fan-dates", bold: false });
  const lb = fitLabel(groups, length, thick, s.gen === 0 ? 16 : 14);
  const t = el("text", { transform: `translate(${anchor.x} ${anchor.y}) rotate(${rot})`, "font-size": lb.size.toFixed(2), "text-anchor": "middle" }, g);
  const first = -(lb.lines.length - 1) * lb.lh / 2 + 0.35;
  lb.lines.forEach((l, i) => { const ts = el("tspan", { x: 0, dy: (i ? lb.lh : first).toFixed(2) + "em", class: l.cls }, t); ts.textContent = l.text; });
}
const deepest = Math.max(1, ...slots.map(s => s.gen)), R = centre + deepest * cfg.ringWidth + 40;
svg.setAttribute("viewBox", `${-R} ${-R} ${2 * R} ${2 * R}`);
</script></body></html>
"""

if __name__ == "__main__":
    main()
