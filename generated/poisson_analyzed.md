# Статистический анализ

- Сессия: `25c281d573b648688a3e4406311f731a`
- Сформирован: 2026-11-27T12:45:20.540626+00:00
- Выбранный закон: **poisson**

## Контекст
_Тип величины, единицы, ограничения и настройки расчётов._

```json
{
  "variable_type": "discrete",
  "variable_name": null,
  "units": null,
  "lower_bound": null,
  "upper_bound": null,
  "integer_only": null,
  "prior_families": [],
  "prior_notes": "",
  "source_description": "",
  "computation": {
    "binning_rule": "sturges",
    "manual_bin_edges": null,
    "max_bins": 50,
    "min_expected": 5.0,
    "alpha": 0.05,
    "yastremsky_theta": 0.5,
    "binomial_n": null,
    "ks_lilliefors": false,
    "ks_min_n": 20,
    "min_bins_for_chi2": 3,
    "min_sample_size": 8,
    "outlier_z": null
  }
}
```

## Данные
_Объём выборки, пропуски, границы и выборочные характеристики._

```json
{
  "n_total": 1000,
  "n_used": 1000,
  "n_missing": 0,
  "n_outliers": 0,
  "n_non_integer": 0,
  "n_negative": 0,
  "min_value": 0.0,
  "max_value": 11.0,
  "issues": [],
  "warnings": [],
  "name": "data",
  "source": "list",
  "source_path": null,
  "n": 1000,
  "missing_count": 0,
  "min": 0.0,
  "max": 11.0,
  "mean": 4.072,
  "std": 2.0945651585002563,
  "variance": 4.387203203203203,
  "median": 4.0,
  "mode": 3.0,
  "skewness": 0.5508715675600088,
  "kurtosis": 0.16292658832464202,
  "n_unique": 12,
  "discrete": true
}
```

## Гистограмма и ЭФР
_Интервалы, частоты, плотности и узлы эмпирической функции._

```json
{
  "histogram": {
    "bin_edges": [
      0.0,
      1.0,
      2.0,
      3.0,
      4.0,
      5.0,
      6.0,
      7.0,
      8.0,
      9.0,
      10.0,
      11.0
    ],
    "counts": [
      15,
      83,
      140,
      195,
      182,
      149,
      116,
      56,
      32,
      17,
      15
    ],
    "density": [
      0.015,
      0.083,
      0.14,
      0.195,
      0.182,
      0.149,
      0.116,
      0.056,
      0.032,
      0.017,
      0.015
    ],
    "widths": [
      1.0,
      1.0,
      1.0,
      1.0,
      1.0,
      1.0,
      1.0,
      1.0,
      1.0,
      1.0,
      1.0
    ],
    "total": 1000,
    "rule": "sturges",
    "relative": false
  },
  "edf": {
    "x": [
      0.0,
      1.0,
      2.0,
      3.0,
      4.0,
      5.0,
      6.0,
      7.0,
      8.0,
      9.0,
      10.0,
      11.0
    ],
    "cdf": [
      0.015,
      0.098,
      0.238,
      0.433,
      0.615,
      0.764,
      0.88,
      0.936,
      0.968,
      0.985,
      0.996,
      1.0
    ],
    "stepwise": true,
    "total": 1000
  }
}
```

## Кандидаты
_Законы-кандидаты с баллами эвристик и причинами отбора._

| Закон | Тип | Балл | Включён | Причины |
| --- | --- | --- | --- | --- |
| poisson | discrete | 0.9677 | да | индекс дисперсии \|var-mean\|/mean = 0.08 (для Пуассона ≈ 0) |
| normal | continuous | 0.8259 | да | контекст указывает на дискретную величину; асимметрия 0.55, эксцесс 0.16 (для нормального ≈ 0) |
| gamma | continuous | 0.7500 | да | контекст указывает на дискретную величину; асимметрия 0.55, CV 0.51 (гамма гибка по форме) |
| exponential | continuous | 0.6077 | да | контекст указывает на дискретную величину; коэффициент вариации 0.51 (для показательного ≈ 1) |
| chi2 | continuous | 0.6000 | да | контекст указывает на дискретную величину; правосторонняя асимметрия 0.55, CV 0.51 |
| maxwell | continuous | 0.5928 | да | контекст указывает на дискретную величину; коэффициент вариации 0.51 (для Максвелла ≈ 0.42) |
| binomial | discrete | 0.1500 | нет | var >= mean: биномиальный закон маловероятен |
| fisher | continuous | 0.1000 | нет | контекст указывает на дискретную величину; закон отношения дисперсий: как модель сырых наблюдений почти не используется |

## Параметры
_Оценки параметров по законам (scipy.stats.fit)._

| Закон | Параметры | loglik | Оценено | Успех | Предупреждения |
| --- | --- | --- | --- | --- | --- |
| poisson | mu=4.072, loc=0 | — | 2 | да | — |
| binomial | n=11, p=0.370182, loc=0 | — | 2 | да | binom_n_required: для биномиального закона требуется n (config.computation.binomial_n или int(max(values))); binom_n_inferred: n биномиального закона не задано, принято n = int(max(values)) = 11 |
| normal | loc=4.072, scale=2.09352 | -2157.78 | 2 | да | — |
| exponential | loc=0, scale=4.072 | -2404.13 | 1 | да | — |
| maxwell | loc=0, scale=2.65681 | — | 1 | да | — |

## Критерии согласия
_Результаты критериев и таблица сравнения законов._

| Закон | Применим | max p-value | min статистика | Решение | Ранг | Предупреждения |
| --- | --- | --- | --- | --- | --- | --- |
| poisson | да | 0.141005 | 0.998299 | accept | 1 | expected_rescaled: ожидаемые частоты масштабированы к сумме наблюдаемых (998.937 → 1000); ks_discrete_not_applicable: классический критерий KS неприменим к дискретным законам; romanovsky_threshold: \|R\| < 3: гипотеза не отвергается; yastremsky_threshold: I < 3: гипотеза не отвергается; yastremsky_theta: использовано θ = 0.5 |
| poisson | да | 0.141005 | 0.998299 | accept | 2 | expected_rescaled: ожидаемые частоты масштабированы к сумме наблюдаемых (998.937 → 1000); ks_discrete_not_applicable: классический критерий KS неприменим к дискретным законам; romanovsky_threshold: \|R\| < 3: гипотеза не отвергается; yastremsky_threshold: I < 3: гипотеза не отвергается; yastremsky_theta: использовано θ = 0.5 |
| normal | да | 6.64281e-15 | 0.128718 | reject | 3 | expected_rescaled: ожидаемые частоты масштабированы к сумме наблюдаемых (973.648 → 1000); ks_pvalue_biased_estimated_params: параметры оценены по выборке (m=2): p-value KS смещён; ks_lilliefors_not_applied: поправка Лиллиефорса не применена; romanovsky_threshold: \|R\| < 3: гипотеза не отвергается; yastremsky_threshold: I < 3: гипотеза не отвергается; yastremsky_theta: использовано θ = 0.5 |
| normal | да | 6.64281e-15 | 0.128718 | reject | 4 | expected_rescaled: ожидаемые частоты масштабированы к сумме наблюдаемых (973.648 → 1000); ks_pvalue_biased_estimated_params: параметры оценены по выборке (m=2): p-value KS смещён; ks_lilliefors_not_applied: поправка Лиллиефорса не применена; romanovsky_threshold: \|R\| < 3: гипотеза не отвергается; yastremsky_threshold: I < 3: гипотеза не отвергается; yastremsky_theta: использовано θ = 0.5 |
| maxwell | да | 5.84839e-16 | 0.16807 | reject | 5 | expected_rescaled: ожидаемые частоты масштабированы к сумме наблюдаемых (999.339 → 1000); ks_pvalue_biased_estimated_params: параметры оценены по выборке (m=1): p-value KS смещён; romanovsky_threshold: \|R\| < 3: гипотеза не отвергается; yastremsky_threshold: I < 3: гипотеза не отвергается; yastremsky_theta: использовано θ = 0.5 |
| maxwell | да | 5.84839e-16 | 0.16807 | reject | 6 | expected_rescaled: ожидаемые частоты масштабированы к сумме наблюдаемых (999.339 → 1000); ks_pvalue_biased_estimated_params: параметры оценены по выборке (m=1): p-value KS смещён; romanovsky_threshold: \|R\| < 3: гипотеза не отвергается; yastremsky_threshold: I < 3: гипотеза не отвергается; yastremsky_theta: использовано θ = 0.5 |
| binomial | да | 1.80922e-43 | 55.6391 | reject | 7 | ks_discrete_not_applicable: классический критерий KS неприменим к дискретным законам; romanovsky_threshold: \|R\| < 3: гипотеза не отвергается; yastremsky_threshold: I < 3: гипотеза не отвергается; yastremsky_theta: использовано θ = 0.5 |
| binomial | да | 1.80922e-43 | 55.6391 | reject | 8 | ks_discrete_not_applicable: классический критерий KS неприменим к дискретным законам; romanovsky_threshold: \|R\| < 3: гипотеза не отвергается; yastremsky_threshold: I < 3: гипотеза не отвергается; yastremsky_theta: использовано θ = 0.5 |
| exponential | да | 5.12393e-75 | 0.290083 | reject | 9 | expected_rescaled: ожидаемые частоты масштабированы к сумме наблюдаемых (932.887 → 1000); ks_pvalue_biased_estimated_params: параметры оценены по выборке (m=1): p-value KS смещён; ks_lilliefors_not_applied: поправка Лиллиефорса не применена; romanovsky_threshold: \|R\| < 3: гипотеза не отвергается; yastremsky_threshold: I < 3: гипотеза не отвергается; yastremsky_theta: использовано θ = 0.5 |
| exponential | да | 5.12393e-75 | 0.290083 | reject | 10 | expected_rescaled: ожидаемые частоты масштабированы к сумме наблюдаемых (932.887 → 1000); ks_pvalue_biased_estimated_params: параметры оценены по выборке (m=1): p-value KS смещён; ks_lilliefors_not_applied: поправка Лиллиефорса не применена; romanovsky_threshold: \|R\| < 3: гипотеза не отвергается; yastremsky_threshold: I < 3: гипотеза не отвергается; yastremsky_theta: использовано θ = 0.5 |

**Подробности по критериям**

- **poisson / pearson**: статистика 12.235423522928878, p-value 0.14100491524625486, решение `accept`
- **poisson / romanovsky**: статистика 1.0588558807322195, p-value —, решение `accept`
- **poisson / yastremsky**: статистика 0.9982988980866755, p-value —, решение `accept`
- **poisson / pearson**: статистика 12.235423522928878, p-value 0.14100491524625486, решение `accept`
- **poisson / romanovsky**: статистика 1.0588558807322195, p-value —, решение `accept`
- **poisson / yastremsky**: статистика 0.9982988980866755, p-value —, решение `accept`
- **normal / pearson**: статистика 89.38923178134907, p-value 1.6514063196815672e-16, решение `reject`
- **normal / kolmogorov**: статистика 0.12871766951894503, p-value 6.64280564648749e-15, решение `reject`
- **normal / romanovsky**: статистика 22.019448406093936, p-value —, решение `reject`
- **normal / yastremsky**: статистика 20.597307945337267, p-value —, решение `reject`
- **normal / pearson**: статистика 89.38923178134907, p-value 1.6514063196815672e-16, решение `reject`
- **normal / kolmogorov**: статистика 0.12871766951894503, p-value 6.64280564648749e-15, решение `reject`
- **normal / romanovsky**: статистика 22.019448406093936, p-value —, решение `reject`
- **normal / yastremsky**: статистика 20.597307945337267, p-value —, решение `reject`
- **maxwell / pearson**: статистика 89.50955583786171, p-value 5.848385238282225e-16, решение `reject`
- **maxwell / kolmogorov**: статистика 0.16807004526465674, p-value 3.6778852100725197e-25, решение `reject`
- **maxwell / romanovsky**: статистика 20.377388959465428, p-value —, решение `reject`
- **maxwell / yastremsky**: статистика 19.21198655481852, p-value —, решение `reject`
- **maxwell / pearson**: статистика 89.50955583786171, p-value 5.848385238282225e-16, решение `reject`
- **maxwell / kolmogorov**: статистика 0.16807004526465674, p-value 3.6778852100725197e-25, решение `reject`
- **maxwell / romanovsky**: статистика 20.377388959465428, p-value —, решение `reject`
- **maxwell / yastremsky**: статистика 19.21198655481852, p-value —, решение `reject`
- **binomial / pearson**: статистика 214.18229782579812, p-value 1.8092242751846287e-43, решение `reject`
- **binomial / romanovsky**: статистика 60.0970528451197, p-value —, решение `reject`
- **binomial / yastremsky**: статистика 55.63905946110501, p-value —, решение `reject`
- **binomial / pearson**: статистика 214.18229782579812, p-value 1.8092242751846287e-43, решение `reject`
- **binomial / romanovsky**: статистика 60.0970528451197, p-value —, решение `reject`
- **binomial / yastremsky**: статистика 55.63905946110501, p-value —, решение `reject`
- **exponential / pearson**: статистика 600.3440061792311, p-value 1.7667833235619236e-123, решение `reject`
- **exponential / kolmogorov**: статистика 0.29008331145204636, p-value 5.123929155231087e-75, решение `reject`
- **exponential / romanovsky**: статистика 139.38111892778466, p-value —, решение `reject`
- **exponential / yastremsky**: статистика 132.22853959038164, p-value —, решение `reject`
- **exponential / pearson**: статистика 600.3440061792311, p-value 1.7667833235619236e-123, решение `reject`
- **exponential / kolmogorov**: статистика 0.29008331145204636, p-value 5.123929155231087e-75, решение `reject`
- **exponential / romanovsky**: статистика 139.38111892778466, p-value —, решение `reject`
- **exponential / yastremsky**: статистика 132.22853959038164, p-value —, решение `reject`

## Выбранный закон
_Лучший закон по правилу выбора (CP6)._

poisson

## Обоснование
_Почему выбран этот закон._

выбран poisson: правило: максимум p-value, max p-value = 0.141, min статистика = 0.9983, применимых критериев: 3

## Предупреждения

- S5: binom_n_required: для биномиального закона требуется n (config.computation.binomial_n или int(max(values)))
- S5: binom_n_inferred: n биномиального закона не задано, принято n = int(max(values)) = 11
- S9: poisson/pearson: expected_rescaled: ожидаемые частоты масштабированы к сумме наблюдаемых (998.937 → 1000)
- S9: poisson/kolmogorov: ks_discrete_not_applicable: классический критерий KS неприменим к дискретным законам
- S9: poisson/romanovsky: romanovsky_threshold: |R| < 3: гипотеза не отвергается
- S9: poisson/yastremsky: yastremsky_threshold: I < 3: гипотеза не отвергается
- S9: poisson/yastremsky: yastremsky_theta: использовано θ = 0.5
- S9: binomial/kolmogorov: ks_discrete_not_applicable: классический критерий KS неприменим к дискретным законам
- S9: binomial/romanovsky: romanovsky_threshold: |R| < 3: гипотеза не отвергается
- S9: binomial/yastremsky: yastremsky_threshold: I < 3: гипотеза не отвергается
- S9: binomial/yastremsky: yastremsky_theta: использовано θ = 0.5
- S9: normal/pearson: expected_rescaled: ожидаемые частоты масштабированы к сумме наблюдаемых (973.648 → 1000)
- S9: normal/kolmogorov: ks_pvalue_biased_estimated_params: параметры оценены по выборке (m=2): p-value KS смещён
- S9: normal/kolmogorov: ks_lilliefors_not_applied: поправка Лиллиефорса не применена
- S9: normal/romanovsky: romanovsky_threshold: |R| < 3: гипотеза не отвергается
- S9: normal/yastremsky: yastremsky_threshold: I < 3: гипотеза не отвергается
- S9: normal/yastremsky: yastremsky_theta: использовано θ = 0.5
- S9: exponential/pearson: expected_rescaled: ожидаемые частоты масштабированы к сумме наблюдаемых (932.887 → 1000)
- S9: exponential/kolmogorov: ks_pvalue_biased_estimated_params: параметры оценены по выборке (m=1): p-value KS смещён
- S9: exponential/kolmogorov: ks_lilliefors_not_applied: поправка Лиллиефорса не применена
- S9: exponential/romanovsky: romanovsky_threshold: |R| < 3: гипотеза не отвергается
- S9: exponential/yastremsky: yastremsky_threshold: I < 3: гипотеза не отвергается
- S9: exponential/yastremsky: yastremsky_theta: использовано θ = 0.5
- S9: maxwell/pearson: expected_rescaled: ожидаемые частоты масштабированы к сумме наблюдаемых (999.339 → 1000)
- S9: maxwell/kolmogorov: ks_pvalue_biased_estimated_params: параметры оценены по выборке (m=1): p-value KS смещён
- S9: maxwell/romanovsky: romanovsky_threshold: |R| < 3: гипотеза не отвергается
- S9: maxwell/yastremsky: yastremsky_threshold: I < 3: гипотеза не отвергается
- S9: maxwell/yastremsky: yastremsky_theta: использовано θ = 0.5
- S11: ignored_fields: ["best", "rationale", "rule"]
