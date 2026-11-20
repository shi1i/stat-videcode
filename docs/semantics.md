# Семантика переигрывания и инвалидации — сжатая версия

Ниже — сокращённый и дедуплицированный вариант исходного текста. Повторы, многократно описывавшие переигрывание и инвалидацию (разделы 5.29–5.33, 5.36, 5.39, 5.43, 5.50, 5.54, 5.57–5.58, 5.62 и примыкающие), сведены в разделы 1–3 и 9–15; контракты, коды ошибок и формулы сохранены.

## 1. Базовые правила переигрывания

- Граф зависимостей — `DEPENDENCIES` в `core/pipeline/graph.py`; у стадии объявлен `depends_on`.
- `rerun(stage_id)`:
  - результаты вне транзитивного downstream от `stage_id` сохраняются;
  - `stage_id` и все downstream → `STALE`, `outputs` очищаются (прежние значения остаются в `history`);
  - затем `stage_id` выполняется с новыми параметрами.
- `keep_downstream_if_compatible=True`: downstream переиспользуются при неизменном `input_hash`, иначе инвалидируются.
- `history[stage_id]` — `list[StageResult]` с `revision`, `timestamp`, `params_hash`, `status`.
- Auto-режим (`config.automation`): стадии идут без остановки на CP; CP доступна для просмотра (`Session.control_point`), но не блокирует выполнение.
- `snapshot()` → `restore()` → `get_state()`: состояние эквивалентно, включая историю ревизий и `revision_counter`.

## 2. submit, CP5 и инвалидация

`Session.submit(stage_id, user_input)` сначала инвалидирует ветку, затем выполняет стадию:

- если для `stage_id` уже была ревизия с непустым `input_hash` — вызывается `invalidate_from(state, stage_id)`, после чего стадия выполняется с провалидированными параметрами;
- если ревизии не было (первый `submit`), инвалидировать нечего.

Инвалидация выполняется даже при совпадении `params_hash`: `submit` — явное переигрывание, а не идемпотентная операция. Идемпотентность достигается через `rerun(keep_downstream_if_compatible=True)`.

Принятые параметры фиксируются в `state.stage_params[stage_id]` **до** выполнения, чтобы `input_hash` потомков считался от новых значений.

**Общая CP5.** CP5 принадлежит S5 (`parameter_estimation`) и S9 (`goodness_of_fit`). Чтобы `run_until(S9)` не застревал на CP5 у S5, `submit(S5, …)` и `submit(S9, …)`, а также `rerun` по ним, записывают параметры в оба слота (`_SHARED_CONTROL_POINT` в `core/pipeline/session.py`). Зеркалируется только `stage_params`; `results`, `history`, `revision` у S5 и S9 независимы.

> Примечание (открытый вопрос 2). Зеркалирование — латентный баг для `rerun(S5)`; в `invalidate_incompatible` обойдён переходом на `StageResult.params` (§8, примечание 2).

### invalidate_from

Помечает `stage_id` и downstream как `STALE`:

- стадия была `DONE` (или в ином статусе с результатом, кроме `PENDING`): в `history` добавляется запись `status=STALE` с новым `revision` и **пустыми** `outputs`; прежние ревизии сохраняются;
- `PENDING` или результата ещё нет: меняется только `status` в `results`, `history` не пополняется;
- стадия уже `STALE` с пустыми `outputs`: повторная запись не создаётся (идемпотентно).

Это предотвращает раздувание истории при многократных `rerun` upstream-стадий.

### reset_stale

Переводит `STALE` → `PENDING` только в `results`. `history` (включая записи `STALE`) не меняется, `revision_counter` не увеличивается.

### revision_counter

Глобальный монотонный счётчик. Номер вычисляется `_next_revision(state) = revision_counter + 1` в момент выпуска результата (`invalidate_from` / `reset_stale` / `_execute` / `submit`); `set_result` фиксирует `revision_counter = max(revision_counter, result.revision)`.

Пример «S1–S11 в `DONE` → `rerun(S5)`»: `history[S5]` содержит `(r1, DONE)`, `(r1+1, STALE)`, `(r1+k, DONE)`, где `k = 2 + n`, `n` — число downstream со `STALE`-записью (S6–S11: `n = 6`, `r3 − r1 = 8`). Для `rerun(S11)` downstream нет, `r3 − r1 = 2`. Если стадия не запускалась — после `rerun` одна запись `DONE`. `revision` уникален в истории стадии и строго возрастает; между стадиями номера перемежаются.

### current_stage

Пересчитывается после каждой операции `Session` (`advance`, `run_until`, `submit`, `rerun`, `invalidate`) как первая стадия в `ORDER` со статусом `AWAITING_INPUT` или `FAILED`, иначе `None`. Это детерминированная функция от `results`; значение, выставленное `set_result`, переопределяется при следующей операции.

> Примечание (открытый вопрос 1). Два источника истины: `set_result` и `_refresh_current_stage`; при `_mark_stale` поле меняется только вторым путём.

## 3. Ошибки стадий и фильтрация параметров

### Трансляция ошибок

- `CoreError` и подклассы (`core.errors`) → `to_stage_error()` → `StageError` с `code` из `CoreError.code` (`stage_execution`, `data_validation`, `invalid_transition`);
- `ValidationError` pydantic v2 при `model_validate` ввода CP → `errors_from_pydantic(exc, stage_id)` → `StageError(code="validation_error")`, `field` из `loc`;
- любое иное исключение из `StageFn.run` → `StageError(code="internal_error", message=str(exc), details={"exception": type(exc).__name__})`.

`Session.submit` / `rerun` / `run_until` / `advance` возвращают `StageResult.failure` (или `FAILED`), не бросая исключение. Бросают служебные методы: `restore` → `ValueError` при неподдерживаемой `schema_version`; `get_spec` / `params_model` → `MissingDependencyError`; `export_report` → `ImportError`, если `core.report` не реализован.

`export_report(path, fmt="json")` лениво импортирует `core.report` (иначе цикл `core.pipeline → core.report → core.pipeline`) и возвращает `Path`.

### `_filter_params`

`_filter_params(model, payload, *, stage_id)` оставляет только поля `model.model_fields`; лишние отбрасываются, `dropped` сортируется и логируется на `DEBUG`. Применяется в `submit` после `control_point.merge_defaults`, в `rerun` после `merge_defaults`/чтения `stage_params` и в `_prepared_params` — **до** `model_validate`.

Причина: общие CP5 (S5+S9) и CP6 (S10+S11) отдают поля, которых нет в модели стадии (например, `rule`/`rationale` для `S11Params`), а модели объявлены с `extra="forbid"`.

`_ignored_warnings(config, dropped)` возвращает `[]`, если `dropped` пуст или `strict_input=False`; иначе — `ignored_fields: ["name", ...]`, которое попадает в `StageResult.warnings` (в том числе в `failure` при `ValidationError`). При `strict_input=False` отброшенные поля видны только в `DEBUG`.

Фильтр не заменяет валидацию: недопустимое значение присутствующего поля даёт обычный `ValidationError` → `StageResult.failure` с `code="validation_error"`.

## 4. S4: пустой `families`

`[]` или `None` в `params.families` означает «не переопределяем выбор»: запускаются эвристики (`suggest_candidates`), `mode='auto'`. Если после эвристик `selected` пуст — `StageResult.failure(code="empty_selection")`. Непустой `families` — явный выбор (`mode='manual'` либо `params.mode`). Причина: CP4 по умолчанию отдаёт `families=[]`, и `run_until(S4)` без `submit` должен идти по эвристикам.

## 5. Подгонка распределений (`core/distributions/fitting.py`)

### Границы и конечность

- `POISSON`: `{'mu': (0.0, max(values) * 3.0)}`.
- `BINOMIAL`: `{'n': (n, n), 'p': (1e-6, 1 − 1e-6)}`, где `n = config.computation.binomial_n` либо `int(max(values))` с предупреждением `binom_n_inferred`.
- Без явных границ `_combine_bounds` падает с `ValueError` (границы не конечны). Для непрерывных (`normal`, `exponential`, `maxwell`, `fisher`, `chi2`, `gamma`) `bounds` сверх `fit_kwargs` (`floc=0`) не задаются.
- Конечность проверяется **только по числовым значениям**, `None` пропускается. `np.isfinite` на всём `result.params` запрещён: у дискретных законов это `object`-массив → `TypeError`. `inf`/`NaN` → `StageExecutionError(code="fit_non_finite_params")`.

### `_default_bounds` и `_fixes_to_bounds`

`_default_bounds` возвращает границы по таблице §2.21; ключ `scale` не задаётся ни для одного семейства.

`_fixes_to_bounds(fit_kwargs)` транслирует фиксации в границы: `loc`/`scale` — как есть; `f`-префикс снимается (`floc → loc`, `fscale → scale`, `f<param> → <param>`); прочие ключи — `DEBUG` и пропуск. Пустое имя, имя только из цифр, неfloat или нефинитное значение → `StageExecutionError(code="fit_kwargs_invalid")`. Значение `v` разворачивается в `(v, v)`.

### `_resolve_bounds`

```python
def _resolve_bounds(
    family: DistributionFamily,
    values: np.ndarray,
    config: Config,
    n_hint: int | None,
) -> tuple[_Bounds | None, dict[str, float], list[str]]: ...
```

Приоритет `n`: `config.computation.binomial_n` → `n_hint` → `int(max(values))`. При выводе из данных — предупреждение:

```
binom_n_inferred: n биномиального закона не задано, принято n = int(max(values)) = {n}
```

Проверки: `n < 1` → `ValueError`; `max(values) > n` → `ValueError`. Для binomial: `bounds["n"] = (n, n)`, `fixed["n"] = float(n)`. Для `floc`/`fscale` в `fixed` — `{"loc": v}` / `{"scale": v}`; пары `(v, v)` добавляет `_call_scipy_fit`.

### `_call_scipy_fit`

1. `family_bounds = dict(family_bounds or {})`.
2. `translated = _fixes_to_bounds(family.fit_kwargs)`.
3. Пересечение ключей → `StageExecutionError(code="fit_bounds_conflict")` с текстом `fit_family({id}): параметры {sorted(overlap)} одновременно в bounds и в fit_kwargs`.
4. `bounds = {**family_bounds, **translated}`.
5. `stats.fit(dist, values, bounds=bounds or None)` (без optimizer).
6. Любое исключение → `StageExecutionError(code="fit_failed", distribution=family.id.value)`.

### Диспетчеризация `fit_family` по `family.is_discrete`

**Дискретная ветка.** `params = dict(zip(_param_names(...), np.atleast_1d(result.params)))`; для binomial `params["n"]` округляется. `success = bool(getattr(result, "success", False))`; при `False` — предупреждение `fit_not_converged: …{message}`. `loglik = _to_loglik(getattr(result, "nllf", None))`, `method = "scipy.stats.fit"`. `_check_finite_params` вызывается без перехвата.

**Непрерывная ветка.** `_fit_continuous_native(family, values)` вызывает `dist.fit(values, **fixed_kwargs)`, конвертируя `loc`/`scale` в `floc`/`fscale`; `RuntimeWarning` подавляется через `warnings.catch_warnings()`. При конечном результате `loglik = float(np.sum(dist.logpdf(values, *raw)))`, иначе `None`. `_check_finite_params` оборачивается в `try/except StageExecutionError`; при ошибке — warning `<code>: <message>`, параметры сохраняются как есть. При успехе `success = True`, `method = "scipy.dist.fit"`. При исключении `_fit_continuous_native` → `ParameterEstimates(params={}, fixed=dict(fixed), success=True, loglik=None, method="scipy.dist.fit")` и warning `fit_failed: dist.fit({id}): {exc}`.

### Прочее

`_check_finite_params` приводит значения через `_to_float`, пропускает `None`/неприводимые, применяет `math.isfinite` только к `float`; нефинитные → `StageExecutionError(code="fit_non_finite_params", invalid=[...])`.

`_to_loglik(nllf)` возвращает `−value` при конечности, иначе `None`.

Перебор семейств: `CoreError` → `ParameterEstimates(params={}, success=False, warnings=[*family_warnings, "<code>: <message>"])`; `ValueError`/`RuntimeError` → то же с предупреждением `fit_failed`. Наружу исключения не выходят.

`fit_warnings` добавляет к `est.warnings`: `fit_not_converged` (если `not success`), `fit_loc_fixed` (если `"loc"` в `fixed`), `fit_no_free_params` (если `success` и `n_estimated == 0`); результат дедуплицируется через `_dedupe` с сохранением порядка.

## 6. CDF, вероятности интервалов, частоты

### `cdf.py`

CDF считается как `dist.cdf(x, *params.scipy_args)` и санируется: `nan → 0`, `+inf → 1`, `−inf → 0`, затем `np.clip(cdf, 0.0, 1.0)`. `theoretical_cdf` сортирует сетку (`np.sort(grid)`); `step_cdf` берёт уникальные значения (`np.unique(values)`).

### `probs.py`

`interval_probs`: при `edges.size < 2` — `ValueError("для расчёта вероятностей нужно минимум две границы интервалов")`; CDF санируется, вероятности — `np.diff(cdf)` с `np.clip(probs, 0.0, 1.0)`.

`discrete_probs`: PMF санируется и обрезается до `[0, 1]`; границы — `[x[0] − 0.5, *x + 0.5]` (`_PMF_HALF_BIN = 0.5`); для пустого входа — `bin_edges=[]`, `probs=[]`. Нормировка к единице не выполняется: сумма может быть < 1 из-за отброшенных хвостов.

### `freqs.py`

`merge_rare_intervals` копирует входы и хранит `groups` исходных индексов. При `rule is TailMerging.NONE` или `len(exp) < 2` — без объединений (`merged=False`). Пока `len(exp) > 1`: среди `exp[i] < min_expected` выбирается самый редкий `source`, цель — `_merge_target`; значения объединяются в `low = min(source, target)`, `high` удаляется, `merged=True`. Остановка — все `exp >= min_expected` или остался один интервал.

`_merge_target(index, expected, rule)`: `last = len(expected) − 1`; для `TailMerging.BOTH_TAILS` и общих краёв — `0 → 1`, `last → last − 1`; иначе сосед с меньшим ожиданием: `index − 1`, если `expected[index − 1] <= expected[index + 1]`, иначе `index + 1`.

`expected_freqs`: `expected = [p * n for p in probs.probs]`; после слияния границы пересобираются через `_group_edges`: первая — `edges[groups[0][0]]`, далее — `edges[group[-1] + 1]`; при выходе индекса за границы — `logger.debug` и прекращение пересборки. `n` приводится к `int`.

## 7. Эвристики (`heuristics.py`)

`_Features`: `cv = std / |mean|` (при `mean == 0` — `0.0`); `dispersion_index = |variance − mean| / max(|mean|, 1e-9)`.

`_features`: значения из `state.dataset.values`, иначе из `state.variation.values`; при `n < 2` — `None`; `variance` с `ddof=1`; `skew` при `n >= 3` и `std > 0`; `kurt` при `n >= 4`; нефинитные признаки → `0.0`; `integer_valued = np.allclose(values, np.round(values))`; `discrete_context = state.context.is_discrete` (иначе `False`); `n_unique` — число уникальных наблюдений.

Проверки носителя: `_POSITIVE_ONLY` при `minimum < 0` и `_INTEGER_ONLY` при нецелых данных → `score = 0.0`, `supported=False`, причина в `reasons`.

Базовый score `0.5`; для нецелочисленного семейства в дискретном контексте — `× 0.5`; далее:

- **normal**: `0.55 + 0.35·exp(−(|skew| + |kurt|) / 3)`
- **poisson**: `0.55 + 0.45 / (1 + dispersion_index)`
- **binomial**: `0.15`; при `variance >= mean` — `0.35 + 0.45·(1 − variance / mean)`
- **exponential**: `0.30 + 0.50·exp(−|cv − 1|)`
- **maxwell**: `0.25 + 0.50·exp(−|cv − 0.42| / 0.25)`; множитель `1.0` при `skew > 0.2`, иначе `0.5`
- **fisher**: `0.10`
- **chi2**: `0.30 + 0.20·[skew > 0.5] + 0.10·[cv < 1]`
- **gamma**: `0.35 + 0.25·[skew > 0] + 0.15·[0.3 < cv < 2.0]`

Итог обрезается до `[0, 1]`; `supported=True` при пройденных проверках носителя и типа. `score_candidate` возвращает `0.0`, если `_features` вернул `None`. `suggest_candidates` при `None` пишет INFO и возвращает `[]`; иначе оценивает восемь семейств, сортирует по `(−score, family.id.value)`, формирует `HypothesisCandidate` (`score` до 6 знаков). Включение — `supported and (score >= 0.30 or position < 3)`; для попавших только в топ-3 добавляется reason `включён кандидат из верхней тройки баллов`. В `warnings` — только статические `family_warnings(dist_id)`.

## 8. Критерии (`core/criteria/*.py`)

- **pearson**: неприменим при `observed.size < 2` (`insufficient_bins`), несовпадении длин (`freq_shape_mismatch`), `expected <= 0` (`expected_zero`), нулевой сумме частот (`empty_sample`), `dof = k − 1 − max(n_params, 0) < 1` (`insufficient_dof`). При `|Σexpected − Σobserved| > 1e-9·max(1, Σobserved)` ожидаемые масштабируются (warning `expected_rescaled`). Расчёт: `scipy.stats.chisquare(f_obs, f_exp, ddof)`; `ACCEPT`, если `p > alpha`, иначе `REJECT`.
- **kolmogorov**: неприменим для дискретного семейства (`ks_discrete_not_applicable`), без данных (`no_data`), при `n < 5` (`sample_too_small`). Warnings: `ks_pvalue_biased_estimated_params` при `n_estimated > 0`; `ks_lilliefors_not_applied` для `normal` и `exponential`. Расчёт: `scipy.stats.kstest(data, dist.cdf, args=params.scipy_args)`, `dof=None`; решение по `p > alpha`.
- **romanovsky**: `R = (chi2 − k) / sqrt(2·k)`, `_THRESHOLD = 3.0`; `ACCEPT` при `|R| < 3`, иначе `REJECT`; при `k <= 0` — `insufficient_dof`; `statistic = R`, `p_value = None`; warning `romanovsky_threshold`.
- **yastremsky**: `I = (chi2 − k) / sqrt(2·k + 4·θ)`; `ACCEPT` при `I < 3`, иначе `REJECT`; при `θ <= 0` используется `settings.yastremsky_theta` и добавляется `theta_fallback`; `p_value = None`; warnings `yastremsky_threshold`, `yastremsky_theta`.

**engine.py**: χ² считается один раз и переиспользуется для `pearson`, `romanovsky`, `yastremsky`. Нет оценок → по одному `_failure(..., "no_estimates")` на критерий. Если хотя бы одному нужен χ² — `run_pearson(freqs, settings, n_params=estimates.n_estimated)`; `kolmogorov` — отдельно. Нет `chi2_base` → `chi2_unavailable`; исключение внутри критерия → `criterion_error`. Порядок результатов — как в `settings.criteria`. Причины неприменимости: `unknown_family`, `no_estimates`, `ks_discrete_not_applicable`, `sample_too_small`, `no_theoretical_freqs`, `insufficient_bins`.

**comparison.py**:

- `build_table`: `alpha` — первый заданный или `_DEFAULT_ALPHA = 0.05`; по применимым строкам `best_p_value = max(p)`, `min_statistic = min(stat)`; решение строки — `ACCEPT`, если есть хотя бы один применимый `ACCEPT`, иначе `REJECT`, иначе `NOT_APPLICABLE`; warnings дедуплицируются. Сортировка по `(not applicable, −best_p_value, min_statistic, distribution.value)`, ранги `1, 2, …` — только применимым. Результат: `ComparisonTable(rows=rows, rule=SelectionRule.MAX_PVALUE, best=None, alpha=alpha)`.
- `select_best`: `MANUAL` — `table.best`; нет применимых строк — `None`; `MAX_PVALUE` — максимум по `(best_p_value, −min_statistic)` (без p-value — минимум `min_statistic`); `MIN_STATISTIC` — минимум по `(min_statistic, −best_p_value)`.

## 9. Загрузка значений, источник и хэш входа

Преобразование выполняется поэлементно с сохранением порядка успешно разобранных чисел. Отбрасываются: `None`, токены `_MISSING_TOKENS`, неразбираемые строки, `NaN`, `±inf`. `bool` — числовое значение (`0.0`/`1.0`).

`missing_count` — число отброшенных при загрузке: для `load_list`, `load_json` и CSV определяется `_split_values`; для `load_ndarray` — числом нефинитных элементов. Пустой очищенный результат — ошибка загрузки, `Dataset` не создаётся. `config` влияет только на CSV.

Ошибки отсутствующего файла, неподдерживаемой структуры, неизвестной колонки, отсутствия числовых значений и неподдерживаемого типа источника — `FileNotFoundError` или `ValueError` (§2.27). В стадии они транслируются в `StageResult` со статусом `FAILED`; загрузчик не подменяет исключение пустым набором.

`Dataset` (результат S1) содержит значения и метаданные: имя, `DatasetSource`, `missing_count`, для CSV — `source_path` и строковое `variable_name`. Дайджест S1 считается по сериализованному `Dataset`, поэтому изменение файла, колонки, имени или состава пропусков меняет вход даже при совпадении части чисел.

**Переигрывание S1.** `rerun(S1)` / `submit(S1, ...)` сначала инвалидируют S1 и все downstream: `STALE`, `outputs` очищаются, прежние результаты — в истории. Затем S1 выполняется заново; при ошибке загрузки S1 получает `FAILED`, downstream остаются недействительными. Если результата не было, запись в историю не добавляется; повторный `submit` при эквивалентном входе всё равно инвалидирует ветку. После успешной загрузки downstream используют новый `Dataset`; старые результаты либо переиспользуются по совпавшему `input_hash`, либо инвалидируются и пересчитываются.

**Совместимость.** `keep_downstream_if_compatible=True` сохраняет downstream только при совпадении ожидаемых `input_hash` с текущими входами. Проверка учитывает транзитивную зависимость через S1, поэтому изменение внешнего файла распространяется на все стадии с изменившимся хэшем.

## 10. Сериализация сессии

Файл — JSON из `SessionState.model_dump_json()`. Поля: `schema_version` (=1), `session_id`, `created_at`, `updated_at`, `config`, `dataset`, `context`, `validation`, `variation`, `edf`, `histogram`, `hypothesis`, `estimates`, `cdf`, `probs`, `freqs`, `criteria_settings`, `criteria_results`, `comparison`, `selected`, `rationale`, `report`, `stage_params`, `results`, `history`, `artifacts`, `revision_counter`, `current_stage`.

`from_json` требует `schema_version == 1`, иначе `ValueError("неподдерживаемая schema_version: …")`. `history`, `artifacts`, `revision_counter`, `current_stage` и прочие поля восстанавливаются вместе с состоянием; продолжение работы опирается на восстановленный `SessionState`.

Ошибки: `load_session` → `SerializationError("не удалось восстановить сессию: {exc}")` при `ValidationError`/`ValueError`/`JSONDecodeError`; `save_session` → `SerializationError("не удалось записать сессию в {target}: {exc}")` при `OSError`; `read_session` → `SerializationError("не удалось прочитать {source}: {exc}")` при `OSError`. Версия схемы и валидация выполняются до принятия данных; частично восстановленное состояние не возвращается.

## 11. Валидаторы (`core/validation`, `stage_id=StageId.S1`)

`validate_context` (порядок проверок):

1. `lower_bound >= upper_bound` → `invalid_bounds`, `field="lower_bound"`, «нижняя граница должна быть меньше верхней», `details={"lower_bound", "upper_bound"}`.
2. `is_discrete` и `lower_bound < 0` → `data_validation`, `field="lower_bound"`, «дискретная величина не может иметь отрицательную нижнюю границу».
3. `is_discrete` и `|upper_bound − round(upper_bound)| > 1e-9` → `invalid_bounds`, `field="upper_bound"`, «для дискретной величины верхняя граница должна быть целой».
4. `len(prior_notes) > 4000` → `context_too_verbose`, `field="prior_notes"`, «априорные сведения слишком длинны (лимит 4000 символов)».

Проверки границ применяются, когда границы заданы.

`validate_dataset`:

1. `n == 0` → единственная ошибка `empty_dataset`, `field="data"`, «набор данных пуст».
2. `n < min_sample_size` → `sample_too_small`, `field="data"`, `details={"min_sample_size", "n"}`.
3. `missing_count > 0` → `missing_values`, `field="data"`, `details={"missing_count", "n_used"}`.
4. `is_discrete` и есть дробные/отрицательные значения → `discrete_violation`, `field="data"`, `details={"n_non_integer", "n_negative"}`.
5. `min < lower_bound` → `below_lower_bound`, `field="data"`.
6. `max > upper_bound` → `above_upper_bound`, `field="data"`.
7. `outlier_z is not None`, `values.size > 2`, `std > 0`: `|(x − mean)/std| > outlier_z` → `outliers_detected`, `field="data"`, `details={"n_outliers", "threshold"}`.

При непустом списке ошибок — `logger.info("validate_dataset: найдено проблем — %d", len(errors))`. Валидаторы не изменяют входные модели и не задают собственного механизма инвалидации.

## 12. Отчёт (`core/report`)

`build_report(state)` создаёт секции строго по порядку:

1. `context` (`json`) — поля `DataContext` + `"computation": config.computation.model_dump(mode="json")`.
2. `dataset` (`json`) — `state.validation` + `name`, `source`, `source_path`, `n`, `missing_count`, `min`, `max`, `mean`, `std`, `variance`, `median`, `mode`, `skewness`, `kurtosis`, `n_unique`, `discrete`.
3. `distribution` (`json`) — `"histogram"` и `"edf"` при наличии.
4. `candidates` (`table`) — `{"header": ["Закон", "Тип", "Балл", "Включён", "Причины"], "rows": …}`.
5. `estimates` (`table`) — `{"header": ["Закон", "Параметры", "loglik", "Оценено", "Успех", "Предупреждения"], "rows": …}`.
6. `criteria` (`json`) — `criteria_table.model_dump(mode="json")` либо `{}`.
7. `selected` (`text`) — `state.selected.value` либо `"не выбран"`.
8. `rationale` (`text`) — `state.rationale` либо `"обоснование не сформировано"`.

Warnings собираются по всем стадиям в порядке `StageId.order`: `f"{stage_id.value}: {warning}"`. В `Report` также передаются `title`, `session_id`, `config`, `context`, `dataset_summary`, `variation`, `histogram`, `edf`, `candidates`, `estimates`, `criteria_table`, `selected`, `rationale`. В конце — `logger.debug("build_report: секций — %d", len(sections))`.

**Рендеринг:**

- `_cell`: `None → "—"`, `bool → "да"/"нет"`, `float → f"{value:.6g}"`, иначе `str`; переводы строк → пробелы, `"|" → "\\|"`, trim; пусто → `"—"`.
- `render_json` — `model_dump_json(indent=indent)`; при `indent == 0` компактно.
- `table_md`: при пустом `header` — `"_таблица пуста_"`; иначе заголовок и разделитель `"---"`; строки дополняются `"—"` и обрезаются по числу колонок; при пустых `rows` — одна строка из `"—"`.
- `render_criteria_table`: заголовок `["Закон", "Применим", "max p-value", "min статистика", "Решение", "Ранг", "Предупреждения"]` + блок `**Подробности по критериям**` с пунктами `- **{закон} / {критерий}**: статистика …, p-value …, решение…`.
- `render_markdown`: `# {title}`, список `session_id`, `generated_at`, выбранный закон; для каждой секции — `## {title}`, `_description_`, тело; в конце `## Предупреждения`.

`export(state, path, fmt="json")`: `ReportFormat(str(fmt).lower())`, иначе `ReportExportError("неподдерживаемый формат отчёта: …")`; `build_report` + рендерер; создание родительского каталога и `write_text(..., encoding="utf-8")` (`OSError` → `ReportExportError("не удалось записать отчёт в {target}: {exc}")`); `logger.info` и возврат `Path`. `generated_at` по умолчанию — текущее UTC.

## 13. CLI

`cmd_run`: читает конфиг (`Config.from_json`); при `--auto` включает `automation.enabled` через `model_copy`; загружает данные (`load_csv` при `--column`, иначе `load_any`); создаёт `Session`; `submit(S0, config.model_dump(mode="json"))`; `submit(S1, {"data": list(dataset.values), "context": {"variable_type": "continuous"}})`; `run_until(_parse_stage(args.until))`; при `--session` — `save_session`; печатает JSON `{"until", "results": [{"stage", "status", "errors"}], "selected", "session"}`. Код `2`, если есть `AWAITING_INPUT`/`FAILED`, иначе `0`.

`cmd_rerun`: `read_session` → `Session(config=state.config, state=state)`; `_parse_stage(args.stage)`; `--params` — JSON-объект (иначе `ValueError("--params должен быть JSON-объектом")`), по умолчанию `None`; `session.rerun(stage_id, params, keep_downstream_if_compatible=args.keep_downstream)`; сохранение в `args.out or args.session`; печать `{"stage", "status", "errors", "session"}`; код `0` при `DONE`, иначе `2`.

`cmd_report`: `read_session` → `Session` → `export_report(args.out, args.fmt)`; печатает путь. `cmd_state`: читает сессию и печатает `state.model_dump_json(indent=2)`. Успех — код `0`.

`_parse_stage(raw)`: `StageId(raw.strip().upper())`; при `ValueError` — `ValueError(f"неизвестная стадия {raw!r}; доступны: …")`.

`main`: `build_parser().parse_args(argv)`; `logging.basicConfig(level=getattr(logging, args.log_level), stream=sys.stderr, format="%(levelname)s %(name)s: %(message)s")`; `args.func(args)` в `try`; `CoreError` → `logger.error(exc.message)`, код `1`; `ValueError`/`FileNotFoundError`/`JSONDecodeError` → `logger.error(exc)`, код `1`. Запуск — `raise SystemExit(main())`; `sys.exit` больше нигде не используется.

Ошибки разбора стадии, параметров, файлов и операций ядра не изменяют состояние через CLI: логируются, код `1`.

## 14. Конфигурация

`_check_consistency` (`model_validator(mode="after")` у `Config`): если `computation.yastremsky_theta is None`, присваивает `self.yastremsky_theta`; при последующем изменении `Config.yastremsky_theta` значение `computation.yastremsky_theta` не пересинхронизируется.

`_check_binning` (`ComputationConfig`): `MANUAL` требует `manual_bin_edges` ≥ 2, иначе `ValueError("binning_rule=manual требует manual_bin_edges (>= 2 значений)")`; ручные границы должны строго возрастать (`ValueError("manual_bin_edges должны быть строго возрастающими")`); `max_bins >= min_bins_for_chi2` (`ValueError("max_bins должен быть >= min_bins_for_chi2")`).

`_strip_title`: `strip()`, пустая строка → `ValueError("title не может быть пустым")`.

Ограничения полей, `extra="forbid"` и `validate_assignment=True` не допускают неизвестных/некорректных значений при создании и изменении.

`AutomationConfig.is_auto(stage_id)`: переопределение из `per_stage`, иначе `enabled`. `stop_on_error` — остановка при ошибке; `max_stage_retries` — 0…5. `ControlPointConfig.is_required(stage_id)`: только для стадий с заданным `stage_id.control_point`; результат `required or stage_id in required_stages`. Параметры визуализации — для UI, ядро их не исполняет.

## 15. Стадии и реестр

`StageSpec` хранит `stage_id`, `depends_on`, модель параметров, `fn`, описание CP и настройки обязательности. `FunctionStage.run` преобразует параметры через `params_model.model_validate(dict(params))` (готовая `BaseModel` используется напрямую), пишет DEBUG и вызывает `fn`.

`StageSpec.validate: ValidateFn | None = None`. `FunctionStage.validate` возвращает `[]` без валидатора, иначе — `list[StageError]`. В `Session._process_stage` `spec.validate` не вызывается ни в одной ветке; единственный путь — `registry.as_stage(stage_id).validate(state)`. Непустой список ошибок сам по себе не даёт `StageResult.failure` и не блокирует выполнение; `Stage.validate` не изменяет `SessionState` и не инвалидирует результаты.

`register(spec)`: повторный `stage_id` → `InvalidStageTransition(f"стадия {spec.stage_id!r} уже зарегистрирована", stage_id=...)`; иначе запись в `STAGE_SPECS` и `STAGES`, DEBUG. `get_spec`/`get_stage` при `KeyError` → `MissingDependencyError(f"стадия {stage_id!r} не зарегистрирована; импортируйте core.pipeline.stages")`; `params_model` и `as_stage` используют `get_spec`.

`core/pipeline/stages/__init__.py` при импорте: импортирует 12 модулей `s0_config … s11_report` (`_MODULES`); `collect_specs()` проверяет `SPEC` типа `StageSpec` (иначе `RuntimeError`), индексирует по `stage_id`; `PARAMS_MODELS` строится из `collect_specs().values()`; `_register_all()` пропускает уже зарегистрированные `stage_id` с DEBUG, остальные регистрирует; итог — DEBUG с числом стадий. `core/pipeline/__init__.py` импортирует `Session`, затем `stages`, поэтому обычный импорт заполняет реестр 12 записями.

Инварианты: уникальность `stage_id` при прямом `register`; наличие `SPEC` типа `StageSpec` в каждом модуле. Совпадение `SPEC.stage_id` с именем модуля, `depends_on` с `DEPENDENCIES` и полнота 12 стадий не проверяются. `_reset()` очищает оба словаря; автоматического повторного заполнения нет.