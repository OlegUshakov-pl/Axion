# Аудит проекта Axion — 03.12.2026

**Объект:** репозиторий `D:\ai_projects\Axion`, ветка `main`, HEAD `3d24169`, Python 3.14.8 (`.venv`), Node v26.10.0.
**Метод:** статический разбор исходников, документации, тестов и CI; **частичный локальный прогон** (см. §1.3); **эмпирические воспроизведения** отдельных находок; сверка заявлений документации с кодом; проверка целостности артефактов верификации (`build-info.json`, `VERIFICATION.md`, `SHA256SUMS`, `Axion.html`, `tools.quality.require_verified`).
**Изменения в код не вносились; создан только этот файл.** Рабочее дерево было чистым до и после аудита. Временные файлы для воспроизведений создавались только в `C:\Users\tomso\AppData\Local\Temp\opencode`, не в репозитории.

> Примечание о честности: «прогон» ниже означает конкретно то, что я запустил сам; цифры «1839 проверок» взяты из **записанных и криптографически перепроверенных** артефактов `tools/verify.py`, а не из повторного полного запуска всего набора.

---

## 0. Резюме для принятия решения

**Axion — зрелая, хорошо задокументированная, локально-ориентированная CAD-система.** Фундамент силён: чистое ядро `axion.core`, честная модель «опциональное ядро OCCT/CadQuery», жёсткая local-only граница сервера, безопасный вычислитель выражений без `eval`, аккуратный формат нативных документов, воспроизводимая offline-сборка `Axion.html`, интеграция верификации с исходниками (fingerprint + SHA + перекрёстная сверка отчётов), почти полное отсутствие мёртвого кода и непокрытых `TODO`, **нет сломанных ссылок в документации**, нет `eval`/`new Function` в продакшен-JS и нет `shell=True`. Культура честности (`docs/FORMATS`, `docs/API`, `VERIFICATION.md`, `kernel.py`, `rebuild.py`, `constraints.py`, `stage_site.py`) заметна и редка.

**Нет блокирующих дефектов в реализации.** Записанная верификация зелёная (`status=passed`, `1839/0`, `require_verified` проходит на текущем дереве); собственный прогон `pytest tests/core` дал **114 passed**.

**Главные находки (приоритизированы в §4):**

1. **[P1, безопасность] Обход защиты скрытых файлов через percent-encoding** в одном из двух серверов — `axion.server.app`. `resolve_file` проверяет **недекодированный** путь, а `http.server.SimpleHTTPRequestHandler.translate_path` затем percent-декодирует. Эмпирически `/.git/config`→403, но `/%2egit/config`, `/%2Egit%2fconfig`, `/%2egit%2fHEAD`, `/%2evenv/pyvenv.cfg`, `/%2egithub/...`→**200**. Нарушает заявленную границу «Directory listings and hidden paths are not served» / «Hidden paths are not served». Сервер `tools/serve.py` (рекомендованный в README) **не** уязвим — проверяет вывод `translate_path`. Реальная эксплуатация сужена local-only + `Host`-allowlist + `Origin`-проверкой + `X-Axion-Client` (читающий только локальный процесс). §4.1.
2. **[P1/P2, робастность] ZIP-бомба в нативных форматах.** `formats/common.py:load` ограничивает **сжатый** размер файла 64 МиБ, но `_read_json` делает `archive.read(entry)` без ограничения **распакованного** размера; `thumbnail.png` читается целиком до проверки. Эмпирически ~49 КБ → 50 МБ и ~486 КБ → 500 МБ `document.json` загружаются. §4.2.
3. **[P2, корректность] `evaluate()` безопасного вычислителя выражений нарушает свой контракт.** Обещает `ValidationError`, но `1/0`→`ZeroDivisionError`, `0^-1`→`ZeroDivisionError`, `2^99999`→`OverflowError`. §4.3.
4. **[P2, корректность] `migrate_kcad`/`load` для `.kcad` не оборачивают `UnicodeDecodeError` в `FormatError`.** Невалидный UTF-8 в `.kcad` пробрасывает `UnicodeDecodeError` (→ HTTP 500 вместо 422). §4.4. (Ветка `.axprt` обрабатывает верно.)
5. **[P1-для-UX, КАЧЕСТВО] Массовая mojibake-кодировка в `web/src/app.js`.** 80+ строк с двойным-UTF-8-мусором (`Ă`,`‚`,`Â`,`„`,`â€`, `Ă˘â‚¬â€ť`, `\u0102…`). Файл валидный UTF-8, но **содержимое** испорчено; переносится в `Axion.html`. **Функциональные баги:** три места `c.alias.split(' Ă‚Â· ')` (разделитель в данных — `' · '`) ломают `commandSuggest`, **Tab-автодополнение команды** и клавишу `kbd` в палитре. Косметически в строках UI/комментариев/сообщении `Unknown input…`. §4.5. Плюс `docs/PART-MODELING.md:92` — `\x07`(BEL) вместо `a` в «assembly». `commands-base.js:492` — mojibake в строке лога.
6. **[P2, архитектура/упаковка] Ядро транзитивно зависит от `tools/`, которые не поставляются в wheel.** `axion.core.kernel` импортирует `part_model`/`kernel` из `ROOT/tools` («transitional… Phase 4»); `pyproject.toml` упаковывает только `axion*`. Установленный `pip install .` + `cadquery` не сможет `rebuild_part`/`section`. `axion.core.geometry` — пустой stub. §4.6.
7. **[P2, проект/брендинг] Остаточные Kestrel-имена и противоречия.** `tools/stage_site.py` по умолчанию `repository='wieslawsoltes/KestrelCAD'`; **doc/code-конфликт по `X-Kestrel-Client`** (`docs/API.md`, `docs/DRAWING-ASSEMBLY-ANALYSIS.md` говорят «legacy принимается»; `security.py` принимает **только** `X-Axion-Client`; `changelog`/`MIGRATION` говорят «удалён»); `ARCHITECTURE.md` противоречит сам себе по фазам и `TODO`, которых в коде нет. §4.7, §5.
8. **[P2, лицензии] `THIRD-PARTY-NOTICES.md` неполон.** Только InventCraft; не упомянуты vendored `third_party/bidi-shaper` (MIT + Unicode License), `web/src/iso286.js` (порт `weiniuyun/fit-calculator`, ISO 286), и (информативно) опциональные GNU LibreDWG/CadQuery-OCCT. §6.
9. **[P3] `view.project` (kernel.project) `DIRECTIONS`.** `bottom==top`, `back==front`, `left==right`, `iso==top`; нет зеркалирования/настоящей изометрии; отрицательные индексы граней не отсекаются. Честно названо «simple orthographic… Phase 4», но таблица вводит в заблуждение. Реальный OCCT-HLR отдельно в `axion.core.drawing.views.hlr_project`. §4.8.
10. **[P3, мелочи] `document.open` утечка temp-каталога; API arbitrary-path read/write; `except Exception→500` с текстом; `NaN/Infinity`; `json` `nan`. §4.9.**
11. **[P3, тесты] Слепые зоны верификации.** `tests/part-sweep-loft.test.py` без CadQuery → `status='skipped'`, `passed=0/failed=0`, exit 0, засчитывается `quality.reports()`; `tests/core.test.js:75` пишет в `examples/` (побочные эффекты); `SHA256SUMS` указывает на 2 `examples/*.kcad`, отсутствующие в чистой копии (469/471); `tests/hatch-screenshot.test.js` режет исходник `app.js` строками + `new Function`; `hatch`-scриншот, `gpu.test.js`, WebGPU, реальный DWG-кодек честно не верифицированы. §7.
12. **Приложение сохранило сильные находки прошлого аудита как решённые.** См. §8.

---

## 1. Фактическое состояние: цифры и проверки

### 1.1 Структура и объём

**Axion** — local-first 2D-черчение + 3D-моделирование, **plain HTML/CSS/JS без фреймворка, без CDN, без npm-зависимостей**, самописный WebGPU-рендер с Canvas-фоллбэком; pure-stdlib Python-сервер; **headless Python-ядро** `axion`. Форк `wieslawsoltes/KestrelCAD`, переименован в **Axion**, MIT.

| Метрика | Значение (посчитано на текущем дереве) |
|---|---|
| Python `axion/` | **33 файла**, ~4 293 строки (`core/` ~3 807, `server/` ~474) |
| `axion.core` модули | `document`, `part/`, `assembly/`, `drawing/`, `sketch/`, `formats/`, `kernel`, `geometry/`, `errors` |
| `axion.server` | `security`, `api`, `app` (3-4 файла) |
| `tools/` Python | **15 файлов**, ~3 644 строки (build, serve, verify, quality, kernel worker, part_model, acis, …) |
| `web/` | **62 файла**, ~16 841 строки; `web/src` JS ~16 606 |
| **`web/src/app.js`** | **4 780 строк / 348 КБ — монолит**; + `commands-base.js` (~2.2 КБ-стр.) |
| Командный диспетчер | `web/src/commands.js`, `K.Commands.install`, **16× `K.Commands.register`**, **1** `App.prototype.run` |
| `tests/` | **126 файлов**, ~11 746 строк; `tests/core` **114** pytest; **45** `*.test.js`; **19** `*.test.py`; **24** `*.browser.py`; **14** `*_interop.py` |
| Standalone `Axion.html` | ~1.87 МБ, офлайн, без CDN, открывается двойным кликом |
| Документация `docs/` | 15 `.md`, нормативные `FORMATS`, `API`, `ARCHITECTURE`, `MIGRATION`, … |
| `third_party/` | `bidi-shaper` (vendored, MIT + Unicode License + manifest) |

### 1.2 Архитектура (как задокументировано и как есть)

- **`axion.core`** — headless-документальная модель: `Document` + `PartDocument`/`AssemblyDocument`/`DrawingDocument`; `schemaVersion`; UUID; units; metadata; thumbnail; глубокая валидация; «unknown fields ignored»; **no dep on server/web**; тестируется голым `pytest`.
- **Форматы:** нативные **`.axprt`/`.axasm`/`.axdrw`** = ZIP `manifest.json`+`document.json`+optional `thumbnail.png`, `format="axion"`, `schemaVersion=1`, проверка совпадения manifest↔document, `UnsupportedSchemaError`, лимит 64 МиБ; **`.kcad` v1–4** (`format="kestrel-cad"`, идентификатор **намеренно** сохранён) структурная неразрушающая миграция с полным `data.legacy`.
- **Геометрия:** фичи `box/extrude/cut/revolve/sweep/loft/hole/pattern/mirror/fillet/chamfer/shell/sketch/workplane/workaxis`, `FEATURE_TYPES`, `MAX_FEATURES=512`, rollback, `new/join/cut/intersect`; **pure-Python планарный LM-решатель** эскизов (`_Compiled`, `_jacobian`, `SolveResult`, atomic apply, DOF/конфликты); **безопасный вычислитель выражений** `evaluate`/`resolve_parameters` (no eval, лимиты 512/256/48, циклы, `__proto__`/`constructor`); `work_features`.
- **Опциональное ядро OCCT:** `axion.core.kernel`, `KernelUnavailable`, `KernelError`, `rebuild_part`, `section`, `project`, `geometry`; **честная деградация без CadQuery** (`rebuild.py` → cached bodies + `kernel_available=False` + `pending`, `docs`); `requirements-kernel.txt` `cadquery==2.8.0` + `ezdxf`.
- **Реальный OCCT HLR** для чертежей: `axion.core.drawing.views.hlr_project` (`HLRBRep_Algo`/`HLRBRep_HLRToShape`, visible/hidden), `section_view`; `DrawingView`; `build_bom`/`auto_number`; 23 типа сборочных ограничений + hinge/slider + joint limits/drivers + «transactional rollback» во frontend/kernel; **23 mate types** (`ASSEMBLY_CONSTRAINT_TYPES`=23) **только валидация**, реальный 3D-solve «stays in kernel/frontend until migration phase, reported honestly».
- **Сервер (два лаунчера, один `Api`):**
  - `python tools/serve.py --open` (**README-рекомендован**; + legacy DWG-bridge `dwg2dxf`/`dxf2dwg`, `/api/kernel`, `/api/part/rebuild`, `/api/convert/*`, `/api/capabilities`, `native_worker`, `CONVERT_LOCK`, `shell=False`, fixed argv, `timeout=60`, DWG-signature, `MAX_BYTES=64MiB`, опц. `AXION_DWG2DXF`/`AXION_DXF2DWG`, POSIX rlimits **но не Windows**).
  - `python -m axion.server.app` («Clean local-only HTTP application…», docs/API.md-поддерживаемый; статика + API, без native-worker/конвертации).
  - **Общая граница безопасности** `axion.server.security`: bind `127.0.0.1`, `Host∈{localhost:port,127.0.0.1:port}`, `Origin`-проверка, POST требует `X-Axion-Client: 1`, `Content-Type: application/json`, `Content-Length` (без `Transfer-Encoding`), тело 1B..64MiB, JSON-object, `MAX_BYTES`, `X-Content-Type-Options`, `X-Frame-Options`, `Referrer-Policy`, `Cache-Control no-store`, no directory listing, `resolve_file` path-traversal + hidden + root-confinement, `daemon_threads`, `RLock`, порт 1024..65535 (+0), `subprocess(shell=False)`, fixed `ROOT`, `tools`-whitelist `('kernel.py','part_worker.py')`, disposable tmp + result≤64MiB + wall-clock 60s. `Axion.handler` static ROOT.
- **Frontend `web/`:** classic scripts + IIFE + global `Axion`, `document.js`, `document-state.js`, `model.js` (.kcad v4 `kestrel-cad` serializer + safe… ), `constraints.js`, `spatial-constraints.js`, `exchange.js` (DXF ASCII+binary + preserve + fidelity), `production.js`, `kernel.js`, `mtext.js`, `fields.js`, `iso286.js`, `unicode-bidi.js`, `dynamic-blocks.js`, `source-document.js`, `api-client.js`, …; `io-worker.js`; `esc()`-эскейпинг (104 vs 40 `innerHTML`); **нет `eval`/`new Function` в продакшене**; offline.
- **Сборка/верификация:** `tools/build.py` (UTF-8, inline CSS+scripts, `<\/script`, `AXION_WORKER_SOURCE`, separate hardcoded worker list); `tools/verify.py` (обязательные сьюты, авто-подхват `*.test.js/*.test.py/*.browser.py/*_interop.py`, build, **fingerprint-source-unchanged**, свежие отчёты, `reports()`, `standalone_sha256`, `webgpu/native_dwg=false`, `VERIFICATION.md`, `build-info.json`); `tools/quality.py` `fingerprint`+`reports`+**`require_verified`**; `tools/update_manifest.py`→`SHA256SUMS`; `tools/stage_site.py`→`_site`+`Axion.zip`+`deployment.json`; CI `verify.yml`/`pages.yml`/`apply-source.yml`/`import-v2.yml` (pinned actions, least privilege, `apply-source` checksum+path-safe patch); `install.*`, `start.*`.
- **История `AXION_MIGRATION.md`:** Phase 0→5, KestrelCAD→Axion, честные «intentional compatibility» (`kestrel-cad`, `KESTREL_EVAL_`, `/src`+`/styles`, `axion.*` localStorage; legacy `kestrel.*` not read). (см. §5.)

### 1.3 Что реально запускалось (проверки этого аудита)

- **`git status`** чисто до/после; `git log`; `git grep`. Python 3.14.8 `.venv`, Node v26.10.0.
- **`pytest tests/core -q` → `114 passed in 6.50s`.**
- **`tools.quality.require_verified(root)` → `OK, total_passed=1839`.** `build-info.json`: `status=passed`, `total_passed=1839`, `total_failed=0`, `source_commit=local`, `python=3.14.8`, `source_fingerprint`, `standalone_sha256`, `webgpu_hardware_verified=false`, `native_dwg_codec_verified=false`.
- **`VERIFICATION.md`** ↔ `build-info.json` совпадают; **`Axion.html` SHA-256** == `standalone_sha256`.
- **`SHA256SUMS`:** 471 записей → **469 совпадают**, **0 несовпадают**, **2 отсутствуют** (`examples/courtyard.kcad`, `examples/fixture.kcad`). (§7)
- **Полный `tools/verify.py` не перезапускался** (нужны Playwright/Chromium + `ezdxf`/`fonttools`/`cadquery`, ~4 мин); вместо этого **перепроверены записанные артефакты** через `quality.require_verified` (fingerprint + standalone + reports + totals). Честно отмечаю границу.
- **Безопасность сервера — live-пробы** на `python -m axion.server.app` и `tools/serve.py` (127.0.0.1, правильный `Host`, 127.0.0.1): список запросов §4.1; результаты сохранены.
- **Эмпирические воспроизведения:** ZIP-бомба; `evaluate('1/0'/'0^-1'/'2^99999')`; `1/0` в эскизе; `migrate_kcad`/`load` на невалидном UTF-8 `.kcad`; `kernel.project` `bottom/back/left/iso`; mojibake-извлечение реального regex/разделителя из файла + `String.split` в Node; `commands.js`/`app.js` `Commands.install`/`register`; `hatch-screenshot`; `part-sweep-loft`; `stage_site`; `examples`. Приведено с доказательством.
- **Сканирование:** `eval(`/`exec(`/`os.system`/`pickle`/`shell=True`/`new Function`/`document.write`/`insertAdjacentHTML`; `TODO/FIXME/XXX/NotImplemented`; `subprocess`; invalid UTF-8; **mojibake**; битые локальные MD-ссылки; `X-Kestrel`/`Kestrel`/`kestrel`; лицензии.
- **Не запускалось / вне объёма:** полный `verify.py`; browser/GPU-сьюты в живом Chromium; сборка wheel `pip install .` (для §4.6 доказано статически: `packages.find=axion*`, `_tools_on_path=ROOT/tools`); полный XSS-аудит `innerHTML`; геометрическая верификация OCCT; реальный DWG-кодек LibreDWG; `apply-source.yml`/`import-v2.yml` runtime. (Честные ограничения.)

---

## 2. Архитектура и её риски

### Что хорошо

- **Маленькое чистое ядро + честная граница**: `axion.core` без зависимости от server/web/kernel; опциональное ядро не ломает headless; `KernelUnavailable` отделён от `KernelError`.
- **local-only хардинг** (`security.py`): bind localhost, host allowlist (анти-DNS-rebinding), origin, custom header, JSON-only, length-delimited, 64 MiB, security headers, no listing, traversal/hidden/root-confinement, bounded subprocess, no shell, `tools`-whitelist, disposable tmp, 60s.
- **Один диспетчер команд** вместо 13 обёрток; `K.Commands.next`; зарегистрированные модули.
- **Безопасные вычислители**: sketch `evaluate` (no eval, bounded, anti-proto), `tools/kernel.py num()` (finite, bounds, no shell/eval), `apply-source.yml`, `migrate_kcad` non-destructive + `data.legacy`, `unknown fields ignored`, `schemaVersion` hard error.
- **Воспроизводимая сборка + source-bound verification**: `require_verified`, fingerprint, sha, freshness, reconcile, `SHA256SUMS`, pinned CI, `VERIFICATION` честность.
- **Честные «honest boundaries»**: `FORMATS`/`API`/`ARCHITECTURE`/`MIGRATION`, `iso`/`simple projection`, `views.py` «degrade honestly», `kernel-unavailable`, `native_dwg=false`, `webgpu=false`, `acisScope`, `stage_site`, `changelog`.
- **Нет `eval`/`new Function`, `shell=True`, `pickle`, `os.system`, CDN, npm-runtime, `__proto__`-pollution-путей.**

### Риски

- **`app.js` монолит 4 780 строк**; `commands-base.js` отделён, диспетчер чист, но app.js всё ещё крупнейший. (Долгосрочный риск; ARCHITECTURE честно «Phase 4… continues».)
- **Два сервера с расходящимся static-security** (`app.py` vs `serve.py`): `app.py` уязвим (§4.1), `serve.py` нет; `serve.py` добавляет native/DWG; дублирование; docs говорят «same API». **Синхронизация границы безопасности вручную.**
- **Ядро → `tools/` transitional + не упаковывается** (§4.6); `geometry/` пуст; `ARCHITECTURE` противоречив по фазам; `kernel` → `tools.part_model`/`tools.kernel` (`Phase 4`), при этом «geometry lives in core».
- **Frontend «thin client» ↔ реальность**: `web` самодостаточен офлайн; свой LM-решатель (`constraints.js`, `spatial-constraints.js`), DXF (`exchange.js`), `.kcad`-модель; `solver.py` — порт JS; docs честно «transitional». `web` ≠ только UI.
- **`tools/kernel.py`** ~1.9k строк OCCT-операций в `tools`, не `axion.core`.
- **`hatch-screenshot` source-slicing**; `core.test.js` побочные эффекты; `part-sweep-loft` skip→green; `SHA256SUMS` 2 отсутствующих; `gpu.test.js` исключён; `hatch`-скриншот; `native_dwg`/`webgpu` не верифицированы. (§7)
- **`kernel.project` vs `drawing.views` два разных `DIRECTIONS`**; `view.project` простой; `iso`/mirror (§4.8).
- **mojibake `app.js`**; `ARCHITECTURE`/`API`/`MIGRATION`/`FORMATS` несоответствия (§4.5, §5).
- **`except Exception→500`** + текст ошибки (§4.9); `UnicodeDecodeError`→500 (§4.4).
- **temp `mkdtemp`** утечка (§4.9); arbitrary-path (§4.9); `.venv`/`.git` корень сервера (§4.1, §5).
- **`view.project` `_numbers`** `nan`/`inf`; `json.dumps` `NaN`; face index `-1` (§4.8, §4.9).
- **`X-Kestrel-Client` doc/code**; `wieslawsoltes/KestrelCAD` default; phase-numbering; `TODO`-claims без `TODO` в коде (§4.7, §5).
- **`requires-python>=3.10`**, записанная верификация на **3.14.8**; не доказана матрица 3.10/3.11/3.12. (§7)
- **`Axion.html`** 1.87 МБ содержит mojibake; строится из испорченных источников; `require_verified` проверяет sha артефакта, **не** читаемость/корректность строк.

---

## 3. Качество верификации: сильные стороны и слепые зоны

### Сильные

- `verify.py`: обязательные сьюты + авто-подхват; `check=True`; **свежий отчёт на каждый сьют** (`previous`/`new`); `pytest tests/core`; `tools/build.py`; `fingerprint` до/после → «A test modified source…»; `reports(ROOT)`; `standalone_sha256`; `total_passed`==sum; `status`.
- `quality.reports()`: отвергает `failed`, `javascript_errors`, **сверяет `passed/failed` с `tests[]`**; требует наличие отчётов.
- `quality.require_verified()`: `status==passed`, `source_fingerprint==fingerprint(root)`, `Axion.html` sha, `tests`==current, `total_passed`.
- `quality.fingerprint()`: web, axion, tools, `.github/workflows`, `third_party`, tests(core+js/py), `web/index.html`, `pyproject`, `requirements*.txt`, фикстуры.
- CI `pages.yml` гоняет `verify.py --previews` + `update_manifest` + `stage_site` + **live-site verification** + `require_verified`; pinned SHA actions; least privilege.
- Честные `webgpu_hardware_verified=false`, `native_dwg_codec_verified=false`, «Mocked DWG… not verify», `gpu.test.js` не в Node, `unicode` test + vendored Unicode-фикстуры, `hatch` region + скриншот, `input-validation`, `scale-robustness`, `exchange-fidelity`, `kernel`/`part-*`/`spatial`/`acis`/`native-*`, `quality.test.py`.
- `quality.test.py` само-проверяет инструменты.

### Слепые зоны

1. **`tests/part-sweep-loft.test.py`**: без CadQuery → `status='skipped'`, `passed=0/failed=0`, `sys.exit(0)`, `quality.reports()` считает сьют зелёным. (В полном `verify.py` ядро обязательно → не молчит; одиночный запуск/без ядра — да.) Старый аудит-находка сохраняется.
2. **`tests/core.test.js:75` побочные эффекты**: пишет `examples/courtyard.kcad`/`fixture.kcad` + перезаписывает `examples/*.dxf`; `examples/` НЕ в `fingerprint`, но `SHA256SUMS` фиксирует эти файлы. **Эмпирически** (`node tests/core.test.js`, 63/63 PASS): после прогона `git status` показывает **2 новых untracked** (`examples/courtyard.kcad`, `examples/fixture.kcad`); `examples/*.dxf` **перезаписываются идентичным содержимым** (не modified); отслеживаемые `examples/*.dxf` не меняются. Запуск ломает «чистоту» рабочего дерева; в `verify.py` `fingerprint` `examples` не входит, поэтому не валит проверку. (Старый аудит.)
3. **`SHA256SUMS`**: 2 записи `examples/*.kcad` не существуют в чистой копии; **CI пересоздаёт** манифест после тестов (`update_manifest.py`), зафиксированный файл — только для ручной проверки; `require_verified` его **не** проверяет. `EXCLUDED` `update_manifest` не исключает `tests/results`. 
4. **`tests/hatch-screenshot.test.js`**: `src.indexOf('        enclosingBoundary(p')`/`src.indexOf('        snapPoint(')` + `new Function`. Реформат/перестановка метода в `app.js` ломает тест. `new Function` в **тесте** (не продакшен). (Старый аудит.)
5. **`gpu.test.js`**: `window` в Node → исключён; **hardware WebGPU не верифицирован**. `native_dwg`/`acis`-моки. `webgpu_hardware_verified=false`.
6. **`native_dwg_codec_verified=false`**; LibreDWG не bundled; `dwg`-bridge моки; `VERIFICATION` честно.
7. **`part-sweep-loft`/native `acis`/`kernel`/`part-*` требуют CadQuery**; полный `verify.py` требует ядро + Playwright + `ezdxf` + `fonttools`; `install.*`; Windows-rlimits отсутствуют. (Старый аудит.)
8. **`requires-python>=3.10`**, верификация на **3.14.8**; `str.is_relative_to`, `X|Y`, `dataclass`, `fromisoformat` ok на 3.10, но **матрица не доказана**.
9. **`docs`/`examples`/`previews`/`Axion.html`** не все в `fingerprint` (`examples` нет; `Axion.html` sha отдельно; `docs` нет); `SHA256SUMS` шире.
10. **`view.project`/`kernel.project`** честно «simple», но `iso`/`bottom`/`back`/`left`/negative-face/`nan` (§4.8); отдельно `views.hlr_project`.
11. **`document.open` `UnicodeDecodeError`→500** (§4.4); `UnsupportedSchemaError`→422; `kcad` invalid UTF-8.
12. **500 `except Exception` + `str(error)[:500]`**; `DocumentStore.open` `500` vs `422`; `list(payload.get('bodies'))` TypeError→500 (§4.9).
13. **`api.open` `data` base64**: `suffix` эвристика `.kcad` if `raw.lstrip()[:1]==b'{'` else `.axprt`; temp + unlink (§4.9).

---

## 4. Найденные проблемы по приоритетам

Уровни: **P0** блокирующее / **P1** доверие/безопасность / **P2** корректность/архитектура / **P3** качество/документация. **Ничего P0 нет.**

### 4.1 [P1] Обход «hidden paths» через percent-encoding — `python -m axion.server.app`

`axion/server/security.py::resolve_file` (строки 60–68):

```python
candidate = (root / relative).resolve()
if not candidate.is_relative_to(root): raise RequestError(403, ...)
if any(part.startswith(".") for part in candidate.relative_to(root).parts): raise RequestError(403, ...)
```

вызывается в `axion/server/app.py::do_GET` (стр. 69–74) как `resolve_file(ROOT, urlsplit(self.path).path.lstrip("/"))` — **на НЕдекодированной `urlsplit(...).path`**, после чего `super().do_GET()`. `http.server.SimpleHTTPRequestHandler.translate_path` делает `urllib.parse.unquote(...)` и фильтрует `os.curdir`/`os.pardir`, **но НЕ скрытые имена**. `pathlib.Path.resolve()` URL-decoding не делает. → проверка `startswith(".")` обходится percent-encoded `.`.

**Эмпирически (Python 3.14.8, `python -m axion.server.app`, `Host: localhost:PORT`, 127.0.0.1):**

| Запрос | Результат |
|---|---|
| `/.git/config` | **403** |
| `/%2egit/config` | **200** (`.git/config`, `[core]…repositoryformatversion=0…`) |
| `/%2Egit%2fconfig` | **200** |
| `/.git%2fconfig` | 403 (`/.git%2fconfig`.startswith('.')==True) |
| `/%2egit%2fHEAD` | **200** (`ref: refs/heads/main`) |
| `/%2egithub/workflows/verify.yml` | **200** |
| `/%2evenv/pyvenv.cfg` | **200** (`.venv/pyvenv.cfg`, `home = …pythoncore-3.14…`) |
| `/%2e%2e/README.md` | 200 (`..` отфильтрован http.server; остаётся внутри root — **не** traversal наружу) |
| `/..%2fREADME.md` | 403 (`..%2f`.startswith('.')) |
| `/.nojekyll` | 403 |

**Traversal наружу `ROOT` НЕ наблюдался** (`..`/`os.pardir` фильтрует `translate_path`; `is_relative_to` + `.resolve()` в `resolve_file`). Под угрозой **скрытые файлы**: `.git/` (config, HEAD, refs, packed-refs, `logs`, `hooks`, `FETCH_HEAD`, `ORIG_HEAD`, `objects`; `.git/config` может содержать URL удалённого с `credentials`, которые документированно *не* блокируются — сам код лишь `is_relative_to`+`startswith('.')`, но `.git` попадает под `startswith('.')`… обходится `%2e`!), `.venv/`, `.github/`, `.pytest_cache/`, `.nojekyll`, любой `.env`. 

**НЕ уязвим `tools/serve.py`** (стр. 121–123): `translated = Path(self.translate_path(self.path)).resolve(); … any(part.startswith('.') for part in translated.relative_to(ROOT).parts)`. Проверка на **декодированном** `translate_path`. Эмпирически `/%2egit/config`→403. 

**Нарушается заявленная граница:** `docs/API.md` «Directory listings and hidden paths are not served»; `security.py` docstring «reject traversal and hidden entries»; `ARCHITECTURE` «path traversal protection». `docs/API.md` прямо называет `python -m axion.server.app` поддерживаемым лаунчером («Both launchers expose the same API») — но заявленные «same» security rules здесь расходятся.

**Смягчения:** local-only `127.0.0.1`; `Host`-allowlist; `Origin`-reject; POST-`X-Axion-Client`; GET read-only. Прочитать ответ может только процесс на той же машине с валидным `Host`; cross-site браузерная страница не пройдёт `Origin` + не сможет прочитать ответ (no CORS), `DNS rebinding` заблокирован `Host`. **Тем не менее документированный инвариант сломан**, это defense-in-depth, и `.git/config`-утечка локальна.

**Рекомендация:** применять `resolve_file`/`translate_path` к **декодированному** пути. Надёжнее переопределить `translate_path` в хендлере (или пост-проверять `super().translate_path(...)`, как в `tools/serve.py`): `final = Path(super().translate_path(self.path)).resolve()`, проверить `is_relative_to(ROOT)` + `not any(p.startswith('.') …)` **перед** `super().do_GET()`. `urllib.parse.unquote(urlsplit(self.path).path, errors='surrogatepass')` → `resolve_file`. Лучше переиспользовать `tools.serve`-логику. Добавить regression-тест на `%2e`/`%2f`. (Не менял код по заданию.)

### 4.2 [P1/P2] ZIP-бомба: лимит на сжатый, не на распакованный размер

`axion/core/formats/common.py::load` `MAX_FILE_BYTES=64*1024*1024`, `source.stat().st_size > MAX_FILE_BYTES` (стр. 24, 155–156). `_read_json` `json.loads(archive.read(entry).decode("utf-8"))` (стр. 133–139). Нет `zipfile.ZipInfo.file_size`/`compress_size`, нет суммарного лимита, нет лимита записей. `thumbnail` `archive.read(THUMBNAIL_ENTRY)` (стр. 171–172) до `_check_thumbnail`. `json.loads` Python допускает `NaN`/`Infinity`. `kcad.py` `_read_source` `MAX_FILE_BYTES` на **несжатом** `.kcad` (не zip) — безопасен по размеру, но **не** `UnicodeDecodeError` (§4.4).

**Эмпирически (`.axdrw`, `document.json`+unknown `data.pad` padding):**
- compressed **49 182 B** → inner `document.json` **50 000 000 B** → `load` **OK**.
- compressed **486 566 B** → inner **500 000 000 B** → `load` **OK**.

Соотношение ~1000×; бо́льше → `MemoryError`. Локальное приложение открывает файлы пользователя; `DocumentStore.open` `path`/`data`. `Api.open` для `data` base64 ограничивает **сжатый** ввод 64 МиБ. **Рекомендация:** проверить `info.file_size`/`info.compress_size`, `archive.infolist()` суммарно, потолок числа записей, и читать `archive.open(...).read(MAX+1)`; для `json` — `parse_constant` запретить `NaN/Infinity`; `_check_thumbnail` до чтения. Отдельно `save`/`migrate_kcad`. 

### 4.3 [P2] `evaluate()` — безопасный вычислитель выражений нарушает контракт `ValidationError`

`axion/core/sketch/solver.py::evaluate` (стр. 91+): docstring «**Evaluate a bounded arithmetic expression safely (no eval)**», обещает `ValidationError`. Все проверки (`_TOKEN`, `_finite`, `MAX_EXPRESSION_*`, arity, unknown fn, `__proto__`…) есть, НО арифметические операции **не** обёрнуты:

```python
if op == "/": value /= rhs
else: value = value ** rhs     # op == "^"
```

**Эмпирически (Python 3.14.8):**

| выражение | результат |
|---|---|
| `1/0`, `0/0`, `1/0*0` | **`ZeroDivisionError`** (не `ValidationError`) |
| `0^-1` | **`ZeroDivisionError`** (`zero to a negative power`) |
| `2^99999` | **`OverflowError`** (`Result too large`) |
| `(-1)^0.5` | `ValidationError("Invalid expression result")` (complex отвергается `_finite`) |
| `1e999` | `ValidationError` |
| `unknown_fn(1)`, `constructor`, … | `ValidationError` |
| `2**99999` | `ValidationError` (оператор `**`; `^`-power — только `^`) |

**Безопасность сохранена** (no eval, bounded, `_finite`, anti-proto), но **контракт исключения нарушен**. `solve()` (стр. 616) → `sys.residual` → `_value` → `evaluate`, **не** ловит → `solve` может бросить `ZeroDivisionError`/`OverflowError`, нарушая «never partially applies» в духе. `resolve_parameters` тоже. **HTTP не падает:** `kernel.rebuild_part` `except Exception→KernelError`, `Api.post except KernelError→422`, внешний `except Exception→500`. Но **прямые вызывающие `evaluate`/`solve`/`resolve_parameters`** (в т.ч. `tools/part_model.py`, `tools/part_sketch.py`) ожидают `ValidationError`. `evaluate` также `_finite(value...)` где `math.isfinite` после вычисления, но **ZeroDivision/Overflow происходят раньше**. **Рекомендация:** обернуть арифметику `try/except (ZeroDivisionError, OverflowError, ValueError)`→`ValidationError`; для `value**rhs` проверить `rhs`/результат и использовать `math.pow`+`try`, `_finite`. 

(Стоит отметить: `1/0` в **эскизе** через `Sketch`→`solve` также даёт `ZeroDivisionError`.)

### 4.4 [P2] `migrate_kcad`/`load` `.kcad` не оборачивают `UnicodeDecodeError` в `FormatError`

`axion/core/formats/kcad.py::_read_source`: `path.read_text(encoding="utf-8")` (стр. 45) и `bytes(source).decode("utf-8")` (стр. 35); `json.loads`→`FormatError`, но **`UnicodeDecodeError` не ловится**. `formats/common.py::load` для `.kcad` вызывает `migrate_kcad(source)` **до** `try: BadZipFile` (стр. 158–161). `UnicodeDecodeError` — `ValueError`, **не** `AxionError`. `Api.open` `except (FormatError,ValidationError,AxionError)`. 

**Эмпирически:** `.kcad` с байтами `\xff\xfe` → `load()`/`migrate_kcad()` бросают **`UnicodeDecodeError`**, не `FormatError`. → `DocumentStore.open`→`Api.post`→**HTTP 500**, не **422**. **Нативная `.axprt`-ветка ДЕЛАЕТ правильно:** `_read_json` `except (UnicodeDecodeError, json.JSONDecodeError)→FormatError`. **Рекомендация:** `except UnicodeDecodeError→FormatError` в `_read_source` (+ `json.loads` guard). (Старый аудит KestrelCAD отмечал мусор; здесь — отсутствие обёртки.)

### 4.5 [P1-для-UX / качество] Mojibake в `web/src/app.js` (+`commands-base`, `Axion.html`, `docs`)

Файл **валидный UTF-8** (`git show HEAD:web/src/app.js` тоже), но **содержимое** строк/комментариев — **двойной-UTF-8-мусор**. Точный scan (Python, `backslashreplace`, исключая `.venv/.git/third_party`, `Axion.html`): **`web/src/app.js` 80 строк**, **`web/src/commands-base.js` 1**, **`docs/PART-MODELING.md` 1 (`\x07`)**; **`Axion.html`** (сборка из источников, `tools/build.py`, UTF-8) наследует. **Invalid UTF-8 — нет.** `app.js` строка 1: `Axion \u0102\u02d8\xe2\u201a\xac\xe2\u20ac\u0165`. Типично: `Ă`,`‚`,`Â`,`„`,`â€`, `Ă˘â‚¬â€ť`, `Ă˘â‚¬Ĺ›…Ă˘â‚¬ĹĄ`, `Â·`, `\u0102…`, `��'��|`, `��'��`, `\xa0`. 

**Функциональные последствия (доказано в Node 26):**
- **`app.js:4213 commandSuggest`**: `c.alias.split(' Ă‚Â· ')[0]`. Реальный разделитель в `ui.js` — `' · '` (`\xb7`). `'LINE \xb7 L'.split(' Ă‚Â· ')[0]` → `"LINE · L"`. В списке подсказок показывается **`LINE · L`**, а не `LINE`.
- **`app.js:4239` (Tab-автодополнение `command-input`)**: `$('command-input').value = c.alias.split(' Ă‚Â· ')[0] + ' '` → вставляет **`LINE · L `**. `executeCommand` делит `line.split(/\s+/)`, `aliases` содержит `LINE`,`L`, не `LINE · L`. Токен **`·`** → `aliases.get('·')` пусто → **`throw Error('Unknown input · …')`** (после `await this.run('line')`). **Tab + Enter ломается.**
- **`app.js:4442 renderPalette`**: `c.alias.split(' Ă‚Â· ').at(-1)` → `<kbd>` показывает **`LINE · L`**, не `L`. 
- **`app.js:93`**: `c.alias.split(/\s*[Ă‚Â·]\s*/)`. Класс-символ содержит мусор + **`·`** (`\xb7`), поэтому `aliases` **случайно работает** (`LINE`→`line`,`L`→`line`); исходник при этом испорчен. 
- **`app.js:4305`**: сообщение **`Unknown input Ă˘â‚¬Ĺ›${token}Ă˘â‚¬ĹĄ.…`** вместо `'${token}'`. 
- **`commands-base.js:492`**: `REPEAT … Ă˘â‚¬â€ť …`. **`app.js`**: `Filter browserâ€¦`, `Provide coordinatesâ€¦`, `Operation selected â€"…`, `Saving locallyâ€¦`, `option…`, `Tolerance…`, `Callout settings…`, `Drag left…→right`, `browser…'s`, `Unknown input…`, `Welcome to Axion…`, `Ordered rectangle`, блоки `Task 1 Ă˘â‚¬â€ť`, `Russian/…` etc. 
- **`docs/PART-MODELING.md:92`**: `feature history → part, assembly constraints → \x07ssembly, else drawing2d`. `\x07`(BEL) вместо `a`. 

**Причина:** `app.js` записан в прошлом в cp1251/cp1252 и пересохранён как UTF-8 без обратной конвертации (double-encoding); `docs/PART-MODELING.md` — точечная `\x07`. **Старый аудит KestrelCAD (п.4.3) отмечал этот класс; в Axion не устранено.** `docs/ARCHITECTURE`/`API`/`MIGRATION`/`FORMATS`/`changelog`/`AXION_MIGRATION` — валидный UTF-8, но консоль `Get-Content` показывает ложную mojibake-рендеринг; **файлы корректны**. **Рекомендация:** пересохранить `app.js`/`commands-base.js` UTF-8 (исправить double-encoding), чисто заменить `c.alias.split(' · ')`, починить regex-класс `[·]`, `\x07`, пересобрать `Axion.html`, добавить CI-проверку (no `Ă|Â|„|‚|â€|\ufffd|\x07`, `ftfy`-style). `docs` рендерятся корректно. (Не менял по заданию.)

### 4.6 [P2] `axion.core` транзитивно зависит от `tools/`; не упаковывается; `geometry/` пуст

- `axion/core/kernel.py::_tool` `importlib.import_module(name)` с `_tools_on_path()` `sys.path.insert(0, ROOT/'tools')`, `ROOT=Path(__file__).resolve().parents[2]`. `rebuild_part`→`tools.part_model.rebuild`; `section`→`tools.kernel.execute`; `views._read_solids`→`kernel._tool('kernel')`. `views._read_solids` использует `kmod.read_shape`, `kmod.checked`.
- docstring: «**The import of the legacy `tools/` workers is transitional and marked for removal once those algorithms move into `axion.core` in Phase 4.**» + «No eval…» `tools/kernel.py`.
- `pyproject.toml` `[tool.setuptools.packages.find] include=["axion*"]` — **`tools/` не в wheel**. `app`/`serve.py` инсертят `ROOT`, но `pip install .` `axion.core.kernel` **не найдёт `part_model`/`kernel`** (`ROOT/tools` не существует). **README «headless Python core… works without a browser, server or CAD kernel»** верно для **исходника**, но **kernel-фичи** + `tools`-привязка требуют checkout. 
- **`axion/core/geometry/__init__.py`** (105 B): только docstring `"""Exact B-rep and display mesh abstractions backed by the kernel."""`, **нет экспортов**; `ARCHITECTURE` `geometry/ B-rep and display mesh abstractions`. 
- `tools/kernel.py` (~1.9k строк) + `part_model.py` (~40KB) + `part_sketch.py`/`part_features.py` в `tools`, не `axion.core`. `ARCHITECTURE` говорит «Geometry, feature rebuild, constraint solving and file formats live in the core», но «**Actual OCCT geometry… wrapped from `tools/` (transitional…)**». 
- **ARCHITECTURE phase-противоречия** (§5). 

**Рекомендация:** включить `tools`-нужное в `axion.*` (или `axion.core.kernel_workers`), `package-data`, `requirements-kernel` extras; `tools.find`/`hatchling`; убрать `tools`-hack; удалить/наполнить `geometry`; согласовать `ARCHITECTURE`. Как минимум **честно** задокументировать «kernel-фичи требуют исходного дерева + CadQuery; wheel не самодостаточен». 

### 4.7 [P2] Остаточный Kestrel-брендинг + doc/code-конфликты

- **`tools/stage_site.py:46`**: `os.environ.get('GITHUB_REPOSITORY', 'wieslawsoltes/KestrelCAD')`. Проект переименован в **Axion**; `GITHUB_REPOSITORY` в CI задан, но default/local `deployment.json.repository` = upstream KestrelCAD. (README сохраняет «fork of wieslawsoltes/KestrelCAD» — upstream, не баг; stage_site default — баг.) 
- **`X-Kestrel-Client`:** `docs/API.md` «The legacy `X-Kestrel-Client` header is still accepted for transition.»; `docs/DRAWING-ASSEMBLY-ANALYSIS.md` «(the legacy `X-Kestrel-Client` header is still accepted…)»; `changelog.md` «Phase 5 removed temporary compatibility shims (`Kestrel`, `kestrel`, `X-Kestrel-Client`, `KESTREL_*`, legacy localStorage reads)» + «`X-Kestrel-Client`→`X-Axion-Client`»; `docs/MIGRATION.md` «Phase 5 removed temporary shims…»; **`security.py LOCAL_HEADER='X-Axion-Client'`; `reject_reason` проверяет только `X-Axion-Client=='1'`**; `web/src/api-client.js` шлёт `X-Axion-Client`. **Документация↔код↔changelog конфликт.** 
- **`ARCHITECTURE.md`**: §1 «Geometry… live in the core»; §4 «transitional `TODO: remove after migration`» + «Until Phase 5, compatibility aliases are marked with `TODO: remove after migration`»; **`TODO` в коде нет**; `kernel.py` говорит «Phase 4»; §4 «Phase 5 removed…» + «Phase 3…» + «A full thin-orchestrator split continues in Phase 4»; §4 «Current state (Phase 0)» + Phase1/2/3/5 смешаны; `kernel.py` «no TODO». 
- `docs/ARCHITECTURE` says `geometry/` etc; §4.6. 
- **Intentional (не баг):** `kestrel-cad` on-disk id (`kcad.py LEGACY_FORMAT`, `docs/FORMATS`, `model.js`, `source-document.js`); **`KESTREL_EVAL_`** generated dynamic-block label (`dynamic-blocks.js`, `docs/MIGRATION`, `tests/fixtures`, `Axion.html`); `Kestrel CAD`→`Axion` rename docs; **README fork** `wieslawsoltes/KestrelCAD`. 

### 4.8 [P3] `view.project` (`kernel.project`) `DIRECTIONS`, face-index, `nan`

`axion/core/kernel.py::DIRECTIONS` (стр. 26–34): `top:(0,1)`, `bottom:(0,1)`, `front:(0,2)`, `back:(0,2)`, `right:(1,2)`, `left:(1,2)`, `iso:(0,1)`. `project` выбирает 2 из 3 осей; `bottom`/`back`/`left` не зеркалируют; `iso==top`. **Эмпирически** для квадрата XY: `bottom==top`, `back==front`, `left==right`, `iso==top`. docstring «simple orthographic mapping is intentional… replaced by OCCT HLR in Phase 4» + `docs/API` `view.project`. **Не баг против контракта**, но `iso` + paired-names вводят в заблуждение; **реальный** orthographic+HLR в `axion.core.drawing.views` (`DIRECTIONS` unit vectors top/bottom/front/back/right/left/iso `[1,1,1]`, `hlr_project`, `section_view`, `_projected`, `_norm`) и `kernel.section`. 

`_numbers` (стр. 96–106): `float(item[0])` без `math.isfinite`, `nan`/`inf`. `project` face-index `all(isinstance(i,int) and i < len(...))` (стр. ~153) **нет `0 <= i`**; `i=-1` проходит → Python negative indexing. `mesh['vertices'][face[0]]`. `json.dumps` (`app.json_response`) **выводит `NaN`/`Infinity`** (invalid strict JSON; `JSON.parse` споткнётся). `_finite` есть в `tools/kernel`, **не** в `kernel._numbers`. См. §4.9. 

### 4.9 [P3] Мелочи и устойчивость

- **`DocumentStore.open` `tempfile.mkdtemp`** (стр. 96) + `temporary.unlink()` (стр. 108): удаляется **файл**, **не каталог** `axion-api-XXXX`. Утечка пустых temp-каталогов. Использовать `shutil.rmtree`. 
- **`document.open` arbitrary read** `Path(source).expanduser(); if not abs: ROOT/source; load(path)`. `document.save` arbitrary write `Path(target).expanduser(); … save(); output.parent.mkdir(parents=True, exist_ok=True)`. Защита **только** local-only + `Host`/`Origin` + `X-Axion-Client`. **Осознанный дизайн**, но combined с §4.1. `save` не `resolve`/root-confinement (в отличие от `resolve_file` для статики). 
- **`Api.post` `except Exception→500`** + `("Internal API error: "+str(error))[:500]`. Внутренние детали в ответ. Также `ValidationError`/`TypeError` из `store.rebuild` (`list(payload.get('bodies'))`, `dict(part)`) → `500`, не `422`; `DocumentStore.open` `UnicodeDecodeError`→500 (§4.4). 
- **`kcad` `_base_kwargs` `units`** без whitelist (но `Document.__init__` `units not in UNITS→ValidationError`); `name=str(...)`; `metadata`; `legacy`. 
- **`docs/FORMATS.md` thumbnail «256x256 or 512x512»**; `document._check_thumbnail` проверяет только `PNG_SIGNATURE` + `1..MAX_THUMBNAIL_BYTES(2MiB)`, **не размеры**. 
- **`json` `NaN/Infinity`**: `json.loads` принимает; `json.dumps` выводит; `_numbers` не `isfinite`; `_finite`/`num()` есть в solver/`tools.kernel`, не в `kernel._numbers`/`_read_json`. 
- **`_resolve_output_path`**: `output.suffix` lower; `mkdir(parents=True)`. 
- **`reject_reason` `Host`** строго lowercase `localhost`/`127.0.0.1` + `:port`; `allowed` exact; `Origin != "http://"+host`; `LOCAL_HEADER`. (Робастность; `Host: LOCALHOST` отвергается.) 
- **`tools/serve.py`** `translate_path` + `.resolve()` (§4.1); `native_worker` `json.loads` → `ValueError`→422; `CONVERT_LOCK`; `self.connection.settimeout(20)`; `result.timeout=60`; **Windows-rlimits отсутствуют** (`pass # Windows…`, `part_worker`, `kernel`); `acis*` `MAX_*`. 
- **`docs/API.md` `X-Kestrel`** §4.7. **`web` `KESTREL_EVAL_`**. 

### 4.10 [P3] Тестовая хрупкость

См. §3/§7. `hatch-screenshot` `new Function` + slicing; `core.test.js` side-effects; `part-sweep-loft` skip→green; `SHA256SUMS` 2 missing; `gpu`/`webgpu`/`native_dwg`. 

---

## 5. Документация и честность (doc↔code сверка)

**Сильно (честные ограничения):** `README` «not a feature-complete AutoCAD replacement… honest boundaries», «no runtime dependencies… server pure stdlib», «optional OpenCascade… never downloaded or bundled», «DWG via separate GNU LibreDWG», `FORMATS` normative + `AXION_MIGRATION` tracked, `API` security rules + `KernelUnavailable→503`, `ARCHITECTURE` transitional, `kernel`/`rebuild`/`views`/`constraints` «honestly», `kernel.project` «simple…Phase 4», `views` «degrade honestly», `stage_site`, `VERIFICATION`, `build-info`, `changelog`, `MIGRATION`, `acisScope`, `native_dwg=false`, `webgpu=false`, `FORMATS` `schemaVersion` hard error + unknown ignored, `MIGRATION` intentional compat. **Битых локальных MD-ссылок: 0** (старый аудит KestrelCAD «22 битых» устранён; README сжат).

**Несоответствия (см. §4.7 + ниже):**
- `X-Kestrel-Client` legacy accepted (docs) **vs** код только `X-Axion-Client` **vs** changelog/MIGRATION «removed». 
- `ARCHITECTURE` phase-нумерация + `TODO: remove after migration` **vs** нет `TODO` + «Phase 5 removed». `kernel` «Phase 4». §4 «Phase 0». 
- `ARCHITECTURE` «geometry in core»/«thin client»/«No geometry» **vs** `kernel`→`tools`, `geometry` stub, frontend solver/DXF, `solver.py` port. (помечено transitional). 
- `docs/API` «Both launchers expose the same API» + same security **vs** §4.1 divergence. 
- `FORMATS` thumbnail 256/512 **vs** `_check_thumbnail`. 
- `kernel.DIRECTIONS` `iso`/`bottom`/`back`/`left`. 
- `stage_site` `wieslawsoltes/KestrelCAD`. 
- `Axion.html` mojibake. `app.js`. `docs/PART-MODELING \x07`. 
- `docs/SKETCH-WORKFLOW-ANALYSIS`, `docs/INVENTCRAFT-ANALYSIS`, `docs/DRAWING-ASSEMBLY-ANALYSIS`, `docs/PART-MODELING-PLAN` — **исторические/аналитические** («Analysis only», «pre-migration KestrelCAD», `src/`→`web/src/` note, `KestrelCAD→Axion`), содержат `Kestrel-CAD.html`, `kestrel.*`, `Kestrel-CAD`, `KestrelCAD`, `Kestrel`-пути — **помечены**, не баги кода; `PART-MODELING-PLAN` `kestrel-cad`. 
- `docs/MIGRATION` `kestrel-cad`, `KESTREL_EVAL_`. intentional. 
- `changelog` «English only». **`AXION_MIGRATION.md`** `KestrelCAD→Axion`, `English only`. 

---

## 6. Лицензии и комплаенс

- **Axion:** MIT (`LICENSE`). `THIRD-PARTY-NOTICES.md` — **только InventCraft (MIT, ©2026 SIA IITEG)**. 
- **Не отражено в корневом notices (хотя поставляется/вендорится):**
  - `third_party/bidi-shaper` **vendored**, own **MIT** `LICENSE` + **`UNICODE-LICENSE.txt`** + `manifest.json`, `web/src/unicode-bidi.js` «MIT: bidi-shaper contributors…», embedded `Axion.html`, `tools/build.py`. **root THIRD-PARTY-NOTICES не упоминает.** 
  - `web/src/iso286.js` **«Data ported from https://github.com/weiniuyun/fit-calculator (ISO 286 fit calculator)»**, ISO 286 таблицы; README «ISO 286 tables… ported from weiniuyun/fit-calculator». **notices не упоминает** + **нет полного текста лицензии**. 
  - InventCraft adapted — **упомянут** (`THIRD-PARTY-NOTICES` + `docs/INVENTCRAFT-ANALYSIS`, `tools/part_model.py`, `tools/part_features.py`, `tools/part_sketch.py`). README «part-engine ideas adapted». 
- **Optional, не bundled:** CadQuery/OCCT (`cadquery-ocp`, `requirements-kernel`; `kernel.available`, «never downloaded or bundled», `tools/serve` «Converters… never downloaded or bundled», own licenses), **GNU LibreDWG** (`dwg2dxf`/`dxf2dwg`, «separate», **нет `LibreDWG.7z`** в Axion — старый Kestrel-находка устранена; `native_dwg=false`; `VERIFICATION`), `ezdxf`, `Playwright`, `pytest`, `fonttools`, `CadQuery 2.8.0`. **README/notices.** `NOTICE` файла нет. 
- **`apply-source.yml`/`import-v2.yml`** CI. `SHA256SUMS`. `build-info`. `LICENSE`. 

**Рекомендация:** расширить `THIRD-PARTY-NOTICES.md` (bidi-shaper MIT+Unicode; fit-calculator + лицензия; InventCraft; опциональные CadQuery-OCCT/LibreDWG/ezdxf; `KESTREL_EVAL_`/`kestrel-cad` — не лицензия, но `docs/MIGRATION`). `stage_site` `wieslawsoltes/KestrelCAD` default. (Не юридический совет.)

---

## 7. Качество верификации: итог + слепые зоны (свод)

См. §3 + §4.10. Кратко:
- **Зелёное:** `pytest tests/core` 114; `verify.py` 1839/0 recorded; `require_verified`; `quality.test.py`. 
- **Не запускалось здесь:** полный `verify.py`, browser/GPU, wheel, DWG. 
- **`SHA256SUMS` 469/471 + 2 missing.** 
- **`part-sweep-loft` skip→green.** 
- **`core.test.js` side-effects.** 
- **`hatch-screenshot` fragile + `new Function` (test).** 
- **`webgpu`/`native_dwg` honestly false.** 
- **Python 3.14.8 vs `>=3.10`.** 
- **`nan`.** 

---

## 8. Что НЕ является проблемой / честные ограничения / сохранённые из прошлого аудита решения

**Подтверждено хорошо:**
- **Нет `eval`, `exec`, `new Function`, `os.system`, `pickle`, `shell=True`, `document.write`, CDN, npm-runtime.** `eval`/`Function` только в **тесте** `hatch-screenshot`. `subprocess` только `serve.py`/`verify.py`, `shell=False`, fixed argv, `tools`-whitelist. `console.log` в `src` не активен (по прошлому аудиту; не перепроверялось 1:1). 
- **`esc()`** `&<>"'`; 104 vs 40. 
- **`migrate_kcad` non-destructive** + `data.legacy`; `format="kestrel-cad"` intentional; v1–4. 
- **`.axprt` `_read_json` `UnicodeDecodeError`→FormatError**; `_check_match`; `schemaVersion`. 
- **`schemaVersion` hard error**; unknown fields/entries ignored. 
- **`evaluate` safe** (no eval, bounded, `_finite`, anti-proto) — но §4.3. 
- **`tools/kernel.py` `num()` finite+bounds+no shell; `MAX_*`; `OPERATIONS`; `num`; no eval.** 
- **`solver.resolve_parameters`** cycle/depth/dup/identifier. 
- **`UNITS`, `MAX_NAME_LENGTH`, `MAX_THUMBNAIL`, `MAX_FEATURES`, `MAX_*` in solver/kernel/server.** 
- **local-only server** + all §1.2. 
- **`KernelUnavailable→503`, `KernelError→422`, `ValidationError→422`, honest no-kernel.** 
- **`views.hlr_project`** real OCCT HLR. 
- **`K.Commands`.** 
- **No broken MD links; no dead `installAdvancedUI`/`installPartSketchShortcuts`/`part-sketch-shortcuts.js`; no duplicate export; no `LibreDWG.7z`.** 

**Старые находки KestrelCAD, которые в Axion устранены:** 13 обёрток `App.prototype.run`→`K.Commands`; `generate-bom`→core `build_bom` + `BOM` (§1.2, `docs/API`, `changelog`; старый P0 `this._generateBOM` **не** обнаружен); Views-from-model заглушки → `DrawingView`+`hlr_project`+`section_view` (не `_createViewBlock` 4×4; старый P0 **не** обнаружен); `_updateAllViews`→… (не обнаружен); assembly TODO `density=1`/`center=[0,0,0]`/hardcoded hinge axes → `axion.core.assembly` + frontend (не обнаружено в `axion`); `LibreDWG.7z`→не bundled; `verify_output.txt`→нет; `Kestrel-CAD.html`→`Axion.html`; broken docs links→0; `X-Kestrel-Client` **в коде**→нет; `KESTREL_*`→`AXION_*`; `kestrel.*` localStorage→`axion.*`; `Kestrel` ns→`Axion`; `Kestrel-CAD.html`→`Axion.html`. **Сохранились:** §4.1, §4.4, §4.5, §4.6, §4.7, §4.8, §4.9, §4.10 + §5/§6. 

**Честные ограничения проекта (заявлены и подтверждены):** «not feature-complete AutoCAD»; offline single-HTML; `.kcad` legacy; **OCCT optional** + no-kernel degrade; **real OCCT HLR vs simple `view.project`**; **23-mate validation vs solve in kernel/frontend**; `axion.core` Phase/`tools` transitional; `native_dwg=false`; `webgpu=false`; `acisScope`; `native_dwg_codec_verified=false`; LibreDWG separate; `gpu` not counted; `unicode`/`hatch`; `apply-source` patch review. 

**Мёртвый код/TODO:** ни одного `TODO/FIXME/XXX/NotImplemented` в `axion`/`web`/`tools`; `NotImplementedError` только `Document._to_dict/_from_dict` base; `pass` лишь `except…:pass` (`kernel` `sys.path.remove`, `part_model` read-only tmp, `solver`, Windows rlimits); `geometry/` stub; `ARCHITECTURE` ссылается на несуществующий `TODO`. 

---

## 9. Рекомендации и дорожная карта (по эффекту/стоимости)

### Фаза 0 — быстрые правки (малая стоимость)
1. **§4.1** `app.py`: проверять **декодированный** `translate_path` + `is_relative_to` + no-hidden; переиспользовать `tools.serve`; regression `%2e`/`%2f`. 
2. **§4.5** пересохранить `app.js`/`commands-base.js` UTF-8 (de-mojibake); `c.alias.split(' · ')`; regex `[·]`; `\x07`; rebuild `Axion.html`; CI no-mojibake. 
3. **§4.4** `kcad._read_source except UnicodeDecodeError→FormatError`. 
4. **§4.3** `evaluate`: `try/except ZeroDivisionError/OverflowError→ValidationError`; `_finite`. 
5. **§4.9** `shutil.rmtree(temporary.parent)`; `400→422` mapping; `NaN`; `0<=i`. 
6. **§4.7** `stage_site` default; `X-Kestrel` docs; `ARCHITECTURE` phases/TODO; `FORMATS` thumbnail. 
7. **§6** `THIRD-PARTY-NOTICES`. 
8. **§7/§4.10** `SHA256SUMS` reproducible; `part-sweep-loft` `skipped`; `core.test.js` tmp/no-side-effects. 

### Фаза 1 — структура
9. **§4.2** ZIP inner-size + entries + `NaN`. 
10. **§4.6** `tools`→`axion.*`, packaging, `geometry`, `ARCHITECTURE`. 
11. **§4.1-дублирование** один сервер; общая `translate_path`-проверка; `security` regression. 
12. **`hatch-screenshot`** не source-slice. 

### Долгосрочно
13. `app.js` decomposition (Phase 4); `tools/kernel`→`axion.core` (Phase 4); `view.project`→OCCT HLR; `X-Kestrel`; Python matrix; `nan` sanitize. 

---

## 10. Итог

Axion — **здоровая инженерная система**: воспроизводимая offline-сборка; **1839 проверок** + **114** pytest зелёные; source-bound verification (`require_verified`); жёсткая **local-only** граница; **no eval/shell**; безопасный вычислитель; честные форматы + миграция; **честные ограничения** (optional OCCT, no-kernel, simple projection, no WebGPU/DWG verification, transitional `tools`, `app.js` Phase-4); **нет P0**, **нет битых ссылок**, **нет мёртвого кода**. 

**Приоритет 1:** §4.1 hidden-file percent-encoding bypass на `python -m axion.server.app`. **Приоритет 2:** §4.2 ZIP-бомба. **Приоритет 3:** §4.3 `evaluate`-контракт; §4.4 `.kcad` UTF-8. **Качество-UX:** §4.5 mojibake `app.js`. **Архитектура/пакет:** §4.6 `tools`+wheel+`geometry`. **Бренд/доки:** §4.7. **Проверки:** §4.10/§7. **Лицензии:** §6. 

*Статический + частичный динамический аудит. Не проводились: полный `tools/verify.py`, live-browser/GPU, `pip install .`, реальный OCCT/DWG-кодек, полный XSS-аудит, юридическая оценка лицензий. Все цитаты кода/строки проверены на текущем дереве; эмпирические воспроизведения указаны явно.*
