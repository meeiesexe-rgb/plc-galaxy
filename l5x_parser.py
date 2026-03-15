#!/usr/bin/env python3
"""
PLC-Galaxy L5X Parser v4
========================
Phases:
  1. Controller + program tags
  2. AOI definitions (params, local tags, logic)
  3. Routines + typed edges (read/write/call)
  4. Cross-program reference map
  5. Impact scores + critical flags
  6. Linter → health report
  7. Emit galaxy_map.json
"""

import xml.etree.ElementTree as ET
import json, re, sys, os, argparse
from collections import defaultdict

TAG_NAME_RE  = re.compile(r'\b([A-Za-z_][A-Za-z0-9_.]*)\b')
JSR_RE       = re.compile(r'\bJSR\s*\(\s*([A-Za-z_][A-Za-z0-9_]*)', re.IGNORECASE)
INSTR_ARG_RE = re.compile(r'\b([A-Z][A-Z0-9_]*)\s*\(([^)]*)\)', re.IGNORECASE)

WRITE_INSTRS = {
    "OTE","OTL","OTU",
    "MOV","MOVE","COP","CPS","FLL","CLR",
    "ADD","SUB","MUL","DIV","MOD","NEG","ABS","SQR","SQRT","LOG","LN","DEG","RAD",
    "AND","OR","XOR","NOT","SCL","SCP","FAL",
    "GSV","SSV","TON","TOF","RTO","CTU","CTD","CTUD","RES",
}
READ_INSTRS = {"XIC","XIO","ONS","OSR","OSF","EQU","NEQ","LES","LEQ","GRT","GEQ","LIM","MEQ"}
KW = WRITE_INSTRS | READ_INSTRS | {
    "JSR","RET","SBR","JMP","LBL","MSG","PID","PIDE","BSL","BSR","BTD",
    "FSC","FBC","DDT","DTR","SQI","SQO","SQL",
    "BOOL","SINT","INT","DINT","LINT","USINT","UINT","UDINT","ULINT",
    "REAL","LREAL","STRING","TIMER","COUNTER","CONTROL",
    "DN","EN","TT","CU","CD","OV","UN","ACC","PRE","POS","true","false","TRUE","FALSE",
}

CRITICAL_THRESHOLD = 5
FAT_RUNG_THRESHOLD = 10


# ─────────────────────────────────────────────────────────────────────────────
def parse_l5x(filepath: str) -> dict:
    tree = ET.parse(filepath)
    root = tree.getroot()

    tags     = {}
    routines = {}
    aoi_defs = {}
    programs = []

    ctrl     = root.find('.//Controller')
    ctrl_name = ctrl.get('Name', 'Unknown') if ctrl is not None else 'Unknown'

    # ── 1. Tags ───────────────────────────────────────────────────────────────
    if ctrl is not None:
        for t in ctrl.findall('Tags/Tag'):
            _reg_tag(t, tags, 'Controller')

    for prog in root.findall('.//Program'):
        pname = prog.get('Name', 'UnknownProgram')
        programs.append(pname)
        for t in prog.findall('Tags/Tag'):
            _reg_tag(t, tags, pname)
        for rout in prog.findall('Routines/Routine'):
            rname = rout.get('Name', 'UnknownRoutine')
            rungs = [tx.text.strip()
                     for rung in rout.findall('.//Rung')
                     for tx in [rung.find('Text')]
                     if tx is not None and tx.text]
            rkey = f"{pname}.{rname}"
            routines[rkey] = {"id": rkey, "shortName": rname, "program": pname,
                               "type": "Routine", "group": 2, "rungTexts": rungs}

    # ── 2. AOI definitions ────────────────────────────────────────────────────
    for aoi in root.findall('.//AddOnInstructionDefinition'):
        aname = aoi.get('Name', 'UnknownAOI')
        params = [{"name": p.get('Name'), "dataType": p.get('DataType','BOOL'),
                   "usage": p.get('Usage','Input'), "required": p.get('Required','true') == 'true'}
                  for p in aoi.findall('Parameters/Parameter')]
        local_tags = [{"name": lt.get('Name'), "dataType": lt.get('DataType','BOOL')}
                      for lt in aoi.findall('LocalTags/LocalTag')]
        aoi_rungs = [tx.text.strip()
                     for rung in aoi.findall('.//Rung')
                     for tx in [rung.find('Text')]
                     if tx is not None and tx.text]
        desc_el = aoi.find('Description')
        aoi_defs[aname] = {
            "id": f"AOI.{aname}", "label": aname, "type": "AOI", "group": 3,
            "revision":    aoi.get('Revision','1.0'),
            "isSafety":    aoi.get('Safety','false').lower() == 'true',
            "description": desc_el.text.strip() if desc_el is not None and desc_el.text else '',
            "params":      params,
            "localTags":   local_tags,
            "rungTexts":   aoi_rungs,
            "calledBy":    [],
            "inputParams": [p["name"] for p in params if p["usage"] in ("Input","InOut")],
            "outputParams":[p["name"] for p in params if p["usage"] in ("Output","InOut")],
        }

    # ── 3. Edges ──────────────────────────────────────────────────────────────
    all_tags  = set(tags.keys())
    aoi_names = set(aoi_defs.keys())
    aoi_upper = {n.upper(): n for n in aoi_names}  # uppercase → original case lookup
    edge_map  = defaultdict(int)   # (src, tgt, etype) → count
    jsr_called = set()
    aoi_calls  = defaultdict(list) # rkey → [aoi_name, ...]

    for rkey, rdata in routines.items():
        for rung in rdata["rungTexts"]:
            # JSR
            for m in JSR_RE.finditer(rung):
                cn = m.group(1)
                for ck, cd in routines.items():
                    if cd["shortName"] == cn:
                        jsr_called.add(ck)
            # AOI calls + regular instructions
            for m in INSTR_ARG_RE.finditer(rung):
                instr = m.group(1).upper()
                args  = [a.strip() for a in m.group(2).split(',')]
                if instr in aoi_upper:
                    instr = aoi_upper[instr]  # restore original case for dict lookup
                if instr in aoi_names:
                    aoi_defs[instr]["calledBy"].append(rkey)
                    aoi_calls[rkey].append(instr)
                    edge_map[(rkey, f"AOI.{instr}", "call")] += 1
                    for i, arg in enumerate(args):
                        base = arg.split('.')[0]
                        if base in all_tags and i < len(aoi_defs[instr]["params"]):
                            usage = aoi_defs[instr]["params"][i]["usage"]
                            etype = "write" if usage in ("Output","InOut") else "read"
                            edge_map[(rkey, base, etype)] += 1
                elif instr.upper() in (KW - READ_INSTRS - WRITE_INSTRS):
                    continue
                elif instr.upper() in WRITE_INSTRS:
                    for i, arg in enumerate(args):
                        base = arg.split('.')[0]
                        if base in all_tags:
                            edge_map[(rkey, base, "write" if i == 0 else "read")] += 1
                elif instr.upper() in READ_INSTRS:
                    for arg in args:
                        base = arg.split('.')[0]
                        if base in all_tags:
                            edge_map[(rkey, base, "read")] += 1
                else:
                    for arg in args:
                        base = arg.split('.')[0]
                        if base in all_tags:
                            edge_map[(rkey, base, "read")] += 1

    # Bare tag refs not inside parens
    for rkey, rdata in routines.items():
        for rung in rdata["rungTexts"]:
            paren_pos = {m.start() for m in INSTR_ARG_RE.finditer(rung)}
            for m in TAG_NAME_RE.finditer(rung):
                base = m.group(1).split('.')[0]
                if base in all_tags and base not in KW:
                    if not any(abs(m.start() - p) < 40 for p in paren_pos):
                        edge_map[(rkey, base, "read")] += 1

    edges = [{"source": s, "target": t, "value": c, "edgeType": et}
             for (s, t, et), c in edge_map.items()]

    # ── 4. Cross-program reference ────────────────────────────────────────────
    rout_prog = {rk: rd["program"] for rk, rd in routines.items()}
    tag_progs = defaultdict(set)
    for edge in edges:
        prog = rout_prog.get(edge["source"])
        if prog and edge["target"] in tags:
            tag_progs[edge["target"]].add(prog)
    xref_tags = {t: sorted(ps) for t, ps in tag_progs.items() if len(ps) > 1}
    tag_progs_list = {t: sorted(ps) for t, ps in tag_progs.items()}

    # ── 5. Impact scores ──────────────────────────────────────────────────────
    link_count = defaultdict(int)
    for e in edges:
        link_count[e["source"]] += 1
        link_count[e["target"]] += 1

    nodes = []
    for tname, tdata in tags.items():
        cnt = link_count[tname]
        nodes.append({
            "id": tname, "label": tname, "type": "Tag", "group": 1,
            "dataType":    tdata["dataType"],
            "description": tdata["description"],
            "scope":       tdata["scope"],
            "linkCount":   cnt, "impactScore": cnt,
            "isCritical":  cnt >= CRITICAL_THRESHOLD,
            "xrefPrograms": tag_progs_list.get(tname, []),
        })

    for rkey, rdata in routines.items():
        cnt = link_count[rkey]
        nodes.append({
            "id": rkey, "label": rdata["shortName"], "type": "Routine", "group": 2,
            "program":    rdata["program"],
            "linkCount":  cnt, "impactScore": cnt,
            "isCritical": cnt >= CRITICAL_THRESHOLD,
            "aoiCalls":   list(set(aoi_calls.get(rkey, []))),
        })

    for aname, adata in aoi_defs.items():
        cnt       = link_count[f"AOI.{aname}"]
        call_cnt  = len(set(adata["calledBy"]))
        score     = cnt + call_cnt
        nodes.append({
            "id":           f"AOI.{aname}",
            "label":        aname,
            "type":         "AOI",
            "group":        3,
            "revision":     adata["revision"],
            "isSafety":     adata["isSafety"],
            "description":  adata["description"],
            "paramCount":   len(adata["params"]),
            "inputParams":  adata["inputParams"],
            "outputParams": adata["outputParams"],
            "calledBy":     list(set(adata["calledBy"])),
            "calledByCount":call_cnt,
            "linkCount":    cnt, "impactScore": score,
            "isCritical":   score >= CRITICAL_THRESHOLD,
        })

    # ── 6. Linter ─────────────────────────────────────────────────────────────
    health = _lint(tags, routines, aoi_defs, nodes, edges, jsr_called)

    crit = [n for n in nodes if n["isCritical"]]
    return {
        "meta": {
            "source_file":    os.path.basename(filepath),
            "controller":     ctrl_name,
            "total_nodes":    len(nodes),
            "total_links":    len(edges),
            "critical_nodes": len(crit),
            "tag_count":      len(tags),
            "routine_count":  len(routines),
            "aoi_count":      len(aoi_defs),
            "program_count":  len(programs),
            "programs":       programs,
            "health":         health,
            "cross_reference": {
                "cross_program_tag_count": len(xref_tags),
                "cross_program_tags":      list(xref_tags.keys())[:20],
            },
        },
        "nodes":       nodes,
        "links":       edges,
        "aoi_catalog": [
            {"name": n, "revision": d["revision"], "isSafety": d["isSafety"],
             "description": d["description"], "paramCount": len(d["params"]),
             "params": d["params"], "calledBy": list(set(d["calledBy"])),
             "usageCount": len(set(d["calledBy"]))}
            for n, d in aoi_defs.items()
        ],
    }


# ─────────────────────────────────────────────────────────────────────────────
def _lint(tags, routines, aoi_defs, nodes, edges, jsr_called):
    issues = []
    score  = 100
    ENTRY  = {"main", "mainroutine", "main_routine"}
    impact = {n["id"]: n["impactScore"] for n in nodes}

    for rkey, rd in routines.items():
        if rkey not in jsr_called and rd["shortName"].lower() not in ENTRY:
            issues.append({"severity":"warning","code":"ORPHANED_ROUTINE","node":rkey,
                           "message":f"Routine '{rd['shortName']}' is never called via JSR"})
            score -= 5

    for tname in tags:
        if impact.get(tname, 0) == 0:
            issues.append({"severity":"info","code":"UNUSED_TAG","node":tname,
                           "message":f"Tag '{tname}' has no routine references (dead code)"})
            score -= 2

    for rkey, rd in routines.items():
        for idx, rung in enumerate(rd["rungTexts"]):
            cnt = len(re.findall(r'\b[A-Z]{2,}\s*\(', rung))
            if cnt > FAT_RUNG_THRESHOLD:
                issues.append({"severity":"warning","code":"FAT_RUNG","node":rkey,
                               "message":f"Rung {idx} in '{rd['shortName']}' has {cnt} instructions — hard to maintain"})
                score -= 3

    scope_map = defaultdict(list)
    for tname, td in tags.items():
        scope_map[tname.lower()].append(td["scope"])
    for dt, scopes in scope_map.items():
        if len(scopes) > 1:
            issues.append({"severity":"info","code":"SHADOWED_TAG","node":dt,
                           "message":f"Tag '{dt}' appears in multiple scopes: {', '.join(scopes)}"})
            score -= 1

    for aname, ad in aoi_defs.items():
        if not ad["calledBy"]:
            issues.append({"severity":"warning","code":"UNUSED_AOI","node":f"AOI.{aname}",
                           "message":f"AOI '{aname}' is defined but never used in any routine"})
            score -= 4
        elif ad["isSafety"]:
            issues.append({"severity":"info","code":"SAFETY_AOI_USAGE","node":f"AOI.{aname}",
                           "message":f"Safety AOI '{aname}' is in use — verify safety integrity level"})

    hs = max(0, min(100, score))
    return {
        "score": hs,
        "grade": "A" if hs>=90 else "B" if hs>=75 else "C" if hs>=60 else "D" if hs>=40 else "F",
        "total_issues": len(issues),
        "orphaned_routines": [rd["shortName"] for rk, rd in routines.items()
                              if rk not in jsr_called and rd["shortName"].lower() not in ENTRY],
        "unused_tags": [t for t in tags if impact.get(t,0) == 0],
        "fat_rungs": [],
        "issues": issues,
    }


# ─────────────────────────────────────────────────────────────────────────────
def diff_l5x(file_v1: str, file_v2: str) -> dict:
    map1 = parse_l5x(file_v1)
    map2 = parse_l5x(file_v2)
    ids1 = {n["id"] for n in map1["nodes"]}
    ids2 = {n["id"] for n in map2["nodes"]}
    added, removed, common = ids2 - ids1, ids1 - ids2, ids1 & ids2
    all_nodes = {}
    for n in map1["nodes"]: all_nodes[n["id"]] = {**n, "diffStatus":"removed"}
    for n in map2["nodes"]: all_nodes[n["id"]] = {**n, "diffStatus":"added" if n["id"] in added else "unchanged"}
    li1 = {(l["source"],l["target"]) for l in map1["links"]}
    li2 = {(l["source"],l["target"]) for l in map2["links"]}
    all_links  = [{**l,"diffStatus":"added" if (l["source"],l["target"]) not in li1 else "unchanged"} for l in map2["links"]]
    all_links += [{**l,"diffStatus":"removed"} for l in map1["links"] if (l["source"],l["target"]) not in li2]
    aois1 = {a["name"] for a in map1.get("aoi_catalog",[])}
    aois2 = {a["name"] for a in map2.get("aoi_catalog",[])}
    aoi_diff = {
        "added":   sorted(aois2-aois1),
        "removed": sorted(aois1-aois2),
        "changed": [{"name":a2["name"],"from":a1["revision"],"to":a2["revision"]}
                    for a2 in map2.get("aoi_catalog",[])
                    for a1 in [next((x for x in map1.get("aoi_catalog",[]) if x["name"]==a2["name"]),None)]
                    if a1 and a1["revision"]!=a2["revision"]],
    }
    return {
        "meta": {"mode":"diff",
                 "file_v1":os.path.basename(file_v1),"file_v2":os.path.basename(file_v2),
                 "added":len(added),"removed":len(removed),"unchanged":len(common),
                 "total_nodes":len(all_nodes),"total_links":len(all_links),"aoi_diff":aoi_diff},
        "nodes": list(all_nodes.values()),
        "links": all_links,
        "aoi_catalog": map2.get("aoi_catalog",[]),
    }


# ─────────────────────────────────────────────────────────────────────────────
def _reg_tag(el, tags, scope):
    name = el.get('Name')
    if not name: return
    desc = el.find('Description')
    tags[name] = {"dataType": el.get('DataType','BOOL'), "scope": scope,
                  "description": desc.text.strip() if desc is not None and desc.text else ""}


# ─────────────────────────────────────────────────────────────────────────────
def main():
    ap = argparse.ArgumentParser(description='PLC-Galaxy v4 — .L5X parser')
    ap.add_argument('input')
    ap.add_argument('--diff', metavar='V2')
    ap.add_argument('-o','--output', default='galaxy_map.json')
    ap.add_argument('--pretty', action='store_true')
    args = ap.parse_args()
    if not os.path.exists(args.input):
        print(f"[ERROR] Not found: {args.input}", file=sys.stderr); sys.exit(1)
    if args.diff:
        result = diff_l5x(args.input, args.diff)
        m = result["meta"]
        print(f"[PLC-Galaxy] Diff: +{m['added']} added  -{m['removed']} removed  ={m['unchanged']} unchanged")
    else:
        result = parse_l5x(args.input)
        m = result["meta"]; h = m["health"]
        print(f"[PLC-Galaxy] {m['source_file']}")
        print(f"  Nodes   : {m['total_nodes']}  ({m['tag_count']} tags · {m['routine_count']} routines · {m['aoi_count']} AOIs)")
        print(f"  Links   : {m['total_links']}  |  Critical: {m['critical_nodes']}")
        print(f"  Health  : {h['grade']} ({h['score']}/100) — {h['total_issues']} issues")
        print(f"  XRef    : {m['cross_reference']['cross_program_tag_count']} cross-program tags")
        for a in result.get("aoi_catalog",[]):
            s = " [SAFETY]" if a["isSafety"] else ""
            print(f"  AOI     : {a['name']} v{a['revision']}{s} — {a['usageCount']} call(s)")
    with open(args.output,'w',encoding='utf-8') as f:
        json.dump(result, f, indent=2 if args.pretty else None)
    print(f"[PLC-Galaxy] ✓ {args.output}")

if __name__ == '__main__':
    main()
