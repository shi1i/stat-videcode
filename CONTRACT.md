# CONTRACT.md — headless-ядро статистического анализа эмпирических данных

**Версия контракта:** 1.6
**Статус:** зафиксирован. Реализация обязана ему соответствовать.
**Область:** только программный API ядра (без UI). Никаких `input()`, GUI/Web, интерактивных циклов, `sys.exit` внутри ядра, `print` для управления ходом выполнения.

**Правила изменения контракта**

1. Существующие публичные сигнатуры и имена полей не меняются.
2. Расширение — только добавлением полей/функций со значениями по умолчанию.
3. Изменения, ломающие совместимость, — только через `schema_version` (миграция `SessionState`).
4. Математика — из SciPy/NumPy. Руками пишутся только: Романовский, Ястремский, объединение редких интервалов, разбиение по уникальным значениям для дискретных данных.
5. **v1.0-fix1** (bugfix, модель не меняется): сняты ограничения `ge=0` с `CriteriaResult.statistic` и `ComparisonRow.min_statistic` — статистика `R` Романовского и `I` Ястремского знакопеременна. Имена, типы, семантика и обязательность полей не менялись; `schema_version` остаётся `1`.
6. **v1.1** (уточнение семантики, сигнатуры не меняются): добавлены §5.7–§5.14 — поведенческие гарантии слоя 3b (submit инвалидирует ветку, зеркалирование CP5, правила записи history в `invalidate_from`, `reset_stale` без истории, выдача `revision`, производный `current_stage`, трансляция ошибок, ленивый импорт `export_report`).
7. **v1.2** (багфиксы + соглашение, сигнатуры не меняются): §5.15 конечные `bounds` для дискретных в `fit_family`; §5.16 проверка конечности параметров только по числовым значениям (`code="fit_non_finite_params"`); §5.17 `_filter_params` в `submit`/`rerun`/`_prepared_params` с `ignored_fields` при `strict_input=True`; §5.18 пустой `families` в S4 → эвристики; §7 — генерация выборок Максвелла только через `scipy.stats.maxwell.rvs`.
8. **v1.3** (спека-фрагменты T-01/T-03/T-04 и примечания, сигнатуры не меняются): в §2.11/§4.4 зафиксированы `SessionState.stage_params_of` (неглубокая копия, никогда не `None`) и read-only `histories`; в §3/§2.26 — `SelectionRule` (`core/enums.py`, цепочка реэкспорта, `title`) и `_DEFAULT_ALPHA`; в §2.8/§2.26 — поля `ComparisonRow`/`ComparisonTable`, свойства `applicable_rows`/`distributions`, заполнение `best` в `S10.run`; спорные места из открытых вопросов вынесены в §8 «Примечания».
9. **v1.4** (спека-фрагменты T-05…T-09 и примечания, сигнатуры не меняются): §2.0 — фактические ключи `outputs` и маппинг `_OUTPUT_FIELDS`; §2.13 — таблица `DEPENDENCIES`/`ORDER`, инварианты `_validate_graph`, публичные функции графа; §2.14 — `_to_jsonable`, `canonical_json`, `_sha256`, `compute_params_hash`, `compute_input_hash`; §2.15 — `ValidateFn` и отсутствие вызова `spec.validate` в оркестрации; §2.17 — `_expected_input_hash`, `_payload_digest`, `_refresh_current_stage`, `_mark_stale`; §2.18 — перенос `outputs` в `SessionState`, порядок фиксации `_execute`; §2.19 — содержимое `validate` по стадиям. Спорные места из открытых вопросов источника `p1.md` вынесены в §8 (примечания 11–22).
18. **v1.6** (спека-фрагменты T-10…T-14 и примечания, сигнатуры не меняются): §2.19 — модели параметров стадий; §2.9 и §2.10 — полные правила `FieldSpec`/`ControlPoint`; §2.2, §2.21, §2.26 и §2.27 — коды ошибок и предупреждений; §2.11, §2.18, §2.7 и §2.8 — недокументированные свойства домена; §2.7 и §2.20 — реестр семейств и привязка к `scipy`. Спорные места из открытых вопросов источника `p2.md` вынесены в §8 (примечания 23–38).

---

## 1. Дерево файлов

```
core/
  __init__.py
  enums.py
  errors.py
  domain/
    __init__.py
    config.py            # AutomationConfig, VisualizationConfig, ControlPointConfig, ComputationConfig, LoggingConfig, Config
    dataset.py           # Dataset, DataContext, ValidationReport
    variation.py         # BinningSpec, VariationSeries, EDF, Histogram
    hypothesis.py        # HypothesisCandidate, HypothesisSelection
    distributions.py     # DistributionFamily, ParameterEstimates, TheoreticalCDF, TheoreticalProbs, TheoreticalFreqs, MergedBins
    criteria.py          # CriteriaSettings, CriteriaResult, ComparisonRow, ComparisonTable
    control.py           # FieldSpec, ControlPoint
    results.py           # StageError, Artifact, StageResult
    session.py           # SessionState
    report.py            # ReportSection, Report
  pipeline/
    __init__.py
    graph.py             # DEPENDENCIES, ORDER, upstream, downstream, next_stage, initial_statuses
    hashing.py           # canonical_json, compute_params_hash, compute_input_hash
    stage.py             # StageFn, Stage (Protocol), StageSpec, FunctionStage
    registry.py          # STAGES, STAGE_SPECS, get_stage, get_spec, params_model, register, as_stage
    invalidation.py      # invalidate_from, reset_stale, can_reuse, invalidate_incompatible
    session.py           # Session
    stages/
      __init__.py        # PARAMS_MODELS, collect_specs
      s0_config.py
      s1_data_input.py
      s2_variation_series.py
      s3_edf_histogram.py
      s4_hypothesis.py
      s5_parameter_estimation.py
      s6_theoretical_cdf.py
      s7_theoretical_probs.py
      s8_theoretical_freqs.py
      s9_goodness_of_fit.py
      s10_comparison.py
      s11_report.py
  distributions/
    __init__.py
    families.py          # FAMILIES, get_family, scipy_dist, families_of, family_warnings
    fitting.py           # fit_family, fit_all, fit_warnings
    cdf.py               # theoretical_cdf, step_cdf
    probs.py             # interval_probs, discrete_probs
    freqs.py             # expected_freqs, merge_rare_intervals
    heuristics.py        # suggest_candidates, score_candidate
  criteria/
    __init__.py
    pearson.py
    kolmogorov.py
    romanovsky.py
    yastremsky.py
    engine.py            # evaluate_family, applicability
    comparison.py        # SelectionRule, build_table, select_best
  io/
    __init__.py
    loaders.py           # load_csv, load_json, load_list, load_ndarray, load_any, parse_values
    serialization.py     # to_jsonable, dump_session, load_session, save_session, read_session
    validators.py        # validate_dataset, validate_context
  report/
    __init__.py          # export
    builder.py           # build_report
    json_report.py       # render_json
    markdown_report.py   # render_markdown, table_md, render_criteria_table
  cli.py
tests/
  conftest.py
  unit/
    test_s0_config.py
    test_s1_data_input.py
    test_s2_variation_series.py
    test_s3_edf_histogram.py
    test_s4_hypothesis.py
    test_s5_fitting_all_families.py
    test_s6_s7_s8_theoretical.py
    test_criteria_pearson.py
    test_criteria_kolmogorov.py
    test_criteria_romanovsky.py
    test_criteria_yastremsky.py
    test_discrete_handling.py
    test_edge_cases.py          # малая выборка, пропуски, редкие интервалы
    test_io_loaders.py
    test_serialization.py
  integration/
    test_normal_end_to_end.py
    test_exponential_end_to_end.py
    test_poisson_end_to_end.py
    test_gamma_end_to_end.py
    test_auto_mode.py
    test_report_export.py
    test_cli.py
  invalidation/
    test_rerun_s5.py
    test_rerun_s9_keep_downstream.py
    test_rerun_s3.py
    test_snapshot_restore_equivalence.py
    test_history_revisions.py
requirements.txt
README.md
CONTRACT.md
config.example.json
data.example.csv
```

---

## 2. Публичный API по файлам

### 2.0 Соглашения

- `Session` — единственный владелец изменяемости. Стадии — чистые функции, не мутирующие вход.
- `StageResult.outputs` и `Artifact.payload` содержат **только JSON-нативные** значения (numpy/enum/datetime конвертируются внутри стадии).
- Внешний ввод CP валидируется `ParamsModel.model_validate(user_input)`; ошибки → `StageResult.errors`, без исключений наружу.
- Контракт `outputs` по стадиям:

| Stage | ключи `StageResult.outputs` |
|---|---|
| S0 | `config` |
| S1 | `dataset`, `context`, `validation` |
| S2 | `variation`, `binning` |
| S3 | `edf`, `histogram` |
| S4 | `hypothesis`, `candidates`, `selected`, `heuristics` |
| S5 | `estimates` (`dict[DistributionId, ParameterEstimates]`) |
| S6 | `cdf` |
| S7 | `probs` |
| S8 | `freqs` |
| S9 | `results` (`dict[DistributionId, list[CriteriaResult]]`) |
| S10 | `comparison`, `selected`, `rationale` |
| S11 | `report`, `paths` |

Таблица соответствия «ключ `outputs` → поле `SessionState`» — `_OUTPUT_FIELDS`
(`core/pipeline/session.py`, подробнее в §2.18): неотображаемые ключи (`S2.binning`,
`S4.candidates`, `S4.selected`, `S4.heuristics`, `S11.paths`) остаются только в
`StageResult.outputs`/`artifacts` и в поле `SessionState.selected` из S4 не попадают
(см. примечание 15, §8).

### 2.1 `core/__init__.py`

```python
__version__: str
Session, StageId, CriterionId, DistributionId, StageStatus
Config, SessionState, StageResult, ControlPoint, FieldSpec   # re-export
```

### 2.2 `core/errors.py`

```python
class CoreError(Exception):
    """Базовое исключение ядра; code — машиночитаемый идентификатор."""
    code: str
    def __init__(self, message: str, *, code: str = "core_error", **details: Any) -> None
    def to_stage_error(self, stage_id: StageId | None = None) -> StageError

class StageValidationError(CoreError):      # code="stage_validation"
class StageExecutionError(CoreError):       # code="stage_execution"
class MissingDependencyError(CoreError):    # code="missing_dependency"
class InvalidStageTransition(CoreError):    # code="invalid_transition"
class DataValidationError(CoreError):       # code="data_validation"
class SerializationError(CoreError):        # code="serialization"
class ReportExportError(CoreError):         # code="report_export"

def errors_from_pydantic(exc: ValidationError, *, stage_id: StageId | None = None) -> list[StageError]:
    """ValidationError pydantic v2 → список структурированных StageError (loc → field)."""
```

#### Коды ошибок и предупреждений (T-12)

### `StageError.code` (структурированные ошибки стадий)

| Код | Где | Условие | Текст |
| --- | --- | --- | --- |
| `invalid_config` | `s1:validate` | `min_sample_size < 2` | `min_sample_size должен быть >= 2` |
| `no_data` | `s1:run` | `params.data is None` и нет `state.dataset` | `данные не переданы` |
| `data_load_failed` | `s1:run` | исключение загрузчика | `не удалось загрузить данные: {exc}` |
| `data_loader_unavailable` | `s1:_load_dataset` | `ImportError` на `core.io.loaders` | `слой core.io не реализован; передайте наблюдения списком` |
| `missing_dataset` | `s2/s3/s5/s6/s8:run` | нет `dataset` | `нет данных для ... / S2 требует загруженный набор данных (S1)` |
| `missing_variation` | `s3/s6:run` | нет `variation` | `нет вариационного ряда (S2)` |
| `invalid_binning` | `s3:run` | границы не возрастают | `не удалось построить возрастающие границы интервалов` |
| `no_candidates` | `s4:run` | `suggest_candidates` вернул `[]` | `недостаточно данных для отбора кандидатов` |
| `empty_selection` | `s4:run` | пустой явный выбор либо пустой авто-отбор | `список законов пуст / эвристики не отобрали ни одного закона; задайте families вручную` |
| `missing_candidates` | `s5:run`, `s5:validate` | нет `hypothesis.selected` | `не отобраны законы-кандидаты (S4)` |
| `fitting_failed` | `s5:run` | все подгонки `success=False` | `ни один закон не удалось подогнать` |
| `missing_estimates` | `s6/s7/s9:run` и `validate` | пусто `estimates` | `нет оценок параметров (S5)` |
| `no_cdf` | `s6:run` | не построено ни одной CDF | `не удалось построить ни одну теоретическую CDF` |
| `missing_histogram` | `s7:run` и `validate` | нет `histogram.bin_edges` | `нет интервалов гистограммы (S3)` |
| `no_probs` | `s7:run` | ни одной записи | `не удалось посчитать вероятности ни для одного закона` |
| `missing_probs` | `s8:run` и `validate` | пусто `probs` | `нет теоретических вероятностей (S7)` |
| `no_freqs` | `s8:run` | ни одной записи | `не удалось рассчитать частоты ни для одного закона` |
| `no_applicable_criteria` | `s9:run` | ни один критерий не применим | `ни один критерий не применим ни к одному закону` |
| `missing_criteria_results` | `s10:run` и `validate` | пусто `criteria_results` | `нет результатов критериев (S9)` |
| `no_winner` | `s10:run` | `select_best` вернул `None` | `не удалось выбрать лучший закон` |
| `missing_comparison` | `s11:run` и `validate` | нет `comparison` | `нет выбранного закона или таблицы сравнения (S10/CP6)` |
| `no_selected_law` | `s11:validate` | `state.selected is None` | `закон не выбран (CP6)` |
| `report_build_failed` | `s11:run` | исключение сборки отчёта | `не удалось собрать отчёт: {exc}` |
| `internal_error` | `session:_execute` | любое не-`CoreError` исключение `spec.fn` | `внутренняя ошибка стадии {stage!r}: {exc}` |

### `StageError.code` из `core/io/validators.py`

| Код | Функция | Условие |
| --- | --- | --- |
| `empty_dataset` | `validate_dataset` | `dataset.n == 0` |
| `sample_too_small` | `validate_dataset` | `dataset.n < computation.min_sample_size` |
| `missing_values` | `validate_dataset` | `dataset.missing_count > 0` |
| `discrete_violation` | `validate_dataset` | дробные или отрицательные значения при `context.is_discrete` |
| `below_lower_bound` | `validate_dataset` | `min(values) < context.lower_bound` |
| `above_upper_bound` | `validate_dataset` | `max(values) > context.upper_bound` |
| `outliers_detected` | `validate_dataset` | число выбросов превышает порог (текст в исходном фрагменте обрезан: ``число ` ``) |
| `data_validation` | `validate_dataset` | тот же код повторно используется для дробных/отрицательных при дискретности |
| `invalid_bounds` | `validate_context` | `lower_bound >= upper_bound`; нецелая `upper_bound` при `is_discrete` |
| `data_validation` | `validate_context` | отрицательная `lower_bound` при `is_discrete` |
| `context_too_verbose` | `validate_context` | `len(prior_notes) > 4000` |

### Коды `core/errors.py`

`core_error`, `stage_validation`, `stage_execution`, `missing_dependency`, `invalid_transition`, `data_validation`, `serialization`, `report_export`, `validation_error` (этот — единственный, что фактически выдаёт `errors_from_pydantic`).

### Коды `StageExecutionError` в `core/distributions/fitting.py`

`fit_failed`, `fit_non_finite_params`, `fit_bounds_conflict`, `fit_kwargs_invalid`.

### Предупреждения-строки формата `"<код>: <текст>"`

| Код | Модуль | Условие |
| --- | --- | --- |
| `fisher_not_typical_model` | `families` (статика `family.warnings`) | всегда для `fisher` |
| `chi2_instability_small_sample` | `families` (статика) | всегда для `chi2` |
| `binom_n_required` | `families` (статика) | всегда для `binomial` |
| `binom_n_inferred` | `fitting` | `binomial_n` не задан в конфиге |
| `fit_param_names_mismatch` | `fitting` | число оценок `scipy` ≠ `len(family.param_names)` |
| `fit_not_converged` | `fitting` | `result.success == False` либо `est.success == False` в `fit_warnings` |
| `fit_loc_fixed` | `fit_warnings` | `"loc" in est.fixed` |
| `fit_no_free_params` | `fit_warnings` | `est.success` и `n_estimated == 0` |
| `fit_failed` | `fitting` | `dist.fit` бросил (continuous) либо `ValueError`/`RuntimeError`/`StageExecutionError` в `fit_all` |
| `fit_bounds_relaxed`, `fit_loc_fixed_fallback` | `fitting` | в текущей версии не формируются (пути расширения bounds удалены) |
| `expected_zero` | `pearson` | `n·p <= 0` |
| `expected_rescaled` | `pearson` | сумма ожидаемых ≠ сумме наблюдаемых |
| `insufficient_dof` | `pearson`, `romanovsky`, `yastremsky` | `dof <= 0` |
| `ks_discrete_not_applicable` | `kolmogorov`, `engine` | дискретный закон |
| `sample_too_small` | `kolmogorov`, `engine` | `n < 5` |
| `ks_pvalue_biased_estimated_params` | `kolmogorov` | `params.n_estimated > 0` |
| `ks_lilliefors_not_applied` | `kolmogorov` | `normal`/`exponential` |
| `romanovsky_threshold` | `romanovsky` | всегда при применимом результате |
| `yastremsky_threshold`, `yastremsky_theta` | `yastremsky` | всегда при применимом результате |
| `theta_fallback` | `yastremsky` | `theta <= 0` |
| `no_estimates` | `engine` | нет `estimates` или `success=False` |

`CriteriaResult.reason` (поле, не предупреждение) дополнительно принимает значения: `insufficient_bins`, `freq_shape_mismatch`, `expected_zero`, `empty_sample`, `insufficient_dof`, `ks_discrete_not_applicable`, `no_data`, `sample_too_small`, `unknown_family`, `no_estimates`, `no_theoretical_freqs`, `chi2_unavailable`, `criterion_error`.

### 2.3 `core/domain/config.py`

```python
class AutomationConfig(BaseModel):
    """Флаги автоматизации: глобальный + переопределения по стадиям."""
    def is_auto(self, stage_id: StageId) -> bool: ...

class VisualizationConfig(BaseModel):
    """Флаги визуализации для UI-слоя (ядро их не исполняет)."""

class ControlPointConfig(BaseModel):
    """Политика обязательности CP."""
    def is_required(self, stage_id: StageId) -> bool: ...

class ComputationConfig(BaseModel):
    """Настройки расчётов: разбиение, α, min_expected, θ, n биномиального."""

class LoggingConfig(BaseModel):
    """Имя логгера и уровень; ядро пишет только в logging."""

class Config(BaseModel):                      # полностью — §4.1
    def to_json(self) -> str: ...
    @classmethod
    def from_json(cls, raw: str) -> Config: ...
```

### 2.4 `core/domain/dataset.py`

```python
class Dataset(BaseModel):
    """Наблюдения + метаданные источника; values — только числа, NaN отфильтрован."""
    @property
    def n(self) -> int: ...
    @classmethod
    def from_values(cls, values: Sequence[float], *, name: str = "data",
                    source: DatasetSource = DatasetSource.LIST) -> Dataset: ...

class DataContext(BaseModel):
    """Смысловой контекст: тип величины, единицы, ограничения, априорные сведения."""

    @property
    def is_discrete(self) -> bool:
        """`True`, если `variable_type is VariableType.DISCRETE` или `integer_only is True`;
        `None` в `integer_only` трактуется как «выводить из `variable_type`»."""

class ValidationReport(BaseModel):
    """Результат проверки данных: пропуски, выбросы, нарушение ограничений, размер."""
    @property
    def ok(self) -> bool: ...

def build_validation_report(dataset: Dataset, context: DataContext | None,
                            config: Config) -> ValidationReport: ...
```

### 2.5 `core/domain/variation.py`

```python
class BinningSpec(BaseModel):
    """Правило разбиения и итоговые границы интервалов."""

class VariationSeries(BaseModel):
    """Отсортированная выборка, ранги, числовые характеристики, уникальные значения."""
    @property
    def is_discrete(self) -> bool: ...
    @property
    def n(self) -> int: ...

class EDF(BaseModel):
    """Эмпирическая функция распределения: x и cdf."""

class Histogram(BaseModel):
    """bin_edges, counts, density, ширины интервалов."""
```

### 2.6 `core/domain/hypothesis.py`

```python
class HypothesisCandidate(BaseModel):
    """Кандидат-закон с оценкой эвристик и причинами включения/исключения."""

class HypothesisSelection(BaseModel):
    """Итог S4: все кандидаты, отобранные, способ отбора (auto/manual/hybrid)."""
```

### 2.7 `core/domain/distributions.py`

```python
class DistributionFamily(BaseModel):
    """Описание семейства: id, имя, scipy-класс, тип, имена параметров, носитель, предупреждения."""
    scipy_name: str
    kind: DistributionKind
    param_names: tuple[str, ...]
    support: tuple[float | None, float | None]    # T-13: поле не читается
    fit_kwargs: dict[str, Any]
    warnings: list[str]

    @property
    def is_discrete(self) -> bool:
        """`True` для `DistributionKind.DISCRETE` (T-13)."""

    @property
    def scipy_obj(self) -> Any:
        """Всегда `None`: в доменном слое scipy не импортируется; привязка — `scipy_dist` (§2.20)."""

class ParameterEstimates(BaseModel):
    """Результат scipy.stats.fit: params, фиксированные аргументы, успех, loglik, warnings."""
    @property
    def scipy_args(self) -> tuple[float, ...]: ...
    @property
    def n_estimated(self) -> int: ...

class TheoreticalCDF(BaseModel):
    """Теоретическая CDF на сетке x; для дискретных — ступенчатая."""

class TheoreticalProbs(BaseModel):
    """Вероятности попадания в интервалы S3 с флагами объединения."""

class TheoreticalFreqs(BaseModel):
    """Ожидаемые частоты n·p, наблюдаемые частоты, объединённые интервалы."""

class MergedBins(BaseModel):
    """Результат объединения редких интервалов: observed, expected, group_map, n_groups."""
```

`TheoreticalDistribution = TheoreticalCDF` — модульный псевдоним, включённый в `__all__`; отдельной модели нет (T-13).

### 2.8 `core/domain/criteria.py`

```python
class CriteriaSettings(BaseModel):
    """Критерии, α, min_expected, θ, max_bins, правило объединения."""

class CriteriaResult(BaseModel):
    """statistic, p_value, dof, decision, applicable, warnings — один критерий для одного закона."""
    statistic: float | None = None            # fix1: БЕЗ ge=0 (R/I знакопеременны)
    p_value: float | None = None
    # ... остальные поля без изменений относительно v1.0

class ComparisonRow(BaseModel):
    """Строка таблицы сравнения по одному закону."""
    min_statistic: float | None = None        # fix1: БЕЗ ge=0 (та же причина)

class ComparisonTable(BaseModel):
    """Таблица сравнения + правило выбора + победитель."""
```

Поля `ComparisonRow` (T-04):

| Поле | Тип | Дефолт / ограничение |
|---|---|---|
| `distribution` | `DistributionId` | обязательное |
| `results` | `list[CriteriaResult]` | `default_factory=list` |
| `applicable` | `bool` | `True` |
| `best_p_value` | `float \| None` | `None`, `ge=0`, `le=1` |
| `min_statistic` | `float \| None` | `None`, без `ge` (ограничение снято фиксом `v1.0-fix1`) |
| `decision` | `Decision` | `Decision.ACCEPT` |
| `rank` | `int \| None` | `None`, `ge=1` |
| `warnings` | `list[str]` | `default_factory=list` |

Поля `ComparisonTable`:

| Поле | Тип | Дефолт / ограничение |
|---|---|---|
| `rows` | `list[ComparisonRow]` | `default_factory=list` |
| `rule` | `SelectionRule` | `SelectionRule.MAX_PVALUE` |
| `best` | `DistributionId \| None` | `None` |
| `alpha` | `float` | `0.05`, фактически `gt=0`, `lt=1` |
| `rationale` | `str` | `""` |
| `warnings` | `list[str]` | `default_factory=list` |

Поле лучшего закона называется `best`; имени `winner` в моделях нет. Заполняется только в `S10.run`:
`table.model_copy(update={"rule": rule, "best": best, "rationale": rationale})`, параллельно
`state.selected = best` и `state.rationale = rationale`.

Отрицательные значения допускает только `min_statistic` — на него ограничение отсутствует, что и
требуется для R Романовского и I Ястремского (знакопеременны). См. примечания 6, 7, 9 (§8).

Свойства `ComparisonTable`:

- `applicable_rows -> list[ComparisonRow]` — фильтр `row.applicable is True`;
- `distributions -> list[DistributionId]` — `[row.distribution for row in rows]` в порядке строк.

Оба вычисляются на каждом обращении, кэша нет.

`CriteriaSettings.chi2_criteria` возвращает `tuple(c for c in self.criteria if c.uses_chi2)` (T-13; примечание 36, §8).

### 2.9 `core/domain/control.py`

```python
class FieldSpec(BaseModel):                  # полностью — §4.4
    def to_json_schema(self) -> dict[str, Any]: ...

class ControlPoint(BaseModel):               # полностью — §4.3
    def field_names(self) -> list[str]: ...
    def form_schema(self) -> dict[str, Any]: ...
    def merge_defaults(self, user_input: Mapping[str, Any]) -> dict[str, Any]: ...
```

**Описания контрольных точек (T-11).** `describe_control_point(state)` возвращает CP1 для S0,
CP2 для S1, CP3 для S3, CP4 для S4, CP5 для S5/S9 и CP6 для S10/S11. Для S2, S6, S7 и S8
`control_point=None`, `requires_control_point=False`. CP1 содержит `title`, `seed`, `yastremsky_theta`,
`strict_input`, `automation`, `visualization`, `control_points`, `computation`; CP2 — `data`,
`context`, `context_confirmed`; CP3 — `binning_rule`, `manual_bin_edges`, `max_bins`, `scale`; CP4 —
`families`, `mode`; CP5 — `criteria`, `alpha`, `min_expected`, `yastremsky_theta`, `merge_rule`;
CP6 — `rule`, `best`, `rationale`. CP6 для S11 дополнительно содержит `include_artifacts`,
`formats` (по умолчанию `["json"]`) и `output_path`. Значения `defaults` берутся из состояния,
а при его отсутствии — из конфигурации; `validators` и `preview_artifacts` соответствуют стадии.
Во всех CP `required = state.config.control_points.is_required(stage_id)`, `allow_skip =
state.config.control_points.allow_skip`.

#### Состав контрольных точек (T-11)

`describe_control_point(state: SessionState) -> ControlPoint`:

| CP | Поля | `defaults` | `validators` | `preview_artifacts` |
| --- | --- | --- | --- | --- |
| CP1 (S0) | `title` (STRING), `seed` (INTEGER, range `0…2^32−1`), `yastremsky_theta` (FLOAT, `0.001…10`), `strict_input` (BOOLEAN), `automation` (OBJECT), `visualization` (OBJECT), `control_points` (OBJECT), `computation` (OBJECT) | одноимённые значения из `state.config`; объекты — `model_dump(mode="json")` | `["seed >= 0", "yastremsky_theta > 0", "computation согласован"]` | `[]` |
| CP2 (S1) | `data` (ARRAY из FLOAT), `context` (OBJECT), `context_confirmed` (BOOLEAN) | `context_confirmed=False`, `data` из `state.dataset.values`, `context` из `state.context` | `["data non_empty", "дискретность согласована с данными"]` | `["dataset_preview", "validation"]` |
| CP3 (S3) | `binning_rule` (ENUM по `BinningRule`), `manual_bin_edges` (ARRAY из FLOAT), `max_bins` (INTEGER, `2…200`), `scale` (ENUM `linear`/`log`) | правило — из `state.histogram.rule` либо `config.computation.binning_rule`; `max_bins` из конфига; `scale="linear"` | `["max_bins in [2, 200]", "manual_bin_edges возрастают"]` | `["edf", "histogram"]` |
| CP4 (S4) | `families` (MULTI_ENUM по `DistributionId`), `mode` (ENUM `auto`/`manual`/`hybrid`) | из `state.hypothesis.selected` и `.mode`, иначе `[]` / `"auto"` | `["families non_empty", "для fisher выдаётся warning"]` | `["heuristics_table"]` |
| CP5 (S5) | `criteria` (MULTI_ENUM по `CriterionId`), `alpha` (FLOAT, `0.001…0.999`), `min_expected` (INTEGER, `1…100`), `yastremsky_theta` (FLOAT, `0.001…10`), `merge_rule` (ENUM по `TailMerging`) | из `state.criteria_settings`, иначе из `config.computation` (`criteria=["pearson"]`, `alpha=computation.alpha`, `min_expected=max(int(computation.min_expected),1)`, `merge_rule="to_neighbour"`) | `["criteria non_empty", "0 < alpha < 1", "min_expected >= 1", "theta > 0"]` | `["estimates_table", "fit_warnings"]` |
| CP5 для S9 | тот же объект, полученный `_describe_cp5(state).model_copy(update={"stage_id": StageId.S9})` | — | — | — |
| CP6 (S10) | `rule` (ENUM по `SelectionRule`), `best` (ENUM по `DistributionId`), `rationale` (STRING) | `rule` из `state.comparison.rule` либо `max_pvalue`; `rationale` из `state.rationale`; `best` — только если `state.selected is not None` | `["выбор согласован с таблицей сравнения"]` | `["comparison_table"]` |
| CP6 для S11 | поля CP6 + `include_artifacts` (BOOLEAN) + `formats` (MULTI_ENUM по `ReportFormat`, default `["json"]`) + `output_path` (STRING) | база CP6 + `include_artifacts=True`, `formats=["json"]` | унаследованы | `["comparison_table", "report"]` |

Для `S2`, `S6`, `S7`, `S8` `describe_control_point` не экспортируется, в `StageSpec.control_point` — `None`, `requires_control_point=False`.

`required` во всех CP вычисляется как `state.config.control_points.is_required(stage_id)`, `allow_skip` — как `state.config.control_points.allow_skip`.

### 2.10 `core/domain/results.py`

```python
class StageError(BaseModel):
    """Структурированная ошибка стадии: code, message, field, details."""

class Artifact(BaseModel):
    """Артефакт для UI: таблица/график/JSON, inline payload или путь к файлу."""

class StageResult(BaseModel):                # полностью — §4.2
    @property
    def is_terminal(self) -> bool: ...
    @classmethod
    def success(cls, stage_id: StageId, *, outputs: dict[str, Any], revision: int,
                input_hash: str, params_hash: str, warnings: list[str] | None = None,
                artifacts: dict[str, Artifact] | None = None,
                control_point: ControlPoint | None = None,
                params: dict[str, Any] | None = None) -> StageResult: ...
    @classmethod
    def failure(cls, stage_id: StageId, errors: list[StageError], *, revision: int,
                control_point: ControlPoint | None = None,
                warnings: list[str] | None = None,
                params: dict[str, Any] | None = None) -> StageResult: ...
    @classmethod
    def awaiting(cls, stage_id: StageId, control_point: ControlPoint, *, revision: int,
                 warnings: list[str] | None = None) -> StageResult: ...
```

### 2.11 `core/domain/session.py`

```python
class SessionState(BaseModel):               # полностью — §4.4
    def result(self, stage_id: StageId) -> StageResult | None: ...
    def status(self, stage_id: StageId) -> StageStatus: ...
    def is_done(self, stage_id: StageId) -> bool: ...
    def stage_params_of(self, stage_id: StageId) -> dict[str, Any]: ...
    def revisions(self, stage_id: StageId) -> list[StageResult]: ...
    def set_result(self, result: StageResult) -> None: ...
    def to_json(self) -> str: ...
    @classmethod
    def from_json(cls, raw: str) -> SessionState: ...
    @property
    def histories(self) -> dict[StageId, list[StageResult]]: ...
```

**Доступ к параметрам стадии (T-01).** `stage_params_of(stage_id)` объявлен в `SessionState`
(`core/domain/session.py`) и возвращает **неглубокую копию** (`dict(...)`) словаря параметров стадии;
никогда не возвращает `None` и не поднимает исключений — при отсутствии стадии в `stage_params`
возвращается пустой словарь `{}`. Вложенные значения не копируются: изменение вложенного объекта в
возвращённом словаре изменит состояние сессии.

Хранение параметров — поле `stage_params: dict[StageId, dict[str, Any]]` (default `{}`),
заполняется `Session._store_params` при `submit` и `rerun`. Метода с именем `stage_params` нет:
имя занято полем, поэтому любой вызов `state.stage_params(...)` приведёт к
`TypeError: 'dict' object is not callable`.

Прочие публичные члены `SessionState`, связанные с параметрами, результатами и историей:

| Член | Тип/сигнатура | Поведение |
| --- | --- | --- |
| `stage_params` | `dict[StageId, dict[str, Any]]` | Принятые параметры CP по стадиям |
| `stage_params_of(stage_id)` | `-> dict[str, Any]` | Копия параметров стадии, `{}` при отсутствии |
| `results` | `dict[StageId, StageResult]` | Актуальный результат каждой стадии |
| `result(stage_id)` | `-> StageResult \| None` | `results.get(stage_id)` |
| `status(stage_id)` | `-> StageStatus` | Статус из результата, иначе `PENDING` |
| `is_done(stage_id)` | `-> bool` | `status(...) is StageStatus.DONE` |
| `history` | `dict[StageId, list[StageResult]]` | Ревизии по стадиям |
| `revisions(stage_id)` | `-> list[StageResult]` | Копия списка ревизий, `[]` при отсутствии |
| `histories` | `@property -> dict[StageId, list[StageResult]]` | Read-only синоним `history` (возвращает тот же объект, не копию) |
| `set_result(result)` | `-> None` | Пишет в `results`, добавляет ревизию в `history`, поднимает `revision_counter = max(counter, result.revision)`, обновляет `updated_at`, выставляет `current_stage` при `AWAITING_INPUT`/`FAILED` и сбрасывает в `None` иначе |
| `revision_counter` | `int = 0` | Глобальный монотонный счётчик |
| `current_stage` | `StageId \| None` | Стадия остановки |
| `to_json()` / `from_json(raw)` | `-> str` / `@classmethod -> SessionState` | Сериализация; `from_json` поднимает `ValueError` при `schema_version != 1` |

Вызовы `stage_params_of` внутри `core/`:

- `Session.rerun` — чтение прежних параметров при `new_params is None`;
- `Session._prepared_params`;
- `Session._process_stage` — проверка «параметры уже приняты»;
- `invalidation.invalidate_incompatible` — как fallback, если у результата пусты `params` (см. примечание 3, §8).

Ревизии в `history` хранятся по порядку добавления. `histories` возвращает тот же словарь без копии и как свойство не входит в `model_dump` (см. примечание 38, §8).

### 2.12 `core/domain/report.py`

```python
class ReportSection(BaseModel):
    """Секция отчёта: заголовок, тип содержимого, данные."""

class Report(BaseModel):
    """Полный отчёт: метаданные, контекст, данные S2–S3, кандидаты, оценки, критерии, выбор, выводы."""
```

### 2.13 `core/pipeline/graph.py`

```python
DEPENDENCIES: dict[StageId, frozenset[StageId]]
ORDER: tuple[StageId, ...]                     # S0..S11

def upstream(stage_id: StageId, *, include_self: bool = False) -> frozenset[StageId]:
    """Транзитивное замыкание предков."""

def downstream(stage_id: StageId, *, include_self: bool = False) -> frozenset[StageId]:
    """Транзитивное замыкание потомков."""

def next_stage(stage_id: StageId) -> StageId | None: ...

def initial_statuses() -> dict[StageId, StageStatus]:
    """S0 → READY, остальные → PENDING."""
```

`DEPENDENCIES` (T-07):

| Стадия | Зависимости |
|---|---|
| S0 | `{}` |
| S1 | `{S0}` |
| S2 | `{S1}` |
| S3 | `{S2}` |
| S4 | `{S3}` |
| S5 | `{S4}` |
| S6 | `{S5}` |
| S7 | `{S6}` |
| S8 | `{S7, S3}` |
| S9 | `{S8}` |
| S10 | `{S9}` |
| S11 | `{S10}` |

`ORDER = (S0, S1, …, S11)`. При импорте модуля строится обратная карта `_DEPENDENTS`
(стадия → непосредственные потомки) и вызывается `_validate_graph()`, проверяющая:

1. `set(DEPENDENCIES) == set(ORDER)` и `len(ORDER) == len(DEPENDENCIES)`, иначе
   `ValueError("DEPENDENCIES и ORDER описывают разные наборы стадий")`;
2. `set(ORDER) == set(StageId)`, иначе
   `ValueError("ORDER должен содержать все стадии StageId ровно по одному разу")`;
3. для каждой зависимости `ORDER.index(dep) < ORDER.index(stage)`, иначе
   `ValueError(f"зависимость {dependency!r} должна идти раньше {stage_id!r}")`;
4. ацикличность через `stage_id in upstream(stage_id)`, иначе
   `ValueError(f"обнаружен цикл в графе зависимостей вокруг {stage_id!r}")`.

`upstream`/`downstream` обходят граф в ширину (`collections.deque`) и возвращают транзитивное
замыкание без стартовой стадии; при `include_self=True` добавляют её. Для неизвестной стадии —
`KeyError(f"стадия {stage_id!r} отсутствует в графе зависимостей")`. `next_stage` возвращает
следующую стадию по `ORDER`, `None` для последней и для неизвестной стадии (перехватывает
`ValueError` от `ORDER.index`).

### 2.14 `core/pipeline/hashing.py`

```python
def canonical_json(obj: Any) -> str:
    """json.dumps(_to_jsonable(obj), sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False)."""

def compute_params_hash(params: Mapping[str, Any] | BaseModel | None) -> str:
    """sha256 от канонического JSON параметров стадии; None трактуется как {}."""

def compute_input_hash(stage_id: StageId, params: Mapping[str, Any] | BaseModel | None,
                       upstream_hashes: Mapping[StageId, str],
                       payload_digest: str | None = None) -> str:
    """sha256(стадия + params + input_hash всех предков + дайджест внешних данных)."""

def _to_jsonable(obj: Any) -> Any: ...
def _sha256(payload: str) -> str: ...
```

Приведение `_to_jsonable` (T-09):

- `None`, `bool`, `int`, `float`, `str` — без изменений;
- `BaseModel` → `model_dump(mode="json")`;
- `Enum` → `.value`;
- `datetime`/`date` → `.isoformat()`;
- `Path` → `str(obj)`;
- `Mapping` → `{str(key): _to_jsonable(value)}`;
- `set`/`frozenset` → `sorted(_to_jsonable(item) for item in obj)`;
- `list`/`tuple` → список;
- `bytes` → `.hex()`;
- объект с вызываемым атрибутом `item` (numpy-скаляры) → `_to_jsonable(obj.item())`;
- иначе `TypeError(f"значение типа {type(obj)!r} не сериализуется в канонический JSON")`.

`compute_input_hash` собирает `{"stage": stage_id.value, "params": <params или {}>, "upstream":
{<ключи приведены к .value>, отсортированные по имени стадии}, "payload": payload_digest}` и
хэширует канонический JSON; перед хэшированием пишет `logger.debug("input_hash(%s) = %s", …)`.
И `stage_id`, и ключи `upstream_hashes` приводятся через
`value if isinstance(…, StageId) else str(…)` (см. примечание 22, §8). Особенности приведения —
примечания 20–22 (§8).

### 2.15 `core/pipeline/stage.py`

```python
StageFn = Callable[[SessionState, BaseModel], StageResult]
ValidateFn = Callable[[SessionState], list[StageError]]

@runtime_checkable
class Stage(Protocol):
    """Интерфейс стадии: зависимости, валидация, выполнение, описание CP."""
    stage_id: StageId
    depends_on: frozenset[StageId]
    def validate(self, state: SessionState) -> list[StageError]: ...
    def run(self, state: SessionState, params: BaseModel) -> StageResult: ...
    def describe_control_point(self, state: SessionState) -> ControlPoint | None: ...

@dataclass(frozen=True, slots=True)
class StageSpec:
    """Метаданные стадии: fn, модель параметров, CP, зависимости."""
    stage_id: StageId
    depends_on: frozenset[StageId]
    params_model: type[BaseModel]
    fn: StageFn
    control_point: Callable[[SessionState], ControlPoint | None] | None = None
    validate: ValidateFn | None = None
    requires_control_point: bool = False

class FunctionStage:
    """Адаптер StageSpec → Stage (реализация интерфейса Stage над одной функцией)."""
    def __init__(self, spec: StageSpec) -> None
    def validate(self, state: SessionState) -> list[StageError]:
        """[] при spec.validate is None, иначе list(spec.validate(state))."""
```

`StageSpec.validate` — `ValidateFn | None = None`, обязательность отсутствует. `FunctionStage.validate`
возвращает `[]`, если `spec.validate is None`. **В `Session._process_stage` `spec.validate` не
вызывается ни в одной ветке** (ни перед гейтом CP, ни перед `_prepared_params`, ни перед
`_execute`); единственный путь вызова — `registry.as_stage(stage_id).validate(state)`, то есть
внешний код через `FunctionStage`. Непустой список ошибок нигде не преобразуется в
`StageResult.failure` и не блокирует выполнение (см. примечание 11, §8).

### 2.16 `core/pipeline/registry.py`

```python
STAGES: dict[StageId, StageFn]
STAGE_SPECS: dict[StageId, StageSpec]

def get_stage(stage_id: StageId) -> StageFn: ...
def get_spec(stage_id: StageId) -> StageSpec: ...
def params_model(stage_id: StageId) -> type[BaseModel]: ...
def register(spec: StageSpec) -> None:
    """Регистрация стадии; повторная регистрация того же id → InvalidStageTransition."""
def as_stage(stage_id: StageId) -> Stage: ...
```

### 2.17 `core/pipeline/invalidation.py`

```python
def _expected_input_hash(state: SessionState, stage_id: StageId, params: object, *,
                         hashes: dict[StageId, str] | None = None) -> str:
    """Ожидаемый input_hash стадии по текущему состоянию."""

def _payload_digest(state: SessionState, stage_id: StageId) -> str | None:
    """Дайджест внешних данных; не None только для S1."""

def _refresh_current_stage(state: SessionState) -> None:
    """current_stage = первая стадия в ORDER со статусом AWAITING_INPUT/FAILED, иначе None."""

def _mark_stale(state: SessionState,
                stage_ids: frozenset[StageId] | set[StageId]) -> frozenset[StageId]:
    """Три ветви: PENDING/нет результата; уже STALE с пустыми outputs; иначе model_copy+set_result."""

def invalidate_from(state: SessionState, stage_id: StageId) -> frozenset[StageId]:
    """Помечает StageId и всех потомков как STALE, очищает outputs, пишет ревизию в историю."""

def reset_stale(state: SessionState) -> frozenset[StageId]:
    """STALE → PENDING (вызывается перед прогоном)."""

def can_reuse(state: SessionState, stage_id: StageId, new_input_hash: str) -> bool:
    """True, если downstream можно переиспользовать: статус DONE и input_hash совпал."""

def invalidate_incompatible(state: SessionState, stage_id: StageId,
                            new_input_hash: str) -> frozenset[StageId]:
    """Инвалидирует только тех потомков, чей пересчитанный input_hash изменился."""
```

Детали T-08:

- `_expected_input_hash` собирает `upstream_hashes` по `DEPENDENCIES[stage_id]`, отсортированным
  по `StageId.order`; для каждой зависимости берёт значение из `hashes` (если передан и содержит
  ключ) либо `state.result(dep).input_hash`, либо `""`; результат передаёт в
  `compute_input_hash(stage_id, params, upstream_hashes, _payload_digest(state, stage_id))`.
- `_payload_digest` для всех стадий, кроме `S1`, возвращает `None`; для `S1` при
  `state.dataset is None` — `None`, иначе
  `compute_params_hash({"dataset": dataset.model_dump(mode="json")})`. Для `S1` в хэш входит
  содержимое набора данных (имя, значения, источник, `missing_count`, `source_path`); для
  остальных стадий внешние данные учитываются только транзитивно через `input_hash` предка `S1`.
- `_mark_stale` идёт по `ORDER` и пропускает стадии вне `stage_ids`:
  - результата нет или статус `PENDING` — создаётся
    `StageResult(stage_id=…, status=STALE, revision=state.revision_counter)` (текущее значение
    счётчика, без инкремента) и кладётся в `state.results` напрямую, без `set_result`, то есть
    без записи в `history`;
  - статус уже `STALE` и `outputs` пусты — пропуск без изменений;
  - иначе `stale = current.model_copy(update={"status": STALE, "outputs": {},
    "revision": _next_revision(state)})` и `state.set_result(stale)` (запись в `history`,
    `revision_counter = max(counter, revision)`).
  В конце — `_refresh_current_stage` и `logger.debug("инвалидированы стадии: %s", …)`.
  Две схемы нумерации — примечание 16 (§8).
- `invalidate_incompatible` строит `hashes` из текущих `input_hash` всех стадий `ORDER`,
  подменяет `hashes[stage_id] = new_input_hash`, берёт `scope = downstream(stage_id)` и для
  каждой стадии `ORDER` внутри `scope`: если результата нет или статус не `DONE` — `hashes`
  остаётся прежним, стадия не трогается; иначе `params = dict(current.params) if current.params
  else state.stage_params_of(order_stage)`, `expected = _expected_input_hash(…, hashes=hashes)`;
  при совпадении непустого `current.input_hash` с `expected` — переиспользование,
  `hashes[order_stage] = expected`; при расхождении — `_mark_stale`, затем
  `state.results[order_stage] = marked.model_copy(update={"input_hash": expected})` и
  `hashes[order_stage] = expected`. Особенности — примечания 3, 17, 18 (§8).

> **Примечания (открытые вопросы 3–4, 9–11).** Fallback параметров потомка, неидемпотентность
> `_mark_stale` по `input_hash`, две схемы `revision` и обход `set_result` в
> `invalidate_incompatible` — см. §8, примечания 3, 4, 16, 17, 18.

### 2.18 `core/pipeline/session.py`

```python
class Session:
    def __init__(self, config: Config, *, state: SessionState | None = None) -> None: ...
    @property
    def state(self) -> SessionState: ...
    @property
    def config(self) -> Config:
        """Доступ к конфигу (`self._state.config`; T-13); сеттера нет — присваивание `session.config = ...` поднимает `AttributeError`."""
    def get_state(self) -> SessionState:
        """Глубокая копия состояния (включая историю ревизий)."""
    def status(self, stage_id: StageId) -> StageStatus: ...
    def result(self, stage_id: StageId) -> StageResult | None: ...
    def control_point(self, stage_id: StageId) -> ControlPoint | None:
        """CP текущей стадии или None."""
    def pending_control_point(self) -> ControlPoint | None:
        """CP, ожидающий ввода (для UI-слоя)."""
    def run_until(self, stage_id: StageId) -> list[StageResult]:
        """Выполняет стадии по порядку до stage_id включительно; останавливается на обязательной CP
        (AWAITING_INPUT) либо на ошибке (FAILED). Возвращает результаты этого вызова."""
    def advance(self) -> StageResult:
        """Один шаг: следующая стадия или повтор ожидающей CP."""
    def submit(self, stage_id: StageId, user_input: dict[str, Any]) -> StageResult:
        """Валидирует ввод через params_model, сохраняет параметры, выполняет стадию.
        Ошибки валидации → StageResult(status=FAILED, errors=[...]), исключений наружу нет."""
    def rerun(self, stage_id: StageId, new_params: dict[str, Any] | None = None,
              keep_downstream_if_compatible: bool = False) -> StageResult:
        """Переигрывает стадию: stage_id + downstream → STALE (outputs остаются в истории),
        затем выполняет stage_id с новыми параметрами."""
    def invalidate(self, stage_id: StageId) -> frozenset[StageId]:
        """Ручная инвалидация ветки без перезапуска."""
    def snapshot(self) -> str:
        """SessionState.model_dump_json()."""
    @classmethod
    def restore(cls, json_str: str) -> Session:
        """SessionState.model_validate_json() + проверка schema_version."""
    def export_report(self, path: str | Path, fmt: ReportFormat | str = "json") -> Path:
        """Экспорт отчёта (использует S11-выходы, при необходимости достраивает их)."""
```

**Перенос `outputs` в `SessionState` (T-05).** `_OUTPUT_FIELDS: dict[StageId, dict[str, str]]`
(`core/pipeline/session.py`) задаёт соответствие «ключ выхода → поле состояния»:

| Стадия | Соответствие |
|---|---|
| S0 | `config → config` |
| S1 | `dataset → dataset`, `context → context`, `validation → validation` |
| S2 | `variation → variation` |
| S3 | `edf → edf`, `histogram → histogram` |
| S4 | `hypothesis → hypothesis` |
| S5 | `estimates → estimates` |
| S6 | `cdf → cdf` |
| S7 | `probs → probs` |
| S8 | `freqs → freqs` |
| S9 | `results → criteria_results` |
| S10 | `comparison → comparison`, `selected → selected`, `rationale → rationale` |
| S11 | `report → report` |

Фактические ключи `outputs` приведены в §2.0. Ключи вне таблицы (`S2.binning`,
`S4.candidates`, `S4.selected`, `S4.heuristics`, `S11.paths`) не приводят к ошибке:
вычисляется `unmapped = set(result.outputs) - set(mapping)` и при непустом множестве пишется
`logger.debug("outputs стадии %s содержат ключи без маппинга в состояние: %s", …)`.
Значения этих ключей остаются только в `StageResult.outputs` (см. примечание 15, §8).

Для ключей из таблицы в `_apply_outputs`: отсутствующий в `outputs` ключ пропускается; значение
`None` пропускается; иначе выполняется `setattr(state, поле, значение)`; исключение при
присваивании перехватывается и логируется на уровне `WARNING`
(`"не удалось записать outputs[%s] стадии %s в поле %s"`). Валидация типа при присваивании не
выполняется (`SessionState.model_config` содержит `validate_assignment=False`), поэтому словарь,
попавший в типизированное поле, сохранится как словарь (см. примечание 14, §8).

**Порядок фиксации в `Session._execute`:**

1. `params_dict = params.model_dump(mode="json")`
2. `input_hash = _expected_input_hash(...)`
3. `params_hash = compute_params_hash(params_dict)`
4. `revision = _next_revision(state)`
5. вызов `spec.fn(state, params)`
6. проверка, что вернулся `StageResult`
7. `stamped = result.model_copy(update={revision, input_hash, params_hash, params, control_point, warnings})`
8. при `status is DONE` — `_apply_outputs(stamped)`
9. `state.set_result(stamped)`
10. `_refresh_current_stage(state)`

Из шага 8 следует, что при `FAILED` присваивания, выполненные стадией напрямую в `state`,
не откатываются (см. примечания 12, 13, §8).

**Возврат `Session.advance()` (T-13).** Если `_next_actionable_stage()` вернул `None`, возвращается результат S11 из `results`; при его отсутствии — синтетический `StageResult(stage_id=S11, status=DONE, revision=state.revision_counter)`. Если `_process_stage(candidate)` вернул `None`, возвращается `state.result(S11)`, а при его отсутствии — `StageResult(stage_id=candidate)` с дефолтным `PENDING`.

### 2.19 `core/pipeline/stages/sN_*.py`

Каждый модуль стадии экспортирует:

```python
class SNParams(BaseModel):
    """Модель пользовательского ввода CP N (валидируется в Session.submit)."""

def run(state: SessionState, params: SNParams) -> StageResult:
    """Чистая функция стадии; возвращает StageResult."""

def describe_control_point(state: SessionState) -> ControlPoint:
    """Декларативное описание CP: поля, дефолты, валидаторы, preview-артефакты."""

def validate(state: SessionState) -> list[StageError]:
    """Проверка предусловий (наличие зависимостей, данных, применимость)."""

SPEC: StageSpec
```

S2, S6, S7, S8 не имеют CP → `describe_control_point` не экспортируется, `requires_control_point=False`.
CP5 общая для S5 и S9: `S59Params` (база) → `S5Params`, `S9Params`.

**Содержимое `validate` по стадиям** (T-06; вызывается только через `registry.as_stage(...).validate(...)`,
в оркестрации — никогда, см. §2.15 и примечание 11, §8):

| Стадия | Проверки и коды `StageError` |
|---|---|
| S0 | нет; возвращает `[]` |
| S1 | `min_sample_size < 2` → `code="invalid_config"`, `field="config.computation.min_sample_size"` |
| S2 | нет `dataset` или пуст → `code="missing_dataset"` |
| S3 | нет `variation` или пуст → `code="missing_variation"` |
| S4 | нет `variation` → `missing_variation`; `dataset.n < min_sample_size` → `sample_too_small` |
| S5 | нет `hypothesis.selected` → `missing_candidates`; нет `dataset` → `missing_dataset` |
| S6 | пусто `estimates` → `missing_estimates`; нет `variation` → `missing_variation` |
| S7 | пусто `estimates` → `missing_estimates`; нет `histogram` → `missing_histogram` |
| S8 | пусто `probs` → `missing_probs`; нет `dataset` → `missing_dataset` |
| S9 | пусто `estimates` → `missing_estimates`; пусто `freqs` → `missing_freqs`; дополнительно пишет `logger.debug` по каждому закону с `len(freqs.observed) < min_bins_for_chi2` |
| S10 | пусто `criteria_results` → `missing_criteria_results` |
| S11 | нет `comparison` → `missing_comparison`; нет `selected` → `no_selected_law` |

`core/pipeline/stages/__init__.py`:

```python
PARAMS_MODELS: dict[StageId, type[BaseModel]]
def collect_specs() -> dict[StageId, StageSpec]: ...
```

**Модели параметров стадий (T-10).** Все 12 моделей — наследники `pydantic.BaseModel` с
`model_config = ConfigDict(extra="forbid")`; `validate_assignment` не включён, `model_validator`
не объявляется ни в одной модели. `validate(state)` параметров не принимает и их не читает.

| Модель | Поля и поведение |
|---|---|
| `S0Params` | `title: str \| None = None` (1…200), `seed: int \| None = None` (0…2**32-1), `yastremsky_theta: float \| None = None` (>0), `strict_input: bool \| None = None`, `automation: AutomationConfig \| None = None`, `visualization: VisualizationConfig \| None = None`, `control_points: ControlPointConfig \| None = None`, `computation: ComputationConfig \| None = None`; `run` читает все через `model_dump(mode="json", exclude_none=True)`. |
| `S1Params` | `data: list[float] \| str \| None = None`, `context: DataContext \| None = None`, `context_confirmed: bool = False`; `run` читает только `data` и `context`. |
| `S2Params` | Пустая модель. |
| `S3Params` | `binning_rule`, `manual_bin_edges`, `max_bins` (2…200), `scale: str \| None = None`; `_edges` читает первые три, `scale` не используется. |
| `S4Params` | `families: list[DistributionId] \| None = None` с `_check_unique` (`ValueError("families содержит дубликаты")`), `mode: Literal["auto", "manual", "hybrid"] \| None = None`; пустое/`None` `families` не переопределяет выбор. |
| `S59Params` | `criteria`, `alpha` (0…1, строго), `min_expected` (>=1), `yastremsky_theta` (>0), `max_bins` (2…200), `merge_rule`; `S5Params` и `S9Params` ничего не добавляют. Все поля читаются через `build_settings`; `max_bins` переносится в `CriteriaSettings`, но в расчётах S5/S9 не используется. |
| `S6Params`, `S7Params`, `S8Params` | Пустые модели. |
| `S10Params` | `best: DistributionId \| None = None`, `rule: SelectionRule \| None = None`, `rationale: str \| None = None`; `run` читает все три, подставляя `table.rule`/`_auto_rationale` при `None`. |
| `S11Params` | `formats: list[ReportFormat] \| None = None`, `output_path: str \| None = None`, `include_artifacts: bool = True`; `run` читает `include_artifacts` и `output_path`, `formats` не используется. |

#### Подробные модели параметров (T-10)

Все 12 моделей — наследники `pydantic.BaseModel` с `model_config = ConfigDict(extra="forbid")`; у всех отсутствует `validate_assignment`, ни одна не объявляет `model_validator`.

### `S0Params`

Поля:

- `title: str | None = None` (`min_length=1`, `max_length=200`)
- `seed: int | None = None` (`ge=0`, `le=2**32-1`)
- `yastremsky_theta: float | None = None` (`gt=0`)
- `strict_input: bool | None = None`
- `automation: AutomationConfig | None = None`
- `visualization: VisualizationConfig | None = None`
- `control_points: ControlPointConfig | None = None`
- `computation: ComputationConfig | None = None`

В `run` читаются все поля через `params.model_dump(mode="json", exclude_none=True)`; `validate` параметров не читает.

### `S1Params`

Поля:

- `data: list[float] | str | None = None` (список чисел, путь к CSV/JSON или JSON-массив)
- `context: DataContext | None = None`
- `context_confirmed: bool = False`

В `run` читаются `data` и `context`; `context_confirmed` объявлено и не используется ни в `run`, ни в `validate`.

### `S2Params`

Пустая модель, только `extra="forbid"`.

### `S3Params`

Поля:

- `binning_rule: BinningRule | None = None`
- `manual_bin_edges: list[float] | None = None`
- `max_bins: int | None = None` (`ge=2`, `le=200`)
- `scale: str | None = None`

В `run` через `_edges` читаются `binning_rule`, `manual_bin_edges`, `max_bins`; `scale` объявлено и не используется (в CP3 попадает как поле с `choices=["linear","log"]`, `default="linear"`).

### `S4Params`

Поля:

- `families: list[DistributionId] | None = None` с `@field_validator("families")` `_check_unique` (при дубликатах `ValueError("families содержит дубликаты")`)
- `mode: Literal["auto","manual","hybrid"] | None = None`

В `run` читаются оба; пустой/`None` `families` трактуется как «не переопределяем» (проверка истинности, не `is not None`).

### `S59Params` (общая база CP5)

Поля:

- `criteria: list[CriterionId] | None = None`
- `alpha: float | None = None` (`gt=0`, `lt=1`)
- `min_expected: int | None = None` (`ge=1`)
- `yastremsky_theta: float | None = None` (`gt=0`)
- `max_bins: int | None = None` (`ge=2`, `le=200`)
- `merge_rule: TailMerging | None = None`

`S5Params(S59Params)` — ничего не добавляет и не переопределяет.
`S9Params(S59Params)` — ничего не добавляет.

Все шесть полей читаются обеими стадиями через общий `build_settings(state, params)`; `max_bins` уходит в `CriteriaSettings`, но в расчётах S5/S9 не используется.

### `S6Params`, `S7Params`, `S8Params`

Пустые модели, только `extra="forbid"`.

### `S10Params`

Поля:

- `best: DistributionId | None = None`
- `rule: SelectionRule | None = None`
- `rationale: str | None = None`

В `run` читаются все три: `best` как ручной override, `rule` подставляется при `None` из `table.rule`, `rationale` подставляется при `None` из `_auto_rationale(...)`.

### `S11Params`

Поля:

- `formats: list[ReportFormat] | None = None`
- `output_path: str | None = None`
- `include_artifacts: bool = True`

В `run` читаются `include_artifacts` (фильтрация секций) и `output_path` (только для формирования предупреждения); `formats` объявлено и не используется.

`validate(state)` ни в одной из 12 стадий не принимает параметров и не читает их; единственный вход — `SessionState`.

### 2.20 `core/distributions/families.py`

```python
FAMILIES: dict[DistributionId, DistributionFamily]

def get_family(dist_id: DistributionId) -> DistributionFamily: ...
def scipy_dist(dist_id: DistributionId) -> rv_continuous | rv_discrete: ...
def families_of(kind: DistributionKind) -> list[DistributionFamily]: ...
def family_warnings(dist_id: DistributionId) -> list[str]:
    """Статические предупреждения (Fisher — про дисперсии, χ²(k) — про малые выборки)."""
```

Таблица `fit` (обязательная реализация):

| id | scipy | тип | вызов |
|---|---|---|---|
| `poisson` | `stats.poisson` | дискретный | `fit(poisson, data)` |
| `binomial` | `stats.binom` | дискретный | `fit(binom, data, bounds={'n': (n, n)})`; `n` из конфига, иначе `int(max(values))` + warning |
| `normal` | `stats.norm` | непрерывный | `fit(norm, data)` |
| `exponential` | `stats.expon` | непрерывный | `fit(expon, data, floc=0)` |
| `maxwell` | `stats.maxwell` | непрерывный | `fit(maxwell, data, floc=0)` |
| `fisher` | `stats.f` | непрерывный | `fit(f, data, floc=0)` + warning |
| `chi2` | `stats.chi2` | непрерывный | `fit(chi2, data, floc=0)` |
| `gamma` | `stats.gamma` | непрерывный | `fit(gamma, data, floc=0)` |

#### Реестр семейств и привязка к SciPy (T-14)

`DistributionFamily.scipy_obj` возвращает `None` всегда: в доменном слое `scipy` не импортируется, привязка выполняется функцией `scipy_dist`. Поле `DistributionFamily.scipy_name: str` (`min_length=1`) хранит имя атрибута `scipy.stats`.

`FAMILIES: dict[DistributionId, DistributionFamily]` — модульный реестр ровно из 8 записей, ключ совпадает с `family.id`; на импорте вызывается `_validate_registry`, проверяющая полноту (`len(FAMILIES) == len(DistributionId)`), совпадение ключа и `family.id`, наличие `scipy_name` в `scipy.stats`; нарушения → `ValueError`.

| `DistributionId` | `scipy_name` | `kind` | `param_names` | `fit_kwargs` | `warnings` |
| --- | --- | --- | --- | --- | --- |
| `poisson` | `poisson` | `discrete` | `("mu","loc")` | `{}` | — |
| `binomial` | `binom` | `discrete` | `("n","p","loc")` | `{}` | `binom_n_required` |
| `normal` | `norm` | `continuous` | `("loc","scale")` | `{}` | — |
| `exponential` | `expon` | `continuous` | `("loc","scale")` | `{"floc": 0.0}` | — |
| `maxwell` | `maxwell` | `continuous` | `("loc","scale")` | `{"floc": 0.0}` | — |
| `fisher` | `f` | `continuous` | `("dfn","dfd","loc","scale")` | `{"floc": 0.0}` | `fisher_not_typical_model` |
| `chi2` | `chi2` | `continuous` | `("df","loc","scale")` | `{"floc": 0.0}` | `chi2_instability_small_sample` |
| `gamma` | `gamma` | `continuous` | `("a","loc","scale")` | `{"floc": 0.0}` | — |

### Функции

- `get_family(dist_id) -> DistributionFamily` — доступ по ключу, при отсутствии `KeyError("семейство {id!r} отсутствует в FAMILIES")`;
- `scipy_dist(dist_id) -> rv_continuous | rv_discrete` — `getattr(stats, family.scipy_name)`, при отсутствии атрибута `AttributeError`;
- `families_of(kind: DistributionKind) -> list[DistributionFamily]` — фильтр по `kind` в порядке объявления;
- `family_warnings(dist_id) -> list[str]` — `list(get_family(dist_id).warnings)`.

### Фактически используемые поля `DistributionFamily`

- `id` (ключ и штампы);
- `scipy_name` (в `scipy_dist`);
- `kind` (ветвление `discrete`/`continuous`, `families_of`);
- `param_names` (в `_param_names` при согласовании числа оценок);
- `fit_kwargs` (в `_resolve_bounds` для заполнения `fixed` и в `_fit_continuous_native` как `floc`/`fscale` для `dist.fit`);
- `warnings` (в `family_warnings` → `ParameterEstimates.warnings`).

Поле `support` объявлено (`tuple[float | None, float | None]`, default `(None, None)`) и не читается ни в одном модуле `core/`; `name` используется только в `HypothesisCandidate.name` при построении кандидатов.

### 2.21 `core/distributions/fitting.py`

```python
def fit_family(family: DistributionFamily, values: Sequence[float], *,
               config: Config, n_hint: int | None = None) -> ParameterEstimates:
    """scipy.stats.fit с fit_kwargs семейства; для binomial — bounds={'n': (n, n)}."""

def fit_all(families: Sequence[DistributionFamily], values: Sequence[float], *,
            config: Config, n_hint: int | None = None) -> dict[DistributionId, ParameterEstimates]: ...

def fit_warnings(est: ParameterEstimates) -> list[str]:
    """Предупреждения по итогам подгонки (фиксированный loc, мало данных, граница параметра)."""
```

### 2.22 `core/distributions/cdf.py`

```python
def theoretical_cdf(family: DistributionFamily, params: ParameterEstimates,
                    grid: Sequence[float]) -> TheoreticalCDF: ...

def step_cdf(family: DistributionFamily, params: ParameterEstimates,
             values: Sequence[float]) -> TheoreticalCDF:
    """Ступенчатая CDF для дискретных законов."""
```

### 2.23 `core/distributions/probs.py`

```python
def interval_probs(family: DistributionFamily, params: ParameterEstimates,
                   bin_edges: Sequence[float]) -> TheoreticalProbs: ...

def discrete_probs(family: DistributionFamily, params: ParameterEstimates,
                   values: Sequence[float]) -> TheoreticalProbs: ...
```

### 2.24 `core/distributions/freqs.py`

```python
def expected_freqs(probs: TheoreticalProbs, observed: Sequence[int], n: int, *,
                   min_expected: float, rule: TailMerging) -> TheoreticalFreqs: ...

def merge_rare_intervals(observed: Sequence[int], expected: Sequence[float], *,
                         min_expected: float = 5.0,
                         rule: TailMerging = TailMerging.TO_NEIGHBOUR) -> MergedBins:
    """Объединение интервалов с n·p < min_expected (единственная ручная группировка)."""
```

### 2.25 `core/distributions/heuristics.py`

```python
def suggest_candidates(state: SessionState) -> list[HypothesisCandidate]:
    """Автоотбор: носитель, дискретность, асимметрия/эксцесс, mean ≈ var для Пуассона."""

def score_candidate(dist_id: DistributionId, state: SessionState) -> float: ...
```

### 2.26 `core/criteria/*.py`

```python
# pearson.py
def run_pearson(freqs: TheoreticalFreqs, settings: CriteriaSettings) -> CriteriaResult:
    """scipy.stats.chisquare(f_obs, f_exp, ddof=m); m = число оценённых параметров."""

# kolmogorov.py
def run_kolmogorov(dataset: Dataset, family: DistributionFamily,
                   params: ParameterEstimates, settings: CriteriaSettings) -> CriteriaResult:
    """scipy.stats.kstest(data, dist.cdf, args=params); для дискретных applicable=False."""

# romanovsky.py
def run_romanovsky(chi2: float, dof: int, settings: CriteriaSettings) -> CriteriaResult:
    """R = (χ² − k) / sqrt(2k); |R| < 3 — гипотеза не отвергается."""

# yastremsky.py
def run_yastremsky(chi2: float, dof: int, theta: float,
                   settings: CriteriaSettings) -> CriteriaResult:
    """I = (χ² − k) / sqrt(2k + 4θ); I < 3 — гипотеза не отвергается."""

# engine.py
def evaluate_family(state: SessionState, dist_id: DistributionId,
                    settings: CriteriaSettings) -> list[CriteriaResult]:
    """Все запрошенные критерии для одного закона; χ² считается один раз и переиспользуется."""

def applicability(state: SessionState, dist_id: DistributionId,
                  criterion: CriterionId) -> tuple[bool, str | None]:
    """Причина неприменимости (KS для дискретного, χ² при <2 интервалах и т.п.)."""

# comparison.py
# SelectionRule физически определён в core/enums.py (§3) и реэкспортируется отсюда
# (`from core.enums import Decision, DistributionId, SelectionRule`; включён в __all__),
# а также из core/criteria/__init__.py (`__all__`). В core/domain/criteria.py он
# импортируется напрямую из core.enums.

_DEFAULT_ALPHA = 0.05

def build_table(results: dict[DistributionId, list[CriteriaResult]]) -> ComparisonTable:
    """Таблица сравнения; alpha — от первого CriteriaResult с непустым alpha, иначе _DEFAULT_ALPHA."""

def select_best(table: ComparisonTable,
                rule: SelectionRule = SelectionRule.MAX_PVALUE) -> DistributionId | None:
    """MANUAL → table.best; иначе max p-value / min статистика среди применимых; None, если выбирать не из чего."""
```

`SelectionRule` (T-03) — `class SelectionRule(StrEnum)` в `core/enums.py`; члены и значения:
`MAX_PVALUE = "max_pvalue"`, `MIN_STATISTIC = "min_statistic"`, `MANUAL = "manual"`. Единственный
член-свойство — `@property title -> str`: `"максимум p-value"`, `"минимум статистики"`,
`"ручной выбор"` соответственно. Способ выбора фиксируется в `ComparisonTable.rule` (default
`SelectionRule.MAX_PVALUE`), `build_table` возвращает `ComparisonTable(..., rule=SelectionRule.MAX_PVALUE)`.

Использование: `select_best(table, rule: SelectionRule = SelectionRule.MAX_PVALUE)`;
`S10Params.rule: SelectionRule | None = None`, `describe_control_point` —
`choices=[rule.value for rule in SelectionRule]`, default `SelectionRule.MAX_PVALUE`, если
`state.comparison` ещё `None`. Константа `_DEFAULT_ALPHA = 0.05` объявлена в
`core/criteria/comparison.py` и используется как fallback, когда ни один `CriteriaResult.alpha`
не задан (см. примечание 5, §8).

Поведение `select_best`: при `SelectionRule.MANUAL` возвращает `table.best`; иначе берёт
`table.applicable_rows` — для `MAX_PVALUE` `max(..., key=(best_p_value, -min_statistic))` среди
строк с непустым `best_p_value`, fallback на `min` по `min_statistic`; для `MIN_STATISTIC` —
`min(..., key=(min_statistic, -best_p_value))`; при отсутствии применимых строк — `None`.
`select_best` сам таблицу не мутирует и `rationale` не формирует: текст обоснования собирает
`s10_comparison._auto_rationale(state, best, rule)` (правило, max p-value, min статистика, число
применимых критериев) либо берётся `params.rationale`. Ограничения `MANUAL` — примечание 8 (§8).

### 2.27 `core/io/*.py`

```python
# loaders.py
def load_csv(path: str | Path, *, column: str | int | None = None,
             config: Config | None = None) -> Dataset: ...
def load_json(path: str | Path, *, key: str | None = None) -> Dataset: ...
def load_list(values: Sequence[float], *, name: str = "data") -> Dataset: ...
def load_ndarray(arr: np.ndarray) -> Dataset: ...
def load_any(source: Any, *, config: Config | None = None) -> Dataset:
    """Диспетчер: путь → CSV/JSON по расширению, list/ndarray → напрямую."""
def parse_values(raw: Sequence[Any]) -> list[float]:
    """Строки/смешанные значения → float; пропуски отбрасываются, их число возвращается в Dataset."""

# validators.py
def validate_dataset(dataset: Dataset, context: DataContext | None,
                     config: Config) -> list[StageError]:
    """Размер, пропуски, выбросы, целочисленность/неотрицательность для дискретных."""
def validate_context(context: DataContext) -> list[StageError]: ...

# serialization.py
def to_jsonable(obj: Any) -> Any:
    """numpy/pydantic/enum/datetime → JSON-нативные типы."""
def dump_session(state: SessionState) -> str: ...
def load_session(raw: str) -> SessionState: ...
def save_session(state: SessionState, path: str | Path) -> Path: ...
def read_session(path: str | Path) -> SessionState: ...
```

### 2.28 `core/report/*.py`

```python
# builder.py
def build_report(state: SessionState) -> Report: ...

# json_report.py
def render_json(report: Report, *, indent: int = 2) -> str: ...

# markdown_report.py
def render_markdown(report: Report) -> str:
    """Контекст, гистограмма/ЭФР, кандидаты, параметры, критерии, выбранный закон, обоснование."""
def table_md(rows: Sequence[Sequence[Any]], header: Sequence[str]) -> str: ...
def render_criteria_table(table: ComparisonTable) -> str: ...

# __init__.py
def export(state: SessionState, path: str | Path, fmt: ReportFormat | str = "json") -> Path: ...
```

### 2.29 `core/cli.py`

```python
def build_parser() -> argparse.ArgumentParser: ...
def cmd_run(args: argparse.Namespace) -> int
def cmd_rerun(args: argparse.Namespace) -> int
def cmd_report(args: argparse.Namespace) -> int
def cmd_state(args: argparse.Namespace) -> int
def main(argv: Sequence[str] | None = None) -> int:
    """Точка входа; коды возврата вместо sys.exit в ядре, sys.exit только в __main__."""
```

Команды:

```
python -m core.cli run    --config config.example.json --data data.example.csv --until S4 [--auto] [--session s.json]
python -m core.cli rerun  --session s.json --stage S9 --params '{"alpha": 0.01}' [--keep-downstream]
python -m core.cli report --session s.json --out report.md [--fmt md]
python -m core.cli state  --session s.json
```

---

## 3. Enum'ы (`core/enums.py`)

```python
from __future__ import annotations
from enum import StrEnum

_STAGE_SLUGS: dict[str, str] = {
    "S0": "config", "S1": "data_input", "S2": "variation_series",
    "S3": "edf_histogram", "S4": "hypothesis", "S5": "parameter_estimation",
    "S6": "theoretical_cdf", "S7": "theoretical_probs", "S8": "theoretical_freqs",
    "S9": "goodness_of_fit", "S10": "comparison", "S11": "report",
}
_STAGE_TITLES: dict[str, str] = {
    "S0": "Конфигурация", "S1": "Ввод данных и контекст", "S2": "Вариационный ряд",
    "S3": "ЭФР и гистограмма", "S4": "Гипотеза о законе",
    "S5": "Оценка параметров", "S6": "Теоретическая CDF",
    "S7": "Теоретические вероятности", "S8": "Теоретические частоты",
    "S9": "Критерии согласия", "S10": "Сравнение законов", "S11": "Отчёт",
}
_STAGE_CP: dict[str, str | None] = {
    "S0": "CP1", "S1": "CP2", "S2": None, "S3": "CP3", "S4": "CP4",
    "S5": "CP5", "S6": None, "S7": None, "S8": None, "S9": "CP5",
    "S10": "CP6", "S11": "CP6",
}


class StageId(StrEnum):
    """Идентификаторы стадий конвейера (значения "S0"…"S11")."""
    S0 = "S0"
    S1 = "S1"
    S2 = "S2"
    S3 = "S3"
    S4 = "S4"
    S5 = "S5"
    S6 = "S6"
    S7 = "S7"
    S8 = "S8"
    S9 = "S9"
    S10 = "S10"
    S11 = "S11"

    @property
    def order(self) -> int:
        """Порядковый номер стадии (0…11)."""
        return int(self.value[1:])

    @property
    def slug(self) -> str:
        """Машиночитаемое имя: "config", "data_input", …"""
        return _STAGE_SLUGS[self.value]

    @property
    def title(self) -> str:
        """Человекочитаемое название стадии."""
        return _STAGE_TITLES[self.value]

    @property
    def control_point(self) -> str | None:
        """Идентификатор CP ("CP1"…"CP6") или None."""
        return _STAGE_CP[self.value]


class CriterionId(StrEnum):
    """Критерии согласия."""
    PEARSON = "pearson"
    KOLMOGOROV = "kolmogorov"
    ROMANOVSKY = "romanovsky"
    YASTREMSKY = "yastremsky"

    @property
    def title(self) -> str:
        """Название критерия для отчёта."""
        return {"pearson": "Пирсона", "kolmogorov": "Колмогорова",
                "romanovsky": "Романовского", "yastremsky": "Ястремского"}[self.value]

    @property
    def uses_chi2(self) -> bool:
        """True для критериев, построенных на χ² (pearson, romanovsky, yastremsky)."""
        return self is not CriterionId.KOLMOGOROV


class DistributionId(StrEnum):
    """Фиксированный перечень 8 законов."""
    POISSON = "poisson"
    BINOMIAL = "binomial"
    NORMAL = "normal"
    EXPONENTIAL = "exponential"
    MAXWELL = "maxwell"
    FISHER = "fisher"
    CHI2 = "chi2"
    GAMMA = "gamma"


class DistributionKind(StrEnum):
    """Тип закона: непрерывный / дискретный."""
    CONTINUOUS = "continuous"
    DISCRETE = "discrete"


class StageStatus(StrEnum):
    """Статус стадии в сессии."""
    PENDING = "pending"
    READY = "ready"
    AWAITING_INPUT = "awaiting_input"
    DONE = "done"
    FAILED = "failed"
    STALE = "stale"


class Decision(StrEnum):
    """Решение по критерию."""
    ACCEPT = "accept"
    REJECT = "reject"
    NOT_APPLICABLE = "not_applicable"


class BinningRule(StrEnum):
    """Правило разбиения на интервалы."""
    STURGES = "sturges"
    SCOTT = "scott"
    FD = "fd"
    MANUAL = "manual"
    UNIQUE = "unique"          # дискретные: по уникальным значениям


class TailMerging(StrEnum):
    """Правило объединения редких интервалов."""
    TO_NEIGHBOUR = "to_neighbour"
    BOTH_TAILS = "both_tails"
    NONE = "none"


class SelectionRule(StrEnum):
    """Правило выбора лучшего закона в таблице сравнения (S10, CP6)."""
    MAX_PVALUE = "max_pvalue"
    MIN_STATISTIC = "min_statistic"
    MANUAL = "manual"

    @property
    def title(self) -> str:
        """Название правила для обоснования выбора."""
        return {"max_pvalue": "максимум p-value", "min_statistic": "минимум статистики",
                "manual": "ручной выбор"}[self.value]


class VariableType(StrEnum):
    """Тип величины в DataContext."""
    CONTINUOUS = "continuous"
    DISCRETE = "discrete"


class DatasetSource(StrEnum):
    """Источник данных."""
    CSV = "csv"
    JSON = "json"
    LIST = "list"
    NDARRAY = "ndarray"
    MANUAL = "manual"


class FieldType(StrEnum):
    """Тип поля CP для генерации формы/JSON Schema."""
    STRING = "string"
    INTEGER = "integer"
    FLOAT = "float"
    BOOLEAN = "boolean"
    ENUM = "enum"
    MULTI_ENUM = "multi_enum"
    ARRAY = "array"
    OBJECT = "object"
    JSON = "json"


class ArtifactKind(StrEnum):
    """Вид артефакта для UI."""
    TABLE = "table"
    PLOT = "plot"
    JSON = "json"
    TEXT = "text"
    FILE = "file"


class ReportFormat(StrEnum):
    """Формат экспорта отчёта."""
    JSON = "json"
    MD = "md"
```

---

## 4. Pydantic-модели (полностью)

### 4.1 `core/domain/config.py`

```python
from __future__ import annotations

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from core.enums import BinningRule, StageId, TailMerging


class AutomationConfig(BaseModel):
    """Флаги автоматизации: глобальный режим + переопределения по стадиям."""

    model_config = ConfigDict(extra="forbid")

    enabled: bool = Field(
        default=False,
        description="Если True — стадии идут без остановки на CP; CP доступна для просмотра.",
    )
    per_stage: dict[StageId, bool] = Field(
        default_factory=dict,
        description="Индивидуальные переопределения: {StageId: True/False}.",
    )
    stop_on_error: bool = Field(
        default=True,
        description="Останавливать прогон при FAILED стадии.",
    )
    max_stage_retries: int = Field(
        default=0, ge=0, le=5,
        description="Сколько раз автоматически повторять упавшую стадию.",
    )

    def is_auto(self, stage_id: StageId) -> bool:
        """True, если стадия должна выполняться без остановки на CP."""
        return self.per_stage.get(stage_id, self.enabled)


class VisualizationConfig(BaseModel):
    """Флаги визуализации для UI-слоя (ядро их не исполняет, только хранит)."""

    model_config = ConfigDict(extra="forbid")

    enabled: bool = True
    show_edf: bool = True
    show_histogram: bool = True
    show_theoretical_pdf: bool = True
    show_theoretical_cdf: bool = True
    show_comparison_chart: bool = True
    show_residuals: bool = False
    figure_dpi: int = Field(default=120, ge=50, le=600)
    max_plot_points: int = Field(default=2000, ge=50, le=100_000)


class ControlPointConfig(BaseModel):
    """Политика обязательности контрольных точек."""

    model_config = ConfigDict(extra="forbid")

    required: bool = Field(
        default=True,
        description="Обязательны ли CP по умолчанию.",
    )
    required_stages: list[StageId] = Field(
        default_factory=list,
        description="Стадии, для которых CP обязательна независимо от флага required.",
    )
    allow_skip: bool = Field(
        default=True,
        description="Разрешено ли пропускать CP (submit с пустым вводом = принять defaults).",
    )
    preview_artifacts: bool = Field(
        default=True,
        description="Показывать ли preview_artifacts в ControlPoint для UI.",
    )

    def is_required(self, stage_id: StageId) -> bool:
        """True, если для стадии требуется остановка на CP."""
        if stage_id.control_point is None:
            return False
        return self.required or stage_id in self.required_stages


class ComputationConfig(BaseModel):
    """Настройки расчётов, используемые стадиями по умолчанию."""

    model_config = ConfigDict(extra="forbid")

    binning_rule: BinningRule = Field(
        default=BinningRule.STURGES,
        description="Правило разбиения на интервалы (Sturges/Scott/FD/manual/unique).",
    )
    manual_bin_edges: list[float] | None = Field(
        default=None,
        description="Явные границы интервалов; обязательны при binning_rule=manual.",
    )
    max_bins: int = Field(default=30, ge=2, le=200)
    min_expected: float = Field(
        default=5.0, gt=0,
        description="Порог объединения редких интервалов (n·p >= min_expected).",
    )
    alpha: float = Field(
        default=0.05, gt=0, lt=1,
        description="Уровень значимости по умолчанию для критериев согласия.",
    )
    yastremsky_theta: float | None = Field(
        default=None, gt=0,
        description="θ для критерия Ястремского; None → берётся Config.yastremsky_theta.",
    )
    binomial_n: int | None = Field(
        default=None, ge=1,
        description="Фиксированное n биномиального закона; None → int(max(values)) + warning.",
    )
    ks_lilliefors: bool = Field(
        default=False,
        description="Применять поправку Лиллиефорса для normal/exponential (требует statsmodels).",
    )
    ks_min_n: int = Field(default=20, ge=5, description="Минимальный объём выборки для KS.")
    min_bins_for_chi2: int = Field(default=3, ge=2, description="Минимум интервалов для χ².")
    min_sample_size: int = Field(default=8, ge=2, description="Минимум наблюдений для анализа.")
    outlier_z: float | None = Field(
        default=None, gt=0,
        description="Порог |z| для пометки выбросов; None — не помечать.",
    )

    @model_validator(mode="after")
    def _check_binning(self) -> "ComputationConfig":
        if self.binning_rule is BinningRule.MANUAL:
            if not self.manual_bin_edges or len(self.manual_bin_edges) < 2:
                raise ValueError("binning_rule=manual требует manual_bin_edges (>= 2 значений)")
            if any(b <= a for a, b in zip(self.manual_bin_edges, self.manual_bin_edges[1:])):
                raise ValueError("manual_bin_edges должны быть строго возрастающими")
        if self.max_bins < self.min_bins_for_chi2:
            raise ValueError("max_bins должен быть >= min_bins_for_chi2")
        return self


class LoggingConfig(BaseModel):
    """Настройки логирования: ядро пишет только через logging, без print."""

    model_config = ConfigDict(extra="forbid")

    level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    logger_name: str = Field(default="core", min_length=1)
    propagate: bool = False


class Config(BaseModel):
    """Конфигурация сессии (S0, CP1). Сериализуется в JSON без потерь."""

    model_config = ConfigDict(extra="forbid", validate_assignment=True)

    title: str = Field(default="Статистический анализ", min_length=1, max_length=200)
    seed: int = Field(
        default=42, ge=0, le=2**32 - 1,
        description="Seed для всех случайных операций (воспроизводимость).",
    )
    yastremsky_theta: float = Field(
        default=0.5, gt=0,
        description="θ критерия Ястремского по умолчанию.",
    )
    strict_input: bool = Field(
        default=True,
        description="Запрещать неизвестные поля в пользовательском вводе CP (extra=forbid).",
    )
    automation: AutomationConfig = Field(default_factory=AutomationConfig)
    visualization: VisualizationConfig = Field(default_factory=VisualizationConfig)
    control_points: ControlPointConfig = Field(default_factory=ControlPointConfig)
    computation: ComputationConfig = Field(default_factory=ComputationConfig)
    logging: LoggingConfig = Field(default_factory=LoggingConfig)

    @field_validator("title")
    @classmethod
    def _strip_title(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("title не может быть пустым")
        return cleaned

    @model_validator(mode="after")
    def _check_consistency(self) -> "Config":
        if self.computation.yastremsky_theta is None:
            object.__setattr__(self.computation, "yastremsky_theta", self.yastremsky_theta)
        return self

    def to_json(self) -> str:
        """Сериализация конфигурации в JSON (model_dump_json)."""
        return self.model_dump_json(indent=2)

    @classmethod
    def from_json(cls, raw: str) -> "Config":
        """Десериализация из JSON (model_validate_json)."""
        return cls.model_validate_json(raw)
```

### 4.2 `core/domain/results.py`

```python
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any

from pydantic import BaseModel, ConfigDict, Field

from core.domain.control import ControlPoint
from core.enums import ArtifactKind, StageId, StageStatus


class StageError(BaseModel):
    """Структурированная ошибка стадии: код, сообщение, поле ввода, детали."""

    model_config = ConfigDict(extra="forbid", frozen=True)

    code: str = Field(min_length=1, description="Машиночитаемый код: 'data_validation', ...")
    message: str = Field(min_length=1, description="Человекочитаемое сообщение.")
    field: str | None = Field(
        default=None,
        description="Имя поля ввода/состояния, к которому относится ошибка.",
    )
    stage_id: StageId | None = Field(default=None, description="Стадия-источник ошибки.")
    details: dict[str, Any] = Field(
        default_factory=dict,
        description="Дополнительные данные (ограничение, фактическое значение, loc).",
    )


class Artifact(BaseModel):
    """Артефакт для UI: таблица/график/JSON — inline payload или ссылка на файл."""

    model_config = ConfigDict(extra="forbid")

    key: str = Field(min_length=1, description="Уникальный ключ артефакта внутри стадии.")
    kind: ArtifactKind = Field(default=ArtifactKind.JSON, description="Вид артефакта.")
    media_type: str = Field(default="application/json", description="MIME-тип.")
    description: str = Field(default="", description="Подпись для UI.")
    path: str | None = Field(default=None, description="Путь к файлу, если артефакт выгружен.")
    payload: Any = Field(
        default=None,
        description="JSON-нативные данные артефакта (таблица, ряд, точки).",
    )


class StageResult(BaseModel):
    """Результат выполнения стадии: статус, выходы, CP, ошибки, артефакты, ревизия."""

    model_config = ConfigDict(extra="forbid", validate_assignment=False)

    stage_id: StageId = Field(description="Стадия, к которой относится результат.")
    status: StageStatus = Field(
        default=StageStatus.PENDING,
        description="Текущий статус стадии.",
    )
    outputs: dict[str, Any] = Field(
        default_factory=dict,
        description="Выходные данные стадии (только JSON-нативные значения).",
    )
    control_point: ControlPoint | None = Field(
        default=None,
        description="CP, ожидающая ввода (для AWAITING_INPUT) или просмотренная (для DONE).",
    )
    errors: list[StageError] = Field(
        default_factory=list,
        description="Структурированные ошибки; непустой список при FAILED.",
    )
    warnings: list[str] = Field(
        default_factory=list,
        description="Предупреждения (KS при оценённых параметрах, Fisher и т.п.).",
    )
    artifacts: dict[str, Artifact] = Field(
        default_factory=dict,
        description="Артефакты стадии по ключам (совпадают с ControlPoint.preview_artifacts).",
    )
    revision: int = Field(
        default=0, ge=0,
        description="Номер ревизии стадии в истории сессии.",
    )
    input_hash: str = Field(
        default="",
        description="sha256 входов стадии + параметров; критерий переиспользования downstream.",
    )
    params_hash: str = Field(
        default="",
        description="sha256 только пользовательских параметров стадии.",
    )
    params: dict[str, Any] = Field(
        default_factory=dict,
        description="Принятые (валидированные) параметры стадии.",
    )
    timestamp: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Момент создания результата (UTC).",
    )
    duration_ms: float | None = Field(
        default=None, ge=0,
        description="Длительность выполнения стадии, мс.",
    )

    @property
    def is_terminal(self) -> bool:
        """True для DONE / FAILED / STALE."""
        return self.status in (StageStatus.DONE, StageStatus.FAILED, StageStatus.STALE)

    @classmethod
    def success(
        cls,
        stage_id: StageId,
        *,
        outputs: dict[str, Any],
        revision: int,
        input_hash: str,
        params_hash: str,
        warnings: list[str] | None = None,
        artifacts: dict[str, Artifact] | None = None,
        control_point: ControlPoint | None = None,
        params: dict[str, Any] | None = None,
    ) -> "StageResult":
        """Успешный результат стадии (status=DONE)."""
        return cls(
            stage_id=stage_id,
            status=StageStatus.DONE,
            outputs=outputs,
            warnings=warnings or [],
            artifacts=artifacts or {},
            control_point=control_point,
            revision=revision,
            input_hash=input_hash,
            params_hash=params_hash,
            params=params or {},
        )

    @classmethod
    def failure(
        cls,
        stage_id: StageId,
        errors: list[StageError],
        *,
        revision: int,
        control_point: ControlPoint | None = None,
        warnings: list[str] | None = None,
        params: dict[str, Any] | None = None,
    ) -> "StageResult":
        """Результат с ошибками (status=FAILED); outputs пусты."""
        return cls(
            stage_id=stage_id,
            status=StageStatus.FAILED,
            outputs={},
            errors=list(errors),
            warnings=warnings or [],
            control_point=control_point,
            revision=revision,
            params=params or {},
        )

    @classmethod
    def awaiting(
        cls,
        stage_id: StageId,
        control_point: ControlPoint,
        *,
        revision: int,
        warnings: list[str] | None = None,
    ) -> "StageResult":
        """Результат «ожидается ввод на CP» (status=AWAITING_INPUT)."""
        return cls(
            stage_id=stage_id,
            status=StageStatus.AWAITING_INPUT,
            outputs={},
            control_point=control_point,
            warnings=warnings or [],
            revision=revision,
        )
```

### 4.3 `core/domain/control.py`

```python
from __future__ import annotations

from typing import Any, Mapping

from pydantic import BaseModel, ConfigDict, Field, model_validator

from core.enums import FieldType, StageId


class FieldSpec(BaseModel):
    """Описание одного поля CP; сериализуется в JSON Schema для генерации формы в UI."""

    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=64, description="Имя поля (ключ в user_input).")
    type: FieldType = Field(description="Тип поля.")
    required: bool = Field(default=True, description="Обязательно ли поле.")
    default: Any = Field(default=None, description="Значение по умолчанию.")
    choices: list[Any] | None = Field(
        default=None,
        description="Допустимые значения (обязательно для enum / multi_enum).",
    )
    range: tuple[float, float] | None = Field(
        default=None,
        description="Допустимый диапазон [min, max] для integer/float.",
    )
    description: str = Field(default="", description="Подсказка для UI.")
    title: str | None = Field(default=None, description="Заголовок поля для UI.")
    multiple: bool = Field(default=False, description="Множественный выбор (multi_enum).")
    items: "FieldSpec | None" = Field(default=None, description="Схема элемента для array.")
    example: Any = Field(default=None, description="Пример значения для UI.")

    @model_validator(mode="after")
    def _check_spec(self) -> "FieldSpec":
        if self.type in (FieldType.ENUM, FieldType.MULTI_ENUM) and not self.choices:
            raise ValueError(f"поле {self.name!r}: choices обязательны для типа {self.type.value}")
        if self.range is not None:
            if self.type not in (FieldType.INTEGER, FieldType.FLOAT):
                raise ValueError(f"поле {self.name!r}: range допустим только для числовых типов")
            low, high = self.range
            if low >= high:
                raise ValueError(f"поле {self.name!r}: range должен быть [min, max] с min < max")
        if self.type is FieldType.ARRAY and self.items is None:
            raise ValueError(f"поле {self.name!r}: для array требуется items")
        if self.default is not None and self.choices is not None:
            if self.multiple:
                if not isinstance(self.default, list) or any(d not in self.choices for d in self.default):
                    raise ValueError(f"поле {self.name!r}: default должен быть подмножеством choices")
            elif self.default not in self.choices:
                raise ValueError(f"поле {self.name!r}: default должен входить в choices")
        return self

    def to_json_schema(self) -> dict[str, Any]:
        """JSON Schema одного поля для UI-формы."""
        schema: dict[str, Any] = {
            "title": self.title or self.name,
            "description": self.description,
        }
        mapping = {
            FieldType.STRING: {"type": "string"},
            FieldType.INTEGER: {"type": "integer"},
            FieldType.FLOAT: {"type": "number"},
            FieldType.BOOLEAN: {"type": "boolean"},
            FieldType.ENUM: {"type": "string", "enum": self.choices},
            FieldType.MULTI_ENUM: {"type": "array", "items": {"enum": self.choices}},
            FieldType.ARRAY: {"type": "array",
                              "items": self.items.to_json_schema() if self.items else {}},
            FieldType.OBJECT: {"type": "object"},
            FieldType.JSON: {},
        }
        schema.update(mapping[self.type])
        if self.range is not None:
            schema["minimum"] = self.range[0]
            schema["maximum"] = self.range[1]
        if self.default is not None:
            schema["default"] = self.default
        if self.example is not None:
            schema["examples"] = [self.example]
        return schema


class ControlPoint(BaseModel):
    """Декларативное описание контрольной точки: поля, дефолты, валидаторы, превью."""

    model_config = ConfigDict(extra="forbid")

    stage_id: StageId = Field(description="Стадия, к которой привязана CP.")
    title: str = Field(min_length=1, description='Идентификатор/заголовок, например "CP5".')
    description: str = Field(default="", description="Что пользователь решает на этой CP.")
    fields: list[FieldSpec] = Field(default_factory=list, description="Состав полей ввода.")
    defaults: dict[str, Any] = Field(
        default_factory=dict,
        description="Значения по умолчанию для всей формы (обычно выводятся из состояния).",
    )
    validators: list[str] = Field(
        default_factory=list,
        description="Декларативные правила: 'alpha in (0,1)', 'families non_empty', ...",
    )
    preview_artifacts: list[str] = Field(
        default_factory=list,
        description="Ключи артефактов, которые UI показывает перед вводом.",
    )
    required: bool = Field(default=True, description="Блокирует ли CP выполнение стадии.")
    submit_label: str = Field(default="Применить", description="Подпись кнопки подтверждения.")
    allow_skip: bool = Field(default=True, description="Можно ли принять defaults без ввода.")

    @model_validator(mode="after")
    def _check_fields(self) -> "ControlPoint":
        names = [f.name for f in self.fields]
        if len(names) != len(set(names)):
            raise ValueError("имена полей CP должны быть уникальны")
        unknown = set(self.defaults) - set(names)
        if unknown:
            raise ValueError(f"defaults содержат неизвестные поля: {sorted(unknown)}")
        return self

    def field_names(self) -> list[str]:
        """Имена полей в порядке объявления."""
        return [f.name for f in self.fields]

    def merge_defaults(self, user_input: Mapping[str, Any]) -> dict[str, Any]:
        """Дополняет пользовательский ввод значениями из defaults / FieldSpec.default."""
        merged: dict[str, Any] = {}
        for spec in self.fields:
            if spec.name in user_input:
                merged[spec.name] = user_input[spec.name]
            elif spec.name in self.defaults:
                merged[spec.name] = self.defaults[spec.name]
            elif not spec.required and spec.default is not None:
                merged[spec.name] = spec.default
        return merged

    def form_schema(self) -> dict[str, Any]:
        """JSON Schema всей CP (для рендеринга формы в UI-слое)."""
        return {
            "type": "object",
            "title": self.title,
            "description": self.description,
            "properties": {f.name: f.to_json_schema() for f in self.fields},
            "required": [f.name for f in self.fields if f.required],
            "default": dict(self.defaults),
        }
```

### 4.4 `core/domain/session.py`

```python
from __future__ import annotations

from datetime import datetime, timezone
from typing import Any, Literal
from uuid import uuid4

from pydantic import BaseModel, ConfigDict, Field

from core.domain.config import Config
from core.domain.criteria import ComparisonTable, CriteriaResult, CriteriaSettings
from core.domain.dataset import DataContext, Dataset
from core.domain.distributions import (
    ParameterEstimates,
    TheoreticalCDF,
    TheoreticalFreqs,
    TheoreticalProbs,
)
from core.domain.hypothesis import HypothesisSelection
from core.domain.results import StageResult
from core.domain.variation import EDF, Histogram, VariationSeries
from core.enums import DistributionId, StageId, StageStatus


class SessionState(BaseModel):
    """Полное сериализуемое состояние сессии: конфиг, данные, выходы стадий, история ревизий."""

    model_config = ConfigDict(extra="forbid", validate_assignment=False)

    schema_version: Literal[1] = Field(
        default=1,
        description="Версия схемы состояния; проверяется при restore.",
    )
    session_id: str = Field(
        default_factory=lambda: uuid4().hex,
        min_length=8,
        description="Идентификатор сессии.",
    )
    created_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Создание сессии (UTC).",
    )
    updated_at: datetime = Field(
        default_factory=lambda: datetime.now(timezone.utc),
        description="Последнее изменение состояния (UTC).",
    )

    # --- S0 -------------------------------------------------------------
    config: Config = Field(description="Конфигурация сессии (CP1).")

    # --- S1 -------------------------------------------------------------
    dataset: Dataset | None = Field(default=None, description="Загруженные наблюдения.")
    context: DataContext | None = Field(default=None, description="Контекст данных (CP2).")
    validation: dict[str, Any] = Field(
        default_factory=dict,
        description="Отчёт валидации S1: пропуски, выбросы, ограничения, размер.",
    )

    # --- S2 / S3 --------------------------------------------------------
    variation: VariationSeries | None = Field(default=None, description="Вариационный ряд (S2).")
    edf: EDF | None = Field(default=None, description="Эмпирическая функция распределения (S3).")
    histogram: Histogram | None = Field(default=None, description="Гистограмма/частости (S3).")

    # --- S4 -------------------------------------------------------------
    hypothesis: HypothesisSelection | None = Field(
        default=None, description="Кандидаты и выбранные законы (S4, CP4)."
    )

    # --- S5..S9 ---------------------------------------------------------
    estimates: dict[DistributionId, ParameterEstimates] = Field(
        default_factory=dict, description="Оценки параметров по законам (S5, CP5)."
    )
    cdf: dict[DistributionId, TheoreticalCDF] = Field(
        default_factory=dict, description="Теоретические CDF (S6)."
    )
    probs: dict[DistributionId, TheoreticalProbs] = Field(
        default_factory=dict, description="Теоретические вероятности интервалов (S7)."
    )
    freqs: dict[DistributionId, TheoreticalFreqs] = Field(
        default_factory=dict, description="Ожидаемые/наблюдаемые частоты (S8)."
    )
    criteria_settings: CriteriaSettings | None = Field(
        default=None, description="Принятые на CP5 настройки критериев."
    )
    criteria_results: dict[DistributionId, list[CriteriaResult]] = Field(
        default_factory=dict, description="Результаты критериев по законам (S9)."
    )

    # --- S10 / S11 ------------------------------------------------------
    comparison: ComparisonTable | None = Field(
        default=None, description="Таблица сравнения законов (S10, CP6)."
    )
    selected: DistributionId | None = Field(
        default=None, description="Выбранный лучший закон (CP6)."
    )
    rationale: str = Field(default="", description="Обоснование выбора закона.")
    report: dict[str, Any] = Field(
        default_factory=dict, description="Сводка отчёта (S11) без внешних путей."
    )

    # --- Машинерия стадий ----------------------------------------------
    stage_params: dict[StageId, dict[str, Any]] = Field(
        default_factory=dict,
        description="Последние принятые параметры CP по стадиям.",
    )
    results: dict[StageId, StageResult] = Field(
        default_factory=dict, description="Актуальный результат каждой стадии."
    )
    history: dict[StageId, list[StageResult]] = Field(
        default_factory=dict,
        description="История ревизий по стадиям: revision, timestamp, params_hash, status.",
    )
    artifacts: dict[str, Any] = Field(
        default_factory=dict, description="Разделяемые артефакты сессии (например, пути к файлам)."
    )
    revision_counter: int = Field(
        default=0, ge=0, description="Глобальный счётчик ревизий (монотонный)."
    )
    current_stage: StageId | None = Field(
        default=None, description="Стадия, на которой сессия остановилась (CP/ошибка)."
    )

    def result(self, stage_id: StageId) -> StageResult | None:
        """Актуальный результат стадии или None."""
        return self.results.get(stage_id)

    def status(self, stage_id: StageId) -> StageStatus:
        """Статус стадии; отсутствующий результат трактуется как PENDING."""
        res = self.results.get(stage_id)
        return res.status if res is not None else StageStatus.PENDING

    def is_done(self, stage_id: StageId) -> bool:
        """True, если стадия завершена успешно и не устарела."""
        return self.status(stage_id) is StageStatus.DONE

    def stage_params_of(self, stage_id: StageId) -> dict[str, Any]:
        """Копия принятых параметров стадии (пустой dict, если не заданы)."""
        return dict(self.stage_params.get(stage_id, {}))

    def revisions(self, stage_id: StageId) -> list[StageResult]:
        """История ревизий стадии в порядке возрастания revision."""
        return list(self.history.get(stage_id, []))

    def set_result(self, result: StageResult) -> None:
        """Публикует результат: актуальный указатель, история ревизий, updated_at, current_stage."""
        self.results[result.stage_id] = result
        self.history.setdefault(result.stage_id, []).append(result)
        self.revision_counter = max(self.revision_counter, result.revision)
        self.updated_at = datetime.now(timezone.utc)
        self.current_stage = (
            result.stage_id
            if result.status in (StageStatus.AWAITING_INPUT, StageStatus.FAILED)
            else None
        )

    @property
    def histories(self) -> dict[StageId, list[StageResult]]:
        """Read-only синоним поля ``history``: возвращает тот же объект, не копию."""
        return self.history

    def to_json(self) -> str:
        """Сериализация состояния (model_dump_json)."""
        return self.model_dump_json()

    @classmethod
    def from_json(cls, raw: str) -> "SessionState":
        """Десериализация состояния (model_validate_json) с проверкой schema_version."""
        state = cls.model_validate_json(raw)
        if state.schema_version != 1:
            raise ValueError(f"неподдерживаемая schema_version: {state.schema_version}")
        return state
```

---

## 5. Семантика переигрывания и инвалидации (обязательная)

1. У стадии объявлен `depends_on`; граф — в `core/pipeline/graph.py` (`DEPENDENCIES`).
2. `rerun(stage_id)`:
   - результаты стадий вне транзитивного замыкания downstream от `stage_id` сохраняются без изменений;
   - `stage_id` и все downstream → `STALE`, `outputs` очищаются (старые значения остаются в `history`);
   - затем `stage_id` выполняется с новыми параметрами.
3. `keep_downstream_if_compatible=True`: downstream переиспользуются при неизменном `input_hash`; иначе инвалидируются.
4. История: `state.history[stage_id]` = `list[StageResult]` с `revision`, `timestamp`, `params_hash`, `status`.
5. Auto-режим (`config.automation`): стадии проходят без остановки на CP; CP доступна для просмотра (`Session.control_point`), но не блокирует выполнение.
6. `snapshot()` → `restore()` → `get_state()`: состояние эквивалентно (включая историю ревизий и `revision_counter`).

### 5.7. `submit` с новыми параметрами инвалидирует ветку

`Session.submit(stage_id, user_input)` сначала инвалидирует ветку, затем выполняет стадию:

- если для `stage_id` уже была ревизия с непустым `input_hash` — вызывается `invalidate_from(state, stage_id)` (все downstream → `STALE`, см. §5.2), после чего `stage_id` выполняется с провалидированными параметрами;
- если ревизии не было (первый `submit` стадии) — инвалидировать нечего, стадия сразу выполняется.

Это гарантирует, что downstream не остаётся с устаревшими `input_hash`.
Если `user_input` эквивалентен уже принятым `stage_params` (`params_hash` совпал) — инвалидация всё равно выполняется: `submit` считается явным переигрыванием, а не идемпотентной операцией. Если нужна идемпотентность — используйте `rerun` с `keep_downstream_if_compatible=True`.

Принятые параметры фиксируются в `state.stage_params[stage_id]` до выполнения, чтобы `input_hash` потомков считался от новых значений.

### 5.8. CP5 общая для S5 и S9 — параметры зеркалятся

CP5 — общая для S5 (`parameter_estimation`) и S9 (`goodness_of_fit`). Чтобы `run_until(S9)` не застревал на CP5 у S5, `Session.submit(S5, …)` и `Session.submit(S9, …)` (а также `rerun` по S5/S9) записывают принятые параметры в оба слота: `submit(S9, …)` кладёт их и в `stage_params[S9]`, и в `stage_params[S5]`; `submit(S5, …)` — наоборот (`_SHARED_CONTROL_POINT` в `core/pipeline/session.py`).

Зеркалирование касается только `stage_params`; результаты (`results`, `history`, `revision`) у S5 и S9 независимы и не синхронизируются.

> **Примечание (открытый вопрос 2).** Зеркалирование `stage_params` S5↔S9 — латентный баг для `rerun(S5)`; в `invalidate_incompatible` обойдён переходом на `StageResult.params` — см. §8, примечание 2.

### 5.9. `invalidate_from` и история ревизий

`invalidate_from(state, stage_id)` помечает `stage_id` и всех downstream как `STALE`. Ведение истории зависит от состояния стадии до инвалидации:

- стадия была `DONE` (или в ином статусе с существующим результатом, кроме `PENDING`): в `history[stage_id]` добавляется запись с `status=STALE`, новым `revision` и **пустыми** `outputs`; предыдущие ревизии сохраняются;
- стадия в `PENDING` или результата ещё нет: меняется только `status` в `results[stage_id]`, `history[stage_id]` не пополняется;
- стадия уже `STALE` и `outputs` пусты: повторная запись не создаётся (операция идемпотентна).

Это предотвращает раздувание истории ревизий при многократных `rerun` upstream-стадий.

### 5.10. `reset_stale` меняет только `results`

`reset_stale(state)` переводит `STALE` → `PENDING` только в `results[stage_id]`. `history[stage_id]` не изменяется: записи `STALE` остаются для аудита. `revision_counter` не меняется.

### 5.11. `revision_counter` — монотонный счётчик, номера выдаются на месте вызова

`SessionState.revision_counter` — глобальный монотонный счётчик. Номер новой записи вычисляется функцией `_next_revision(state) = revision_counter + 1` в момент выпуска результата (`invalidate_from` / `reset_stale` / `Session._execute` / `submit`), а `SessionState.set_result(result)` фиксирует `revision_counter = max(revision_counter, result.revision)` (то есть не инкрементирует сам, а поднимает до выданного номера).

Пример «S1–S11 в `DONE` → `rerun(S5)`»: `history[S5]` содержит три записи — `(revision=r1, status=DONE)`, `(revision=r1+1, status=STALE)`, `(revision=r1+k, status=DONE)`, где `k = 2 + n`, `n` — число downstream-стадий, получивших запись `STALE` (для S6–S11 `n = 6`, значит `r3 − r1 = 8`). Если переигрывается последняя стадия (`rerun(S11)`), downstream нет и `r3 − r1 = 2`. Если стадия до `rerun` никогда не запускалась, `history[stage_id]` после `rerun` содержит одну запись `DONE` (см. §5.9).

`revision` уникален в пределах истории одной стадии и строго возрастает; между стадиями номера перемежаются (глобальный счётчик).

### 5.12. `current_stage` — производное поле

`SessionState.current_stage` пересчитывается после каждой операции `Session` (`advance`, `run_until`, `submit`, `rerun`, `invalidate`) как первая стадия в `ORDER` со статусом `AWAITING_INPUT` или `FAILED`. Если таких нет — `current_stage = None`.

Это делает `current_stage` детерминированной функцией от `results`, а не накопительным полем: значение, выставленное `SessionState.set_result` (домен), при следующей операции переопределяется пересчётом.

> **Примечание (открытый вопрос 1).** `current_stage` имеет два источника истины: `set_result` выставляет его по последнему записанному результату, а `_refresh_current_stage` пересчитывает как первую стадию в `AWAITING_INPUT`/`FAILED`; при `_mark_stale` (без `set_result`) поле меняется только вторым путём — см. §8, примечание 1.

### 5.13. Трансляция ошибок стадий

Ошибки `StageFn.run` и ошибки валидации ввода транслируются в `StageResult` следующим образом:

- `CoreError` и его подклассы (`core.errors`) → `CoreError.to_stage_error()` → `StageError` с `code` из `CoreError.code` (например, `"stage_execution"`, `"data_validation"`, `"invalid_transition"`);
- `ValidationError` pydantic v2 при `model_validate` ввода CP → `errors_from_pydantic(exc, stage_id)` → список `StageError` с `code="validation_error"` и `field` из `loc`;
- любое иное исключение из `StageFn.run` → `StageError(code="internal_error", message=str(exc), details={"exception": type(exc).__name__})`.

Гарантия «наружу не пробрасывается» действует для выполнения стадий и валидации пользовательского ввода: `Session.submit` / `rerun` / `run_until` / `advance` в этих случаях возвращают `StageResult.failure(...)` (или результат со `status=FAILED`), а не бросают исключение. Служебные методы могут бросать: `Session.restore` → `ValueError` при неподдерживаемой `schema_version`, `get_spec`/`params_model` → `MissingDependencyError` для незарегистрированной стадии, `Session.export_report` → `ImportError`, если `core.report` ещё не реализован.

### 5.14. `export_report` — ленивый импорт

`Session.export_report(path, fmt="json")` делегирует в `core.report.export(state, path, fmt)`. Импорт `core.report` выполняется внутри метода (лениво), чтобы не создавать циклическую зависимость `core.pipeline → core.report → core.pipeline`. Возвращает `Path`, который вернул `export`.

### 5.15. `scipy.stats.fit`: конечные границы для дискретных законов

Для integral-распределений `scipy.stats.fit` требует конечных границ всех параметров. Поэтому `fit_family` обязан передавать в `bounds`:

- для `DistributionId.POISSON` — `{'mu': (0.0, max(values) * 3.0)}` (или эквивалент с запасом от наблюдаемого максимума);
- для `DistributionId.BINOMIAL` — `{'n': (n, n), 'p': (1e-6, 1 - 1e-6)}`, где `n = config.computation.binomial_n` либо `int(max(values))` с предупреждением `binom_n_inferred`.

Причина: без явных границ `scipy.stats._fit._combine_bounds` завершается `ValueError: The intersection of user-provided bounds for 'mu' and the domain of the distribution is not finite`.

Для непрерывных законов (`normal`, `exponential`, `maxwell`, `fisher`, `chi2`, `gamma`) `bounds` не задаются сверх `fit_kwargs` семейства (`floc=0`, см. §2.20).

### 5.16. Проверка конечности оценённых параметров

`fit_family` проверяет конечность оценок **только по числовым значениям**: `None` (для `floc`-фиксированных или неоценённых параметров) пропускается.

Использование `np.isfinite` на всём `result.params` запрещено: для дискретных законов `result.params` может быть `object`-массивом, и `isfinite` падает с `TypeError: ufunc 'isfinite' not supported for the input types`. При обнаружении `inf`/`NaN` среди числовых параметров — `StageExecutionError` с `code="fit_non_finite_params"`.

### 5.17. `_filter_params`: фильтрация payload по полям `params_model`

`Session.submit`, `Session.rerun` и `_prepared_params` применяют приватный фильтр `_filter_params(spec.params_model, payload, *, stage_id)` **до** `model_validate`.

Причина: общие CP5 (S5 + S9) и CP6 (S10 + S11) отдают поля, которых нет в `SNParams` конкретной стадии (например, `rule`/`rationale` для `S11Params`), а модели объявлены с `extra="forbid"` — без фильтра `submit(S11, {})` падал бы `ValidationError`.

Поведение:

- поля, отсутствующие в `params_model`, отбрасываются;
- отброшенные поля логируются на `DEBUG`;
- при `Config.strict_input=True` отброшенные поля добавляются в `StageResult.warnings` как `ignored_fields: ["rule", ...]`, чтобы опечатки (например, `alph` вместо `alpha`) не терялись молча;
- при `Config.strict_input=False` — только `DEBUG`-лог.

Фильтр не заменяет валидацию: если поле присутствует в `params_model`, но значение недопустимо, срабатывает обычный `ValidationError` pydantic, и результат уходит в `StageResult.failure` с `StageError(code="validation_error")` (`errors_from_pydantic`, см. §5.13).

### 5.18. S4: пустой `families` эквивалентен «не переопределяем»

В `S4.run` пустой `params.families` (`[]` или `None`) трактуется как «не переопределяем выбор»: запускаются эвристики (`suggest_candidates`), `mode='auto'`.

Если после эвристик `selected` пуст (все кандидаты исключены) — `StageResult.failure` с `code="empty_selection"`.

Непустой `params.families` — явный выбор пользователя (`mode='manual'` либо `params.mode`, если задан).

Причина: CP4 по умолчанию отдаёт `families=[]`, и в auto-режиме `run_until(S4)` без предварительного `submit` должен идти по эвристикам, а не падать.

---

## 6. Эталонный сценарий (для README и tests/integration)

```python
from core import Session, StageId
from core.domain.config import Config

session = Session(Config())
session.run_until(StageId.S0)
session.submit(StageId.S0, {"automation": {"enabled": True}, "yastremsky_theta": 0.5})

session.run_until(StageId.S1)
session.submit(StageId.S1, {"data": [...], "context": {"variable_type": "continuous"}})

session.run_until(StageId.S3)
session.rerun(StageId.S3, {"binning": {"rule": "sturges"}})          # S4+ → STALE

session.run_until(StageId.S4)
session.submit(StageId.S4, {"families": ["normal", "gamma", "maxwell"]})

session.run_until(StageId.S9)
session.submit(StageId.S9, {
    "criteria": ["pearson", "kolmogorov", "romanovsky", "yastremsky"],
    "alpha": 0.05,
})
session.rerun(StageId.S9, {"alpha": 0.01})                            # S10+ → STALE, S0–S8 сохранены

session.run_until(StageId.S10)
session.submit(StageId.S10, {"best": "gamma"})
session.export_report("report.md", fmt="md")
```

---

## 7. Обязательные свойства для приёмки

- Ни одного `input()`, `print`, `sys.exit` в `core/` (кроме `sys.exit` в `cli.main` под `__main__`).
- Все внешние входы — через pydantic v2; ошибки валидации → `StageResult.errors` (`code`, `message`, `field`).
- `snapshot`/`restore` — только `model_dump_json` / `model_validate_json`.
- Подгонка — только `scipy.stats.fit`; χ² — `scipy.stats.chisquare`; KS — `scipy.stats.kstest`; границы интервалов — `numpy.histogram_bin_edges`.
- Ручная арифметика ограничена: `run_romanovsky`, `run_yastremsky`, `merge_rare_intervals`, разбиение по уникальным значениям.
- KS для дискретных законов → `CriteriaResult.applicable=False` + warning; для `normal`/`exponential` при оценённых параметрах → warning о смещении p-value.
- Fisher и χ²(k) → статические warning'и в `DistributionFamily.warnings` и в отчёте.
- `pytest tests/` проходит локально; CI/CD не настраивается.
- Генерация выборок из `DistributionId.MAXWELL` в тестах и фикстурах — только через `scipy.stats.maxwell.rvs(scale=..., size=..., random_state=seed)`. В `numpy.random.Generator` метода `maxwell` нет (`AttributeError`), попытка его вызвать — регресс (см. §5.18). Для остальных 7 законов допустимы методы `numpy.random.Generator`: `poisson`, `binomial`, `normal`, `exponential`, `chisquare`, `f`, `gamma` (см. §1, `tests/conftest.py`, `tests/unit/*`).

---

## 8. Примечания (спорные места и открытые вопросы)

Примечания собраны из открытых вопросов источников `p0.md` (примечания 1–10), `p1.md`
(примечания 11–22) и `p2.md` (примечания 23–38). Они фиксируют известные особенности реализации и **не меняют** сигнатур
и семантику, описанную в §1–§7; ссылки на примечания стоят в соответствующих разделах.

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

**Открытые вопросы источника `p2.md` (исходные номера 4–19).** Следующие пункты приведены как примечания к описанному поведению; оценки и спорные утверждения требуют проверки.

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

### 8.1 Источники (p0.md)

| Утверждение | Источник |
| --- | --- |
| `stage_params_of(self, stage_id: StageId) -> dict[str, Any]`, возвращает `dict(self.stage_params.get(stage_id, {}))` | `core/domain/session.py:SessionState.stage_params_of` |
| Поле `stage_params: dict[StageId, dict[str, Any]]` | `core/domain/session.py:SessionState` |
| `result`/`status`/`is_done`/`revisions`/`set_result`/`histories` | `core/domain/session.py:SessionState` |
| `from_json` поднимает `ValueError` при `schema_version != 1` | `core/domain/session.py:SessionState.from_json` |
| Вызовы `stage_params_of` | `core/pipeline/session.py:Session.rerun`, `Session._prepared_params`, `Session._process_stage`; `core/pipeline/invalidation.py:invalidate_incompatible` |
| `class SelectionRule(StrEnum)`, члены `max_pvalue`/`min_statistic`/`manual`, свойство `title` | `core/enums.py:SelectionRule` |
| Реэкспорт `SelectionRule` из `comparison` | `core/criteria/comparison.py:__all__` |
| Реэкспорт `SelectionRule` из пакета | `core/criteria/__init__.py:__all__` |
| `ComparisonTable.rule` default `MAX_PVALUE` | `core/domain/criteria.py:ComparisonTable` |
| `select_best(table, rule=SelectionRule.MAX_PVALUE)` | `core/criteria/comparison.py:select_best` |
| `_DEFAULT_ALPHA = 0.05` | `core/criteria/comparison.py:_DEFAULT_ALPHA` |
| `S10Params.rule`, default `MAX_PVALUE` в CP6 | `core/pipeline/stages/s10_comparison.py:S10Params`, `describe_control_point` |
| Поля `ComparisonRow` / `ComparisonTable`, `min_statistic` без `ge` | `core/domain/criteria.py:ComparisonRow`, `ComparisonTable` |
| `best` заполняется в `S10.run` | `core/pipeline/stages/s10_comparison.py:run` |
| Свойства `applicable_rows`, `distributions` | `core/domain/criteria.py:ComparisonTable` |
| `build_table` | `core/criteria/comparison.py:build_table` |
| `_auto_rationale` | `core/pipeline/stages/s10_comparison.py:_auto_rationale` |

### 8.2 Источники (p1.md)

В источнике `p1.md` файлы кода не открывались, поэтому источники указаны как `путь:символ`
(без номеров строк); при переносе в контракт формулировки сверены с фактическим кодом.

| Утверждение | Источник |
| --- | --- |
| `_OUTPUT_FIELDS` и его 12 записей | `core/pipeline/session.py:_OUTPUT_FIELDS` |
| Лог `debug` по неотображённым ключам, `sorted(unmapped)` | `core/pipeline/session.py:_apply_outputs` |
| `setattr` без валидации, перехват исключения с `warning` | `core/pipeline/session.py:_apply_outputs` |
| `validate_assignment=False` у состояния | `core/domain/session.py:SessionState.model_config` |
| Порядок шагов `_execute` и место `revision` | `core/pipeline/session.py:_execute` |
| `revision = _next_revision(state)` до вызова `spec.fn` | `core/pipeline/session.py:_execute` |
| `_apply_outputs` только при `DONE` | `core/pipeline/session.py:_execute` |
| `outputs` стадии S0 | `core/pipeline/stages/s0_config.py:run` |
| `outputs` стадии S1 | `core/pipeline/stages/s1_data_input.py:run` |
| `outputs` стадии S2 (включая `binning`) | `core/pipeline/stages/s2_variation_series.py:run` |
| `outputs` стадии S3 | `core/pipeline/stages/s3_edf_histogram.py:run` |
| `outputs` стадии S4 (4 ключа) | `core/pipeline/stages/s4_hypothesis.py:run` |
| `outputs` стадий S5–S9 | `core/pipeline/stages/s5_parameter_estimation.py:run`, `s6_theoretical_cdf.py:run`, `s7_theoretical_probs.py:run`, `s8_theoretical_freqs.py:run`, `s9_goodness_of_fit.py:run` |
| `outputs` стадий S10, S11 | `core/pipeline/stages/s10_comparison.py:run`, `s11_report.py:run` |
| `validate: ValidateFn \| None = None` | `core/pipeline/stage.py:StageSpec` |
| Сигнатура `ValidateFn` | `core/pipeline/stage.py:ValidateFn` |
| `FunctionStage.validate` возвращает `[]` при `None` | `core/pipeline/stage.py:FunctionStage.validate` |
| Отсутствие вызова `spec.validate` в оркестрации | `core/pipeline/session.py:_process_stage` |
| Коды `StageError` в `validate` по стадиям | `core/pipeline/stages/s0..s11*.py:validate` |
| `DEPENDENCIES` (все 12 записей, `S8 → {S7, S3}`) | `core/pipeline/graph.py:DEPENDENCIES` |
| `ORDER` | `core/pipeline/graph.py:ORDER` |
| `_DEPENDENTS` | `core/pipeline/graph.py:_DEPENDENTS` |
| Инварианты и тексты исключений `_validate_graph` | `core/pipeline/graph.py:_validate_graph` |
| Вызов `_validate_graph()` на импорте | `core/pipeline/graph.py` (модульный уровень) |
| `_closure` на `deque` | `core/pipeline/graph.py:_closure` |
| `upstream`/`downstream` и `KeyError` | `core/pipeline/graph.py:upstream`, `downstream` |
| `next_stage` → `None` для неизвестной стадии | `core/pipeline/graph.py:next_stage` |
| `initial_statuses` | `core/pipeline/graph.py:initial_statuses` |
| `_expected_input_hash`, сортировка по `.order` | `core/pipeline/invalidation.py:_expected_input_hash` |
| `_payload_digest` только для `S1` | `core/pipeline/invalidation.py:_payload_digest` |
| `_refresh_current_stage` | `core/pipeline/invalidation.py:_refresh_current_stage` |
| `_mark_stale`, три ветки, `revision_counter` vs `_next_revision` | `core/pipeline/invalidation.py:_mark_stale` |
| `invalidate_incompatible`, `hashes`, `current.params`, checked-лог | `core/pipeline/invalidation.py:invalidate_incompatible` |
| Значения `StageStatus` | `core/enums.py:StageStatus` |
| `_to_jsonable`, `_sha256`, `canonical_json` | `core/pipeline/hashing.py` |
| `compute_params_hash`, `compute_input_hash` | `core/pipeline/hashing.py` |


### 8.3 Источники (p2.md)

Файлы кода в этой сессии не открывались: доступен только инструмент чтения документов чата, а среди приложенных документов — лишь запрещённый к чтению. Номера строк поэтому не приводятся; источник дан как `путь:символ`.

| Утверждение | Источник (`путь:символ`) |
| --- | --- |
| `S0Params` и его 8 полей | `core/pipeline/stages/s0_config.py:S0Params` |
| `S1Params`, `context_confirmed` не используется | `core/pipeline/stages/s1_data_input.py:S1Params`, `run` |
| `S2Params` пустая | `core/pipeline/stages/s2_variation_series.py:S2Params` |
| `S3Params`, `scale` не используется | `core/pipeline/stages/s3_edf_histogram.py:S3Params`, `_edges` |
| `S4Params.families` validator и истинностная проверка | `core/pipeline/stages/s4_hypothesis.py:S4Params._check_unique`, `run` |
| `S59Params` и наследники без изменений | `core/pipeline/stages/s5_parameter_estimation.py:S59Params`, `S5Params`; `s9_goodness_of_fit.py:S9Params` |
| `build_settings` читает все поля `S59Params` | `core/pipeline/stages/s5_parameter_estimation.py:build_settings` |
| `S6Params`/`S7Params`/`S8Params` пустые | `s6_theoretical_cdf.py`, `s7_theoretical_probs.py`, `s8_theoretical_freqs.py` |
| `S10Params` и его использование в `run` | `core/pipeline/stages/s10_comparison.py:S10Params`, `run` |
| `S11Params`, `formats` не используется | `core/pipeline/stages/s11_report.py:S11Params`, `run` |
| `FieldSpec` поля и `_check_spec` | `core/domain/control.py:FieldSpec` |
| `FieldSpec.to_json_schema` | `core/domain/control.py:FieldSpec.to_json_schema` |
| `ControlPoint` поля и `_check_fields` | `core/domain/control.py:ControlPoint` |
| `merge_defaults`, `form_schema`, `field_names` | `core/domain/control.py:ControlPoint` |
| CP1: поля, defaults, validators | `core/pipeline/stages/s0_config.py:describe_control_point` |
| CP2 | `core/pipeline/stages/s1_data_input.py:describe_control_point` |
| CP3 | `core/pipeline/stages/s3_edf_histogram.py:describe_control_point` |
| CP4 | `core/pipeline/stages/s4_hypothesis.py:describe_control_point` |
| CP5 и её общая база | `core/pipeline/stages/s5_parameter_estimation.py:describe_control_point` |
| CP5 у S9 — `model_copy(update={"stage_id": S9})` | `core/pipeline/stages/s9_goodness_of_fit.py:describe_control_point` |
| CP6 и CP6 у S11 | `core/pipeline/stages/s10_comparison.py:describe_control_point`; `s11_report.py:describe_control_point` |
| `required`/`allow_skip` из конфигурации | все `describe_control_point` |
| S2/S6/S7/S8 без CP | `s2/s6/s7/s8 SPEC` (`control_point=None`, `requires_control_point=False`) |
| Коды `StageError` стадий | `s0..s11*.py:run`, `:validate` |
| `errors_from_pydantic` → `code="validation_error"` | `core/errors.py:errors_from_pydantic` |
| Коды `CoreError`-наследников | `core/errors.py:StageValidationError` и др. |
| Коды `validate_dataset`/`validate_context` | `core/io/validators.py:validate_dataset`, `validate_context` |
| `fit_*` коды исключений | `core/distributions/fitting.py:fit_family`, `_fixes_to_bounds`, `_call_scipy_fit`, `_check_finite_params` |
| `fit_*` предупреждения | `core/distributions/fitting.py:_resolve_bounds`, `_param_names`, `fit_family`, `fit_all`, `fit_warnings` |
| Статические предупреждения семейств | `core/distributions/families.py:_WARNING_FISHER`, `_WARNING_CHI2`, `_WARNING_BINOMIAL` |
| `pearson` коды и `reason` | `core/criteria/pearson.py:run_pearson`, `_not_applicable` |
| `kolmogorov` коды и `reason` | `core/criteria/kolmogorov.py:run_kolmogorov`, `_not_applicable` |
| `romanovsky`/`yastremsky` предупреждения | `core/criteria/romanovsky.py:run_romanovsky`; `core/criteria/yastremsky.py:run_yastremsky` |
| `engine` reason-коды | `core/criteria/engine.py:_failure`, `applicability`, `evaluate_family` |
| `SessionState.history` / `histories` | `core/domain/session.py:SessionState` |
| `Session.config` property | `core/pipeline/session.py:Session.config` |
| Три fallback-ветки `advance` | `core/pipeline/session.py:Session.advance`, `_next_actionable_stage` |
| `DataContext.is_discrete` | `core/domain/dataset.py:DataContext.is_discrete` |
| `TheoreticalDistribution = TheoreticalCDF` | `core/domain/distributions.py` (модульный уровень) |
| `DistributionFamily.is_discrete`, `scipy_obj` | `core/domain/distributions.py:DistributionFamily` |
| `CriteriaSettings.chi2_criteria` | `core/domain/criteria.py:CriteriaSettings.chi2_criteria` |
| `ComparisonTable.applicable_rows`, `.distributions` | `core/domain/criteria.py:ComparisonTable` |
| `FAMILIES`, `scipy_name`, `fit_kwargs`, `warnings` по 8 законам | `core/distributions/families.py:FAMILIES` |
| `get_family`, `scipy_dist`, `families_of`, `family_warnings` | `core/distributions/families.py` |
| `_validate_registry` и его вызов на импорте | `core/distributions/families.py:_validate_registry` |
| `support` не используется | `core/domain/distributions.py:DistributionFamily.support`; отсутствие чтений в `core/distributions/*`, `core/criteria/*` |
| `name` попадает в `HypothesisCandidate.name` | `core/distributions/heuristics.py:suggest_candidates` |