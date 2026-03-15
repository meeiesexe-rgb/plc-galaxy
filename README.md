# 🌌 PLC-Galaxy — Actionable Intelligence for PLC Code

[![License: MIT](https://img.shields.io/badge/License-MIT-blue.svg)](LICENSE)
[![Python](https://img.shields.io/badge/Python-3.10%2B-blue?logo=python)](https://python.org)
[![Tests](https://img.shields.io/badge/Tests-50%20passing-22c55e)](tests/test_parser.py)
[![Flask](https://img.shields.io/badge/Flask-3.x-black?logo=flask)](https://flask.palletsprojects.com)
[![D3.js](https://img.shields.io/badge/D3.js-v7-orange?logo=d3.js)](https://d3js.org)
[![Docker](https://img.shields.io/badge/Docker-ready-2496ED?logo=docker)](docker-compose.yml)

> **Transform RSLogix 5000 / Studio 5000 ladder logic into an interactive Galaxy Map.**  
> Parse `.L5X` files, visualise tag-to-routine dependencies, audit code quality, track AOIs, diff versions — all from a self-hostable web app that works fully air-gapped.

---

## ✨ Features

| | Feature | Description |
|--|---------|-------------|
| 🌌 | **Galaxy Map** | Force-directed D3.js graph — tags, routines, AOIs as glowing nodes |
| ☀ | **Critical Node Detection** | High-dependency nodes glow amber |
| ◈ | **AOI Tracking** | Add-On Instructions parsed with full param signatures; violet nodes show call graph |
| ⟶ | **Directional Edges** | Read (dashed blue) · Write (solid red) · AOI Call (dotted violet) with arrowheads |
| 🩺 | **Code Health Report** | Linter: orphaned routines, unused tags, fat rungs, unused AOIs, safety checks — grades A–F |
| 📄 | **PDF Report Export** | Self-contained HTML/PDF with grade badge, tables, charts — browser prints to PDF |
| 🔀 | **Version Diff** | Compare two `.L5X` files — green=added, red=removed; AOI revision changes tracked |
| 🔒 | **Zero-Footprint Mode** | Pyodide (Python-in-WASM) parses entirely in-browser — no PLC code leaves the machine |
| 🐳 | **Self-Hostable** | `docker-compose up` — air-gapped factory workstation ready |
| 📸 | **PNG Export** | Export Galaxy Map as high-res PNG for documentation |

---

## 🚀 Quick Start

```bash
git clone https://github.com/YOUR_USERNAME/plc-galaxy.git
cd plc-galaxy

# Docker (recommended)
docker-compose up -d
open http://localhost:5000

# Local Python
pip install -r requirements.txt
python web/app.py

# CLI only
python parser/l5x_parser.py MyProgram.L5X -o galaxy_map.json --pretty
python parser/l5x_parser.py V1.L5X --diff V2.L5X -o diff.json
python report_generator.py galaxy_map.json --open
```

---

## 📂 Project Structure

```
plc-galaxy/
├── parser/
│   └── l5x_parser.py        # Core engine: parse, AOI track, lint, diff (stdlib only)
├── report_generator.py      # HTML/PDF report generator (stdlib only)
├── web/
│   ├── app.py               # Flask: /api/parse  /api/diff  /api/report  /api/sample
│   ├── static/
│   │   └── l5x_parser.py    # Mirror for Pyodide in-browser execution
│   └── templates/
│       └── index.html       # Complete D3.js Galaxy UI (self-contained)
├── tests/
│   └── test_parser.py       # 50-test suite (stdlib unittest)
├── sample_data/
│   ├── sample_program.L5X   # Demo program with 3 AOIs
│   └── galaxy_map.json      # Pre-parsed demo output
├── .env.example
├── .gitignore
├── .github/workflows/ci.yml  # CI: tests + Docker smoke
├── Dockerfile
├── docker-compose.yml
├── requirements.txt
├── CHANGELOG.md
└── CONTRIBUTING.md
```

---

## 🧩 AOI Tracking

PLC-Galaxy v4 parses `AddOnInstructionDefinition` blocks and:

- Creates **◈ violet AOI nodes** in the galaxy — sized by how many routines call them
- Maps parameter usages to **read/write edges** on the underlying tags
- Draws **dotted violet call edges** from each routine to its AOI instances
- Populates an **AOI Catalog** tab in the PDF report (name, revision, safety flag, params, callers)
- Linter flags **`UNUSED_AOI`** (defined but never called) and **`SAFETY_AOI_USAGE`** (safety-rated AOIs for SIL review)

---

## 🩺 Code Health Linter

| Code | Sev | Score Impact |
|------|-----|-------------|
| `ORPHANED_ROUTINE` | ⚠ Warning | −5 |
| `UNUSED_TAG` | ℹ Info | −2 |
| `FAT_RUNG` | ⚠ Warning | −3 |
| `SHADOWED_TAG` | ℹ Info | −1 |
| `UNUSED_AOI` | ⚠ Warning | −4 |
| `SAFETY_AOI_USAGE` | ℹ Info | 0 |

**Grade:** A (90–100) · B (75–89) · C (60–74) · D (40–59) · F (<40)

---

## 🧪 Running Tests

```bash
python tests/test_parser.py
# Ran 50 tests in 0.07s  OK
```

---

## 🐳 Docker

```bash
docker-compose up -d      # start
docker-compose down       # stop
docker-compose logs -f    # tail logs
```

---

## 🗺 Roadmap

- [x] v1 — L5X parser + D3.js force graph
- [x] v2 — Full-canvas UI, colour-coded by data type
- [x] v3 — Linter, directional edges, version diff, Pyodide zero-footprint
- [x] v4 — AOI tracking, PDF reports, 50-test suite, cross-program reference
- [ ] v5 — Side-by-side rung diff viewer
- [ ] v5 — Multi-controller project support
- [ ] v5 — Tag usage timeline (from backup history)
- [ ] v6 — AOI internal logic visualisation (nested galaxy)

---

## 📄 License

MIT — free to self-host in air-gapped industrial environments.

<p align="center">Built for industrial engineers who deserve better tooling.</p>
