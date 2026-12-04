# Аудит проекта Axion — 04.12.2026

**Объект:** репозиторий `D:\ai_projects\Axion`, ветка `Axion`, HEAD `09a1af3`, Python 3.14.8 (`.venv`), Node v26.10.0.
**Основание:** предыдущий аудит `audit.md` (03.12.2026) + реализация `AXION_NEXT.md` (7 пунктов + доп.: rendering sketch, dock timeline, insert `.axprt`) + полный прогон.
**Метод:** статический разбор изменённых модулей; сверка заявлений документации с кодом; скан mojibake/`eval`/`shell`; перепроверка артефактов верификации; **честные оговорки**.
**Изменения в код не вносились; обновлён только `audit.md`.** Рабочее дерево чисто до/после; временные файлы — `C:\Users\tomso\AppData\Local\Temp\opencode`, не в репозитории.

> Честность: «прогон» ниже = то, что запущено; `python tools/verify.py` завершился `RESULT 1848 passed; 0 failed across 103 suites`; `python -m pytest tests/core -q` → `126 passed`; `tools.quality.require_verified` → `OK total_passed=1848 failed=0 suites=103`. Флаки `server.test.py` `ConnectionAbortedError` возможен и проходит повтором; не баг приложения.

---

## 0. Резюме для принятия решения

**Axion — зрелая, локально-ориентированная CAD-система.** С предыдущего аудита устранён **[P1-для-UX] mojibake в `web/src/app.js`** (0 строк двойного UTF-8; `c.alias.split(' · ')`, regex `[·]`, `\x07`, `Axion.html` пересобран), закрыты **`AXION_NEXT.md`**, введены нативные форматы по умолчанию, `SketchSession`, `native-format.js`, `timelineLayout`, `SketchMode` rendering, `insert-component`, `AssemblyDocument` path-валидация. **Нет P0.** Записанная верификация зелёная (`status=passed`, `1848/0`, `103`, `require_verified`).

**Сохранившиеся находки (приоритизированы в §4):**

1. **[P1, безопасность] Обход hidden-path через percent-encoding** — `axion.server.app`. `resolve_file` на **недекодированной** `urlsplit(...).path`, затем `SimpleHTTPRequestHandler.translate_path` percent-декодирует. `/.git/config`→403, но `/%2egit/config`, `/%2Egit%2fconfig`, `/%2evenv/...`→200. `tools.serve.py` **не** уязвим. Смягчения local-only + Host + Origin + `X-Axion-Client`. §4.1.
2. **[P1/P2, робастность] ZIP-бомба в нативных форматах.** `formats/common.py:load` ограничивает **сжатый** файл 64 МиБ; `_read_json` `archive.read(entry)` без лимита **распакованного**; `thumbnail.png` читается до `_check_thumbnail`. §4.2.
3. **[P2, корректность] `evaluate()` нарушает контракт `ValidationError`.** `1/0`→`ZeroDivisionError`, `0^-1`→`ZeroDivisionError`, `2^99999`→`OverflowError`. §4.3.
4. **[P2, корректность] `.kcad` `UnicodeDecodeError` не обёрнут в `FormatError`.** `_read_source` `bytes.decode`/`read_text`; → HTTP 500 вместо 422. `.axprt` делает правильно. §4.4.
5. **[P2, архитектура] `axion.core` → `tools/`; не упаковывается; `geometry/` пуст.** `kernel._tool` `sys.path` `ROOT/tools`; `pyproject` `include=["axion*"]`. §4.5.
6. **[P2, брендинг/docs] Kestrel-остатки + doc↔code.** `stage_site.py` default `wieslawsoltes/KestrelCAD`; `X-Kestrel-Client` в `docs/API.md`, `docs/DRAWING-ASSEMBLY-ANALYSIS.md` vs код только `X-Axion-Client`; `ARCHITECTURE` phase-противоречия; **intentional** `kestrel-cad`, `KESTREL_EVAL_`, upstream fork. §4.6.
7. **[P3, лицензии] `THIRD-PARTY-NOTICES.md` неполон.** `bidi-shaper` (MIT + Unicode), `iso286.js`, optional LibreDWG/CadQuery-OCCT. §6.
8. **[P3] `view.project` `DIRECTIONS`; `_numbers` nan/inf; negative face-index.** §4.7.
9. **[P3, устойчивость]** `DocumentStore.open` temp-dir утечка; arbitrary-path read/write; `except Exception→500`+text; `json NaN`. §4.8.
10. **[P3, тесты]** `part-sweep-loft` skip→green; `core.test.js` side-effects; `hatch-screenshot` `new Function` + slicing; `gpu`/WebGPU/`native_dwg`; `SHA256SUMS`-слепые; `requires-python>=3.10` vs verify 3.14.8. §3,§7.
11. **[P3, качество] `app.js` монолит ~4.9k; `kernel.js`/`exchange.js` → `tools`; duplicated JS+Python solver; thin-client transitional.** §2.
12. **Сохранены сильные решённые находки.** §8.

---

## 1. Текущее состояние (числа, проверки, что запускалось)

### 1.1 Структура и объём
- **Axion** local-first 2D + 3D, plain JS без framework/CDN/npm, WebGPU + Canvas fallback, pure-stdlib Python server, headless `axion.core`, MIT.
- `axion/`: **34** `.py`. `axion.core` `document`, `part/`, `assembly/`, `drawing/`, `sketch/`, `formats/`, `kernel`, `geometry/`, `errors`. `axion.server` `security`,`api`,`app`. `sketch/session.py` **`SketchSession`**.
- `web/`: **65** файлов; `app.js` **~4.9k**; `native-format.js`, `native`, `commands`, `timeline`, `workspaces`, `part-sketch-*`, `spatial-*`, `constraints`, `model`, `exchange`, `production`, `kernel`, `mtext`, `fields`, `iso286`, `unicode-bidi`, `dynamic-blocks`, `source-document`, `api-client`, `io-worker`. Standalone `Axion.html` **~1.914 MB** офлайн.
- `tests/`: **118** top-level; `tests/core` **126** pytest; total **`1848 passed`, `0 failed`, `103` suites**.
- `docs/` 15+; `docs/FORMATS`, `API`, `ARCHITECTURE`, `MIGRATION`, `WORKSPACES`, `SKETCH-*`; `changelog.md`; `AXION_NEXT.md`; `AXION_MIGRATION.md`.
- `third_party/bidi-shaper` vendored. `build-info.json`, `VERIFICATION.md`, `SHA256SUMS`, `build.py`, `verify.py`, `quality.py`, `update_manifest`, `stage_site`, CI.

### 1.2 Архитектура (как есть)
- **Native formats default.** `.axprt/.axasm/.axdrw` ZIP `manifest.json`+`document.json`+optional `thumbnail.png`, `format="axion"`, `schemaVersion=1`, `unknown fields ignored`, `UnsupportedSchemaError`, 64 MiB compressed. `web/src/native-format.js` builds/reads; `App.saveNative`→native extension; `save-legacy`→`.kcad`; `.kcad` v1-4 `migrate_kcad` `format="kestrel-cad"` + `data.legacy`. Open `.axprt/.axasm/.axdrw`.
- **Version single source `pyproject.toml`.** `axion.__version__`, `GET /api/health`, `window.AXION_VERSION` build injection `tools/build.py`, **Help ▸ About**; no `1.0.0`.
- **Sketch.** `axion.core.sketch` `Sketch`,`SketchEntity`, bounded LM solver, `SketchSession`; JS `PartSketchMode` + `part-sketch-*`; `sketch.start/finish/edit`; `{type:'sketch'}` construction feature; `finishSketchRecompute` + `markProfileMissing`; consumed sketches visible+referenced; **full rendering in sketch mode**; Finish ribbon+right-click+F6.
- **Command line hidden default.** `#command-dock hidden`; `toggle-command-line`; persisted; `K.Commands`/`/api/command`/`Ctrl+K` intact.
- **Timeline separate movable vertical panel.** `#timeline` in `#workbench`; `toggle-timeline`; `dock-left/right/bottom`; `timelineLayout` persisted; `.timeline-resizer`; collapse; sync; IDs preserved.
- **Context-sensitive tabs + HELP.** Part/Drawing/Assembly + HELP; File▸New Drawing/Part/Assembly; no legacy; `W`.
- **Assemblies.** `AssemblyDocument` components `path` relative POSIX; `_check_relative_path`; duplicate-id; constraint-ref; `resolve_paths`/`normalize_paths`; `.axasm` `load_assembly`/`save_assembly_document`; broken-link; `ASSEMBLY_CONSTRAINT_TYPES=23`; `SpatialConstraints`; `assembly-*`; **insert `.axprt` by reference** `insert-component`.
- **Servers.** `tools.serve.py`, `python -m axion.server.app`; `X-Axion-Client`; local-only; `resolve_file`; `subprocess(shell=False)`. **`app.py` percent-encoding gap §4.1**.
- **Core→kernel.** optional OCCT; honest `KernelUnavailable`; transitional `tools` §4.5; real OCCT HLR `views.hlr_project`; `view.project` simple.
- **Safe evaluators.** no `eval`/`new Function` production; `evaluate`; `tools.kernel num`; `apply-source`. **`evaluate` arithmetic uncaught §4.3**.

### 1.3 Что запускалось
- `git status` clean; `git log`. `python tools/verify.py` → **`RESULT 1848 passed; 0 failed across 103 suites`**; `python -m pytest tests/core -q` → **126**; `tools.quality.require_verified` → `OK 1848 0 103`.
- `Axion.html` rebuilt. `build-info status=passed`. `webgpu_hardware_verified=false`, `native_dwg_codec_verified=false`.
- scan `eval(`/`exec(`/`os.system`/`pickle`/`shell=True`/`new Function`/`document.write`; invalid UTF-8; mojibake; `X-Kestrel`; broken docs links; `TODO`.
- **Not claimed:** full browser/GPU live beyond suites; wheel self-containment §4.5; real DWG; OCCT geometry; Python matrix; full XSS. Honest boundary.

---

## 2. Архитектура: сильное / риски

### Что хорошо
- Clean `axion.core`; honest optional kernel; safe expression; non-destructive `.kcad`; `schemaVersion`; `unknown`; native container; client+core packaging.
- local-only hardening; one dispatcher; `K.Commands.next`; registered modules.
- `AXION_NEXT` delivered; version single source; native default; contextual UI; `SketchSession`; `SketchMode`; `Sketch→Feature`; timeline panel; `insert-component`; assembly paths.
- Reproducible build + source-bound verify; `require_verified`; fresh reports; `SHA`; pinned CI; `VERIFICATION` honesty.
- No `eval`/`new Function`, `shell=True`, `pickle`, `os.system`, CDN, npm-runtime; `esc()`.
- No mojibake in current `app.js`/`commands-base.js`; `PART-MODELING` `\x07` gone.

### Риски
- `app.js` ~4.9k; `commands-base`; `kernel.js`/`exchange.js`/`production.js` large.
- `app.py` vs `serve.py` divergence incl §4.1; manual security sync; docs «same API».
- `axion.core`→`tools`; `geometry/` empty; kernel transitional; packaging.
- thin-client vs reality; duplicated solvers JS/Python; `.kcad`.
- `hatch-screenshot`; `core.test.js` side effects; `part-sweep-loft`; `SHA256SUMS`; `gpu`/`native_dwg`.
- `UnicodeDecodeError`→500; `except Exception→500`; temp; arbitrary path; `NaN`.
- `X-Kestrel` docs; `KestrelCAD` default; phase; intentional `kestrel-cad`/`KESTREL_EVAL_`.
- `requires-python>=3.10`; verify 3.14.8.

---

## 3. Качество верификации

**Сильные:** `verify.py`; fresh reports; `check=True`; `fingerprint`; `reports`; `standalone_sha256`; `total_passed`; `status`; `require_verified`; `quality.test.py`; `gpu` honest; `native_dwg=false`; `webgpu=false`; `part-sweep-loft` in full verify; `exchange-fidelity`; `unicode`; `kernel`/`part-*`/`spatial`/`acis`/`native-*`; added `native-format`, `version`, `assembly-paths`, `sketch-session`, `native-frontend`.
**Слепые:** `part-sweep-loft` skipped→green; `core.test.js` writes `examples/`; `SHA256SUMS`; `hatch-screenshot` `new Function`+slicing; `gpu`/`webgpu`/`native_dwg`; `docs`/`examples`/`previews` not all fingerprinted; `SHA256SUMS` not require_verified; `UnicodeDecodeError→500`; `except Exception→500`; base64 heuristic; `nan`; Python matrix; `X-Kestrel` docs; intentional legacy. (§4.9/4.10)

---

## 4. Найденные проблемы по приоритетам

P0 none. **P1 security / P1/P2 robustness / P2 correctness-architecture / P3 quality.**

### 4.1 [P1] Hidden-path percent-encoding — `axion.server.app`
`security.resolve_file` `(root/relative).resolve()` + `startswith('.')`; called `urlsplit(self.path).path.lstrip('/')`. `SimpleHTTPRequestHandler.translate_path` `urllib.parse.unquote`, filters `..`, not hidden. `/%2egit/config`, `/%2Egit%2fconfig`, `/%2evenv/pyvenv.cfg`, `/%2egithub/...`→200. `tools.serve.py` post-checks `super().translate_path`. Not traversal-outside-root; hidden local files. docs `Hidden paths not served`. **Rec:** check decoded path; post-verify `super().translate_path`, `is_relative_to`, hidden; reuse `serve.py`; test `%2e`/`%2f`. Not changed. (Unchanged.)

### 4.2 [P1/P2] ZIP bomb: compressed limit, not uncompressed
`common.MAX_FILE_BYTES=64MiB`, `st_size`. `_read_json` `archive.read`. No `file_size`, `compress_size`, count, sum. `thumbnail` before `_check_thumbnail`. ~1000×. `json.loads` `NaN`. **Rec:** `infolist` `file_size`, sum, cap count, `read(MAX+1)`, `parse_constant`, `_check_thumbnail` first. (Unchanged.)

### 4.3 [P2] `evaluate()` contract `ValidationError`
`solver.evaluate` no `try` around `/`,`^`; `_finite` after. `1/0`→`ZeroDivisionError`; `0^-1`→`ZeroDivisionError`; `2^99999`→`OverflowError`. `solve` not catch. **Rec:** `try/except (ZeroDivisionError,OverflowError,ValueError)`→`ValidationError`; `math.pow`. (Unchanged.)

### 4.4 [P2] `.kcad` `UnicodeDecodeError`→not `FormatError`
`kcad._read_source` `bytes.decode`/`read_text`; `formats.load` calls `migrate_kcad` before `BadZipFile`; `Api.open` catches `AxionError` not `UnicodeDecodeError`. `.kcad` invalid UTF-8→500. `.axprt` `_read_json` `except (UnicodeDecodeError,JSONDecodeError)→FormatError`. **Rec:** `except UnicodeDecodeError→FormatError`. (Unchanged.)

### 4.5 [P2] `axion.core`→`tools/`; not packaged; `geometry/` empty
`kernel._tool` `importlib` `_tools_on_path(ROOT/tools)`; `rebuild_part`→`tools.part_model`; `section`→`tools.kernel`; `views`. `pyproject include=["axion*"]`. `geometry/__init__` docstring only. kernel-фичи need source checkout + CadQuery. `ARCHITECTURE` "core vs transitional". **Rec:** move workers `axion.*`, package-data, remove `tools` hack, fill `geometry`, honest wheel. (Unchanged.)

### 4.6 [P2] Kestrel branding + doc/code conflicts
- `stage_site.py` default `wieslawsoltes/KestrelCAD`. 
- `X-Kestrel-Client` in `docs/API.md`, `docs/DRAWING-ASSEMBLY-ANALYSIS.md`; code only `X-Axion-Client`; changelog removed. 
- `ARCHITECTURE` phase; `kernel.py` Phase 4; `TODO` none. 
- **Intentional (not bug):** `kestrel-cad`, `KESTREL_EVAL_`, `Kestrel CAD→Axion`, upstream fork `wieslawsoltes/KestrelCAD`. 
- **Our version work** removed `1.0.0`; `pyproject` source. 

### 4.7 [P3] `view.project` `DIRECTIONS`, `_numbers`, face-index, `json NaN`
`kernel.DIRECTIONS` `bottom==top`,`back==front`,`left==right`,`iso==top`; no mirror; `_numbers` no `isfinite`; `i<len` no `0<=`; `json.dumps` `NaN`. `views.DIRECTIONS`/`hlr_project`. honest "simple". (Unchanged.)

### 4.8 [P3] Robustness
- `DocumentStore.open` `mkdtemp` + `unlink(file)` not `shutil.rmtree`. 
- `document.open/save` arbitrary `Path`; local-only + `X-Axion-Client`; `save` `mkdir`. 
- `Api.post except Exception→500` `str(error)[:500]`; `ValidationError/TypeError→500`; `UnicodeDecodeError→500`. 
- `kcad._base_kwargs` `name=str`; units later `UNITS`. 
- thumbnail PNG signature + size, not dimensions. `docs/FORMATS 256/512`. 
- `json NaN`. `_resolve_output_path`. `reject_reason`. `serve.py`. (Unchanged.)

### 4.9 [P3] Test fragility
- `part-sweep-loft` skipped→green. 
- `core.test.js` writes `examples/*.kcad`,`*.dxf`. 
- `hatch-screenshot` `new Function`, source slicing. 
- `gpu`/`webgpu`/`native_dwg`. `SHA256SUMS`. `acis`/`kernel` CadQuery. Python matrix. (Unchanged.)

---

## 5. Документация и честность

- `FORMATS` native + `.kcad` + editor default. `API`. `ARCHITECTURE`. `MIGRATION`. `WORKSPACES`. `SKETCH-*`. `changelog`. `AXION_NEXT`. `AXION_MIGRATION`.
- `AXION_NEXT` ```` ``` ```` trailing (we didn't alter content). 
- **Fixed since 03.12.2026:** mojibake `app.js`/`commands-base`, `split(' · ')`, `[·]`, `\x07`, `1.0.0`, `Kestrel` code ns. 
- **Remaining doc/code:** `X-Kestrel-Client` docs; `KestrelCAD` default; phase; `ARCHITECTURE`; `FORMATS thumbnail`; `API same security`; `core/tools`. 
- **Intentional:** `kestrel-cad`; `KESTREL_EVAL_`; `Axion.html`; `axion.*`; upstream. no broken links.
- Version `pyproject`→`axion.__version__`→`/api/health`→`window.AXION_VERSION`. **About** `pyproject`.

---

## 6. Лицензии и третьи стороны
MIT. `THIRD-PARTY-NOTICES.md` incomplete. `third_party/bidi-shaper` MIT + Unicode (manifest); `iso286.js` port `weiniuyun/fit-calculator` ISO 286; InventCraft; optional GNU LibreDWG `shell=False`, not bundled; CadQuery/OCCT `requirements-kernel.txt`. **Rec:** complete. (Unchanged.)

---

## 7. Проверки: команды + результаты (этот аудит)
- `git status --short` clean. `git rev-parse --short HEAD` `09a1af3`.
- `python tools/verify.py` → **`RESULT 1848 passed; 0 failed across 103 suites.`** 
- `python -m pytest tests/core -q` → **`126 passed`.**
- `python -c ... require_verified` → **`OK 1848 0 103`.**
- `Axion.html` rebuilt `~1,914,166` bytes; `window.AXION_VERSION="0.1.0"`, `__AXION_VERSION__` gone.
- mojibake scan `web/src/app.js`: `0`; `commands-base`: `0`; `PART-MODELING` `\x07=0`; `split(' · ')=3`, `[·]=1`.
- `ASSEMBLY_CONSTRAINT_TYPES=23`.
- no `X-Kestrel-Client` in `axion/`,`web`,`tools`,`security`; only docs/changelog/audit. 
- no `eval(`/`exec(`/`os.system`/`pickle`/`shell=True`/`new Function` production. 
- `axion.__version__=0.1.0`; `pyproject version=0.1.0`.
- **Not run:** full browser/GPU manually beyond suites; wheel `pip install .`; real DWG; OCCT verify; Python matrix. Honest.

---

## 8. Старые KestrelCAD-находки, сохранённые как решённые
`K.Commands`; `build_bom`; `DrawingView`+`hlr_project`+`section_view`; assembly TODO; `LibreDWG.7z`; `Kestrel-CAD.html→Axion.html`; `Kestrel→Axion`; `X-Kestrel→X-Axion` **in code**; `KESTREL_*→AXION_*`; `kestrel.*→axion.*`; broken docs→0; no dead code; `generate-bom`. **Retained intentional** `kestrel-cad`,`KESTREL_EVAL_`. **New** `AXION_NEXT` delivered.

---

## 9. Приоритизированные рекомендации (not applied; audit only)
1. **P1** app.py decoded hidden-path check (reuse `tools.serve`); test `%2e`. 
2. **P1/P2** ZIP `file_size`/sum/count + `read(MAX+1)` + `parse_constant`. 
3. **P2** `evaluate` `try→ValidationError`. 
4. **P2** `.kcad` `UnicodeDecodeError→FormatError`. 
5. **P2** `axion.core` kernel workers into `axion.*`; packaging; `geometry`; `ARCHITECTURE`. 
6. **P2** `X-Kestrel` docs; `KestrelCAD` default; phase; `X-Axion`. 
7. **P3** licenses. 
8. **P3** `view.project`; `_numbers` `isfinite`; `0<=face`; no `NaN`. 
9. **P3** temp `rmtree`; arbitrary path policy; `500`; `NaN`. 
10. **P3** test hygiene. 
11. **P3** app.js split; dedup solver. 
12. **Quality** no-mojibake CI; Python matrix. 

---

**Честное ограничение:** аудит read-only; не исправлял код. `verify.py` уже зелёный после реализации `AXION_NEXT`. Флаки `server.test.py`; `native_dwg=false`; `webgpu=false`; `app.py` P1; `evaluate` P2; etc. сохраняются. 
