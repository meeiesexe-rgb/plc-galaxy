# Contributing to PLC-Galaxy

Thank you for your interest in contributing! This guide will get you set up quickly.

## Development Setup

```bash
git clone https://github.com/YOUR_USERNAME/plc-galaxy.git
cd plc-galaxy

# Create virtual environment
python -m venv .venv
source .venv/bin/activate   # Windows: .venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Copy environment config
cp .env.example .env

# Run development server
DEBUG=true python web/app.py
```

## Project Layout

| Path | Purpose |
|------|---------|
| `parser/l5x_parser.py` | Core XML parsing, linting, and diff logic — pure stdlib |
| `web/app.py` | Flask API — thin wrapper around the parser |
| `web/templates/index.html` | Entire frontend — D3.js, CSS, JS in one file |
| `web/static/l5x_parser.py` | Mirror of parser served for Pyodide in-browser execution |
| `sample_data/` | Demo files for testing |

## Branching

| Branch | Purpose |
|--------|---------|
| `main` | Stable, production-ready |
| `develop` | Integration branch for features |
| `feature/*` | New features |
| `fix/*` | Bug fixes |
| `docs/*` | Documentation only |

## Commit Message Format

We follow [Conventional Commits](https://www.conventionalcommits.org/):

```
feat: add AOI dependency tracking
fix: handle empty rung text without crash
docs: update README with Pyodide setup steps
chore: upgrade Flask to 3.1
refactor: split parser into phases module
test: add unit tests for linter rules
```

## Pull Request Checklist

- [ ] Parser changes tested against `sample_data/sample_program.L5X`
- [ ] `galaxy_map.json` regenerated if parser output changes: `python parser/l5x_parser.py sample_data/sample_program.L5X -o sample_data/galaxy_map.json --pretty`
- [ ] `web/static/l5x_parser.py` synced if parser changes: `cp parser/l5x_parser.py web/static/l5x_parser.py`
- [ ] CHANGELOG.md updated with your change
- [ ] No secrets or `.env` files committed

## Reporting Bugs

Open a GitHub Issue with:
1. Your `.L5X` file (or a minimal reproduction — remove sensitive tag names if needed)
2. Expected vs actual behaviour
3. Python version and OS

## Roadmap Items Open for Contribution

- AOI (Add-On Instruction) dependency tracking
- Multi-program cross-reference view
- PDF report export (WeasyPrint or pdfkit)
- Side-by-side rung diff viewer
- Unit test suite (pytest)
- Tag usage timeline from backup history
