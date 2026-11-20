# Примечания (спорные места и открытые вопросы)

1. **`current_stage` — два источника истины** (`core/domain/session.py:SessionState.set_result`,
   `core/pipeline/invalidation.py:_refresh_current_stage`; §5.12). `set_result` выставляет поле
   по последнему записанному результату, а `_refresh_current_stage` пересчитывает его как первую
   стадию в `AWAITING_INPUT`/`FAILED`. При вызове `_mark_stale` (без `set_result`) поле меняется
   только вторым путём; семантика «кто последний, тот и прав» держится на порядке вызовов в
   `Session._execute`/`_process_stage`.
2. **Зеркалирование `stage_params` S5↔S9** (`core/pipeline/session.py:_store_params`; §5.8).
   `submit(S9, …)` перезаписывает `stage_params[S5]` словарём параметров S9 (и наоборот), хотя
   `S5Params`/`S9Params` — разные модели. Латентный баг для `rerun(S5)`; в
   `invalidate_incompatible` обойдён переходом на `StageResult.params`.
3. **`invalidate_incompatible` — fallback параметров** (`core/pipeline/invalidation.py:invalidate_incompatible`;
   §2.17). Параметры потомка берутся из `current.params` с fallback на `stage_params_of`; если оба
   пусты (стадия выполнена до появления штамповки `params`), сравнение даёт ложное
   «несовместимо», и потомок инвалидируется всегда.
4. **`_mark_stale` не идемпотентен по `input_hash`** (`core/pipeline/invalidation.py:_mark_stale`;
   §2.17). Для уже-`STALE`-с-пустыми-`outputs` стадии ранний `continue` оставляет прежний
   `input_hash`; новый хэш проставляет только вызывающий код (`invalidate_incompatible` через
   `model_copy`).
5. **`build_table` — `alpha` эвристикой** (`core/criteria/comparison.py:build_table`; §2.26).
   `alpha` определяется эвристикой: берётся `alpha` первого `CriteriaResult`, у которого он не
   `None`, иначе `_DEFAULT_ALPHA`; `CriteriaSettings` в функцию не передаются. При смеси α по
   разным законам таблица получит α первого встретившегося.
6. **`build_table` — `decision` из `any(ACCEPT)`** (`core/criteria/comparison.py:build_table`;
   §2.8). Если хотя бы один применимый критерий дал `ACCEPT`, вся строка `ACCEPT`; частичное
   отвержение нигде не отражается, кроме `warnings`.
7. **`_minstat_key`/`_maxp_key` — `None` в ключах сортировки**
   (`core/criteria/comparison.py:_minstat_key`, `_maxp_key`; §2.26). `None` заменяется на
   `-1.0`/`inf` для сортировки; строка с `best_p_value is None`, но `applicable=True`, получит
   худший ключ и не может выиграть, хотя формально применима.
8. **`SelectionRule.MANUAL` требует уже проставленного `best`** (`core/enums.py:SelectionRule`;
   `core/pipeline/stages/s10_comparison.py:run`; §3, §2.26). `SelectionRule.MANUAL` и
   `TailMerging.NONE` не связаны; `S10Params.rule = MANUAL` требует, чтобы `ComparisonTable.best`
   уже был кем-то проставлен, иначе `select_best` вернёт `None` →
   `StageResult.failure(code="no_winner")`.
9. **Асимметрия `distribution`** (`core/domain/criteria.py:ComparisonRow.distribution`,
   `CriteriaResult.distribution`; §2.8). `ComparisonRow.distribution` — обязательное поле, а
   `CriteriaResult.distribution` — `DistributionId | None`; `s10/engine` закрывает асимметрию
   через `model_copy(update={"distribution": dist_id})` в `core/criteria/engine.py:evaluate_family`.
10. **Глубокая копия `SessionState` в `s10_comparison.run`**
    (`core/pipeline/stages/s10_comparison.py:run`). Проекция состояния в доменную модель для
    расчёта обоснования: `_auto_rationale(state.model_copy(update={"comparison": table}), …)`
    копирует весь `SessionState` только чтобы подставить таблицу; копия deep, стоимость растёт
    с историей ревизий.
11. **`spec.validate` недостижим из оркестрации** (`core/pipeline/session.py:_process_stage`;
    §2.15, §2.19). `spec.validate` не вызывается; все 12 реализаций `validate` недостижимы из
    оркестрации и работают только через `registry.as_stage(...).validate(...)`. Непустой список
    ошибок нигде не превращается в `StageResult.failure`.
12. **S1 присваивает состояние до `FAILED`** (`core/pipeline/stages/s1_data_input.py:run`;
    §2.18). При `report.ok == False` стадия возвращает `FAILED`, но перед этим уже выполнила
    `state.dataset = dataset`, `state.context = context`, `state.validation = ...`; из-за
    `if stamped.status is DONE` в `_execute` эти присваивания не откатываются, и состояние
    содержит данные провалившейся стадии.
13. **S9 присваивает состояние до `FAILED`** (`core/pipeline/stages/s9_goodness_of_fit.py:run`).
    Аналогично присваивает `state.criteria_settings` и `state.criteria_results` до возврата; при
    последующем `return StageResult.failure(... code="no_applicable_criteria")` состояние
    остаётся частично изменённым.
14. **`_apply_outputs`: `setattr` без валидации** (`core/pipeline/session.py:_apply_outputs`;
    §2.18). `setattr` идёт без валидации (`validate_assignment=False`), поэтому несоответствие
    типа (например, `dict` в поле `variation`) не отлавливается и проявится позже;
    `except Exception` вокруг `setattr` срабатывает только на frozen/несуществующем атрибуте.
15. **`_OUTPUT_FIELDS`: пять ключей без маппинга** (`core/pipeline/session.py:_OUTPUT_FIELDS`;
    §2.0, §2.18). Ключи `S2.binning`, `S4.candidates`, `S4.selected`, `S4.heuristics`,
    `S11.paths` не отображаются ни в одно поле, хотя `S4.selected` совпадает по имени с полем
    `SessionState.selected` (в таблице его нет, поэтому `state.selected` от S4 не заполняется).
    Пять ключей доступны только в `StageResult.outputs`/`artifacts`.
16. **`_mark_stale`: две схемы `revision`** (`core/pipeline/invalidation.py:_mark_stale`;
    §2.17). Для стадии без результата/в `PENDING` создаётся `StageResult` с
    `revision=state.revision_counter` без инкремента и без записи в `history`; две стадии,
    инвалидированные в одном вызове, получают одинаковый `revision`. Для готовых стадий
    используется `_next_revision` (инкремент и запись в историю) — две разные схемы нумерации
    в одной функции.
17. **`invalidate_incompatible` пишет в `results` в обход `set_result`**
    (`core/pipeline/invalidation.py:invalidate_incompatible`; §2.17). Результат `_mark_stale`
    переписывается через
    `state.results[order_stage] = marked.model_copy(update={"input_hash": expected})` в обход
    `set_result`; `history` хранит запись с прежним `input_hash`, а `results` — с новым, то есть
    актуальный результат и последняя ревизия расходятся по полю `input_hash`.
18. **`invalidate_incompatible`: пустые параметры → инвалидация всегда**
    (`core/pipeline/invalidation.py:invalidate_incompatible`; §2.17). То же место, что
    примечание 3: при пустых `current.params` и пустых `stage_params_of(...)` вычисление идёт
    по `{}`, что даёт заведомо иной хэш, чем был посчитан в `_execute`, и стадия
    инвалидируется всегда.
19. **Зеркалирование `stage_params` S5↔S9** (`core/pipeline/session.py:_store_params`; §5.8).
    То же место, что примечание 2: двустороннее зеркалирование через `_SHARED_CONTROL_POINT`;
    `submit(S9, …)` записывает параметры S9 в `stage_params[S5]`, хотя `S5Params` и `S9Params` —
    разные модели.
20. **`_to_jsonable`: нефинитные `float`** (`core/pipeline/hashing.py:_to_jsonable`; §2.14).
    `float` возвращается как есть, `NaN`/`inf` не нормализуются, а `canonical_json` вызывает
    `json.dumps(..., allow_nan=False)`, поэтому нефинитное значение в параметрах приводит к
    `ValueError` из недр `json`, а не к доменной ошибке. В `core/io/serialization.py:to_jsonable`
    для того же случая нефинитный `float` заменяется на `None` — две разные политики в двух
    модулях.
21. **`_to_jsonable`: `sorted` по `set`/`frozenset` и приведение ключей `Mapping`**
    (`core/pipeline/hashing.py:_to_jsonable`). `sorted(...)` падает с `TypeError` на смешанных
    типах (например, `{1, "a"}`) и на несравнимых приведённых значениях; приведение ключей
    `Mapping` к `str` может схлопнуть ключи `1` и `"1"`.
22. **`compute_input_hash`: приведение `stage_id`** (`core/pipeline/hashing.py:compute_input_hash`;
    §2.14). В текущей реализации `stage_id` и ключи `upstream_hashes` приводятся через
    `value if isinstance(…, StageId) else str(…)`, поэтому передача строки вместо `StageId` не
    даёт `AttributeError` (в отличие от утверждения источника `p1.md`). Риск остаётся только в
    каноническом представлении произвольного объекта: для строк-слагов `str("S1")` и
    `StageId.S1.value` совпадают, но для произвольного значения результат может отличаться от
    ожидаемого.
23. `S1Params.context_confirmed` попадает в CP2, но `run` и `validate` его не читают; подтверждение контекста не влияет на выполнение.
24. `S3Params.scale` экспонируется в CP3 (`linear`/`log`), но `run` его не читает; масштаб не меняет `edf` и `histogram`.
25. `S11Params.formats` экспонируется в CP6, но `run` его не читает; формат задаётся аргументом `fmt` у `Session.export_report`.
26. `S59Params.max_bins` переносится в `CriteriaSettings`, но S5, S9 и `core/criteria/*` его не читают; разбиение определяется в S3.
27. `FieldSpec.example` поддерживается `to_json_schema()`, но `describe_control_point` его не заполняет; в схемах поле отсутствует.
28. `ControlPoint.validators` содержит декларативные строки, которые нигде не исполняются; фактическая валидация идёт через `params_model.model_validate`.
29. `FieldSpec.range` имеет тип `tuple[float, float]`, поэтому для integer-полей `minimum`/`maximum` в JSON Schema могут быть float.
30. Строка CP4 `"для fisher выдаётся warning"` описывает поведение, а не исполняемое правило проверки.
31. CP6 может содержать поле `best` типа ENUM с `default=None`; при `selected is None` это нестандартное значение вне enum в JSON Schema.
32. `fit_loc_fixed_fallback` и `fit_bounds_relaxed` упоминаются исторически, но текущая реализация их не формирует.
33. Статическое предупреждение `binom_n_required` добавляется любому биномиальному фиту, включая случай заданного в конфигурации `n`.
34. `DistributionFamily.support` заполняется, но не читается; проверки носителя выполняются через собственные множества эвристик.
35. `DistributionFamily.scipy_obj` публично всегда возвращает `None`, поэтому внешнее обращение не получает объект распределения.
36. `CriteriaSettings.chi2_criteria` вычисляет подмножество критериев, но фактические проверки используют `criterion.uses_chi2` напрямую.
37. `ComparisonTable.applicable_rows` и `distributions` вычисляются при каждом обращении; `distributions` в `core/` не используется.
38. `SessionState.histories` возвращает тот же словарь, что `history`; мутация через него обходит `set_result` и не увеличивает `revision_counter`.
39. **`core/criteria/pearson.py:run_pearson`** — `m` (число оценённых параметров) не хранится ни в `TheoreticalFreqs`, ни в `CriteriaSettings`; фактическое значение приходит только из `engine.evaluate_family` через keyword `n_params`. Прямой вызов `run_pearson(freqs, settings)` даёт `ddof=0` и завышает `p-value`.
40. **`core/criteria/kolmogorov.py:run_kolmogorov`** — `Config.computation.ks_min_n` и `ks_lilliefors` не используются: порог зашит константой `_MIN_N_KS = 5`, поправка Лиллиефорса не применяется, на `normal`/`exponential` выдаётся только предупреждение.
41. **`core/criteria/pearson.py` и `core/criteria/kolmogorov.py`** — `CriteriaResult.reason` заполняется кодом, а `StageError` не создаётся; то есть неприменимость критерия видна только в `reason`/`applicable`, но не в `errors`.
42. **`core/criteria/engine.py:evaluate_family`** — `applicability(...)` вызывается только для `logger.debug`; фактическое решение о применимости принимают сами `run_*`. Двойная проверка, способная разойтись (например, `applicability` требует `freqs` для χ²-критериев, а `run_romanovsky` их не видит).
43. **`core/criteria/engine.py:evaluate_family`** — `except Exception` вокруг каждого критерия превращает любую ошибку в `criterion_error`, поэтому причина (например, `TypeError` из `scipy`) теряется, остаётся только `logger.exception`.
44. **`core/criteria/romanovsky.py:run_romanovsky`** — `_THRESHOLD` дублируется в `yastremsky.py` как независимая константа; обе равны `3.0`, но связь не выражена.
45. **`core/criteria/romanovsky.py` / `yastremsky.py`** — `p_value=None`, `statistic` знакопеременна, а `warnings` содержит информационную строку `"…threshold: …гипотеза не отвергается"` даже при `REJECT`; текст предупреждения не отражает фактическое решение.
46. **`core/criteria/comparison.py:build_table`** — `alpha` берётся как первое непустое значение среди результатов, поэтому при разных α по законам таблица получает α первого встретившегося; `CriteriaSettings` в функцию не передаются.
47. **`core/criteria/comparison.py:build_table`** — `decision` строки равен `ACCEPT`, если хотя бы один применимый критерий дал `ACCEPT`; частичное отвержение отражено только в `warnings`.
48. **`core/criteria/comparison.py:_maxp_key` / `_minstat_key`** — отсутствующие значения подменяются `-1.0`/`inf`; строка с `applicable=True` и `best_p_value=None` не может выиграть по `MAX_PVALUE`.
49. **`core/distributions/freqs.py:merge_rare_intervals`** — слияние идёт по самому редкому интервалу, а не по первому слева; итоговая конфигурация групп зависит от порядка значений в `expected` при равных частотах, а при `rule=TO_NEIGHBOUR` выбор соседа определяется только `expected`, без учёта `observed`.
50. **`core/distributions/freqs.py:merge_rare_intervals`** — при `rule=TailMerging.NONE` и при `len(exp) < 2` возвращается `merged=False`, но `group_map` всё равно строится (`[[0], [1], …]`), поэтому признак «объединение не выполнялось» неотличим от «объединять было нечего».
51. **`core/distributions/freqs.py:_group_edges`** — при выходе индекса за `edges` выполняется `break`, из-за чего возвращённые `bin_edges` короче числа групп; `TheoreticalFreqs` при этом не проверяет согласованность `len(bin_edges) - 1` и `n_groups`.
52. **`core/distributions/probs.py:interval_probs`** — вероятности не нормируются к единице: сумма может быть заметно меньше 1 при узком наборе интервалов, а `pearson` затем масштабирует ожидаемые частоты (см. п. 1 по `expected_rescaled`), из-за чего `n·p` и наблюдаемые суммы могут расходиться дважды.
53. **`core/distributions/probs.py:discrete_probs`** — границы строятся как полуцелые окрестности (`x ± 0.5`), поэтому `TheoreticalProbs.bin_edges` для дискретного закона не совпадают с `Histogram.bin_edges` из S3 (там уникальные значения), и S8 сопоставляет их по длине, а не по значениям.
54. **`core/distributions/cdf.py:theoretical_cdf`** — `stepwise` выставляется по `family.is_discrete`, но функция не запрещает вызов на дискретном законе; для дискретного распределения непрерывная сетка даёт «лестницу» с произвольным шагом.
55. **`core/distributions/heuristics.py:_score_family`** — штраф `score *= 0.5` при `discrete_context` применяется и к `fisher`/`gamma`/`chi2`, у которых базовый балл и без того низкий, а признаки «непрерывности» данных не проверяются; порог `_INCLUDE_THRESHOLD = 0.30` и правило «верхняя тройка» могут включить закон с баллом, не согласующимся с носителем (носитель проверяется отдельно, но несовпадение типа — только штрафом).
56. **`core/distributions/heuristics.py:suggest_candidates`** — при `_features(...) is None` возвращается `[]`, а `S4.run` на это отвечает `StageResult.failure(code="no_candidates")`, то есть отсутствие данных для эвристик становится ошибкой стадии, а не пустым списком кандидатов.
57. **`core/distributions/fitting.py:fit_warnings`** — коды `fit_loc_fixed_fallback` и `fit_bounds_relaxed` остались в описаниях прошлых ревизий; фактически пути их формирования удалены, предупреждения не возникают.
58. **`core/io/loaders.py:load_csv`, `load_any`** — параметр `config` объявлен в сигнатуре, но не используется ни в одной ветке (мёртвый параметр).
59. **`core/io/loaders.py:load_any`** — строка без расширения трактуется как JSON-массив: путь вида `data.txt` или путь с опечаткой даёт `ValueError` про «не является путём к файлу или JSON-массивом», а не `FileNotFoundError`; при этом `Dataset` на входе принимается (ветка `isinstance(source, Dataset)`), хотя тип аргумента `Any` этого не описывает.
60. **`core/io/loaders.py:load_csv`** — при нескольких числовых колонках выбор фиксируется логом `logger.info`, способы повлиять отсутствуют (аргумент `config` не читается); данные будут молча взяты из первой колонки.
61. **`core/io/loaders.py:_split_values`** — `missing_count` объединяет и настоящие пропуски, и неразбираемые строки (`"abc"`), поэтому опечатка в данных выглядит как пропуск, а `validate_dataset` сообщает `missing_values` без указания, что часть значений была текстом.
62. **`core/io/loaders.py:load_json`** — при отсутствии ключей из `_JSON_VALUE_KEYS` берётся словарь скалярных значений в порядке ключей JSON, то есть результат зависит от порядка полей в файле.
63. **`core/io/serialization.py:to_jsonable` против `core/pipeline/hashing.py:_to_jsonable`** — две разные политики для нефинитных `float`: здесь `NaN`/`inf` → `None`, там значение остаётся и `json.dumps(..., allow_nan=False)` поднимает `ValueError`.
64. **`core/io/serialization.py:load_session` и `core/pipeline/session.py:Session.restore`** — одинаковое условие (несовместимая `schema_version`) даёт разные исключения: `SerializationError` через `load_session`/`read_session` и `ValueError` через `SessionState.from_json`/`Session.restore`.
65. **`core/io/serialization.py:to_jsonable`** — `sorted()` по `set`/`frozenset` падает `TypeError` на смешанных типах; приведение ключей `Mapping` к `str` схлопывает `1` и `"1"`.
66. **`core/io/validators.py:validate_dataset`** — код `missing_values` попадает в `errors`, хотя данные уже очищены и пригодны; при этом `core/pipeline/stages/s1_data_input.py:_validate_data` считает пропуски неблокирующими (`warnings`). Два валидатора расходятся в трактовке одного и того же условия.
67. **`core/io/validators.py:validate_context`** — код `data_validation` совпадает с `code` класса `DataValidationError` из `core/errors.py`, но это `StageError`, а не исключение; одно и то же имя обозначает две разные сущности.
68. **`core/io/validators.py:validate_dataset`** — проверка выбросов выполняется при `values.size > 2` без верхнего ограничения на `outlier_z`; при `std == 0` блок молча пропускается, то есть одинаковые значения никогда не считаются выбросами.
69. **`core/report/builder.py:build_report`** — payload секции `dataset` и поле `Report.dataset_summary` формируются одним и тем же вызовом `_dataset_section`, то есть данные дублируются в отчёте дважды.
70. **`core/report/builder.py:_context_section`** — секция `context` смешивает сведения о данных (`DataContext`) с настройками расчётов (`computation`), из-за чего `kind="json"` содержит разнородные ключи.
71. **`core/report/markdown_report.py:table_md`** — «лишние» ячейки строки обрезаются по числу заголовков без предупреждения; при пустых `rows` печатается строка из `"—"`, что визуально неотличимо от строки с пустыми значениями.
72. **`core/report/markdown_report.py:_render_section`** — для секции `criteria` при `report.criteria_table is None` срабатывает общая ветка `json`, но при пустом `data` выводится `"_нет данных_"`; при `kind="chart"` данные рендерятся как json-блок, то есть отдельного представления для графиков нет.
73. **`core/report/json_report.py:render_json`** — при `indent=0` вызывается `model_dump_json()` без аргументов, то есть «нулевой отступ» означает компактный JSON, а не отступ `0`.
74. **`core/report/__init__.py:export`** — формат разбирается через `ReportFormat(str(fmt).lower())`, поэтому `"markdown"` или `".md"` дают `ReportExportError`, а `"MD"` работает; путь к файлу не проверяется на существующий каталог заранее — ошибка приходит из `OSError`.
75. **`core/cli.py:cmd_run`** — контекст жёстко фиксирован как `{"variable_type": "continuous"}`; дискретные данные (счётчики, Пуассон) через CLI невозможно объявить дискретными.
76. **`core/cli.py:cmd_run`** — `config.model_dump(mode="json")` передаётся в `S0Params`, где нет поля `logging`; ключ отбрасывается `_filter_params`, и при `strict_input=True` в `StageResult.warnings` попадает `ignored_fields: ["logging"]` при каждом запуске.
77. **`core/cli.py:cmd_run`** — результат `submit(S0)` и `submit(S1)` не проверяется: при провале S1 выполнение продолжается `run_until`, а код возврата считается только по результатам `run_until` (`_resolve_status_code`), поэтому диагностика провала зависит от того, какая стадия упадёт следующей.
78. **`core/cli.py:cmd_run`** — `--column` несовместим с не-CSV `--data`: при `--data x.json --column value` вызывается `load_csv` и `pandas` падает на JSON-файле.
79. **`core/cli.py:cmd_state`** — печатает `model_dump_json(indent=2)` целиком, включая `history` со всеми ревизиями; фильтрации по стадиям нет.
80. **`core/cli.py:main`** — `logging.basicConfig` берёт уровень из `--log-level` и игнорирует `Config.logging` (`level`, `logger_name`, `propagate`), то есть `LoggingConfig` не применяется нигде в `core/`.
81. **`core/domain/config.py:Config`** — `strict_input` документирован как «Запрещать неизвестные поля в пользовательском вводе CP (extra=forbid)», фактическое поведение — только предупреждение `ignored_fields`; запрета нет, опечатка (`alph` вместо `alpha`) даёт дефолт поля, а не ошибку.
82. **`core/domain/config.py:_check_consistency`** — мутирует вложенную модель `computation.yastremsky_theta` во время валидации; повторной синхронизации при изменении `Config.yastremsky_theta` нет, а `model_copy` (используется в CLI для `--auto`) копирует ссылку на `computation`, так что копия и оригинал делят вложенный объект.
83. **`core/domain/config.py:Config`** — `validate_assignment=True` действует только на верхнем уровне; `ComputationConfig` и остальные вложенные модели не имеют `validate_assignment`, поэтому `config.computation.alpha = 2.0` проходит без проверки `lt=1`.
84. **`core/domain/config.py:ComputationConfig.yastremsky_theta`** — дефолт `None`, который сразу заполняется в `_check_consistency`, поэтому в `core/pipeline/stages/s5_parameter_estimation.py:build_settings` и `describe_control_point` ветка `computation.yastremsky_theta or state.config.yastremsky_theta` недостижима по `None`.
85. **`core/io/loaders.py:parse_values`** — при полностью пустом/нечисловом входе поднимает `ValueError`; `load_any` с пустым списком пробрасывает это же исключение, то есть «пустые данные» и «некорректный источник» не различаются по типу ошибки.
86. **`core/pipeline/registry.py`** — реестр реализован модульными изменяемыми словарями, то есть глобальным состоянием: два теста в одном процессе делят реестр, а `register` после первого импорта способен только упасть.
87. **`core/pipeline/registry.py:_reset`** — единственная точка сброса реестра, но она не экспортируется и нигде не вызывается; после её вызова `core.pipeline.stages` уже импортирован и повторной регистрации не произойдёт (см. п. 4), поэтому реестр остаётся пустым до перезагрузки модулей.
88. **`core/pipeline/stage.py:Stage`** — протокол объявлен `runtime_checkable`, но проверки `isinstance(x, Stage)` опираются только на наличие атрибутов и не проверяют типы аргументов; фактическая сигнатура `FunctionStage.run` шире протокольной (`BaseModel | Mapping[str, Any]`), то есть протокол и реализация формально расходятся.
89. **`core/pipeline/stages/__init__.py:_register_all`** — идемпотентность реализована пропуском уже зарегистрированных, поэтому изменение/перезагрузка модуля стадии не обновляет `STAGE_SPECS` и `STAGES`: реестр навсегда сохраняет первый вариант спецификации.
90. **`core/pipeline/stages/__init__.py:PARAMS_MODELS`** — `collect_specs()` вызывается дважды (для `PARAMS_MODELS` и внутри `_register_all`), то есть все 12 модулей обходятся и `SPEC` извлекается дважды на импорте.
91. **`core/pipeline/stages/__init__.py:collect_specs`** — ключом берётся `spec.stage_id`, а не имя модуля: если в `s5_parameter_estimation.py` объявить `StageId.S6`, запись молча подменит `S6` и дубликат по `S5` не возникнет; соответствие «модуль ↔ stage_id» не проверяется.
92. **`core/pipeline/stages/__init__.py`** — `depends_on` из `SPEC` не сверяется с `DEPENDENCIES` из `core/pipeline/graph.py`: граф и спецификации — два независимых источника истины, их расхождение не диагностируется.
93. **`core/pipeline/registry.py:register`** — проверяет только `STAGE_SPECS`, но не согласованность `spec.fn` с `spec.params_model`/`spec.stage_id`; ошибочная спецификация (например, `fn` другой стадии) регистрируется без замечаний.
94. **`core/pipeline/registry.py:get_stage`, `STAGES`** — словарь функций дублирует `STAGE_SPECS[...].fn`, синхронизируется только в `register`; `STAGES` читается единственным `get_stage`, тогда как оркестрация использует `get_spec(...).fn`, то есть `STAGES`/`get_stage` фактически не задействованы в работе конвейера.
95. **`core/pipeline/registry.py:as_stage`, `FunctionStage`** — `as_stage` не вызывается ни из `Session`, ни из стадий; весь путь `Stage`/`FunctionStage`/`validate` в текущей сборке недостижим из оркестрации и доступен только внешнему коду.
96. **`core/pipeline/stage.py:FunctionStage.run`** — при передаче `Mapping` выполняет `params_model.model_validate(dict(params))` без фильтрации полей (в отличие от `Session._filter_params`), поэтому для общих CP5/CP6 путь через `as_stage` даёт `ValidationError` там, где `Session.submit` его уже не даёт.
97. **`core/pipeline/stage.py:StageSpec`** — `frozen=True` без `hash=True`-оговорок, но `slots=True` и поля `type[BaseModel]`/функции делают хэширование зависящим от объектов-функций; `StageSpec` не используется как ключ нигде, поэтому фактически это лишь запрет мутации.
98. **`core/pipeline/stage.py:FunctionStage.validate`** — возвращает новый список, но не проверяет тип элементов; при `ValidateFn`, вернувшей, например, строки, `Session.as_stage(...).validate(...)` вернёт их без диагностики.
99. **`core/pipeline/stage.py:ControlPointFn`/`ValidateFn`** — имена объявлены публичными и включены в `__all__`, но не используются ни в одной аннотации за пределами `StageSpec`; внешний код, импортирующий их, не получает никакого поведения.
100. **`core/pipeline/stage.py:FunctionStage`** — отсутствует `params_model` в открытом интерфейсе: получить модель параметров через `as_stage(...)` нельзя, только через `registry.params_model(...)` или `stage.spec.params_model`.
