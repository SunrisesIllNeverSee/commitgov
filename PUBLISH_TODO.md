# commitgov — Publish TODO

**Repo:** `~/Desktop/moses-governance/`
**Package:** `commitgov` v1.0.0
**Status:** Built, tested (469/469), git committed. Ready to publish.

## Owner Actions (when ready)

### 1. PyPI Publish
```bash
cd ~/Desktop/moses-governance
pip install twine
twine upload dist/commitgov-1.0.0*
```
- Needs PyPI account + API token
- Package name: `commitgov` (verified not taken)

### 2. GitHub Repo
```bash
# Create repo at github.com/new (name: commitgov, private or public)
cd ~/Desktop/moses-governance
git remote add origin git@github.com:SunrisesIllNeverSee/commitgov.git
git push -u origin main
```

### 3. MCP Registry
- Register at https://registry.modelcontextprotocol.io
- Server command: `python3 server.py`
- Or use `.mcp.json.example` as config template

### 4. Smithery (optional)
- Submit at https://smithery.ai
- Increases MCP server discoverability

## What's Already Done
- [x] All 7 build phases (core, execution, extended core, enterprise, MCP server, CLI, tests)
- [x] 469 tests passing
- [x] Renamed from moses-governance → mosesgov → commitgov
- [x] pyproject.toml PyPI-ready (entry points, classifiers, optional deps)
- [x] constitution.json + core_principles.json data files
- [x] LICENSE (MIT), README, .gitignore, .mcp.json.example
- [x] Git initialized, first commit (da9c77f)
- [x] Wheel + sdist built (dist/commitgov-1.0.0-*)
- [x] Reported to D-REP-SCRATCH.md
