# Аудит KestrelCAD — 02.12.2026

**Объект:** репозиторий `D:\ai_projects\KestrelCAD`, ветка `main`, HEAD `f7da660` («Tasks 3 & 4: face picking + Extrude dialog»).
**Метод:** статический разбор исходников, документации, тестов и CI + локальный прогон всех node-сьютов + сверка записанных артефактов верификации. Изменения в код **не вносились**; создан только этот файл.

---

## 0. Резюме для принятия решения

Проект **здоров как инженерная система**: есть воспроизводимая сборка, 97 автоматических сьютов с 1 818 зелёными проверками, аккуратная политика «честных ограничений» в документации и жёсткие границы локального сервера. Фундамент (2D-черчение, DXF-обмен, аннотации, MTEXT/fields, нативный B-rep) зрелый и покрыт тестами.

Но **передний край разработки (новые задачи Task 1–4) сейчас содержит незавершённую функциональность, которую нельзя считать готовой**:

1. **«Views from model» — почти полностью заглушки** (`src/app.js:3120–3217`): все проекции рисуют один и тот же фиксированный прямоугольник 4×4, игнорируя модель; `Update View` удаляет существующие виды и **не создаёт новые**. Это самая опасная находка: команда выглядит рабочей, но результатом становится потеря видов.
2. **`generate-bom` вызывает несуществующий метод** `this._generateBOM()` (`src/app.js:1333–1334`) — гарантированный `TypeError`.
3. **Повреждённая кодировка в пользовательском интерфейсе** (`src/app.js:499, 2021, 4945, 784`; `README.md:156–157`): символы `⌀ Ø R □ ± °` и многоточия записаны двойным UTF-8 (mojibake), в README вместо «assembly» — символ BEL `\x07`.
4. **Сборка и верификация актуальны, но метаданные частично устарели**: standalone-HTML байт-в-байт совпадает с исходниками, отпечаток (`fingerprint`) совпадает с `build-info.json`, но `SHA256SUMS` устарел (51 из 57 записей не совпадают), а `verify_output.txt` в репозитории — старый **провальный** прогон.

**Рекомендация:** сначала закрыть «позорный список» (фаза 0), затем либо доработать Views/BOM, либо честно отключить эти команды; только после этого продолжать Task 5 и углублять эскизник. Параллельно начать декомпозицию `app.js` (5 275 строк) — это главный долгосрочный риск поддержки.

---

## 1. Фактическое состояние: цифры

### Исходники
| Показатель | Значение |
|---|---|
| JS-файлов в `src/` | **51**, **16 333** физических строки |
| Крупнейшие | `app.js` — **5 275** строк / 377 КБ; `unicode-bidi.js` — 1 145 (vendor); `exchange.js` — 680; `renderer.js` — 653; `production.js` — 518; `iso286.js` — 479; `part-ui.js` — 473; `part-sketch-mode.js` — 442; `geometry.js` — 426; `source-document.js` — 422 |
| Модульная система | **classic script + IIFE + глобальный namespace `Kestrel`**; ES `import`/`export` — 0; 49 `<script>` в `index.html:52–68`, порядок = порядок зависимостей |
| Расширение 기능ов | 37 присваиваний `App.prototype.X`; **13 модулей независимо оборачивают `App.prototype.run`** одинаковым шаблоном |
| Standalone-сборка | `Kestrel-CAD.html` — 1 865 581 B; пересборка в temp дала **тот же SHA-256 `615c5154…d6f6`**, что и в `build-info.json`; `fingerprint` `4abddde4…a53` тоже совпадает |
| Тестовые файлы | `tests/`: 42 node-сьюты, 24 `*.browser.py`, 18 `*.test.py`, 14 `*_interop.py`, 6 ручных `trim-*.py`, 1 harness HTML. `inventcraft/tests/`: 216 `test_*.py`, 34 `shot_*.py` — **не** в CI |
| Документация | в `docs/` всего 11 файлов; из 29 ссылок `README.md` на `docs/*.md` **22 битые** |

### Проверки (что реально запускалось)
- Локальный прогон всех `tests/*.test.js`: **41/42 прошли**. `gpu.test.js` — браузерный тест (`window` не определён в Node); `tools/verify.py:59` сознательно его исключает — значит, фактически **41 node-сьют зелёный**, как и записано.
- Записанный прогон `tools/verify.py`: **2026-12-02 09:21:08 → 09:25:13 UTC**, 98 команд (97 сьютов + сборка), **1 818 passed / 0 failed**, 97 отчётов, 1 819 отдельных проверок; Python 3.14.8. Отпечаток исходников и отчёты мной перепроверены — совпадают.
- `python -m compileall -q tools inventcraft/tests tests` — успешно (только `SyntaxWarning` в upstream `inventcraft/tests/test_update_others.py`).
- Playwright в `.venv` установлен; системный `chromium` в PATH отсутствует (CI задаёт `CHROMIUM_PATH`).

### Состояние рабочего дерева
Первоначально `git status` показывал 2 изменённых файла — `examples/courtyard.kcad` и `examples/fixture.kcad` (побочный эффект `tests/core.test.js:75`, который перезаписывает примеры). По просьбе пользователя они **удалены из репозитория** (`git rm -f`, удаление staged). Важно: `tests/core.test.js:75` воссоздаёт их при каждом полном прогоне `verify.py`, а `tests/browser.test.py:478` открывает `courtyard.kcad` — при запуске browser-сьюта отдельно без предварительного `core.test.js` он упадёт. `examples/` исключён из `fingerprint`, поэтому существующая верификация остаётся валидной; после полного прогона ожидайте два новых неотслеживаемых файла.

---

## 2. Архитектура и её риски

**Что хорошо:** нет фреймворков и CDN; офлайн-standalone открывается двойным кликом; WebGPU с fallback на Canvas; локальный сервер слушает только `127.0.0.1`, имеет allowlist Host/Origin + заголовок `X-Kestrel-Client`, блокирует path traversal и dot-каталоги, ограничивает тело запроса 64 МиБ, вызывает конвертеры и воркеры с фиксированным argv, `shell=False` и таймаутом 60 с; в `src` нет активного `console.log`, нет `eval`/`new Function`, глобальная поверхность фактически одна (`root.Kestrel`).

**Риски:**
- **`app.js` — монолит** на 5 275 строк, 188 методов. Крупнейшие: `trimExtend` ~603 строки, `run` ~494, `acceptPoint` ~391, `enclosingBoundary` ~301, `bind` ~244. Другой файл больше 2 000 строк нет.
- **Порядковая связность:** 49 скриптов подключаются последовательно; любая новая зависимость должна быть вручную добавлена и в `index.html`, и в жёстко зашитый список воркера в `tools/build.py:14` (там уже есть лишний `iso286.js` по сравнению с `io-worker.js:2`). Рассинхронизация молчалива.
- **13 одинаковых обёрток `App.prototype.run`** (`acis-ui.js:18`, `constraints-ui.js:32`, `dynamic-blocks-ui.js:68`, `fields-ui.js:44`, `fonts-ui.js:15`, `kernel-ui.js:24`, `mtext-ui.js:22`, `native-analysis-ui.js:10`, `native-curves-ui.js:8`, `production-ui.js:74`, `source-ui.js:63`, `spatial-ui.js:35`, `text-search-ui.js:9`) — централизуемый dispatch вместо цепочки патчей.
- **Мёртвый код:** `src/part-sketch-shortcuts.js` не подключён в `index.html`, `installPartSketchShortcuts` нигде не вызывается (файл при этом упомянут в `README.md:184`); `app.js:5262` вызывает `K.installAdvancedUI?.()`, которого не существует — тихий no-op; `part-sketch-mode.js` дважды экспортирует один и тот же объект API (`:379`, `:440`).
- **Хрупкий тест:** `tests/hatch-screenshot.test.js:7–11` вырезает `enclosingBoundary()` из текста `src/app.js` и компилирует через `new Function(...)` — любое переформатирование метода ломает тест.
- `native_worker()` в `serve.py:215` разрешает `font_engine.py`, которого нет в `tools/`.

---

## 3. Качество верификации: сильные стороны и слепые зоны

**Сильные:** `tools/quality.py:24–44` перекрёстно сверяет результаты, отклоняет любые `failed` и JS-ошибки; `require_verified()` перед публикацией проверяет отпечаток, SHA standalone и равенство отчётов; `fingerprint` покрывает `src/`, `tools/`, `tests/`, `index.html`, workflow'ы и `third_party/`, но **не** покрывает `docs/`, `inventcraft/`, `examples/`, `previews/`.

**Слепые зоны (важно для доверия к «0 failed»):**
1. `tests/results/browser-results.json`: проверка «DWG saved with .dxf opens via codec bridge» имеет `status: passed`, но `detail: skipped (DWG codec bridge requires the local server…)` — причина в `tests/browser.test.py:28–39`. То есть **skip замаскирован под pass**.
2. `tests/results/server-results.json`: честный `skipped` — символьные ссылки запрещены Windows (`WinError 1314`); `quality.reports()` это игнорирует.
3. `tests/part-sweep-loft.test.py:31–37`: при отсутствии CadQuery пишет `skipped` и `sys.exit(0)` — **целый сьют молча зелёный**. Другие нативные сьюты (`acis.test.py`) CadQuery импортируют безусловно, поэтому полный `verify.py` требует ядра.
4. `build-info.json`: `webgpu_hardware_verified: false`, `native_dwg_codec_verified: false`; `VERIFICATION.md:107–109` прямо говорит, что реальные WebGPU и DWG-кодек не проверялись.
5. `verify_output.txt` (7 845 B, закоммичен) — **старый провальный запуск** от 01.12: `RuntimeError: Test suite did not create a fresh result report: node tests\assembly.test.js`. Он вводит в заблуждение; актуальный результат — в `build-info.json`/`VERIFICATION.md`.
6. `SHA256SUMS`: из 57 записей **51 не совпадает**, 4 отсутствуют (в т.ч. `Kestrel-CAD.html`, `build-info.json`, часть `previews/`). CI пересобирает манифест в `pages.yml:30`, но ни `quality.py`, ни `verify.yml` его не проверяют.
7. CI-запуски (`verify.yml`, `pages.yml`, `apply-source.yml`, `import-v2.yml`) есть, но **логи/отчёты CI в репозитории не хранятся**: единственная записанная верификация — локальная (`source_commit: "local"`).

---

## 4. Найденные проблемы по приоритетам

### P0 — блокирующие (реализация не соответствует заявленному)

**4.1. Views from model — заглушки, и одна деструктивная команда.** `src/app.js:3120–3139`: `_createViewBlock()` всегда строит прямоугольник `[-2,-2]…[2,2]`, аргумент `solid` не используется. `:3141–3169`: Top/Front/Right/Left/Back/Iso просто делегируют ему. `:3172–3185`: разрез — тот же прямоугольник + `ANSI31`. `:3188–3204`: деталь — фиксированная окружность радиуса 2. `:3207–3217`: `_updateAllViews()` удаляет все `INSERT view-*` и пишет `'Update View triggered (placeholder)'`, **не воссоздаёт**. Эндпоинтов `/api/section-view` и `/api/project-view` в `tools/serve.py:97–136` нет, хотя они предлагались в `docs/DRAWING-ASSEMBLY-ANALYSIS.md:202–203`. Это главный кандидат на ближайший спринт.

**4.2. `generate-bom` падает.** `src/app.js:1333–1334` вызывает `this._generateBOM()`, но определения нет ни в `src`, ни в `tools` (только эти два вызова + собранный HTML). Команда из TASK-2 «BOM and Balloons» не работает.

**4.3. Повреждённые символы в UI.** Байты подтверждены напрямую: `src/app.js:499` содержит `Filter browser\u0102\u02d8\u00e2\u202a\u00ac\u00c2\u2026` вместо «Filter browser…»; `:2021` — те же «Provide coordinates…»; `:4945` — `⌀ Ø R □ ± °` превратились в `Ă˘Ĺšâ‚¬ Ä‚Â…`. Диалог допуска (README.md:95) показывает пользователю кракозябры вместо символов. `README.md:156–157`: `\x07ssembly` вместо `assembly`, `feature history \xe2\x86\x92 part` — смешанные повреждения.

**4.4. Сборочные/ассамблейные операции — заглушки.** `app.js:3287` `density = 1 // TODO`; `:3317` `center = [0,0,0] // TODO`; `:3351/3369/3383` жёстко заданные оси шарниров; `:3483` выноска всегда привязана к первому компоненту. Это противоречит заявленным в `README.md:140–142` «mass properties» и критериям TASK-2.

### P1 — доверие, интеграция, комплаенс

**4.5. Мёртвый код и висячие хуки** — см. §2. Минимальная цена исправления, высокий эффект: убрать файл или подключить и вызвать installer; убрать `installAdvancedUI?.()`; убрать дублирующий экспорт.

**4.6. Документация.** 22 битые ссылки из 29 в `README.md:193–195` (файлы удалены коммитом `47cbabd`, восстанавливаются из git); описание `docs/SKETCH-WORKFLOW.md:120–128` честно перечисляет partial-функции; `docs/SKETCH-WORKFLOW-ANALYSIS.md:806–835` содержит **12 открытых вопросов**, требующих решения пользователя (нормали XZ, undo policy, workpoint, scope Smooth/driven, атрибуция, browser vs OCCT regions).

**4.7. Честность верификации** — см. §3 (пункты 1–6). Минимум: развести skip и pass в `browser.test.py`, явно помечать отсутствие ядра, починить `verify_output.txt` и `SHA256SUMS`.

**4.8. Лицензионный комплаенс.** `LibreDWG.7z` (5,998,342 B) закоммичен и попадает в публикуемый ZIP (`tools/stage_site.py:35–40`), хотя `README.md:199` говорит «никогда не bundle». Внутри — GPLv3-бинарники, в архиве нет полного текста лицензии. Root `THIRD-PARTY-NOTICES.md` не упоминает LibreDWG/GPLv3, bidi-shaper + Unicode License 3.0 и порт `weiniuyun/fit-calculator` (упомянут только в README). Требуется решение: удалить архив из репозитория или добавить корректные уведомления/лицензию и править формулировку README.

**4.9. Хрупкость окружения.** Полный `verify.py` требует `.venv` с CadQuery, `CHROMIUM_PATH`, часто `PYTHONUTF8=1`; системный Python 3.15 без CadQuery проваливает `acis.test.py`. На Windows не действуют POSIX rlimits воркеров (`kernel.py:562–567`, `part_worker.py:11–17`) — остаётся только 60-секундный wall-clock и лимиты I/O сервера.

### P2 — долгосрочные и стратегические

**4.10. Архитектурный долг:** `app.js` монолит, 13 дублирующих `run`-обёрток, 8 пар точных дублей длинных строк (`part-sketch-mode.js:379/440`, `renderer.js:218/295`, `app.js:3035/3050`, `2790/2809`, `2991/4321`, `4442/4828`, `fields-ui.js:8` ↔ `mtext-ui.js:7`), `own = …hasOwnProperty…` переопределён в 8 модулях.

**4.11. Гигиена репозитория:** `null` — 8 004-B обрывок `src/app.js:5246+` (случайная redirect-artifact, коммит `f941d2e`); `image.png` — 345 КБ, нигде не используется; `inventcraft/**` добавляет ~16 МБ больших `.icdraw`; 6 примитивных `tests/trim-*.py` без единого `assert` — ручные отладочные скрипты, не тесты.

**4.12. Остатки серверной поверхности:** `KESTREL_DWG2DXF`/`KESTREL_DXF2DWG` из env позволяют запустить произвольный бинарник с фиксированными аргументами; `__pycache__/` и `tests/results/` доступны раздаче (не dot-каталоги); ошибки конвертера возвращают до 3 500 символов сырого лога; общий semaphore(1) сериализует DWG и B-rep (при медленном запросе — 429 для остальных); аутентификации нет (для локального инструмента приемлемо, но граница — именно localhost).

**4.13. Отсутствие MCP-поверхности** у KestrelCAD, тогда как вендоренный InventCraft содержит ~5k строк MCP-сервера. `docs/INVENTCRAFT-ANALYSIS.md:122–127` явно помечает это как SKIP. Стратегический выбор, а не баг.

**4.14. Потолок точности обмена:** DXF — только подмножество AC1015/R2000; новые таблицы/лидеры/нелинейные размеры экспортируются как display geometry; UCS, ассоциативности и layouts — нативные только; DWG — через внешний LibreDWG, недоступен на GitHub Pages; SAT/SAB — планарные; Big Font SHX не реализован (`src/fonts-ui.js:17`); базовые 3D-инструменты дают полигональные меши, не точные аналитические тела (`README.md:152`).

---

## 5. Карта пробелов по подсистемам (что уже честно задокументировано)

| Подсистема | Ключевые ограничения (источник) |
|---|---|
| Part modeling | Нет ARC в редакторе эскиза (движок поддерживает), нет sheet-metal/threads/CAM/FEA, подсветка граней только на нативных телах; persistent naming — «fingerprints», не формальный OCC (`README.md:69`, `docs/PART-MODELING.md:67–88`, `docs/FEATURE-HISTORY.md:74–85`) |
| Sketching | `Smooth` = coincident+tangent+equal-curvature, не полный G2; driven — частично; `to-next`/`through-all` — частично; `extract_profiles_regions` не подключён к `apply_feature`; `app.part`/`part.result` — частично; projected geometry не участвует в профилях; `stale`; нет `workpoint`; нет persistent topological naming (`docs/SKETCH-WORKFLOW.md:120–128`) |
| Solver | Плоский нелинейный, 1 plane на drawing, лимиты ≤256 ограничений / ≤512 скаляров / ≤160 переменных / ≤128 параметров; ранг локального Якобиана ≠ доказательство глобальной независимости; нет DOF-подсветки/null-space (`docs/SKETCH-WORKFLOW-ANALYSIS.md:112–144`) |
| Assembly | Bounded numerical solver, не contact/deformable engine; нет нативной структуры B-rep сборки; DXF INSERT-исследуют по-разному downstream; BOM uniqueness не решена (`README.md:142`, `docs/DRAWING-ASSEMBLY-ANALYSIS.md:72–75,185–194`) |
| Drawing | PLOT — только top-view, не полноценный paper space; Stage B (staleness по хэшу) не реализован (`README.md:87`, `docs/DRAWING-ASSEMBLY-ANALYSIS.md:37–38,196–207`) |
| Kernel | CadQuery/OCP опционален; без него сохранённые part — read-only с кэш-мешем; STEP экспорт требует rebuild; not ACIS, не читает/пишет SAT/SAB (`README.md:69,127,138`, `docs/FEATURE-HISTORY.md:69–72`) |
| Обмен | См. 4.14 |
| MCP | Отсутствует (`docs/INVENTCRAFT-ANALYSIS.md:122–127`) |

---

## 6. Куда двигаться: рекомендуемый план

### Фаза 0 — «Гигиена и доверие» (1–2 дня)
**Цель:** устранить дефекты, которые стоят дёшево, но подрывают доверие к продукту.
1. Починить кодировку в `src/app.js:499, 2021, 4945, 784` и `README.md:156–157` (BEL → `a`, mojibake → `…`, `⌀ Ø R □ ± °`). Проверить собранный `Kestrel-CAD.html` после пересборки.
2. Добавить `_generateBOM()` (или явно отключить команду с сообщением) и покрыть node-тестом; убрать/подключить `part-sketch-shortcuts.js`, убрать `installAdvancedUI?.()`.
3. Восстановить 22 документа из git либо заменить ссылки на существующие; зафиксировать кодировку UTF-8 в CI-проверке (`grep` на BEL/mojibake).
4. Развести skip/pass в `tests/browser.test.py:28–39`, пометить `part-sweep-loft` как «skipped due to missing kernel» в сводке, обновить `SHA256SUMS` через `tools/update_manifest.py`, удалить или переименовать `verify_output.txt` (актуальный результат — `build-info.json`/`VERIFICATION.md`).
5. Решить судьбу `LibreDWG.7z`: либо убрать из репозитория и оставить только установку через `install.bat`, либо добавить GPLv3 + недостающие уведомления и исправить «never bundled» в README.

**Критерий готовности:** `python tools/verify.py` зелёный, `git status` не содержит случайных правок примеров после прогона, `SHA256SUMS` совпадает, ни одного BEL/mojibake в `src` и README.

### Фаза 1 — «Views/BOM: сделать или честно убрать» (1–2 недели)
**Цель:** устранить главный функциональный обман.
1. Выбрать путь A (реальный HLR/разрез через OCCT: эндпоинты `/api/project-view`, `/api/section-view`, генерация из текущего тела, сохранение linked metadata) или путь B (убрать команды из меню до готовности и оставить явное сообщение «not implemented»). **Нельзя оставлять текущее состояние.**
2. Для `_updateAllViews()`: либо регенерация из сохранённых параметров вида, либо запрет команды; добавить тест, который проверяет, что после `Update View` существуют entity с геометрией, отличной от фиксированного прямоугольника.
3. Реализовать `_generateBOM` + `Update BOM`/CSV, убрать хардкоды density/center/осей, привязать balloon к выбранному компоненту.

**Критерий:** пример теста «создал вид из куба → получил 4 его ребра в проекции, а не прямоугольник 4×4»; BOM открывается без TypeError.

### Фаза 2 — «Эскизник: закрыть объявленные partials» (2–4 недели)
**Цель:** выполнить обещания `docs/SKETCH-WORKFLOW.md:120–128` и снять 12 вопросов из `SKETCH-WORKFLOW-ANALYSIS.md:806–835`.
Приоритет внутри фазы: (1) подключить `extract_profiles_regions` к `apply_feature` (regions между пересекающимися линиями, construction/reference уже исключаются); (2) настоящие driven/reference dimensions и `Smooth` G2; (3) `to-next`/`through-all`; (4) `workpoint`, `stale`, `app.part`/`part.result` sync; (5) snapping/профили для projected geometry. Сохранить инвариант: «no Drawing-workspace changes», один undo на действие, off-line эскизы без ядра.

### Фаза 3 — «Архитектура» (параллельно, 3–6 недель)
**Цель:** снизить стоимость следующих фич.
1. Ввести единый `command dispatch` вместо 13 `App.prototype.run`-обёрток: таблица `{commandId → handler}` в одном модуле.
2. Разбить `app.js` на домены (document/timeline, drawing tools, assembly, views/BOM, dialogs, command line) через те же IIFE-модули, не ломая order-dependent загрузку; добавить проверку в `verify.py`, что каждый `src/*.js` либо в `index.html`, либо явно помечен как worker/vendor.
3. Устранить дубли (см. §4.10), заменить хрупкий `new Function` в `hatch-screenshot.test.js` на экспорт функции.

### Фаза 4 — «Стратегия»
- Решить вопрос MCP (портировать минимальный read-only surface из InventCraft или зафиксировать отказ в docs).
- Поднять потолок DXF-фидельности и снять зависимость от LibreDWG (или легализовать её).
- Улучшить UX ядра: внятная диагностика отсутствия CadQuery/OCP вместо «engine not installed» на любой ImportError; не молча обнулять `triangle_faces` (`kernel.py:240–241`).

### Инварианты, которые нельзя ломать
`.kcad` v1–v4 читается; офлайн-standalone открывается без сервера; опциональность ядра; английский UI; undo не сохраняется на диск (80 снапшотов / 32 МБ); уже выбранный Drawing-воркспейс не меняется эскизными фичами; `inventcraft/` — read-only источник идей, исключён из build/verify/fingerprint; `tools/verify.py` остаётся зелёным.

---

## 7. Приложение: команды для воспроизведения

```powershell
# Быстрая проверка JS-сьютов (gpu.test.js — браузерный, ожидаемо падает в Node)
Get-ChildItem tests -Filter *.test.js -File | ForEach-Object { node $_.FullName }

# Полная верификация (нужны .venv + Chromium + CadQuery)
.\.venv\Scripts\python.exe tools\verify.py --previews

# Сверка отпечатка и отчётов с записанными артефактами
.\.venv\Scripts\python.exe -c "import json,sys; sys.path.insert(0,'tools'); import quality; b=json.load(open('build-info.json')); print(quality.fingerprint('.'), b['fingerprint'], len(quality.reports('.')))"

# Проверка целостности standalone (ожидается SHA 615c5154…d6f6)
python tools\build.py; Get-FileHash Kestrel-CAD.html -Algorithm SHA256
```

**Источники выводов:** `README.md`, `docs/*.md` (11 файлов), `src/*.js`, `tools/{build,serve,kernel,part_worker,quality,verify,update_manifest,stage_site}.py`, `.github/workflows/*.yml`, `requirements*.txt`, `install.bat`, `build-info.json`, `VERIFICATION.md`, `SHA256SUMS`, `tests/results/*.json`, `git log`/`git status`. Все ссылки вида `file:line` указывают на состояние HEAD `f7da660`.
