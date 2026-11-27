мой вайбкод (делал только первичный анализ требования задания и немного орекстрировал, а так все делал deepseek flash 1017 & claude sonnet 5.5)

# Условия задачи
- Разработать программу обработки и визуализации эмпирических данных, построения эмпирической функции распределения, а также подбора теоретического закона распределения случайной величины из набора известных законов по критериям согласия и определения наиболее подходящего закона.

> **Только UI_BETA работает корректно как графический интерфейс. Само задание покрыто на 90 процентов**

## Эталонный сценарий (Use-case)

# РАБОТАЕТ ТОЛЬКО UI-BETA (КОРРЕКТНО)
---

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

## Обязательные свойства для приёмки

---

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