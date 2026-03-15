# Changelog

## [4.0.0] — 2026-03-15 — AOI Tracking + Reports

### Added
- **AOI Tracking** — parses `AddOnInstructionDefinition` blocks; extracts name, revision, safety flag, and full parameter signatures (Input/Output/InOut); emits `aoi_catalog[]` in JSON output
- **AOI Nodes** — AOI definitions appear as violet `◈` nodes in the galaxy (group 3); sized by call count
- **AOI Call Edges** — `edgeType: "call"` dotted violet edges from routines to their AOI instances
- **AOI Parameter Edges** — actual tag-to-AOI param mappings resolved as read/write edges
- **Case-insensitive AOI matching** — instruction scanner normalises to uppercase before matching AOI names
- **Cross-program reference map** — `meta.cross_reference` identifies tags used across 2+ programs
- **PDF/HTML Report** (`report_generator.py`) — professional 32 KB self-contained HTML with print CSS, grade badge, critical nodes table, tag reference, routine reference, AOI catalog, cross-reference section, diff section; "Save as PDF" button in browser
- **Flask `/api/report`** — POST galaxy_map JSON, download HTML report
- **`📄 Report` button** in UI topbar
- **AOI display toggle** in sidebar (show/hide AOI nodes independently)
- **AOI stat card** in sidebar stats (violet)
- **AOI legend entry** + AOI call edge legend
- **50-test suite** (`tests/test_parser.py`) — `TestBasicParsing` (11), `TestEdgeDirectionality` (3), `TestImpactScores` (3), `TestLinter` (6), `TestAOITracking` (10), `TestDiffEngine` (8), `TestSampleFile` (9)
- **Linter rules**: `UNUSED_AOI` (−4 pts), `SAFETY_AOI_USAGE` (info)
- **CI workflow** updated — runs 50-test suite on 3.10/3.11/3.12, verifies parser sync, tests report generator, Docker smoke test hits `/api/sample`

### Fixed
- AOI name matching was case-sensitive (MOTORSTARTER ≠ MotorStarter) — fixed with uppercase lookup dict
- Sidebar overflow — sections now `flex-shrink:0`, node list renders as scrollable `.ss` block

### Changed
- `meta.aoi_count` added to all parse outputs
- `meta.programs[]` array lists all program names in document order
- Node `aoiCalls[]` array on Routine nodes lists AOI names called
- Sample L5X extended with 3 AOI definitions (MotorStarter, TempRegulator, SafetyGate)

---

## [3.0.0] — 2026-03-15 — Actionable Intelligence
- Code Health Linter (A–F grade), directional edges (read/write + arrowheads), version diff, Pyodide zero-footprint mode

## [2.0.0] — 2026-03-15 — GitNexus-style full-canvas UI
- Full-viewport D3.js graph, colour-coded by data type, floating overlay panels

## [1.0.0] — 2026-03-15 — MVP
- L5X parser, D3.js force graph, Docker deploy, PNG export
