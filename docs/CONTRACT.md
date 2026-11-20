# CONTRACT.md — headless-ядро статистического анализа эмпирических данных

**Версия контракта:** 1.8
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
10. **v1.6** (спека-фрагменты T-10…T-14 и примечания, сигнатуры не меняются): §2.19 — модели параметров стадий; §2.9 и §2.10 — полные правила `FieldSpec`/`ControlPoint`; §2.2, §2.21, §2.26 и §2.27 — коды ошибок и предупреждений; §2.11, §2.18, §2.7 и §2.8 — недокументированные свойства домена; §2.7 и §2.20 — реестр семейств и привязка к `scipy`. Спорные места из открытых вопросов источника `p2.md` вынесены в §8 (примечания 23–38).
11. **v1.8** Содержимое контракта разбито на логические связанные части и сохраненно в отдельных файлах (одна логическая часть соответсвует одному файлу).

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

### Модель `Config`

`Config` запрещает дополнительные поля (`extra="forbid"`) и поддерживает проверку присваивания (`validate_assignment=True`). Поля модели:

- `title: str = "Статистический анализ"` (`min_length=1`, `max_length=200`);
- `seed: int = 42` (`ge=0`, `le=2**32-1`);
- `yastremsky_theta: float = 0.5` (`gt=0`);
- `strict_input: bool = True`;
- `automation: AutomationConfig`;
- `visualization: VisualizationConfig`;
- `control_points: ControlPointConfig`;
- `computation: ComputationConfig`;
- `logging: LoggingConfig`.

`Config.to_json() -> str` сериализует конфигурацию, а `Config.from_json(raw: str) -> Config` восстанавливает её из JSON.

### Валидаторы и реэкспорт

`CriteriaSettings` реэкспортируется из `core/domain/criteria.py` через `from core.domain.criteria import CriteriaSettings` и включается в `__all__`.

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

`ReportSection` запрещает дополнительные поля (`extra="forbid"`) и содержит:

- `key: str` и `title: str` — непустые строки (`min_length=1`);
- `kind: Literal["text", "table", "json", "chart", "file"] = "text"`;
- `description: str = ""`;
- `data: Any = None`.

`Report` также запрещает дополнительные поля (`extra="forbid"`) и содержит:

- `schema_version: Literal[1] = 1`;
- `title: str = "Статистический анализ"`;
- `generated_at: datetime` — по умолчанию `datetime.now(timezone.utc)`;
- `session_id: str | None = None`;
- `config: Config | None = None`;
- `context: DataContext | None = None`;
- `dataset_summary: dict[str, Any] = {}`;
- `variation: VariationSeries | None = None`;
- `histogram: Histogram | None = None`;
- `edf: EDF | None = None`;
- `candidates: list[HypothesisCandidate] = []`;
- `estimates: dict[DistributionId, ParameterEstimates] = {}`;
- `criteria_table: ComparisonTable | None = None`;
- `selected: DistributionId | None = None`;
- `rationale: str = ""`;
- `warnings: list[str] = []`;
- `sections: list[ReportSection] = []`.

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

### Псевдонимы типов

- `StageFn = Callable[[SessionState, BaseModel], StageResult]`;
- `ControlPointFn = Callable[[SessionState], ControlPoint | None]`;
- `ValidateFn = Callable[[SessionState], "list[StageError]"]`, при этом аннотация возврата задана строковым литералом.

`StageFn`, `StageSpec`, `FunctionStage`, `Stage`, `ControlPointFn` и `ValidateFn` перечислены в `__all__` модуля и реэкспортированы из `core/pipeline/__init__.py`.

### `Stage`

`Stage` — `@runtime_checkable Protocol` с атрибутами `stage_id: StageId` и `depends_on: frozenset[StageId]` и методами:

- `validate(self, state: SessionState) -> list[StageError]`;
- `run(self, state: SessionState, params: BaseModel) -> StageResult`;
- `describe_control_point(self, state: SessionState) -> ControlPoint | None`.

Все три метода объявлены с `...` в теле; реализация в протоколе отсутствует.

### `StageSpec`

`StageSpec` — `@dataclass(frozen=True, slots=True)` со следующими полями:

- `stage_id: StageId`;
- `depends_on: frozenset[StageId]`;
- `params_model: type[BaseModel]`;
- `fn: StageFn`;
- `control_point: ControlPointFn | None = None`;
- `validate: ValidateFn | None = None`;
- `requires_control_point: bool = False`.

Обязательны четыре поля: `stage_id`, `depends_on`, `params_model` и `fn`. `control_point` и `validate` допускают `None`, а `requires_control_point` по умолчанию равен `False`. Свойств и методов у `StageSpec` нет.

### `FunctionStage`

`FunctionStage(spec: StageSpec)` — единственный конструктор; объект хранит исходную спецификацию в `self._spec`.

Открытые члены:

- `@property spec -> StageSpec` — возвращает исходную спецификацию;
- `@property stage_id -> StageId` — возвращает `self._spec.stage_id`;
- `@property depends_on -> frozenset[StageId]` — возвращает `self._spec.depends_on`;
- `validate(state) -> list[StageError]` — возвращает `[]`, если `self._spec.validate is None`, иначе `list(self._spec.validate(state))`;
- `run(state: SessionState, params: BaseModel | Mapping[str, Any]) -> StageResult` — если `params` не является `BaseModel`, выполняет `self._spec.params_model.model_validate(dict(params))`, затем записывает `logger.debug("запуск стадии %s", ...)` и возвращает `self._spec.fn(state, prepared)`;
- `describe_control_point(state) -> ControlPoint | None` — возвращает `None`, если `self._spec.control_point is None`, иначе `self._spec.control_point(state)`;
- `__repr__ -> str` — возвращает строку в форме `FunctionStage(stage_id='S0')`.

`FunctionStage` не хранит отдельных ссылок на функции: операции `run`, `describe_control_point` и `validate` делегируют полям `fn`, `control_point` и `validate` спецификации. При `None` в соответствующем необязательном поле возвращаются нейтральные значения `None` или `[]`. Выполнение без `fn` невозможно, поскольку `fn` является обязательным полем `StageSpec`.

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

Модульные словари изначально пусты:

- `STAGES: dict[StageId, StageFn] = {}` — функции стадий;
- `STAGE_SPECS: dict[StageId, StageSpec] = {}` — спецификации стадий.

Функции реестра:

- `register(spec: StageSpec) -> None` регистрирует спецификацию и её функцию; повторная регистрация того же идентификатора вызывает `InvalidStageTransition`.
- `get_spec(stage_id: StageId) -> StageSpec` возвращает спецификацию из `STAGE_SPECS`.
- `get_stage(stage_id: StageId) -> StageFn` возвращает функцию из `STAGES`.
- `params_model(stage_id: StageId) -> type[BaseModel]` возвращает `get_spec(stage_id).params_model`.
- `as_stage(stage_id: StageId) -> Stage` возвращает `FunctionStage(get_spec(stage_id))`.

Приватная функция `_reset() -> None` очищает `STAGE_SPECS` и `STAGES` и записывает `logger.debug("реестр стадий очищен")`. Она не включена в `__all__` и не вызывается из оркестрации или пакетных `__init__` внутри `core/`; её можно вызвать извне по приватному имени.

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

### `core/pipeline/stages/__init__.py`

Пакет экспортирует только:

- `collect_specs() -> dict[StageId, StageSpec]` — собирает спецификации из модулей стадий;
- `PARAMS_MODELS: dict[StageId, type[BaseModel]]` — отображение идентификаторов стадий на модели параметров.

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

#### Константы

```python
_POISSON_MU_MARGIN = 3.0
_BINOMIAL_P_BOUNDS = (1e-6, 1.0 - 1e-6)
_MIN_POISSON_UPPER = 1.0
_SHAPE_BOUNDS = (1e-3, 1e5)
_FIX_PREFIX = "f"
_FIX_PLAIN_KEYS = frozenset({"loc", "scale"})
```

#### Сигнатуры

```python
def fit_family(
    family: DistributionFamily,
    values: Sequence[float],
    *,
    config: Config,
    n_hint: int | None = None,
) -> ParameterEstimates:
    """Подгонка распределения с учётом fit_kwargs семейства."""

def fit_all(
    families: Sequence[DistributionFamily],
    values: Sequence[float],
    *,
    config: Config,
    n_hint: int | None = None,
) -> dict[DistributionId, ParameterEstimates]: ...

def fit_warnings(est: ParameterEstimates) -> list[str]:
    """Предупреждения по итогам подгонки."""
```

#### Границы параметров по умолчанию (`_default_bounds`)

| Семейство | bounds |
|---|---|
| poisson | `{"mu": (0.0, max(3.0·max(values), 1.0))}` |
| binomial | `{"p": (1e-6, 1 - 1e-6)}` |
| gamma | `{"a": (1e-3, 1e5)}` |
| fisher | `{"dfn": (1e-3, 1e5), "dfd": (1e-3, 1e5)}` |
| chi2 | `{"df": (1e-3, 1e5)}` |
| normal, exponential, maxwell | `{}` |

Ключ `scale` не задаётся ни для одного семейства.

#### Соглашения по фиксациям параметров

- ключи `loc` и `scale` берутся как есть;
- ключ с префиксом `f` теряет префикс: `floc` → `loc`, `fscale` → `scale`, `f<param>` → `<param>`;
- прочие ключи логируются на уровне DEBUG и пропускаются;
- корректное значение `v` разворачивается в пару `(v, v)`.

#### Соглашения по результатам и кодам

- `fit_family` возвращает `ParameterEstimates`; `fit_all` возвращает словарь `dict[DistributionId, ParameterEstimates]`.
- `fit_all` не выпускает исключения наружу: `CoreError`, `ValueError` и `RuntimeError` преобразуются в записи результата.
- Значения `method`: `"scipy.stats.fit"` для дискретной ветки, `"scipy.dist.fit"` для непрерывной.
- Коды `StageExecutionError`: `fit_kwargs_invalid`, `fit_bounds_conflict`, `fit_failed`, `fit_non_finite_params`.
- Коды предупреждений: `binom_n_inferred`, `fit_not_converged`, `fit_loc_fixed`, `fit_no_free_params`, `fit_failed`.

### 2.22 `core/distributions/cdf.py` — теоретическая CDF

#### Сигнатуры

```python
def theoretical_cdf(
    family: DistributionFamily,
    params: ParameterEstimates,
    grid: Sequence[float],
) -> TheoreticalCDF: ...

def step_cdf(
    family: DistributionFamily,
    params: ParameterEstimates,
    values: Sequence[float],
) -> TheoreticalCDF:
    """Ступенчатая CDF для дискретных законов."""
```

#### Соглашения

- Результат — `TheoreticalCDF` с полями `distribution`, `x`, `cdf`, `stepwise`.
- `theoretical_cdf` возвращает сетку `x` в возрастающем порядке.
- Для `theoretical_cdf` флаг `stepwise` равен `family.is_discrete`.
- Для `step_cdf` флаг `stepwise` всегда равен `True`, а `x` содержит уникальные значения.
- Значения `cdf` лежат в диапазоне `[0.0, 1.0]`.

### 2.23 `core/distributions/probs.py` — вероятности интервалов

#### Сигнатуры

```python
def interval_probs(
    family: DistributionFamily,
    params: ParameterEstimates,
    bin_edges: Sequence[float],
) -> TheoreticalProbs: ...

def discrete_probs(
    family: DistributionFamily,
    params: ParameterEstimates,
    values: Sequence[float],
) -> TheoreticalProbs: ...
```

#### Константа

```python
_PMF_HALF_BIN = 0.5
```

#### Соглашения

- Результат — `TheoreticalProbs` с полями `distribution`, `bin_edges`, `probs`, `stepwise`.
- Для `interval_probs` длина `probs` равна `len(bin_edges) - 1`; `stepwise` равен `family.is_discrete`.
- Для `discrete_probs` длина `bin_edges` равна `len(x) + 1`, где `x` — уникальные значения; `stepwise` всегда `True`.
- Каждому дискретному значению соответствует полуцелая окрестность шириной 1.
- Нормировка вероятностей к единице не выполняется.
- Для пустого входа `discrete_probs` возвращает `bin_edges=[]` и `probs=[]`.

### 2.24 `core/distributions/freqs.py`

#### Сигнатуры

```python
def expected_freqs(
    probs: TheoreticalProbs,
    observed: Sequence[int],
    n: int,
    *,
    min_expected: float,
    rule: TailMerging,
) -> TheoreticalFreqs: ...

def merge_rare_intervals(
    observed: Sequence[int],
    expected: Sequence[float],
    *,
    min_expected: float = 5.0,
    rule: TailMerging = TailMerging.TO_NEIGHBOUR,
) -> MergedBins:
    """Объединение интервалов с n·p < min_expected."""
```

#### Соглашения

- Единственная ручная группировка интервалов выполняется функцией `merge_rare_intervals`.
- `expected_freqs` возвращает `TheoreticalFreqs` с полями `distribution`, `bin_edges`, `observed`, `expected`, `n`, `groups`, `n_groups`, `min_expected`.
- `merge_rare_intervals` возвращает `MergedBins` с полями `observed`, `expected`, `group_map`, `n_groups`, `merged`.
- `groups` / `group_map` — списки групп исходных индексов интервалов.
- Длины `observed` и `expected` должны совпадать; в `expected_freqs` длина `observed` должна совпадать и с `len(probs.probs)`.
- Значения по умолчанию: `min_expected=5.0`, `rule=TailMerging.TO_NEIGHBOUR`.

### 2.25 `core/distributions/heuristics.py`

#### Сигнатуры

```python
def suggest_candidates(state: SessionState) -> list[HypothesisCandidate]:
    """Автоотбор распределений по носителю, дискретности,
    асимметрии, эксцессу и соотношению mean ≈ var для Пуассона.
    """

def score_candidate(dist_id: DistributionId, state: SessionState) -> float: ...
```

#### Константы

- `_POSITIVE_ONLY = {POISSON, BINOMIAL, EXPONENTIAL, MAXWELL, FISHER, CHI2, GAMMA}`
- `_INTEGER_ONLY = {POISSON, BINOMIAL}`
- `_INCLUDE_THRESHOLD = 0.30`
- `_TOP_FALLBACK = 3`
- `_MAXWELL_REFERENCE_CV = 0.42`

#### `_Features`

Неизменяемый dataclass со слотами:

```python
@dataclass(frozen=True, slots=True)
class _Features:
    n: int
    minimum: float
    maximum: float
    mean: float
    variance: float
    std: float
    skew: float
    kurt: float
    integer_valued: bool
    discrete_context: bool
    n_unique: int
```

Свойства: `cv` и `dispersion_index`.

#### Соглашения

- `HypothesisCandidate` создаётся с полями `distribution`, `name`, `kind`, `included`, `score`, `reasons`, `warnings`.
- `score` округляется до 6 знаков.
- Результаты сортируются по ключу `(-score, family.id.value)`.
- Кандидат включается при условии `supported and (score >= 0.30 or position < 3)`.
- В `HypothesisCandidate.warnings` попадают только статические предупреждения из `family_warnings(dist_id)`: `fisher_not_typical_model`; `chi2_instability_small_sample`; `binom_n_required`.
- Служебный признак дискретности отдельным полем не возвращается: он выводится из `state.context`.
- В конце модуля размещается пометка `# TODO(contract)`.

### 2.26 `core/criteria/*.py`

#### Файлы и сигнатуры

`pearson.py` — критерий Пирсона χ²:

```python
def run_pearson(
    freqs: TheoreticalFreqs,
    settings: CriteriaSettings,
    *,
    n_params: int = 0,
) -> CriteriaResult:
    """Критерий Пирсона χ²."""
```

`kolmogorov.py` — критерий Колмогорова–Смирнова:

```python
def run_kolmogorov(
    dataset: Dataset | None,
    family: DistributionFamily,
    params: ParameterEstimates,
    settings: CriteriaSettings,
) -> CriteriaResult:
    """Критерий Колмогорова–Смирнова."""
```

`romanovsky.py` — критерий Романовского:

```python
def run_romanovsky(
    chi2: float,
    dof: int,
    settings: CriteriaSettings,
) -> CriteriaResult:
    """Критерий Романовского."""
```

`yastremsky.py` — критерий Ястребского:

```python
def run_yastremsky(
    chi2: float,
    dof: int,
    theta: float,
    settings: CriteriaSettings,
) -> CriteriaResult:
    """Критерий Ястребского."""
```

`engine.py`:

```python
def evaluate_family(
    state: SessionState,
    dist_id: DistributionId,
    settings: CriteriaSettings,
) -> list[CriteriaResult]:
    """Все запрошенные критерии для одного закона."""

def applicability(
    state: SessionState,
    dist_id: DistributionId,
    criterion: CriterionId,
) -> tuple[bool, str | None]:
    """Причина неприменимости критерия."""
```

#### Константы

```python
_MIN_N_KS = 5
_LILLIEFORS_FAMILIES = frozenset({NORMAL, EXPONENTIAL})
_THRESHOLD = 3.0
_DEFAULT_ALPHA = 0.05
```

#### `SelectionRule`

`SelectionRule` физически определён в `core/enums.py` и реэкспортируется из `core/criteria/comparison.py` и `core/criteria/__init__.py`.

```python
class SelectionRule(StrEnum):
    MAX_PVALUE = "max_pvalue"
    MIN_STATISTIC = "min_statistic"
    MANUAL = "manual"
```

Свойство `title` возвращает:

- для `MAX_PVALUE` — `"максимум p-value"`;
- для `MIN_STATISTIC` — `"минимум статистики"`;
- для `MANUAL` — `"ручной выбор"`.

Способ выбора хранится в `ComparisonTable.rule`; значение по умолчанию — `SelectionRule.MAX_PVALUE`. `S10Params.rule` имеет тип `SelectionRule | None = None`. Если `state.comparison` ещё равен `None`, используется `SelectionRule.MAX_PVALUE`.

#### Соглашения

- Число оценённых параметров `m` передаётся в `run_pearson` через keyword-параметр `n_params`; вызывающий код передаёт `estimates.n_estimated`. Собственного источника `m` в `TheoreticalFreqs` и `CriteriaSettings` нет.
- Параметры `Config.computation.ks_min_n` и `ks_lilliefors` в `run_kolmogorov` не передаются; используется константа `_MIN_N_KS`, поправка Лиллиефорса не применяется.
- `evaluate_family` возвращает результаты в порядке `settings.criteria`; каждый результат получает идентификатор распределения через `result.model_copy(update={"distribution": dist_id})`.
- Критерий χ² вычисляется один раз и переиспользуется для `pearson`, `romanovsky` и `yastremsky`.
- `select_best` не изменяет таблицу и не формирует `rationale`; текст обоснования собирает `s10_comparison._auto_rationale(state, best, rule)`, если не задан `params.rationale`.
- Ограничения для `SelectionRule.MANUAL` задаются примечанием 8 (§8).

---

### 2.27 `core/io/*.py` (T-20)

#### `core/io/loaders.py`

Модуль предоставляет загрузчики наблюдений. Все загрузчики возвращают `Dataset`; значения в результате представлены конечными числами `float`. Пропуски и неразбираемые значения не попадают в `Dataset.values`, а их число фиксируется в `Dataset.missing_count`. Загрузчики не изменяют входные объекты и не управляют состоянием сессии.

```python
_MISSING_TOKENS = frozenset({"", "na", "n/a", "nan", "none", "null", "-"})
_JSON_VALUE_KEYS = ("values", "data", "observations")

def load_csv(
    path: str | Path,
    *,
    column: str | int | None = None,
    config: Any | None = None,
) -> Dataset: ...

def load_json(path: str | Path, *, key: str | None = None) -> Dataset: ...

def load_list(values: Sequence[float], *, name: str = "data") -> Dataset: ...

def load_ndarray(arr: np.ndarray) -> Dataset: ...

def load_any(source: Any, *, config: Any | None = None) -> Dataset: ...

def parse_values(raw: Sequence[Any]) -> list[float]: ...
```

Приватные функции загрузчика:

```python
def _coerce_float(value: Any) -> float | None: ...
def _split_values(raw: Sequence[Any]) -> tuple[list[float], int]: ...
```

`_coerce_float` преобразует одно значение по следующим правилам:

- `None` преобразуется в `None`;
- `bool` преобразуется в `float(value)`;
- `int`, `float`, `np.integer` и `np.floating` преобразуются в `float`; нефинитный результат преобразуется в `None`;
- остальные значения рассматриваются как строки: выполняются `strip()`, приведение к нижнему регистру и проверка на `_MISSING_TOKENS`; токен пропуска преобразуется в `None`, остальные строки преобразуются через `float(text.replace(",", "."))`;
- неразбираемая строка и нефинитный результат преобразования преобразуются в `None`.

`_split_values` возвращает пару `(числа, missing)`: числа сохраняют исходный порядок, `missing` равен числу отброшенных значений. `parse_values` использует `_split_values`; если список чисел пуст, она поднимает `ValueError("не удалось извлечь ни одного числового значения")`. Если были отброшенные значения, пишется:

```python
logger.debug("parse_values: отброшено пропусков — %d", missing)
```

#### `load_list`

`load_list` разбирает значения через `_split_values`. При пустом исходном списке или отсутствии чисел поднимается `ValueError("список значений пуст или не содержит чисел")`. Результат создаётся вызовом:

```python
Dataset.from_values(
    parsed,
    name=name,
    source=DatasetSource.LIST,
    missing_count=missing,
)
```

#### `load_ndarray`

`load_ndarray` принимает `np.ndarray`. При `ndim != 1` массив преобразуется к одномерному через `reshape(-1)`. Пустой массив вызывает `ValueError("массив не содержит данных")`. Если `dtype` не является числовым, поднимается `ValueError`

`missing` равен числу нефинитных элементов. После удаления нефинитных значений пустой результат вызывает `ValueError("массив не содержит конечных чисел")`. Результат имеет `source=DatasetSource.NDARRAY` и `name="array"`.

#### `load_csv`

Путь принимается как `str | Path` и приводится к `Path`. При отсутствии файла поднимается `FileNotFoundError`

Содержимое читается через `pd.read_csv`.

Если `column is None`, выбирается первая колонка с числовым `dtype`. Если такой колонки нет, все колонки приводятся через `frame.apply(pd.to_numeric, errors="coerce")`, после чего выбирается первая колонка хотя бы с одним непустым числовым значением. Если числовых колонок нет, поднимается `ValueError`

При наличии более одной числовой колонки пишется информационное сообщение `logger.info`

Если `column` имеет тип `int`, сначала проверяется диапазон. При выходе индекса за диапазон поднимается `ValueError`

Затем выбирается `frame.iloc[:, column]` и выполняется `pd.to_numeric(..., errors="coerce")`.

Если `column` имеет тип `str`, при отсутствии имени поднимается `ValueError`

При наличии имени выбирается соответствующая колонка и выполняется `pd.to_numeric(..., errors="coerce")`.

После выбора колонки применяется `_split_values`. Если чисел нет, поднимается `ValueError`

Имя набора равно имени выбранной колонки, а если имя колонки недоступно — `source.stem`. `source=DatasetSource.CSV`, `source_path=str(source)`. Поле `variable_name` заполняется только при выборе колонки строковым аргументом `column`.

#### `load_json`

Путь принимается как `str | Path` и приводится к `Path`. При отсутствии файла поднимается `FileNotFoundError`

Файл читается как UTF-8 и разбирается вызовом `json.loads`

Если корневое значение — словарь:

- при явном `key` отсутствующий ключ вызывает `ValueError(f"ключ {key!r} отсутствует; доступны: {list(payload)}")`;
- без явного ключа выбирается первый найденный ключ из `_JSON_VALUE_KEYS`;
- если ключей `_JSON_VALUE_KEYS` нет, словарь рассматривается как набор скалярных `int`/`float` значений;
- если словарь не содержит подходящего списка наблюдений или скалярных значений, поднимается `ValueError(f"в {source} нет списка наблюдений; ожидался один из ключей {_JSON_VALUE_KEYS}")`.

Список наблюдений берётся из `dict.values()` либо из `list`/`tuple`. Иная структура вызывает `ValueError`:

После разбора применяется `_split_values`. Пустой результат вызывает `ValueError(f"в {source} не найдено числовых наблюдений")`. Результат имеет `name=key or source.stem` и `source=DatasetSource.JSON`.

#### `load_any`

Диспетчер обрабатывает источники в следующем порядке:

- `Dataset` возвращается без изменений;
- `np.ndarray` передаётся в `load_ndarray`;
- `list` и `tuple` передаются в `load_list`;
- `Path` рассматривается как путь к файлу;
- `str` с суффиксом `.csv` или `.json` рассматривается как путь к файлу;
- для `str` с другим суффиксом выполняется попытка `load_list(json.loads(source))`; при неудаче поднимается `ValueError(f"источник {source!r} не является путём к файлу или JSON-массивом: {exc}")`;
- прочие типы вызывают `ValueError(f"неподдерживаемый тип источника данных: {type(source).__name__}")`.

Для пути с расширением `.csv` вызывается `load_csv(source, config=config)`, для `.json` — `load_json(source)`. Иное расширение вызывает `ValueError`

#### `core/io/validators.py`

```python
def validate_dataset(
    dataset: Dataset,
    context: DataContext | None,
    config: Config,
) -> list[StageError]:
    """Размер, пропуски, выбросы, целочисленность/неотрицательность для дискретных."""

def validate_context(context: DataContext) -> list[StageError]: ...
```

`validate_dataset` проверяет размер набора, наличие пропусков, выбросы и ограничения дискретных данных, включая целочисленность и неотрицательность. При наличии контекста функция также проверяет границы данных.

`validate_context` проверяет согласованность контекста, границ и ограничений дискретных данных, а также длину априорных сведений. Обе функции возвращают список структурированных `StageError` и не изменяют входные модели.

Из `Config` функция `validate_dataset` читает только `config.computation.min_sample_size` и `config.computation.outlier_z`; из `DataContext` — `is_discrete` (определяемое через `variable_type` и `integer_only`), `lower_bound` и `upper_bound`.

#### `core/io/serialization.py`

```python
def to_jsonable(obj: Any) -> Any:
    """numpy/pydantic/enum/datetime → JSON-нативные типы."""

def dump_session(state: SessionState) -> str: ...
def load_session(raw: str) -> SessionState: ...
def save_session(state: SessionState, path: str | Path) -> Path: ...
def read_session(path: str | Path) -> SessionState: ...
```

`to_jsonable` преобразует значения numpy, pydantic, enum, datetime, date, Path, bytes и контейнеры к JSON-нативным типам. Функции работы с сессией сохраняют и восстанавливают `SessionState` с проверкой версии схемы.

### `to_jsonable(obj) -> Any`

Ветви преобразования применяются в следующем порядке:

- `None`/`bool`/`int`/`str` → без изменений;
- `float` → значение при `math.isfinite`, иначе `None`;
- `BaseModel` → `model_dump(mode="json")`;
- `Enum` → `.value`;
- `datetime`/`date` → `.isoformat()`;
- `Path` → `str(obj)`;
- `np.ndarray` → список результатов `to_jsonable(item)` для элементов `obj.tolist()`;
- `np.generic` → `to_jsonable(obj.item())`;
- `Mapping` → `{str(key): to_jsonable(value)}`;
- `set`/`frozenset` → `sorted(to_jsonable(item) …)`;
- `list`/`tuple` → список;
- `bytes` → `obj.hex()`;
- для остальных типов поднимается `TypeError(f"значение типа {type(obj)!r} не приводится к JSON")`.

### Сигнатуры и соглашения

- `dump_session(state: SessionState) -> str` — делегирует `state.to_json()`;
- `load_session(raw: str) -> SessionState` — делегирует `SessionState.from_json`;
- `save_session(state: SessionState, path: str | Path) -> Path` — создаёт родительский каталог, записывает сериализованное состояние через `write_text(..., encoding="utf-8")` и возвращает целевой `Path`; после сохранения выполняет `logger.debug("сессия сохранена: %s", target)`;
- `read_session(path: str | Path) -> SessionState` — читает файл через `read_text`, затем вызывает `load_session`.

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

`build_report` создаёт отчёт из состояния сессии. `render_json` и `render_markdown` представляют его в соответствующем текстовом формате. `export` строит отчёт, записывает его в файл и возвращает целевой `Path`.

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

Точка входа CLI — `python -m core.cli`. `main` возвращает код завершения; `sys.exit` используется только в блоке `if __name__ == "__main__":`.

Поддерживаются команды:

```text
python -m core.cli run    --config config.example.json --data data.example.csv --until S4 [--auto] [--session s.json]
python -m core.cli rerun  --session s.json --stage S9 --params '{"alpha": 0.01}' [--keep-downstream]
python -m core.cli report --session s.json --out report.md [--fmt md]
python -m core.cli state  --session s.json
```

### Парсер

`build_parser() -> argparse.ArgumentParser` создаёт парсер с `prog="core.cli"`, глобальным аргументом `--log-level` с `choices=["DEBUG", "INFO", "WARNING", "ERROR"]` и `default="WARNING"`.

Подкоманды создаются с `dest="command"`, `required=True`; каждая устанавливает обработчик через `set_defaults(func=cmd_*)`.

| Команда | Аргументы |
| --- | --- |
| `run` | `--config` (required), `--data` (required), `--column` (default `None`), `--until` (default `"S11"`), `--auto` (`store_true`), `--session` (default `None`) |
| `rerun` | `--session` (required), `--stage` (required), `--params` (default `None`), `--keep-downstream` (`store_true`), `--out` (default `None`) |
| `report` | `--session` (required), `--out` (required), `--fmt` (default `"json"`, choices из `ReportFormat`) |
| `state` | `--session` (required) |