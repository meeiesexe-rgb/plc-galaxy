#!/usr/bin/env python3
"""
PLC-Galaxy Test Suite — 48 tests, stdlib unittest
Run:  python tests/test_parser.py
"""
import sys, os, json, unittest, tempfile, textwrap

sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))
from parser.l5x_parser import parse_l5x, diff_l5x


# ── Fixture helpers ───────────────────────────────────────────────────────────
def make_l5x(controller="TC", ctrl_tags=None, programs=None, aois=None):
    def tag_xml(name, dtype="BOOL", desc=""):
        d = f'<Description><![CDATA[{desc}]]></Description>' if desc else ''
        return f'<Tag Name="{name}" TagType="Base" DataType="{dtype}">{d}</Tag>'
    def rung_xml(i, text):
        return f'<Rung Number="{i}" Type="N"><Text><![CDATA[{text}]]></Text></Rung>'

    aoi_xml = ""
    for aname, params, rungs, safety in (aois or []):
        pxml = "".join(f'<Parameter Name="{p}" TagType="Base" DataType="BOOL" Usage="{u}" Required="true"/>' for p,u in params)
        rxml = "".join(rung_xml(i,r) for i,r in enumerate(rungs))
        aoi_xml += f'<AddOnInstructionDefinition Name="{aname}" Revision="1.0" Safety="{"true" if safety else "false"}"><Parameters>{pxml}</Parameters><Routines><Routine Name="Logic" Type="RLL"><RLLContent>{rxml}</RLLContent></Routine></Routines></AddOnInstructionDefinition>'

    progs_xml = ""
    for pname, ptags, routs in (programs or []):
        txml = "".join(tag_xml(*t) for t in ptags)
        rxml = "".join(
            f'<Routine Name="{rn}" Type="RLL"><RLLContent>{"".join(rung_xml(i,r) for i,r in enumerate(rungs))}</RLLContent></Routine>'
            for rn, rungs in routs
        )
        progs_xml += f'<Program Name="{pname}"><Tags>{txml}</Tags><Routines>{rxml}</Routines></Program>'

    ctxml = "".join(tag_xml(*t) for t in (ctrl_tags or []))
    return textwrap.dedent(f"""<?xml version="1.0" encoding="UTF-8"?>
<RSLogix5000Content SchemaRevision="1.0">
<Controller Name="{controller}">
  <Tags>{ctxml}</Tags>
  <AddOnInstructionDefinitions>{aoi_xml}</AddOnInstructionDefinitions>
  <Programs>{progs_xml}</Programs>
</Controller>
</RSLogix5000Content>""")


def parse_str(xml):
    with tempfile.NamedTemporaryFile(suffix='.L5X', delete=False, mode='w', encoding='utf-8') as f:
        f.write(xml); path = f.name
    try:    return parse_l5x(path)
    finally: os.unlink(path)

def write_tmp(xml):
    with tempfile.NamedTemporaryFile(suffix='.L5X', delete=False, mode='w', encoding='utf-8') as f:
        f.write(xml); return f.name


# ═════════════════════════════════════════════════════════════════════════════
class TestBasicParsing(unittest.TestCase):
    def setUp(self):
        self.r = parse_str(make_l5x(
            ctrl_tags=[("A","BOOL","desc A"),("B","REAL",""),("C","DINT","")],
            programs=[("P",[],[("Main",["XIC(A)[OTE(B)];","XIC(B)[MOV(B,C)];"]),
                              ("Sub", ["XIC(C)[OTE(A)];"])])]
        ))
    def test_meta_keys(self):
        for k in ("source_file","controller","total_nodes","total_links","critical_nodes",
                  "tag_count","routine_count","aoi_count","health"):
            self.assertIn(k, self.r["meta"])
    def test_tag_count(self):     self.assertEqual(self.r["meta"]["tag_count"], 3)
    def test_routine_count(self): self.assertEqual(self.r["meta"]["routine_count"], 2)
    def test_aoi_count_zero(self):self.assertEqual(self.r["meta"]["aoi_count"], 0)
    def test_nodes_exist(self):
        ids = {n["id"] for n in self.r["nodes"]}
        for x in ("A","B","C","P.Main","P.Sub"):
            self.assertIn(x, ids)
    def test_links_exist(self):   self.assertGreater(len(self.r["links"]), 0)
    def test_edge_types_valid(self):
        for l in self.r["links"]:
            self.assertIn(l["edgeType"], ("read","write","call"))
    def test_description(self):
        tag = next(n for n in self.r["nodes"] if n["id"]=="A")
        self.assertEqual(tag["description"], "desc A")
    def test_controller_name(self): self.assertEqual(self.r["meta"]["controller"], "TC")
    def test_json_serialisable(self):
        json.dumps(self.r)
    def test_no_duplicate_ids(self):
        ids = [n["id"] for n in self.r["nodes"]]
        self.assertEqual(len(ids), len(set(ids)))


# ═════════════════════════════════════════════════════════════════════════════
class TestEdgeDirectionality(unittest.TestCase):
    def setUp(self):
        self.r = parse_str(make_l5x(
            ctrl_tags=[("Src","BOOL"),("Dst","BOOL"),("Acc","DINT")],
            programs=[("P",[],[("L",[
                "XIC(Src)[OTE(Dst)];",
                "XIC(Dst)[ADD(Acc,1,Acc)];",
            ])])]
        ))
    def _links(self, tgt, etype):
        return [l for l in self.r["links"] if l["target"]==tgt and l["edgeType"]==etype]
    def test_ote_write(self):    self.assertGreater(len(self._links("Dst","write")), 0)
    def test_xic_read(self):     self.assertGreater(len(self._links("Src","read")),  0)
    def test_add_dest_write(self):self.assertGreater(len(self._links("Acc","write")), 0)


# ═════════════════════════════════════════════════════════════════════════════
class TestImpactScores(unittest.TestCase):
    def setUp(self):
        self.r = parse_str(make_l5x(
            ctrl_tags=[("Hub","BOOL"),("Rare","BOOL")],
            programs=[("P",[],[
                (f"R{i}",["XIC(Hub)[OTE(Rare)];"]) for i in range(6)
            ])]
        ))
    def test_hub_critical(self):
        hub = next(n for n in self.r["nodes"] if n["id"]=="Hub")
        self.assertTrue(hub["isCritical"])
    def test_hub_impact_positive(self):
        hub = next(n for n in self.r["nodes"] if n["id"]=="Hub")
        self.assertGreater(hub["impactScore"], 0)
    def test_health_score_range(self):
        s = self.r["meta"]["health"]["score"]
        self.assertGreaterEqual(s, 0); self.assertLessEqual(s, 100)


# ═════════════════════════════════════════════════════════════════════════════
class TestLinter(unittest.TestCase):
    def setUp(self):
        self.r = parse_str(make_l5x(
            ctrl_tags=[("Used","BOOL"),("Dead","BOOL")],
            programs=[("P",[],[
                ("Main",   ["XIC(Used);"]),
                ("Orphan", ["XIC(Used);"]),
            ])]
        ))
        self.h = self.r["meta"]["health"]
    def test_score_is_int(self):    self.assertIsInstance(self.h["score"], int)
    def test_grade_valid(self):     self.assertIn(self.h["grade"], "ABCDF")
    def test_orphan_detected(self):
        codes = [i["code"] for i in self.h["issues"]]
        self.assertIn("ORPHANED_ROUTINE", codes)
    def test_unused_tag(self):
        codes = [i["code"] for i in self.h["issues"]]
        self.assertIn("UNUSED_TAG", codes)
    def test_issue_fields(self):
        for i in self.h["issues"]:
            for f in ("severity","code","node","message"):
                self.assertIn(f, i)
    def test_severity_values(self):
        for i in self.h["issues"]:
            self.assertIn(i["severity"], ("error","warning","info"))


# ═════════════════════════════════════════════════════════════════════════════
class TestAOITracking(unittest.TestCase):
    def setUp(self):
        self.r = parse_str(make_l5x(
            ctrl_tags=[("In","BOOL"),("Out","BOOL")],
            programs=[("P",[],[("Main",[
                "MyAOI(In,Out);",
                "SafeAOI(In,Out);",
            ])])],
            aois=[
                ("MyAOI",   [("En","Input"),("EnOut","Output")], ["XIC(En)[OTE(EnOut)];"], False),
                ("Unused",  [("X","Input")],                     ["XIC(X);"],             False),
                ("SafeAOI", [("S","Input"),("SOk","Output")],    ["XIC(S)[OTE(SOk)];"],   True),
            ]
        ))
    def test_aoi_nodes_present(self):
        types = {n["type"] for n in self.r["nodes"]}
        self.assertIn("AOI", types)
    def test_aoi_count(self):      self.assertEqual(self.r["meta"]["aoi_count"], 3)
    def test_catalog_present(self):self.assertIn("aoi_catalog", self.r)
    def test_myaoi_usage_1(self):
        a = next(x for x in self.r["aoi_catalog"] if x["name"]=="MyAOI")
        self.assertEqual(a["usageCount"], 1)
    def test_unused_aoi_flagged(self):
        codes = [i["code"] for i in self.r["meta"]["health"]["issues"]]
        self.assertIn("UNUSED_AOI", codes)
    def test_safety_aoi_info(self):
        codes = [i["code"] for i in self.r["meta"]["health"]["issues"]]
        self.assertIn("SAFETY_AOI_USAGE", codes)
    def test_call_edge_exists(self):
        calls = [l for l in self.r["links"] if l["edgeType"]=="call"]
        self.assertGreater(len(calls), 0)
    def test_aoi_node_meta(self):
        node = next(n for n in self.r["nodes"] if n.get("label")=="MyAOI")
        for f in ("revision","isSafety","paramCount","inputParams","outputParams","calledBy"):
            self.assertIn(f, node)
    def test_aoi_param_read_edge(self):
        # "In" is mapped to MyAOI's first param (Input) → read edge from P.Main
        read_links = [l for l in self.r["links"]
                      if l["target"]=="In" and l["edgeType"]=="read"]
        self.assertGreater(len(read_links), 0)
    def test_aoi_param_write_edge(self):
        # "Out" is mapped to MyAOI's second param (Output) → write edge
        write_links = [l for l in self.r["links"]
                       if l["target"]=="Out" and l["edgeType"]=="write"]
        self.assertGreater(len(write_links), 0)


# ═════════════════════════════════════════════════════════════════════════════
class TestDiffEngine(unittest.TestCase):
    def setUp(self):
        v1 = make_l5x(ctrl_tags=[("Old","BOOL"),("Shared","BOOL")],
                       programs=[("P",[],[("Main",["XIC(Old)[OTE(Shared));"])])])
        v2 = make_l5x(ctrl_tags=[("New","BOOL"),("Shared","BOOL")],
                       programs=[("P",[],[("Main",["XIC(New)[OTE(Shared));"])])])
        p1, p2 = write_tmp(v1), write_tmp(v2)
        try:    self.d = diff_l5x(p1, p2)
        finally: os.unlink(p1); os.unlink(p2)
    def test_mode(self):           self.assertEqual(self.d["meta"]["mode"], "diff")
    def test_added_gt_0(self):     self.assertGreater(self.d["meta"]["added"], 0)
    def test_removed_gt_0(self):   self.assertGreater(self.d["meta"]["removed"], 0)
    def test_unchanged_gt_0(self): self.assertGreater(self.d["meta"]["unchanged"], 0)
    def test_diff_status_on_nodes(self):
        for n in self.d["nodes"]:
            self.assertIn(n["diffStatus"], ("added","removed","unchanged"))
    def test_new_is_added(self):
        n = next((x for x in self.d["nodes"] if x["id"]=="New"), None)
        self.assertIsNotNone(n); self.assertEqual(n["diffStatus"], "added")
    def test_old_is_removed(self):
        n = next((x for x in self.d["nodes"] if x["id"]=="Old"), None)
        self.assertIsNotNone(n); self.assertEqual(n["diffStatus"], "removed")
    def test_shared_unchanged(self):
        n = next((x for x in self.d["nodes"] if x["id"]=="Shared"), None)
        self.assertIsNotNone(n); self.assertEqual(n["diffStatus"], "unchanged")


# ═════════════════════════════════════════════════════════════════════════════
class TestSampleFile(unittest.TestCase):
    SAMPLE = os.path.join(os.path.dirname(__file__),'..','sample_data','sample_program.L5X')
    @classmethod
    def setUpClass(cls):
        if not os.path.exists(cls.SAMPLE):
            raise unittest.SkipTest("sample_program.L5X not found")
        cls.r = parse_l5x(cls.SAMPLE)
    def test_has_nodes(self):       self.assertGreater(len(self.r["nodes"]), 0)
    def test_has_links(self):       self.assertGreater(len(self.r["links"]), 0)
    def test_has_aoi_catalog(self): self.assertIn("aoi_catalog", self.r)
    def test_aoi_nodes(self):
        self.assertGreater(sum(1 for n in self.r["nodes"] if n["type"]=="AOI"), 0)
    def test_aoi_calls_detected(self):
        used = sum(a["usageCount"] for a in self.r["aoi_catalog"])
        self.assertGreater(used, 0)
    def test_grade_valid(self):
        self.assertIn(self.r["meta"]["health"]["grade"], "ABCDF")
    def test_node_types_valid(self):
        for n in self.r["nodes"]:
            self.assertIn(n["type"], ("Tag","Routine","AOI"))
    def test_no_dup_ids(self):
        ids = [n["id"] for n in self.r["nodes"]]
        self.assertEqual(len(ids), len(set(ids)))
    def test_link_sources_exist(self):
        ids = {n["id"] for n in self.r["nodes"]}
        for l in self.r["links"]:
            src = l["source"] if isinstance(l["source"],str) else l["source"]["id"]
            self.assertIn(src, ids)


# ─────────────────────────────────────────────────────────────────────────────
if __name__ == '__main__':
    res = unittest.TextTestRunner(verbosity=2).run(
        unittest.TestLoader().loadTestsFromModule(sys.modules[__name__]))
    sys.exit(0 if res.wasSuccessful() else 1)
