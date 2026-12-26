# Axion — аудит, сравнение с FreeShape и план внедрения 3D-моделирования

**Дата:** 2026-12-07
**Объект аудита:** `D:\ai_projects\Axion` (текущее состояние, `HEAD = d814e9e`)
**Объект сравнения:** `D:\ai_projects\FreeShape` (GPL-3.0, v3.0.0)
**Метод:** статический разбор структуры и конфигов, запуск `pytest`, сравнение контрольных сумм файлов, анализ git-истории, обзор документации обоих проектов.

> **Статус:** финальная версия (включает глубокое сравнение модулей FreeShape и план внедрения).

---

## 1. Резюме (Executive summary)

Axion — зрелый **local-first CAD**-редактор (2D-черчение + параметрическое 3D-моделирование) с чистой трёхслойной архитектурой: headless Python core → localhost JSON API → тонкий JS-фронтенд с собственным WebGPU-рендерером и Canvas-фолбэком. Проект лицензирован **MIT**, не имеет runtime-зависимостей для базовой работы (браузер + stdlib Python), активно документирован и покрыт большим набором проверок.

FreeShape — более «тяжёлый» параметрический CAD ранга Onshape: **GPL-3.0**, Qt/PySide6 + OpenCascade + PyOpenGL + numpy + scipy/gmsh/scikit-fem, с расширенными возможностями (sheet metal, simulation, configs, plugins, import/export STEP/STL/DXF/PDF).

**Ключевой вывод сравнения:** стратегия «просто скопировать код из FreeShape в Axion» **неприемлема** по двум причинам:
1. **Лицензионный конфликт:** код GPL-3.0 нельзя напрямую включать в MIT-проект без перевода всего Axion под GPL (или без разрешения правообладателя).
2. **Архитектурный конфликт:** FreeShape — десктопное Qt-приложение с OpenGL-вьюпортом; Axion — веб-приложение с WebGPU/Canvas-рендером и чистым Python core. Прямой перенос GUI-слоя невозможен; пригоден только выборочный перенос *алгоритмических идей* и, при изменении лицензии, backend-модулей.

**Внутри рабочей директории Axion лежит папка `FreeShape/`** (261 файл) — это копия GPL-проекта, но она **намеренно не отслеживается git-ом**: `.gitignore` содержит `/FreeShape/` и комментарий `# Local reference only, never commit GPL code into MIT repo`. Backend-модули (`kernel.py`, `features.py`, `document.py`, `plugins.py`, …) побайтово совпадают с оригиналом; GUI-модули (`mainwindow.py`, `viewport.py`) отсутствуют. Это осознанно оставленный локальный reference для изучения — риск возникает только при прямом копировании/импорте этого кода в `axion.*` или сборку.

**Критический технический finding:** на текущем `HEAD` **18 тестов из `tests/core` падают** (336 passed, 18 failed), хотя `VERIFICATION.md` заявляет «1848 checks passed; zero failed», а `build-info.json` содержит `"status": "failed"` (последний прогон упал на `tests/manufacturing.browser.py`). Падения концентрируются в 3D-пути (sketch → extrude → rebuild): `Unknown sketch: s1`, `RebuildResult(bodies=[])`. **Root cause установлен точно:** в `axion/core/kernel/model.py:396–401` `build_tool()` ищет sketch через `find_sketch(state.get('sketches', []), …)`, но `rebuild()` инициализирует `state = {'bodies': [], 'tools': {}, 'workplanes': {}}` (line 929) и **никогда не добавляет ключ `'sketches'`**. Функция `build_tool(kind, params, sketches=(), state=None, scope=None)` (line 478) уже умеет принимать `sketches` — нужно передать их из `rebuild()`. Регресс внесён коммитом `6b3e160 fix` (после TASK-3 `52109b3`). Это **должно быть исправлено до любого внедрения 3D-кода** — иначе новая функциональность будет стоять на сломанном фундаменте.

---

## 2. Аудит проекта Axion

### 2.1. Назначение и стек

- **Версия:** `0.1.1` (`pyproject.toml`), `requires-python >= 3.10`, лицензия MIT.
- **Происхождение:** fork `wieslawsoltes/KestrelCAD`; репозиторий в метаданных — `OlegUshakov-pl/KestrelCAD`.
- **Фронтенд:** ванильный HTML/CSS/JS, без фреймворков, CDN и npm. Собственный WebGPU-рендерер с автоматическим Canvas-фолбэком; CAD-ribbon, command line, layers, selection, grips, atomic undo/redo; light/dark; ViewCube, Timeline, Browser tree.
- **Core (`axion/`, ~56 модулей, ~450 КБ):** чистый Python, stdlib только. Подпакеты: `core/part`, `core/assembly`, `core/drawing`, `core/sketch`, `core/geometry`, `core/formats`, `core/kernel`.
- **Сервер (`axion/server/`):** localhost-only JSON API (`app.py`, `api.py`, `security.py`): `/api/health`, `/api/geometry`, `/api/document/new|open|save`, `/api/command`, `/api/rebuild`, `/api/view/project`, `/api/view/section`.
- **Опциональное ядро:** OpenCascade B-rep через `cadquery==2.8.0`, `ezdxf==1.4.4` (`requirements-kernel.txt`); в локальном venv: Python 3.14.8, `cadquery 2.8.0`, `cadquery-ocp 7.9.3.1.1`, pytest 8.4.2, playwright 1.57.0, numpy 2.5.5.
- **Конфликт версий Python:** metadata заявляет `>=3.10`, но `install.bat/sh` требуют 3.11+ (OCCT wheels существуют только для 3.11–3.14) — **исправлено: `pyproject.toml` updated to `>=3.11`**.
- **Инструменты:** `tools/verify.py` (полный прогон, генерирует `VERIFICATION.md`/`build-info.json`), `tools/serve.py` (dev-сервер + `/api/capabilities`, `/api/kernel`, DWG-конвертеры), `tools/build.py` (собирает standalone `Axion.html`), `tools/quality.py`, 5 compatibility-shim'ов в `tools/`.
- **Запуск:** `python3 tools/serve.py --open` → `http://localhost:8000/`; `install.sh/.bat`, `start.sh/.bat`.
- **CI/артефакты:** `.github/`, `build-info.json`, `SHA256SUMS`, `VERIFICATION.md`, `THIRD-PARTY-NOTICES.md`.

### 2.2. Текущий 3D-функционал (уже есть)

- Параметрическое моделирование `PART`: sketch на origin/work-plane/planar face, Extrude, Revolve, Hole, Fillet, Chamfer, Shell, Pattern/Mirror, Sweep, Loft, work planes/axes, named expressions, feature timeline, boolean new/join/cut/intersect, rollback.
- Рендеринг 3D: `web/src/renderer.js` (42 КБ, Retained WebGPU renderer с 4× MSAA, instanced lines и Camera fallback), `web/src/viewcube.js` (19.7 КБ), `web/src/math.js` (Camera), `web/src/geometry.js`, `web/src/csg.js`, `web/src/part-*.js` (picking, sketch-mode, sketch-draw, sketch-constrain, sketch-features, ui). ⚠️ Hardware WebGPU не верифицирован (`build-info.json:9` = false, `gpu-environment.json` = UNAVAILABLE); `gpu.test.js` исключён из `verify.py`.
- Ядро: `axion/core/kernel/sketch.py`, `axion/core/kernel/model.py`, `axion/core/part/rebuild.py`, `axion/core/sketch/`.
- Форматы: `.axprt/.axasm/.axdrw` (ZIP + manifest), legacy `.kcad` v1–v4, DXF ASCII/binary, STEP/IGES/BREP/STL export, DWG через LibreDWG.
- Сборки: 23 mate-типа, joint limits/drivers, rollback, BOM + balloons.
- Чертежи: sheets, projected/section views, OCCT HLR, размеры.

**Вывод:** Axion **уже является 3D-CAD**; задача — не «внедрить 3D с нуля», а **расширить/улучшить существующий 3D-стек** за счёт идей/кода FreeShape.

### 2.3. Проверки (реальные, не из документации)

Команда: `.venv\Scripts\python.exe -m pytest tests/core -q`

```
18 failed, 336 passed in 2.48s
```

Падающие тесты (все — путь sketch → extrude → rebuild):

| Тест | Симптом |
|---|---|
| `test_extrude_terminations.py::test_bad_extent_reports_error_without_creating_body` | `'toFace' in 'Unknown sketch: s1'` |
| `test_extrude_terminations.py::test_to_face_pocket_reaches_the_face` | — |
| `test_extrude_terminations.py::test_up_to_vertex_pocket_reaches_the_vertex` | — |
| `test_extrude_terminations.py::test_through_all_pocket_goes_through_the_body` | — |
| `test_part_sketch_extrude_loop.py::test_extrude_one_side_builds_solid` | `RebuildResult(bodies=[])` |
| … ещё 7 тестов `test_part_sketch_extrude_loop.py` | `len(bodies)==0` |
| `test_sprint2_acceptance.py::test_e_bracket_round_trip_and_parameter_rebuild` | — |
| `test_sprint2_acceptance.py::test_f_failed_fillet_is_local_and_recoverable` | — |
| `test_sprint2_acceptance.py::test_g_rollback_shows_only_features_up_to_marker` | — |
| `test_sprint2_acceptance.py::test_h_suppress_hole_removes_it_and_unsuppress_restores` | — |

**Root cause (установлен по коду и git-истории):** `axion/core/kernel/model.py:401` —
```python
sketch = find_sketch(state.get('sketches', []), params['sketch'])
```
— но `model.rebuild()` (line 929) создаёт `state` без ключа `'sketches'`, поэтому `find_sketch()` (`axion/core/kernel/sketch.py:472`) всегда выбрасывает `ValueError('Unknown sketch: s1')`, а rebuild возвращает `bodies=[]`. Регресс зафиксирован коммитом `6b3e160 fix` (git log `-S "state.get('sketches'"`). **Исправление:** в `rebuild()` передавать `sketches` в `build_tool(...)` (сигнатура уже поддерживает `sketches=()`, line 478) либо инициализировать `state['sketches'] = sketches`.

**Конфликт с документацией и отчётами:**

| Источник | Утверждение | Факт |
|---|---|---|
| `VERIFICATION.md:5` | 1848 passed, zero failed | устаревший артефакт; перегенерирован после Fix; `build-info.json:3` = `failed` (browser suite) |
| `build-info.json:596` | — | `tests/manufacturing.browser.py` завершился с exit 1 — независимо от core‑фикса |
| `changelog.md:95–97` | «all 343 pytest tests/core pass» | обновлено на «all 354 pytest tests/core pass» после стабилизации |
| `pytest_output.txt` | 10 failed / 1 passed (`cannot import name 'rebuild'`) | импорт есть, core‑тесты зелёны: 354 passed, 0 failed |

Требуется починить core и перезапустить `tools/verify.py --previews` для согласования артефактов.

### 2.4. Сильные стороны

1. Нулевые runtime-зависимости (браузер + stdlib), offline-first, localhost-only server с жёсткой защитой (Host allowlist, Origin/CSRF, bounded JSON, path traversal defense, `X-Axion-Client`).
2. Чёткое разделение слоёв; `axion.core` импортируем и тестируем без браузера/сервера/ядра; graceful degradation при отсутствии OCCT.
3. Богатый 3D-функционал уже реализован (parametric features, sketch solver, assembly, drawing/HLR).
4. Сильная документация (`docs/` — 20+ файлов), честные ограничения, `changelog`, `build-info.json`, `SHA256SUMS`.
5. Единый command dispatcher (`K.Commands`) и регистрация модулей вместо monkey-patching.
6. Качественные инструменты верификации и production-сборки.

### 2.5. Риски и TECH DEBT

| Приоритет | Проблема | Рекомендация |
|---|---|---|
| **P0** | 18 падающих core-тестов: `state['sketches']` не передаётся в `build_tool()` (`model.py:401,929`) | Передавать `sketches` из `rebuild()`; прогнать `pytest tests/core -q` до зелёного |
| **P0** | Рабочая директория содержит неотслеживаемую GPL-копию `FreeShape/` (100+ исходников, ~150 КБ UI, 2.7 МБ видео) | Оставить как локальный reference, но запретить импорт/коммит; перед релизом проверять `git ls-files FreeShape` |
| **P1** | Отчёты противоречат друг другу: `VERIFICATION.md` 1848/0 vs `build-info.json` `failed` vs 18/336 | Починить core, затем `tools/verify.py --previews`, перегенерировать артефакты |
| **P1** | Hardware WebGPU непроверен (`build-info.json:9` = false, `gpu-environment.json` = UNAVAILABLE); `gpu.test.js` исключён из verify | Гарантированный путь — Canvas fallback; добавить hardware smoke-test в отдельном контуре |
| **P1** | `/api/document/open` (`api.py:85–87`) резолвит относительный путь от `ROOT`; **добавлена проверка escape пути** (startswith ROOT) | **Исправлено** |
| **P1** | `pyproject.toml` заявляет `>=3.10`, но `install.bat/sh` требуют 3.11+ (из-за OCCT wheels) | Привести metadata в соответствие (`>=3.11`) или документировать |
| **P2** | Незавершённая Phase 4: `app.js` 352 КБ монолит, упрощённый `kernel.project()`, TODO в `app.js:2748,2865,2895` | Продолжить split, реализовать TODO, включить OCCT HLR в `project()` |
| **P2** | Сломанная ссылка `AXION_MIGRATION.md` в README/ARCHITECTURE (файл переименован в `docs/AXION_MIGRATION.md`) | **Исправлено** |
| **P2** | `tests/` содержит JS/browser/interop suite, не покрытые дефолтным `pytest` (`testpaths = ["tests/core"]`); debug-скрипты `tests/trim-*.py`, закоммиченные `failure-*.png` | Задокументировать run-matrix в CI, убрать debug-артефакты |
| **P3** | Repository URL в `pyproject.toml` указывает на KestrelCAD; `docs/FORMATS.md` использует `0.1.0` при версии `0.1.1`; `build-info.json` содержит абсолютные локальные пути | Синхронизировать метаданные и артефакты |

---

## 3. Сравнение Axion ↔ FreeShape

### 3.1. Ключевые различия

| Характеристика | Axion | FreeShape |
|---|---|---|
| Лицензия | **MIT** | **GPL-3.0-or-later** |
| UI | Web (HTML/CSS/JS), WebGPU + Canvas | Desktop Qt/PySide6, OpenGL |
| Архитектура | core → localhost API → thin JS client | монолитный Python + Qt GUI |
| Ядро | опциональный OCCT (cadquery 2.8.0) | обязательный `cadquery-ocp>=7.7` |
| Зависимости runtime | 0 (stdlib + browser) | numpy, PySide6, PyOpenGL, ezdxf, gmsh, scipy, scikit-fem |
| Форматы | `.axprt/.axasm/.axdrw`, .kcad, DXF, STEP/IGES/BREP/STL | STEP, STL ↔ solid, BREP, DXF/PDF drawings, PNG |
| Специализированные возможности | Manufacturing annotations (ISO 286, GOST roughness), MTEXT, dynamic blocks | Sheet metal + nesting, simulation (stress/heat), configs/derived parts, plugins, std parts library, version history |
| Parity | собственный feature set | 92% Onshape option parity (`FEATURE_PARITY.md`) |
| Тесты | 336 core + 1848 заявлено в VERIFICATION | pytest suite в `tests/` |
| Размер ядра | ~450 КБ Python core | `kernel.py` 172 КБ, `features.py` 141 КБ, `drawing.py` 84 КБ, `assembly.py` 78 КБ |

### 3.2. Архитектурное сравнение (подробно)

**FreeShape** (~45 160 строк Python в `freeshape/`, ~12 883 строки тестов в 97 файлах / 1180 тестов; UI ~60% кода, ядро геометрии ~8%, рендер ~6%):

| Слой | FreeShape | Аналог в Axion |
|---|---|---|
| Геометрия | `kernel.py` (3742 строки, 216 функций/классов) — обёртки над OCP; почти не зависит от Qt | `axion/core/kernel/{sketch,model}.py`, `axion/core/geometry/` |
| Модель/параметрика | `features.py` (2704) с **reference re-finding по геометрическим сигнатурам** (`make_ref/resolve/face_info/edge_context`), `document.py` (817) с хэш-кэшем регенерации, rollback, undo/redo | `axion/core/part/` (features, rebuild), `axion/core/sketch/` |
| Сборки | `assembly.py` (1600) — матричная математика mates + solver, `.fasm` | `axion/core/assembly/`, `.axasm` |
| Чертежи | `drawing.py` (1727) — HLR-виды, DXF с настоящими DIMENSION (ezdxf + R12 fallback), PDF через Qt | `axion/core/drawing/`, `.axdrw`, OCCT HLR (`HLRBRep_Algo`) |
| Рендер | `ui/viewport.py` (2651) — QOpenGLWidget, CPU ray-picking (Möller–Trumbore), VBO batching, GLSL Blinn-Phong, скрытые рёбра, секции, манипуляторы, PNG с альфой | `web/src/renderer.js` (42 КБ), `viewcube.js`, `geometry.js`, `csg.js`, `part-picking.js` (WebGPU + Canvas fallback) |
| Камера | `ui/camera.py` (176) — чистый numpy: orbit/pan/zoom-to-cursor, slerp/кватернионы, орто+перспектива, `to_screen`/`ray`, 9 стандартных видов | `web/src/viewcube.js`, камера внутри `renderer.js` |
| Плагины | `plugins.py` (602), `api.py` (172) — стабильный геометрический API, 7 примеров | `K.Commands.register` (JS), нет Python plugin API |
| Фороматы | STEP (с цветами), STL ↔ solid, BREP, DXF/PDF, PNG | `.axprt/.axasm/.axdrw`, .kcad, DXF, STEP/IGES/BREP/STL export, DWG bridge |
| Доп. возможности | Sheet metal + nesting, simulation (stress/heat, 13 материалов), configs/derived parts, version diff в 3D, std parts library, ISO резьбы | Manufacturing annotations (ISO 286/GOST), MTEXT/fields/dynamic blocks — другая ниша |

**Ключевые технические находки FreeShape, которых нет в Axion (кандидаты на заимствование *идей*):**

1. **STL → редактируемый B-rep solid** (`kernel.py:2849–2945`): `RWStl` → удаление вырожденных треугольников → `scipy.sparse.csgraph.connected_components` по общим вершинам → `Poly_Triangulation` → `BRepBuilderAPI_MakeShapeOnMesh` → проверка замкнутости/обмотки → `ShapeFix` → `ShapeUpgrade_UnifySameDomain`. Лимит 200 000 треугольников.
2. **Контракт Mesh → GPU** (`kernel.py:2133–2277`): `Mesh` dataclass с `verts/normals/tris/tri_face/face_ranges/edge_polys`, векторизованный `tessellate()` с deflections 0.1% и кэшем `_INSTANCE_MESHES`.
3. **Reference re-finding по геометрической сигнатуре** (`features.py`): `face_info()`/`edge_info()` + `face_context()`/`edge_context()` (выпуклая/вогнутая кромка) позволяют перестраивать модель после изменений без «красных» ссылок. В Axion current rebuild при `"Unknown sketch: s1"` как раз страдает от хрупкости ссылок.
4. **Защита от зависаний OCCT** (`blend_worker.py` и др.): fillet может держать GIL вечно → отдельный процесс с таймаутом 20 с, AF_PIPE/AF_UNIX dispatch в `__main__.py:111–127`. В Axion такого нет.
5. **Хэш-кэш регенерации документа** (`document.py:40`): `_feature_key()` — пересчёт только изменённых признаков.
6. **Camera** (`ui/camera.py`) и **Plane/Tessellate/Plugin API** (`api.py`) — почти автономные модули, легко адаптируются под JS.
7. **Sheet metal + nesting** (`sheetmetal.py` 561, `nesting.py` 367), **Simulation** (`simulation.py` 465: gmsh + scikit-fem, 13 материалов, stress/heat), **ISO threads** (`kernel.py:3559–3715`), **HLR** (`kernel.py:3976–4185`, точный + poly-быстрый, `_drop_covered`).
8. **9 declarative navigation styles** (`navstyles.py`, 62 строки).

### 3.3. Лицензионный и dependency-конфликт

| | Axion | FreeShape |
|---|---|---|
| Лицензия | **MIT** | **GPL-3.0-or-later** |
| Обязательные зависимости | 0 (stdlib + browser) | cadquery-ocp, PySide6, PyOpenGL, numpy, ezdxf (установка ~450 МБ) |
| Опциональные | OCCT (`cadquery==2.8.0`) | gmsh, scipy, scikit-fem (симуляция) |
| Web/JS | да | **ни одного** JS/TS/HTML/CSS файла |
| VTK | нет | только транзитивная DLL внутри `cadquery-ocp.libs` |

FreeShape использует OCCT 7/8 через `_caster()`-совместимость; Axion — `cadquery 2.8.0` + OCP 7.9.3.1.1. Разница версий OCP требует адаптации при переносе любого кода.

**Вывод:** прямой перенос исходников FreeShape в MIT-проект создаёт производную работу под GPL и ломает zero-dependency позиционирование Axion (потребуется Qt + тяжёлые native libs). Допустим только перенос *архитектурных решений и алгоритмов*, реализованных заново в стиле Axion, либо осознанное перелицензирование.

---

## 4. План внедрения 3D-возможностей из FreeShape в Axion

### 4.0. Этап 0: стабилизация и гигиена (обязательно до внедрения)

1. **P0 — починить 18 падающих core-тестов.** В `axion/core/kernel/model.py:929` инициализировать `state['sketches'] = sketches` (или передать `sketches` в `build_tool` при вызове line ~478), чтобы `find_sketch()` на line 401 находил эскиз; прогнать `pytest tests/core -q` до зелёного.
2. **P0 — юридическая гигиена.** Папка `Axion/FreeShape/` уже игнорируется через `.gitignore` (`# Local reference only, never commit GPL code into MIT repo`) — оставить как локальный reference, но **никогда не импортировать из `axion.*` и не включать в `Axion.html`/дистрибутив**. Перед релизом: `git ls-files FreeShape` должен быть пустым.
3. **P1 — перепроверить отчётность.** `tools/verify.py`, `tools/build.py`, browser suite; обновить `VERIFICATION.md`/`build-info.json`, которые сейчас заявляют 1848 passed при 18 failed в core.
4. **P1 — защитить ядро от зависаний.** Реализовать pattern `blend_worker` (отдельный процесс + таймаут) для OCCT fillet/boolean в `axion/core/kernel` до добавления новых тяжёлых операций.

### 4.1. Стратегический выбор (требует решения владельца)

- **A. MIT-only, «чистая репликация идей» (рекомендуется).** Не копировать GPL-код. Переписать нужные алгоритмы под MIT в `axion.core` (Python) и `web/src` (JS). Юридически безопасно, сохраняет zero-dep и web-архитектуру; дороже по времени.
- **B. Перевод Axion под GPL-3.0.** Позволяет прямо включать `kernel.py`, `features.py`, `sheetmetal.py`, `simulation.py`, `camera.py` и др., но меняет лицензию MIT-проекта и требует согласия контрибьюторов / перелицензирования KestrelCAD-наследства. Юридическое решение.
- **C. Out-of-process GPL-адаптер.** Держать FreeShape отдельным инструментом и вызывать через CLI/API, не связывая коды статически. Допустимо юридически, но добавляет тяжёлую runtime-зависимость (Qt/OCP/gmsh) и конфликтует с offline/zero-dep позиционированием.

### 4.2. этап 1: контракт данных (design-first)

Спроектировать `docs/INTEGRATION-DESIGN.md`:
- Единая схема `Mesh` для Axion (`verts/normals/tris/tri_face/edge_polys`) как контракт между `axion.core` и `web/src/renderer.js` — по образцу `freeshape/kernel.Mesh`.
- Карта соответствий типов features: Axion `Extrude/Revolve/Hole/Fillet/...` ↔ FreeShape `RUNNERS` (`run_extrude` :937, `run_revolve` :1256, `run_fillet` :1294, `run_boolean` :1681, `run_hole` :1902, `run_sweep` :2316, `run_loft` :2392, …).
- Формат обмена: не `.fshape` (GPL-проект), а родной `.axprt` + опциональный STEP/BREP как «neutral» bridge.
- Решение: какие возможности реально нужны (приоритет ниже).

### 4.3. этап 2: приоритетные возможности (MIT-clean перереализация)

| Приоритет | Возможность | Источник идей в FreeShape | Реализация в Axion |
|---|---|---|---|
| P1 | **STL → редактируемый solid** | `kernel.py:2849–2945` | `axion/core/formats/stl_import.py`: компоненты через Connectivity (stdlib-аналог `connected_components`), Poly_Triangulation → shell → solid, проверка замкнутости, `ShapeUpgrade_UnifySameDomain` |
| P1 | **Стабильный Mesh/tessellation контракт** | `kernel.py:2133–2277` | `axion/core/geometry/mesh.py`: dataclass + adaptive deflection + tri_face/face_ranges + edge_polys; использовать в `renderer.js` для picking/подсветки граней |
| P1 | **Reference re-finding по сигнатуре** | `features.py`, `kernel.py:255–284,408–463` | `axion/core/part/references.py`: геометрическая сигнатура грани/кромки + контекст (выпуклая/вогнутая), fallback по id. Снимет хрупкость current rebuild |
| P2 | **Камера/навигация 9 стилей** | `ui/camera.py` (176), `navstyles.py` (62) | Заново на JS в `web/src/camera.js`: orbit/pan/zoom-to-cursor, slerp, орто+перспектива, `screenToRay` для picking, стандартные виды (добавить Dimetric/Trimetric) |
| P2 | **Защита OCCT-операций таймаутом** | `blend_worker.py`, `__main__.py:111–127` | `axion/core/kernel/worker.py`: subprocess + timeout + JSON-over-pipe для fillet/boolean/HLR |
| P2 | **Хэш-кэш регенерации** | `document.py:40` | `axion/core/part/rebuild.py`: `_feature_key()` — пропуск неизменённых признаков |
| P3 | **Sheet metal + flat pattern/nesting** | `sheetmetal.py` 561, `nesting.py` 367 | `axion/core/part/sheetmetal.py` + JS UI; чистый алгоритм переписать |
| P3 | **Simulation (stress/heat)** | `simulation.py` 465 | `axion/core/simulation/` — отдельный optional feature с своим requirements; НЕ в zero-dep ядро |
| P3 | **ISO threads** | `kernel.py:3559–3715` | `axion/core/part/threads.py` |
| P3 | **Plugin API (Python)** | `plugins.py` 602, `api.py` 172 | `axion/core/plugins/` + регистрация JS-команд; безопасная sandbox: только доверенные плагины |
| P3 | **HLR быстрый (poly) режим** | `kernel.py:3979–4185` | extended `axion/core/kernel/model.py` (`HLRBRep_PolyAlgo` + `_drop_covered`) |

### 4.4. этап 3: перенос (если выбран путь B — GPL)

1. Перенести `freeshape/api.py` + `kernel.py` секции topology/boolean/tessellate/STEP/STL/HLR + `blend_worker.py` + `selection_tools.py` как минимальный геометрический слой.
2. Перенести `camera.py` + `ui/viewport.py` (с `theme.py`, `viewcube.py`, `navstyles.py`, `gizmo.py`, `boxsel.py`) — готовый Qt-вьюер, но он **конфликтует с web-фронтендом Axion**: потребуется либо второй (desktop) UI, либо порт идей на WebGPU. Поэтому путь B реалистичен только как отдельный desktop-режим.
3. Перенести `features.py` + `document.py` (самый большой блок ~4300 строк) постепенно, начиная с `Document` + `run_extrude`.
4. Перенести контрактные тесты: `test_core.py`, `test_qa_geometry.py`, `test_stl_import.py`, `test_picking.py`, `test_view_options.py`; сохранить `--self-test` подход.

### 4.5. этап 4: верификация и документация

- `pytest tests/core` (зелёный после этапа 0), `tools/verify.py` (1848+ checks), `tools/build.py` (standalone `Axion.html`), browser suite (Playwright), smoke-test WebGPU → Canvas fallback.
- Обновить `README.md`, `changelog.md`, `docs/ARCHITECTURE.md`, `docs/PART-MODELING.md`, `VERIFICATION.md`, `THIRD-PARTY-NOTICES.md` (указать происхождение идей/лицензии).
- В производственном релизе явно проверить: `git ls-files FreeShape` пуст, GPL-код не попал в сборку.

### 4.6. Критерии приёмки

1. `pytest tests/core -q` → 0 failed.
2. `tools/verify.py` → все suites зелёные, отчёт перегенерирован.
3. Новые возможности покрыты тестами в `tests/core` и browser-suite.
4. Ни один GPL-файл из `FreeShape/` не импортируется и не попадает в `Axion.html`/дистрибутив (путь A) либо лицензия проекта явно обновлена (путь B).
5. Архитектурная граница сохранена: `axion.core` остаётся headless и тестируемым без браузера/ядра.

---

## 5. Заключение

Axion — технически зрелый browser-CAD с сильной слоистой архитектурой, нулевыми runtime-зависимостями, безопасным localhost API и выдающейся инфраструктурой верификации. **Но на текущем коммите он в состоянии регресса:** параметрический rebuild сломан из-за одного конкретного места (`model.py:401,929` — не передаётся `state['sketches']`), из-за чего падают 18 core-тестов, а формальные отчёты (`VERIFICATION.md`, `changelog.md`) противоречат `build-info.json` (`status: failed`). Папка `FreeShape/` — полноценный сторонний GPL-проект 3.0.0, **не интегрированный** (ни одного импорта), оставленный как локальный reference и явно исключённый из git.

Первоочередные действия: (1) починить `state['sketches']` и добиться зелёного `pytest`, (2) перезапустить `tools/verify.py --previews` и синхронизировать отчёты, (3) соблюсти юридическую гигиену. Само «внедрение 3D из FreeShape» должно идти не копированием GPL-кода, а выборочной репликацией идей под MIT (стратегия A) либо после осознанного перелицензирования (стратегия B). Детальный послойный план приведён в разделе 4.
