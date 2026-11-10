# 1. Дерево файлов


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
    distributions.py     # DistributionFamily, ParameterEstimates, TheoreticalCDF, TheoreticalProbs, TheoreticalFreqs
    criteria.py          # CriteriaSettings, CriteriaResult, ComparisonRow, ComparisonTable
    control.py           # FieldSpec, ControlPoint
    results.py           # StageError, Artifact, StageResult
    session.py           # SessionState
    report.py            # ReportSection, Report
  pipeline/
    __init__.py
    graph.py             # DEPENDENCIES, downstream/upstream, ORDER
    hashing.py           # canonical_json, compute_params_hash, compute_input_hash
    stage.py             # StageFn, Stage (Protocol), StageSpec, FunctionStage
    registry.py          # STAGES, STAGE_SPECS, get_stage, register
    invalidation.py      # invalidate_from, can_reuse, reset_stale
    session.py           # Session
    stages/
      __init__.py        # PARAMS_MODELS, collect_specs()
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
    families.py          # FAMILIES, get_family, families_of, scipy_dist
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
    comparison.py        # build_table, select_best
  io/
    __init__.py
    loaders.py           # load_csv/load_json/load_list/load_ndarray/load_any
    serialization.py     # dump_session/load_session/save/read/to_jsonable
    validators.py        # validate_dataset, validate_context
  report/
    __init__.py          # export
    builder.py           # build_report
    json_report.py       # render_json
    markdown_report.py   # render_markdown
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
config.example.json
data.example.csv
```

# 2. Публичный API по файлам


Соглашения о outputs по стадиям (контракт для UI)


| Stage | ключи StageResult.outputs                            |
| ----- | ---------------------------------------------------- |
| S0    | config                                               |
| S1    | dataset, context, validation                         |
| S2    | variation, binning                                   |
| S3    | edf, histogram                                       |
| S4    | candidates, selected, heuristics                     |
| S5    | estimates (dict[DistributionId, ParameterEstimates]) |
| S6    | cdf                                                  |
| S7    | probs                                                |
| S8    | freqs                                                |
| S9    | results (dict[DistributionId, list[CriteriaResult]]) |
| S10   | comparison, selected, rationale                      |
| S11   | report, paths                                        |



Во всех outputs/artifacts допускаются только JSON-нативные значения (numpy → python конвертируется внутри стадии).