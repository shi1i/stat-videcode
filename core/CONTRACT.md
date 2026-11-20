# CONTRACT.md — headless-ядро статистического анализа эмпирических данных

**Версия контракта:** 1.2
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
| S4 | `candidates`, `selected`, `heuristics` |
| S5 | `estimates` (`dict[DistributionId, ParameterEstimates]`) |
| S6 | `cdf` |
| S7 | `probs` |
| S8 | `freqs` |
| S9 | `results` (`dict[DistributionId, list[CriteriaResult]]`) |
| S10 | `comparison`, `selected`, `rationale` |
| S11 | `report`, `paths` |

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
    support: tuple[float | None, float | None]
    fit_kwargs: dict[str, Any]
    warnings: list[str]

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

### 2.9 `core/domain/control.py`

```python
class FieldSpec(BaseModel):                  # полностью — §4.4
    def to_json_schema(self) -> dict[str, Any]: ...

class ControlPoint(BaseModel):               # полностью — §4.3
    def field_names(self) -> list[str]: ...
    def form_schema(self) -> dict[str, Any]: ...
    def merge_defaults(self, user_input: Mapping[str, Any]) -> dict[str, Any]: ...
```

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
class SessionState(BaseModel):               # полностью — §4.5
    def result(self, stage_id: StageId) -> StageResult | None: ...
    def status(self, stage_id: StageId) -> StageStatus: ...
    def is_done(self, stage_id: StageId) -> bool: ...
    def stage_params(self, stage_id: StageId) -> dict[str, Any]: ...
    def revisions(self, stage_id: StageId) -> list[StageResult]: ...
    def set_result(self, result: StageResult) -> None: ...
    def to_json(self) -> str: ...
    @classmethod
    def from_json(cls, raw: str) -> SessionState: ...
```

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

### 2.14 `core/pipeline/hashing.py`

```python
def canonical_json(obj: Any) -> str:
    """Детерминированная JSON-сериализация (sort_keys, без пробелов) для хэширования."""

def compute_params_hash(params: Mapping[str, Any]) -> str:
    """sha256 от канонического JSON параметров стадии."""

def compute_input_hash(stage_id: StageId, params: Mapping[str, Any],
                       upstream_hashes: Mapping[StageId, str],
                       payload_digest: str | None = None) -> str:
    """sha256(стадия + params + input_hash всех предков + дайджест внешних данных)."""
```

### 2.15 `core/pipeline/stage.py`

```python
StageFn = Callable[[SessionState, BaseModel], StageResult]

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
    control_point: Callable[[SessionState], ControlPoint | None] | None
    validate: Callable[[SessionState], list[StageError]] | None
    requires_control_point: bool

class FunctionStage:
    """Адаптер StageSpec → Stage (реализация интерфейса Stage над одной функцией)."""
    def __init__(self, spec: StageSpec) -> None
```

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

### 2.18 `core/pipeline/session.py`

```python
class Session:
    def __init__(self, config: Config, *, state: SessionState | None = None) -> None
    @property
    def state(self) -> SessionState: ...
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

`core/pipeline/stages/__init__.py`:

```python
PARAMS_MODELS: dict[StageId, type[BaseModel]]
def collect_specs() -> dict[StageId, StageSpec]: ...
```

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
class SelectionRule(StrEnum):
    MAX_PVALUE = "max_pvalue"
    MIN_STATISTIC = "min_statistic"
    MANUAL = "manual"

def build_table(results: dict[DistributionId, list[CriteriaResult]]) -> ComparisonTable: ...

def select_best(table: ComparisonTable,
                rule: SelectionRule = SelectionRule.MAX_PVALUE) -> DistributionId | None:
    """max p-value среди применимых, tie-break по min статистике."""
```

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
