# Test Report

**Summary:** 83/104 passed, 21 failed

## Errors

### tests/unit/test_s6_s7_s8_theoretical.py::test_theoretical_cdf_is_monotone ERROR in setup

```python
tests\unit\test_s6_s7_s8_theoretical.py:27: in normal_fit
    return fit_family(get_family(DistributionId.NORMAL),
core\distributions\fitting.py:217: in fit_family
    loglik = -float(nllf) if nllf is not None and np.isfinite(nllf) else None
                                                  ^^^^^^^^^^^^^^^^^
E   TypeError: ufunc 'isfinite' not supported for the input types, and the inputs could not be safely coerced to any supported types according to the casting rule ''safe''
```

### tests/unit/test_s6_s7_s8_theoretical.py::test_interval_probs_sum_to_one ERROR in setup

```python
tests\unit\test_s6_s7_s8_theoretical.py:27: in normal_fit
    return fit_family(get_family(DistributionId.NORMAL),
core\distributions\fitting.py:217: in fit_family
    loglik = -float(nllf) if nllf is not None and np.isfinite(nllf) else None
                                                  ^^^^^^^^^^^^^^^^^
E   TypeError: ufunc 'isfinite' not supported for the input types, and the inputs could not be safely coerced to any supported types according to the casting rule ''safe''
```

### tests/unit/test_s6_s7_s8_theoretical.py::test_expected_freqs_preserves_total ERROR in setup

```python
tests\unit\test_s6_s7_s8_theoretical.py:27: in normal_fit
    return fit_family(get_family(DistributionId.NORMAL),
core\distributions\fitting.py:217: in fit_family
    loglik = -float(nllf) if nllf is not None and np.isfinite(nllf) else None
                                                  ^^^^^^^^^^^^^^^^^
E   TypeError: ufunc 'isfinite' not supported for the input types, and the inputs could not be safely coerced to any supported types according to the casting rule ''safe''
```

## Failures

### tests/unit/test_criteria_kolmogorov.py::test_kolmogorov_matches_scipy FAILED

```python
tests\unit\test_criteria_kolmogorov.py:27: in test_kolmogorov_matches_scipy
    estimates = fit_family(family, values, config=Config(seed=42))
                ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
core\distributions\fitting.py:217: in fit_family
    loglik = -float(nllf) if nllf is not None and np.isfinite(nllf) else None
                                                  ^^^^^^^^^^^^^^^^^
E   TypeError: ufunc 'isfinite' not supported for the input types, and the inputs could not be safely coerced to any supported types according to the casting rule ''safe''
```

### tests/unit/test_criteria_kolmogorov.py::test_kolmogorov_warns_about_estimated_params FAILED

```python
tests\unit\test_criteria_kolmogorov.py:47: in test_kolmogorov_warns_about_estimated_params
    estimates = fit_family(family, values, config=Config(seed=42))
                ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
core\distributions\fitting.py:217: in fit_family
    loglik = -float(nllf) if nllf is not None and np.isfinite(nllf) else None
                                                  ^^^^^^^^^^^^^^^^^
E   TypeError: ufunc 'isfinite' not supported for the input types, and the inputs could not be safely coerced to any supported types according to the casting rule ''safe''
```

### tests/unit/test_discrete_handling.py::test_s3_stepwise_edf_for_discrete FAILED

```python
core\distributions\fitting.py:201: in fit_family
    result = _call_scipy_fit(dist, data, bounds, config)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
core\distributions\fitting.py:137: in _call_scipy_fit
    return stats.fit(dist, values, bounds=bounds, optimizer=optimizer)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\scipy\stats\_fit.py:640: in fit
    combined = _combine_bounds(name, user_bound, param_domain, integral)
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\scipy\stats\_fit.py:37: in _combine_bounds
    raise ValueError(message)
E   ValueError: The intersection of user-provided bounds for `mu` and the domain of the distribution is not finite. Please provide finite bounds for shape `mu` in `bounds`.

The above exception was the direct cause of the following exception:
tests\unit\test_discrete_handling.py:52: in test_s3_stepwise_edf_for_discrete
    state = _prepared_discrete(make_state, sample_poisson(120, 31))
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
tests\unit\test_discrete_handling.py:41: in _prepared_discrete
    DistributionId.POISSON: fit_family(family,
core\distributions\fitting.py:204: in fit_family
    raise RuntimeError(
E   RuntimeError: подгонка <DistributionId.POISSON: 'poisson'> не удалась: The intersection of user-provided bounds for `mu` and the domain of the distribution is not finite. Please provide finite bounds for shape `mu` in `bounds`.
```

### tests/unit/test_discrete_handling.py::test_s6_uses_step_cdf_for_discrete FAILED

```python
core\distributions\fitting.py:201: in fit_family
    result = _call_scipy_fit(dist, data, bounds, config)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
core\distributions\fitting.py:137: in _call_scipy_fit
    return stats.fit(dist, values, bounds=bounds, optimizer=optimizer)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\scipy\stats\_fit.py:640: in fit
    combined = _combine_bounds(name, user_bound, param_domain, integral)
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\scipy\stats\_fit.py:37: in _combine_bounds
    raise ValueError(message)
E   ValueError: The intersection of user-provided bounds for `mu` and the domain of the distribution is not finite. Please provide finite bounds for shape `mu` in `bounds`.

The above exception was the direct cause of the following exception:
tests\unit\test_discrete_handling.py:65: in test_s6_uses_step_cdf_for_discrete
    state = _prepared_discrete(make_state, sample_poisson(120, 32))
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
tests\unit\test_discrete_handling.py:41: in _prepared_discrete
    DistributionId.POISSON: fit_family(family,
core\distributions\fitting.py:204: in fit_family
    raise RuntimeError(
E   RuntimeError: подгонка <DistributionId.POISSON: 'poisson'> не удалась: The intersection of user-provided bounds for `mu` and the domain of the distribution is not finite. Please provide finite bounds for shape `mu` in `bounds`.
```

### tests/unit/test_discrete_handling.py::test_s7_uses_discrete_probs FAILED

```python
core\distributions\fitting.py:201: in fit_family
    result = _call_scipy_fit(dist, data, bounds, config)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
core\distributions\fitting.py:137: in _call_scipy_fit
    return stats.fit(dist, values, bounds=bounds, optimizer=optimizer)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\scipy\stats\_fit.py:640: in fit
    combined = _combine_bounds(name, user_bound, param_domain, integral)
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\scipy\stats\_fit.py:37: in _combine_bounds
    raise ValueError(message)
E   ValueError: The intersection of user-provided bounds for `mu` and the domain of the distribution is not finite. Please provide finite bounds for shape `mu` in `bounds`.

The above exception was the direct cause of the following exception:
tests\unit\test_discrete_handling.py:79: in test_s7_uses_discrete_probs
    state = _prepared_discrete(make_state, sample_poisson(120, 33))
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
tests\unit\test_discrete_handling.py:41: in _prepared_discrete
    DistributionId.POISSON: fit_family(family,
core\distributions\fitting.py:204: in fit_family
    raise RuntimeError(
E   RuntimeError: подгонка <DistributionId.POISSON: 'poisson'> не удалась: The intersection of user-provided bounds for `mu` and the domain of the distribution is not finite. Please provide finite bounds for shape `mu` in `bounds`.
```

### tests/unit/test_discrete_handling.py::test_ks_not_applicable_for_discrete FAILED

```python
core\distributions\fitting.py:201: in fit_family
    result = _call_scipy_fit(dist, data, bounds, config)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
core\distributions\fitting.py:137: in _call_scipy_fit
    return stats.fit(dist, values, bounds=bounds, optimizer=optimizer)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\scipy\stats\_fit.py:640: in fit
    combined = _combine_bounds(name, user_bound, param_domain, integral)
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\scipy\stats\_fit.py:37: in _combine_bounds
    raise ValueError(message)
E   ValueError: The intersection of user-provided bounds for `mu` and the domain of the distribution is not finite. Please provide finite bounds for shape `mu` in `bounds`.

The above exception was the direct cause of the following exception:
tests\unit\test_discrete_handling.py:93: in test_ks_not_applicable_for_discrete
    state = _prepared_discrete(make_state, sample_poisson(120, 34))
            ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
tests\unit\test_discrete_handling.py:41: in _prepared_discrete
    DistributionId.POISSON: fit_family(family,
core\distributions\fitting.py:204: in fit_family
    raise RuntimeError(
E   RuntimeError: подгонка <DistributionId.POISSON: 'poisson'> не удалась: The intersection of user-provided bounds for `mu` and the domain of the distribution is not finite. Please provide finite bounds for shape `mu` in `bounds`.
```

### tests/unit/test_s1_data_input.py::test_validate_context_accepts_valid_and_rejects_bad_bounds FAILED

```python
tests\unit\test_s1_data_input.py:125: in test_validate_context_accepts_valid_and_rejects_bad_bounds
    bad = DataContext(lower_bound=5.0, upper_bound=1.0)
          ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E   pydantic_core._pydantic_core.ValidationError: 1 validation error for DataContext
E     Value error, lower_bound должен быть меньше upper_bound [type=value_error, input_value={'lower_bound': 5.0, 'upper_bound': 1.0}, input_type=dict]
E       For further information visit https://errors.pydantic.dev/2.14/v/value_error
```

### tests/unit/test_s5_fitting_all_families.py::test_normal_recovers_moments FAILED

```python
tests\unit\test_s5_fitting_all_families.py:29: in test_normal_recovers_moments
    estimates = fit_family(get_family(DistributionId.NORMAL),
core\distributions\fitting.py:217: in fit_family
    loglik = -float(nllf) if nllf is not None and np.isfinite(nllf) else None
                                                  ^^^^^^^^^^^^^^^^^
E   TypeError: ufunc 'isfinite' not supported for the input types, and the inputs could not be safely coerced to any supported types according to the casting rule ''safe''
```

### tests/unit/test_s5_fitting_all_families.py::test_exponential_scale_is_inverse_rate FAILED

```python
tests\unit\test_s5_fitting_all_families.py:42: in test_exponential_scale_is_inverse_rate
    estimates = fit_family(get_family(DistributionId.EXPONENTIAL),
core\distributions\fitting.py:217: in fit_family
    loglik = -float(nllf) if nllf is not None and np.isfinite(nllf) else None
                                                  ^^^^^^^^^^^^^^^^^
E   TypeError: ufunc 'isfinite' not supported for the input types, and the inputs could not be safely coerced to any supported types according to the casting rule ''safe''
```

### tests/unit/test_s5_fitting_all_families.py::test_poisson_recovers_lambda FAILED

```python
core\distributions\fitting.py:201: in fit_family
    result = _call_scipy_fit(dist, data, bounds, config)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
core\distributions\fitting.py:137: in _call_scipy_fit
    return stats.fit(dist, values, bounds=bounds, optimizer=optimizer)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\scipy\stats\_fit.py:640: in fit
    combined = _combine_bounds(name, user_bound, param_domain, integral)
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\scipy\stats\_fit.py:37: in _combine_bounds
    raise ValueError(message)
E   ValueError: The intersection of user-provided bounds for `mu` and the domain of the distribution is not finite. Please provide finite bounds for shape `mu` in `bounds`.

The above exception was the direct cause of the following exception:
tests\unit\test_s5_fitting_all_families.py:53: in test_poisson_recovers_lambda
    estimates = fit_family(get_family(DistributionId.POISSON),
core\distributions\fitting.py:204: in fit_family
    raise RuntimeError(
E   RuntimeError: подгонка <DistributionId.POISSON: 'poisson'> не удалась: The intersection of user-provided bounds for `mu` and the domain of the distribution is not finite. Please provide finite bounds for shape `mu` in `bounds`.
```

### tests/unit/test_s5_fitting_all_families.py::test_gamma_recovers_shape FAILED

```python
core\distributions\fitting.py:201: in fit_family
    result = _call_scipy_fit(dist, data, bounds, config)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
core\distributions\fitting.py:137: in _call_scipy_fit
    return stats.fit(dist, values, bounds=bounds, optimizer=optimizer)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\scipy\stats\_fit.py:640: in fit
    combined = _combine_bounds(name, user_bound, param_domain, integral)
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\scipy\stats\_fit.py:37: in _combine_bounds
    raise ValueError(message)
E   ValueError: The intersection of user-provided bounds for `a` and the domain of the distribution is not finite. Please provide finite bounds for shape `a` in `bounds`.

The above exception was the direct cause of the following exception:
tests\unit\test_s5_fitting_all_families.py:63: in test_gamma_recovers_shape
    estimates = fit_family(get_family(DistributionId.GAMMA),
core\distributions\fitting.py:204: in fit_family
    raise RuntimeError(
E   RuntimeError: подгонка <DistributionId.GAMMA: 'gamma'> не удалась: The intersection of user-provided bounds for `a` and the domain of the distribution is not finite. Please provide finite bounds for shape `a` in `bounds`.
```

### tests/unit/test_s5_fitting_all_families.py::test_binomial_infers_n_with_warning FAILED

```python
tests\unit\test_s5_fitting_all_families.py:77: in test_binomial_infers_n_with_warning
    estimates = fit_family(get_family(DistributionId.BINOMIAL),
core\distributions\fitting.py:217: in fit_family
    loglik = -float(nllf) if nllf is not None and np.isfinite(nllf) else None
                                                  ^^^^^^^^^^^^^^^^^
E   TypeError: ufunc 'isfinite' not supported for the input types, and the inputs could not be safely coerced to any supported types according to the casting rule ''safe''
```

### tests/unit/test_s5_fitting_all_families.py::test_binomial_respects_config_n FAILED

```python
tests\unit\test_s5_fitting_all_families.py:96: in test_binomial_respects_config_n
    estimates = fit_family(get_family(DistributionId.BINOMIAL),
core\distributions\fitting.py:217: in fit_family
    loglik = -float(nllf) if nllf is not None and np.isfinite(nllf) else None
                                                  ^^^^^^^^^^^^^^^^^
E   TypeError: ufunc 'isfinite' not supported for the input types, and the inputs could not be safely coerced to any supported types according to the casting rule ''safe''
```

### tests/unit/test_s5_fitting_all_families.py::test_maxwell_fits_successfully FAILED

```python
tests\unit\test_s5_fitting_all_families.py:107: in test_maxwell_fits_successfully
    values = np.random.default_rng(8).maxwell(1.0, 200)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
E   AttributeError: 'numpy.random._generator.Generator' object has no attribute 'maxwell'
```

### tests/unit/test_s5_fitting_all_families.py::test_fisher_and_chi2_carry_warnings FAILED

```python
core\distributions\fitting.py:201: in fit_family
    result = _call_scipy_fit(dist, data, bounds, config)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
core\distributions\fitting.py:137: in _call_scipy_fit
    return stats.fit(dist, values, bounds=bounds, optimizer=optimizer)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\scipy\stats\_fit.py:640: in fit
    combined = _combine_bounds(name, user_bound, param_domain, integral)
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\scipy\stats\_fit.py:37: in _combine_bounds
    raise ValueError(message)
E   ValueError: The intersection of user-provided bounds for `dfn` and the domain of the distribution is not finite. Please provide finite bounds for shape `dfn` in `bounds`.

The above exception was the direct cause of the following exception:
tests\unit\test_s5_fitting_all_families.py:121: in test_fisher_and_chi2_carry_warnings
    fisher = fit_family(get_family(DistributionId.FISHER),
core\distributions\fitting.py:204: in fit_family
    raise RuntimeError(
E   RuntimeError: подгонка <DistributionId.FISHER: 'fisher'> не удалась: The intersection of user-provided bounds for `dfn` and the domain of the distribution is not finite. Please provide finite bounds for shape `dfn` in `bounds`.
```

### tests/unit/test_s5_fitting_all_families.py::test_fit_all_covers_requested_families FAILED

```python
tests\unit\test_s5_fitting_all_families.py:142: in test_fit_all_covers_requested_families
    estimates = fit_all(families, sample_normal(150, 10), config=config)
                ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
core\distributions\fitting.py:256: in fit_all
    estimates[family.id] = fit_family(family,
core\distributions\fitting.py:217: in fit_family
    loglik = -float(nllf) if nllf is not None and np.isfinite(nllf) else None
                                                  ^^^^^^^^^^^^^^^^^
E   TypeError: ufunc 'isfinite' not supported for the input types, and the inputs could not be safely coerced to any supported types according to the casting rule ''safe''
```

### tests/unit/test_s6_s7_s8_theoretical.py::test_step_cdf_for_discrete FAILED

```python
core\distributions\fitting.py:201: in fit_family
    result = _call_scipy_fit(dist, data, bounds, config)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
core\distributions\fitting.py:137: in _call_scipy_fit
    return stats.fit(dist, values, bounds=bounds, optimizer=optimizer)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\scipy\stats\_fit.py:640: in fit
    combined = _combine_bounds(name, user_bound, param_domain, integral)
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\scipy\stats\_fit.py:37: in _combine_bounds
    raise ValueError(message)
E   ValueError: The intersection of user-provided bounds for `mu` and the domain of the distribution is not finite. Please provide finite bounds for shape `mu` in `bounds`.

The above exception was the direct cause of the following exception:
tests\unit\test_s6_s7_s8_theoretical.py:58: in test_step_cdf_for_discrete
    estimates = fit_family(family,
core\distributions\fitting.py:204: in fit_family
    raise RuntimeError(
E   RuntimeError: подгонка <DistributionId.POISSON: 'poisson'> не удалась: The intersection of user-provided bounds for `mu` and the domain of the distribution is not finite. Please provide finite bounds for shape `mu` in `bounds`.
```

### tests/unit/test_s6_s7_s8_theoretical.py::test_discrete_probs_match_pmf FAILED

```python
core\distributions\fitting.py:201: in fit_family
    result = _call_scipy_fit(dist, data, bounds, config)
             ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
core\distributions\fitting.py:137: in _call_scipy_fit
    return stats.fit(dist, values, bounds=bounds, optimizer=optimizer)
           ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\scipy\stats\_fit.py:640: in fit
    combined = _combine_bounds(name, user_bound, param_domain, integral)
               ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
.venv\Lib\site-packages\scipy\stats\_fit.py:37: in _combine_bounds
    raise ValueError(message)
E   ValueError: The intersection of user-provided bounds for `mu` and the domain of the distribution is not finite. Please provide finite bounds for shape `mu` in `bounds`.

The above exception was the direct cause of the following exception:
tests\unit\test_s6_s7_s8_theoretical.py:74: in test_discrete_probs_match_pmf
    estimates = fit_family(family,
core\distributions\fitting.py:204: in fit_family
    raise RuntimeError(
E   RuntimeError: подгонка <DistributionId.POISSON: 'poisson'> не удалась: The intersection of user-provided bounds for `mu` and the domain of the distribution is not finite. Please provide finite bounds for shape `mu` in `bounds`.
```
