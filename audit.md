# Axion — Full Project Audit

**Date:** 2026-12-05
**Scope:** entire repository at `D:\ai_projects\Axion` (commit `9fd7e36`, clean working tree)
**Method:** static inspection of layout, packaging, security boundary, docs; full test run; TODO/FIXME scan.

## 1. Project Summary

Axion (v0.1.0) is a **local-first 2D drafting + 3D modeling CAD application**. Fork of KestrelCAD (MIT).

- **Frontend:** plain HTML/CSS/JS, no framework, no CDN, no npm deps. Custom WebGPU renderer with Canvas 2D fallback, CAD ribbon, command line, layers, grips, atomic undo/redo. Source in `web/src` + `web/styles`, entry `web/index.html`. Built single-file `Axion.html` (~built artifact) via `tools/build.py`; standalone double-click mode.
- **Headless Python core** (`axion/`, 56 modules, ~450 KB, `requires-python >= 3.10`, **zero runtime deps**, stdlib only):
  - `axion/core/document.py` — document model; subpackages: `geometry`, `kernel`, `formats` (DXF/KCAD I/O), `assembly`, `drawing`, `part`, `sketch`.
  - `axion/server/` — local-only HTTP server: `app.py`, `api.py`, `security.py`.
- **Optional kernel:** OpenCascade B-rep kernel (OCCT) installed separately via `requirements-kernel.txt`. Build tooling in `tools/` (build, serve, stage_site, verify, kernel, part_*, native_*, quality).
- **Entry points:** `python tools/serve.py --open` → `http://localhost:8000/` (localhost-bound); `install.sh`/`install.bat`; `start.sh`/`start.bat`.
- **Packaging:** setuptools, package `axion`, reads `pyproject.toml`. Version declared in one place.
- **Docs:** `docs/` (ARCHITECTURE, API, FORMATS, MIGRATION, PART-MODELING, SKETCH-WORKFLOW, V2-REVIEW, …) + `changelog.md`, `VERIFICATION.md`, `THIRD-PARTY-NOTICES.md`, `LICENSE`.
- **CI:** `.github/`. Integrity artifacts: `SHA256SUMS`, `build-info.json`. Honest scope statements in README (“not a feature-complete AutoCAD replacement”).

## 2. Verification Run

- `python -m pytest tests/core -q` → **337 passed in 2.85 s**. No failures, no skips reported.
- Working tree clean; no uncommitted changes.
- **No TODO / FIXME / XXX / HACK markers** in `axion/` or `web/src`.
- Note: `pytest` config `testpaths = ["tests/core"]`, `python_files = ["test_*.py"]`. The `tests/` root contains a large extra suite (JS `*.test.js`, `*.test.py`, browser tests `*.browser.py`, interop scripts, `tests/results/`) **not run** by default pytest config and largely **not** run in this audit. Git history shows a prior `audit.md` was committed and then deleted (`67dcbc3 Delete audit.md`); this is a fresh audit.

## 3. Security Review (`axion/server/security.py` + `app.py`)

Strong, well-commented local security boundary:

- **Host allowlist:** only `localhost:<port>` / `127.0.0.1:<port>` Host headers.
- **CSRF/origin protection:** cross-origin `Origin` rejected; POST requires custom header `X-Axion-Client: 1`.
- **Bounded JSON:** POST requires `Content-Type: application/json`, `Content-Length` 1 byte … 64 MiB, rejects `Transfer-Encoding`, rejects malformed/non-object JSON, verifies full body read.
- **Path safety:** `resolve_file()` resolves under app root, rejects traversal (`is_relative_to(root)`), rejects hidden entries; `decode_request_path()` percent-decodes up to 3 times (bounded) to block `.git` smuggling (`/%2egit/...`); references an “audit P1” fix.
- Localhost-only binding stated in README.

## 4. Findings & Recommendations

### Strengths
1. Zero-dependency core + zero-runtime-dep frontend; reproducible offline use.
2. Clear layered architecture; docs kept in-repo; honest feature boundaries.
3. Hardened local server security (see §3).
4. Full green core test suite (337 tests); quality tooling (`tools/quality.py`, `tools/verify.py`, `VERIFICATION.md`, `SHA256SUMS`).
5. No lingering TODO/FIXME debt markers.

### Gaps / Risks (prioritized)
1. **P1 — Default test run covers only `tests/core`.** The much larger `tests/` root suite (JS, browser, interop, native kernel tests) is not included in `pytest` defaults; nothing in CI config verified in this audit. *Recommendation:* document which suites CI runs; consider `testpaths = ["tests"]` with markers, or a documented `make test` / `verify.py` entry. Run `tests/*.test.js`, `tests/*.browser.py`, interop suites before releases.
2. **P1 — Not fully verified here.** Browser/WebGPU paths, optional OpenCascade kernel, and `Axion.html` build were not exercised in this environment. *Recommendation:* run `tools/build.py`, `tools/verify.py`, and browser suites; verify `requirements-kernel.txt` install.
3. **P2 — Repo hygiene.** Committed artifacts `tests/results/`, `Axion.html`, `Axion.html`-style build output, `SHA256SUMS`, `.pytest_cache`, `__pycache__`, `previews/`, `third_party/`. Not harmful but review `.gitignore` coverage; a previous `audit.md` was added then deleted — this file re-adds it intentionally.
4. **P2 — Size.** `web/src` ≈ 1.36 MB total across 62 files; core ≈ 450 KB. Consider checking largest modules for splitting; not a defect.
5. **P3 — Version metadata.** `version = "0.1.0"` in `pyproject.toml` vs project maturity; keep `changelog.md`, `SHA256SUMS`, `build-info.json` in sync at release (`tools/update_manifest.py` exists).
6. **P3 — Platform.** `pyproject.toml` fine; Windows PowerShell quirks irrelevant to shipped product. `install.bat`/`start.bat` present.

### Suggested Next Steps
1. `python -m pytest tests/core` (green) → then run full `tests/` suite + `tools/verify.py`.
2. Build `Axion.html` (`tools/build.py`) and re-run `tools/update_manifest.py`; verify `SHA256SUMS`.
3. Smoke-test in browser incl. WebGPU→Canvas fallback; test optional OpenCascade kernel path.
4. Confirm CI workflows under `.github/` execute the full suite + security checks; add `security.py` unit tests if absent (test `reject_reason`, `resolve_file`, traversal payloads).
5. Review `.gitignore`; drop committed caches/results.

## 5. Conclusion

Axion is a well-structured, honestly-documented, local-first CAD project with a **green core test suite (337 passed)**, **zero-dependency** runtime, and a **strong localhost security boundary**. Main audit gaps are process-level: incomplete verification of browser/WebGPU/optional-kernel paths in this environment, a **narrow default test scope**, and minor repo hygiene. No security vulnerabilities identified in the request-handling layer on inspection; no TODO/FIXME debt markers; clean working tree.
