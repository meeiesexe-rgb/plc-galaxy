#!/usr/bin/env python3
"""
PLC-Galaxy Report Generator
============================
Generates a professional self-contained HTML report from galaxy_map.json.
No external dependencies — uses only stdlib.
The HTML is @media print optimised; browser "Print → Save as PDF" = clean PDF.

Usage:
    python report_generator.py galaxy_map.json
    python report_generator.py galaxy_map.json -o report.html --open
"""

import json, os, sys, argparse, datetime
from collections import defaultdict

C = {
    "bg":"#000d1a","panel":"#0a1628","border":"#1e3a5f",
    "accent":"#3b82f6","sun":"#f59e0b","routine":"#22d3ee",
    "bool":"#818cf8","real":"#4ade80","int":"#f87171",
    "timer":"#38bdf8","aoi":"#a78bfa","text":"#dde8ff",
    "t2":"#7899cc","t3":"#3a5580",
    "ga":"#22c55e","gb":"#86efac","gc":"#fbbf24","gd":"#f97316","gf":"#ef4444",
    "added":"#22c55e","removed":"#ef4444","unchanged":"#64748b",
    "warn":"#f59e0b","info":"#60a5fa","err":"#ef4444",
}

def ncolor(n):
    if n.get("diffStatus")=="added":   return C["added"]
    if n.get("diffStatus")=="removed": return C["removed"]
    if n.get("type")=="AOI":     return C["aoi"]
    if n.get("isCritical"):      return C["sun"]
    if n.get("type")=="Routine": return C["routine"]
    dt = (n.get("dataType") or "").upper()
    if dt in ("REAL","LREAL"):   return C["real"]
    if dt in ("DINT","INT","SINT","LINT"): return C["int"]
    if dt in ("TIMER","COUNTER"): return C["timer"]
    return C["bool"]

def gcolor(g): return {"A":C["ga"],"B":C["gb"],"C":C["gc"],"D":C["gd"]}.get(g,C["gf"])
def scolor(s): return {"warning":C["warn"],"info":C["info"],"error":C["err"]}.get(s,C["t2"])

def badge(txt,col): return f'<span style="background:{col}22;color:{col};border:1px solid {col}44;padding:1px 7px;border-radius:3px;font-size:9.5px;font-family:IBM Plex Mono,monospace">{txt}</span>'
def dot(col,sz=9): return f'<span style="display:inline-block;width:{sz}px;height:{sz}px;border-radius:50%;background:{col};box-shadow:0 0 5px {col}88;flex-shrink:0;vertical-align:middle"></span>'
def bar(v,mx,col,h=8):
    pct=min(100,int(v/max(mx,1)*100))
    return f'<div style="background:#0a1628;border-radius:3px;height:{h}px;overflow:hidden"><div style="width:{pct}%;height:100%;background:{col};border-radius:3px"></div></div>'
def kpi(v,lbl,col):
    return f'<div style="background:rgba(10,22,50,.6);border:1px solid {C["border"]};border-radius:7px;padding:10px 12px"><div style="font-family:Orbitron,monospace;font-size:22px;font-weight:700;color:{col};line-height:1;margin-bottom:3px">{v}</div><div style="font-size:8px;color:{C["t3"]};text-transform:uppercase;letter-spacing:.1em">{lbl}</div></div>'


def generate_report(data: dict, output_path: str):
    meta     = data.get("meta",{})
    nodes    = data.get("nodes",[])
    links    = data.get("links",[])
    health   = meta.get("health",{})
    aoi_cat  = data.get("aoi_catalog",[])
    is_diff  = meta.get("mode")=="diff"
    now      = datetime.datetime.now().strftime("%Y-%m-%d  %H:%M")

    tags_s    = sorted([n for n in nodes if n["type"]=="Tag"],     key=lambda n:-n["impactScore"])
    routs_s   = sorted([n for n in nodes if n["type"]=="Routine"], key=lambda n:-n["impactScore"])
    aois_s    = sorted([n for n in nodes if n["type"]=="AOI"],     key=lambda n:-n.get("impactScore",0))
    crits     = [n for n in nodes if n.get("isCritical")]
    issues    = health.get("issues",[])
    grade     = health.get("grade","?")
    score     = health.get("score",0)
    gc        = gcolor(grade)

    # Write/read counts per tag
    wcnt = defaultdict(int); rcnt = defaultdict(int)
    for l in links:
        tgt = l["target"] if isinstance(l["target"],str) else l["target"].get("id","")
        if l.get("edgeType")=="write": wcnt[tgt]+=1
        else: rcnt[tgt]+=1

    # Data type distribution
    dtypes = defaultdict(int)
    for n in tags_s: dtypes[(n.get("dataType") or "BOOL").upper()]+=1

    # ── Sections ──────────────────────────────────────────────────────────────
    # Critical nodes table
    crit_rows = "".join(f"""<tr>
      <td>{dot(ncolor(n))} &nbsp;{n['label']}</td>
      <td style="color:{ncolor(n)}">{n['type']}</td>
      <td style="color:{C['t2']}">{n.get('dataType','') or n.get('program','')}</td>
      <td style="font-family:IBM Plex Mono,monospace;color:{C['sun']};font-weight:700">{n['impactScore']}</td>
      <td style="font-size:10px;color:{C['t3']}">R:{rcnt.get(n['id'],0)} W:{wcnt.get(n['id'],0)}</td>
    </tr>""" for n in sorted(crits, key=lambda x:-x["impactScore"]))

    # Tags table (top 60)
    mx = max((n["impactScore"] for n in tags_s),default=1)
    tag_rows = "".join(f"""<tr>
      <td>{dot(ncolor(n))} &nbsp;{n['label']}</td>
      <td style="color:{C['t2']}">{n.get('dataType','BOOL')}</td>
      <td style="color:{C['t3']};font-size:10px">{n.get('scope','')}</td>
      <td style="width:90px">{bar(n['impactScore'],mx,ncolor(n))}</td>
      <td style="font-family:IBM Plex Mono,monospace;color:{ncolor(n)}">{n['impactScore']}</td>
      <td style="color:{C['t3']};font-size:10px">{(n.get('description') or '')[:55]}</td>
    </tr>""" for n in tags_s[:60])

    # Routines table
    rout_rows = "".join(f"""<tr>
      <td>{dot(ncolor(n))} &nbsp;{n['label']}</td>
      <td style="color:{C['t2']}">{n.get('program','')}</td>
      <td style="font-family:IBM Plex Mono,monospace;color:{ncolor(n)}">{n['impactScore']}</td>
      <td style="font-size:10px;color:{C['t3']}">{', '.join(n.get('aoiCalls',[]))[:40] or '—'}</td>
      <td>{'<span style="color:' + C['sun'] + '">☀</span>' if n.get('isCritical') else ''}</td>
    </tr>""" for n in routs_s)

    # AOI catalog table
    aoi_rows = ""
    for a in aoi_cat:
        sf  = badge("SAFETY",C["err"]) if a.get("isSafety") else ""
        ins = ", ".join(p["name"] for p in a["params"] if p["usage"] in ("Input","InOut"))[:45]
        outs= ", ".join(p["name"] for p in a["params"] if p["usage"] in ("Output","InOut"))[:45]
        callers = ", ".join(a.get("calledBy",[]))[:50] or "—"
        aoi_rows += f"""<tr>
          <td>{dot(C['aoi'])} &nbsp;{a['name']} {sf}</td>
          <td style="color:{C['t2']}">{a.get('revision','1.0')}</td>
          <td style="font-family:IBM Plex Mono,monospace;color:{C['aoi']};font-weight:700">{a.get('usageCount',0)}</td>
          <td style="font-size:10px;color:{C['t2']}">{ins or '—'}</td>
          <td style="font-size:10px;color:{C['t2']}">{outs or '—'}</td>
          <td style="font-size:10px;color:{C['t3']}">{callers}</td>
        </tr>"""

    # Issues list
    issue_rows = "".join(f"""<tr>
      <td>{badge(i['severity'].upper(), scolor(i['severity']))}</td>
      <td style="font-family:IBM Plex Mono,monospace;font-size:10px;color:{C['t2']}">{i['code']}</td>
      <td style="color:{C['text']}">{i['message']}</td>
    </tr>""" for i in issues)

    # Data type chart
    dtype_html = "".join(f"""<div style="display:flex;align-items:center;gap:10px;margin:5px 0">
      <div style="width:56px;font-size:10px;color:{C['t2']};text-align:right">{dt}</div>
      <div style="flex:1">{bar(cnt,max(dtypes.values(),default=1),ncolor({'type':'Tag','dataType':dt}),12)}</div>
      <div style="width:28px;font-family:IBM Plex Mono,monospace;font-size:11px;color:{ncolor({'type':'Tag','dataType':dt})}">{cnt}</div>
    </div>""" for dt,cnt in sorted(dtypes.items(),key=lambda x:-x[1]))

    # Cross-reference section
    xref_data = meta.get("cross_reference",{})
    xref_tags = xref_data.get("cross_program_tags",[])
    xref_sec  = ""
    if xref_tags:
        chips = "".join(f'<span style="display:inline-block;padding:2px 8px;margin:2px;border-radius:4px;border:1px solid {C["accent"]}44;font-size:10px;color:{C["accent"]}">{t}</span>' for t in xref_tags[:40])
        xref_sec = f"""<div class="sec">
          <div class="sec-t">🔗 Cross-Program Tags ({len(xref_tags)})</div>
          <p style="color:{C['t2']};font-size:11px;margin-bottom:10px">Tags referenced across multiple programs — key inter-program communication points.</p>
          {chips}
        </div>"""

    # Diff section
    diff_sec = ""
    if is_diff:
        added_n   = [n for n in nodes if n.get("diffStatus")=="added"]
        removed_n = [n for n in nodes if n.get("diffStatus")=="removed"]
        def diff_chips(nlist, col):
            c = "".join(f'<span style="display:inline-block;padding:2px 8px;margin:2px;border-radius:4px;border:1px solid {col}44;font-size:10px;color:{col}">{n["label"]} <small style="color:{C["t3"]}">{n["type"]}</small></span>' for n in nlist[:30])
            more = f'<span style="font-size:10px;color:{C["t3"]}">+{len(nlist)-30} more…</span>' if len(nlist)>30 else ""
            return c+more
        aoi_diff = meta.get("aoi_diff",{})
        aoi_chg  = "".join(f'<div>{badge("+",C["added"])} <span style="color:{C["added"]}">{a}</span></div>' for a in aoi_diff.get("added",[]))
        aoi_chg += "".join(f'<div>{badge("-",C["removed"])} <span style="color:{C["removed"]}">{a}</span></div>' for a in aoi_diff.get("removed",[]))
        aoi_chg += "".join(f'<div>{badge("~",C["warn"])} {a["name"]} v{a["from"]}→v{a["to"]}</div>' for a in aoi_diff.get("changed",[]))
        diff_sec = f"""<div class="sec pg">
          <div class="sec-t">🔀 Version Diff  <small style="color:{C['t3']};font-size:10px">{meta.get('file_v1','')} ⟷ {meta.get('file_v2','')}</small></div>
          <div style="display:grid;grid-template-columns:repeat(3,1fr);gap:10px;margin-bottom:16px">
            {kpi(meta.get('added',0),'Added',C['added'])}
            {kpi(meta.get('removed',0),'Removed',C['removed'])}
            {kpi(meta.get('unchanged',0),'Unchanged',C['unchanged'])}
          </div>
          <div style="display:grid;grid-template-columns:1fr 1fr;gap:20px">
            <div><div style="font-size:9px;letter-spacing:.15em;color:{C['added']};margin-bottom:6px">+ ADDED</div>{diff_chips(added_n,C['added'])}</div>
            <div><div style="font-size:9px;letter-spacing:.15em;color:{C['removed']};margin-bottom:6px">− REMOVED</div>{diff_chips(removed_n,C['removed'])}</div>
          </div>
          {('<div style="margin-top:14px;padding:10px;background:#0a1628;border-radius:6px;border:1px solid ' + C['border'] + '"><div style="font-size:9px;letter-spacing:.15em;color:' + C['t3'] + ';margin-bottom:6px">AOI CHANGES</div>' + (aoi_chg or '<span style="font-size:10px;color:' + C['t3'] + '">No AOI changes</span>') + '</div>') if aoi_diff else ''}
        </div>"""

    # KPI row
    kpis = "".join([
        kpi(meta.get('total_nodes','—'), 'Total Nodes', C['accent']),
        kpi(meta.get('total_links','—'), 'Total Links', C['t2']),
        kpi(meta.get('critical_nodes','—'), 'Critical ☀', C['sun']),
        kpi(meta.get('tag_count','—'), 'Tags', C['bool']),
        kpi(meta.get('routine_count','—'), 'Routines', C['routine']),
        kpi(meta.get('aoi_count',0), 'AOIs', C['aoi']),
    ])

    # ── Full HTML ──────────────────────────────────────────────────────────────
    html = f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="UTF-8">
<title>PLC-Galaxy Report — {meta.get('source_file','')}</title>
<style>
@import url('https://fonts.googleapis.com/css2?family=Orbitron:wght@600;700;900&family=IBM+Plex+Mono:wght@300;400;500&display=swap');
*{{box-sizing:border-box;margin:0;padding:0}}
body{{background:{C['bg']};color:{C['text']};font-family:'IBM Plex Mono',monospace;font-size:12px;line-height:1.5}}
@media print{{
  body{{background:#fff!important;color:#111!important}}
  .noprint{{display:none!important}}
  .pg{{page-break-before:always}}
  .sec{{border-color:#ddd!important;background:#fafafa!important}}
  th{{background:#f0f0f0!important;color:#333!important}}
  .cover{{background:linear-gradient(135deg,#0d2040,#1a3a6b)!important}}
}}
.wrap{{max-width:1080px;margin:0 auto;padding:24px 20px}}
.cover{{background:linear-gradient(135deg,#000d1a 0%,#0d2040 50%,#000d1a 100%);border-bottom:2px solid {C['accent']};padding:40px 32px;margin-bottom:20px}}
.cover-logo{{font-family:Orbitron,monospace;font-size:26px;font-weight:700;letter-spacing:.18em;background:linear-gradient(90deg,#93c5fd,#67e8f9,#a5b4fc);-webkit-background-clip:text;-webkit-text-fill-color:transparent;background-clip:text;margin-bottom:4px}}
.cover-sub{{font-size:10px;color:{C['t3']};letter-spacing:.12em;margin-bottom:20px}}
.cover-file{{font-size:20px;font-weight:500;color:{C['text']};margin-bottom:4px}}
.cover-meta{{font-size:12px;color:{C['t2']};margin-bottom:2px}}
.grade-badge{{display:inline-flex;align-items:center;gap:14px;background:{gc}18;border:1px solid {gc}44;border-radius:10px;padding:12px 20px;margin-top:16px}}
.grade-letter{{font-family:Orbitron,monospace;font-size:42px;font-weight:900;color:{gc};line-height:1}}
.sec{{background:{C['panel']};border:1px solid {C['border']};border-radius:10px;padding:18px 20px;margin-bottom:16px}}
.sec-t{{font-family:Orbitron,monospace;font-size:11px;font-weight:600;letter-spacing:.18em;color:{C['accent']};text-transform:uppercase;margin-bottom:14px;padding-bottom:8px;border-bottom:1px solid {C['border']}}}
.kpi-grid{{display:grid;grid-template-columns:repeat(auto-fit,minmax(110px,1fr));gap:10px}}
table{{width:100%;border-collapse:collapse;font-size:11px}}
th{{background:#0d1e3a;color:{C['t3']};font-family:Orbitron,monospace;font-size:8px;letter-spacing:.12em;text-transform:uppercase;padding:7px 10px;text-align:left;border-bottom:1px solid {C['border']}}}
td{{padding:6px 10px;border-bottom:1px solid rgba(30,58,95,.3);vertical-align:middle}}
tr:last-child td{{border-bottom:none}}
tr:hover td{{background:rgba(59,130,246,.04)}}
.hbar-bg{{background:#0a1628;border-radius:4px;height:10px;overflow:hidden;margin:8px 0}}
.hbar{{height:100%;border-radius:4px;background:{gc}}}
.print-btn{{position:fixed;bottom:20px;right:20px;z-index:100;background:linear-gradient(135deg,#2563eb,#1d4ed8);color:#fff;border:none;border-radius:8px;padding:10px 18px;font-family:'IBM Plex Mono',monospace;font-size:12px;cursor:pointer;box-shadow:0 0 20px #3b82f666}}
.footer{{text-align:center;padding:20px;font-size:9px;color:{C['t3']};border-top:1px solid {C['border']};margin-top:8px}}
</style>
</head>
<body>
<button class="print-btn noprint" onclick="window.print()">🖨 Save as PDF</button>
<div class="wrap">

  <div class="cover">
    <div class="cover-logo">🌌 PLC-GALAXY</div>
    <div class="cover-sub">ACTIONABLE INTELLIGENCE REPORT — v4</div>
    <div class="cover-file">{meta.get('source_file','Unknown')}</div>
    <div class="cover-meta">Controller: {meta.get('controller','Unknown')}</div>
    <div class="cover-meta">Generated: {now}</div>
    {('<div style="margin-top:8px">' + badge("DIFF MODE",C['aoi']) + f' {meta.get("file_v1","")} ⟷ {meta.get("file_v2","")}</div>') if is_diff else ''}
    <div class="grade-badge">
      <div class="grade-letter">{grade}</div>
      <div>
        <div style="font-family:Orbitron,monospace;font-size:15px;color:{gc}">{score}/100</div>
        <div style="font-size:11px;color:{C['t2']}">Health Score</div>
        <div style="font-size:11px;color:{C['t2']}">{health.get('total_issues',0)} issue(s) detected</div>
      </div>
    </div>
  </div>

  <div class="sec">
    <div class="sec-t">📊 Project Overview</div>
    <div class="kpi-grid">{kpis}</div>
    {('<div style="margin-top:10px;font-size:10px;color:' + C['t2'] + '"><b>Programs:</b> ' + ', '.join(meta.get('programs',[])) + '</div>') if meta.get('programs') else ''}
    {('<div style="margin-top:4px;font-size:10px;color:' + C['t3'] + '">' + str(meta.get('cross_reference',{}).get('cross_program_tag_count',0)) + ' cross-program tags detected</div>') if not is_diff else ''}
  </div>

  <div class="sec">
    <div class="sec-t">🩺 Code Health Report</div>
    <div style="display:grid;grid-template-columns:140px 1fr;gap:24px;align-items:start">
      <div style="text-align:center">
        <div style="font-family:Orbitron,monospace;font-size:52px;font-weight:900;color:{gc};line-height:1">{grade}</div>
        <div style="font-size:11px;color:{C['t2']};margin-top:4px">{score} / 100</div>
        <div class="hbar-bg"><div class="hbar" style="width:{score}%"></div></div>
      </div>
      <div>
        {'<div style="color:' + C['ga'] + ';font-size:11px;padding:8px 0">✅ No issues — code is clean!</div>' if not issues else ''}
        {''.join(f"""<div style="display:flex;align-items:flex-start;gap:8px;padding:5px 0;border-bottom:1px solid {C['border']}">
          {badge(i['severity'].upper(), scolor(i['severity']))}
          <div><div style="color:{C['text']}">{i['message']}</div><div style="font-size:9px;color:{C['t3']}">{i['code']}</div></div>
        </div>""" for i in issues)}
      </div>
    </div>
  </div>

  {('''<div class="sec">
    <div class="sec-t">☀ Critical Nodes (''' + str(len(crits)) + ''')</div>
    <p style="color:''' + C['t2'] + ''';font-size:11px;margin-bottom:12px">Impact score ≥ 5 — highest dependency, highest change risk.</p>
    <table><thead><tr><th>Name</th><th>Type</th><th>Data/Program</th><th>Impact</th><th>R/W</th></tr></thead>
    <tbody>''' + crit_rows + '''</tbody></table></div>''') if crits else ''}

  <div class="sec">
    <div class="sec-t">📋 Tag Type Distribution</div>
    <div style="max-width:380px">{dtype_html}</div>
  </div>

  <div class="sec pg">
    <div class="sec-t">🏷 Tag Reference — {('Top 60 of ' + str(len(tags_s))) if len(tags_s)>60 else str(len(tags_s)) + ' tags'}</div>
    <table><thead><tr><th>Tag Name</th><th>Type</th><th>Scope</th><th>Impact</th><th>#</th><th>Description</th></tr></thead>
    <tbody>{tag_rows}</tbody></table>
  </div>

  <div class="sec">
    <div class="sec-t">⚙ Routine Reference — {len(routs_s)} routines</div>
    <table><thead><tr><th>Routine</th><th>Program</th><th>Impact</th><th>AOI Calls</th><th></th></tr></thead>
    <tbody>{rout_rows}</tbody></table>
  </div>

  {('''<div class="sec pg">
    <div class="sec-t">🧩 AOI Catalog — ''' + str(len(aoi_cat)) + ''' AOIs</div>
    <table><thead><tr><th>AOI Name</th><th>Rev</th><th>Used</th><th>Inputs</th><th>Outputs</th><th>Called By</th></tr></thead>
    <tbody>''' + aoi_rows + '''</tbody></table></div>''') if aoi_cat else ''}

  {xref_sec}
  {diff_sec}

  <div class="footer">PLC-Galaxy Actionable Intelligence Report · {now} · {meta.get('source_file','')} · MIT License</div>
</div>
</body>
</html>"""

    with open(output_path,"w",encoding="utf-8") as f:
        f.write(html)
    print(f"[PLC-Galaxy] ✓ Report → {output_path}  ({len(html)//1024} KB)")


def main():
    ap = argparse.ArgumentParser(description='PLC-Galaxy: Generate HTML report from galaxy_map.json')
    ap.add_argument('input')
    ap.add_argument('-o','--output', default='plc_galaxy_report.html')
    ap.add_argument('--open', action='store_true')
    args = ap.parse_args()
    if not os.path.exists(args.input):
        print(f"[ERROR] Not found: {args.input}", file=sys.stderr); sys.exit(1)
    with open(args.input,encoding='utf-8') as f:
        data = json.load(f)
    generate_report(data, args.output)
    if args.open:
        import webbrowser
        webbrowser.open(f"file://{os.path.abspath(args.output)}")

if __name__ == '__main__':
    main()
