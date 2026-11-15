# Test Report

**Summary:** 103/106 passed, 3 failed

## Failures

### tests/unit/test_s5_fitting_all_families.py::test_exponential_scale_is_inverse_rate FAILED

```python
tests\unit\test_s5_fitting_all_families.py:48: in test_exponential_scale_is_inverse_rate
    assert estimates.params["scale"] == pytest.approx(1.0 / 1.5, rel=0.25)
E   assert 1.0 == 0.6666666666666666 ± 0.166667
E     
E     comparison failed
E     Obtained: 1.0
E     Expected: 0.6666666666666666 ± 0.166667
```

### tests/unit/test_s5_fitting_all_families.py::test_gamma_recovers_shape FAILED

```python
tests\unit\test_s5_fitting_all_families.py:69: in test_gamma_recovers_shape
    assert estimates.params["scale"] == pytest.approx(0.5, rel=0.4)
E   assert 1.0 == 0.5 ± 0.2
E     
E     comparison failed
E     Obtained: 1.0
E     Expected: 0.5 ± 0.2
```

### tests/unit/test_s5_fitting_all_families.py::test_fit_all_covers_requested_families FAILED

```python
tests\unit\test_s5_fitting_all_families.py:151: in test_fit_all_covers_requested_families
    assert all(item.success for item in estimates.values())
E   assert False
E    +  where False = all(<generator object test_fit_all_covers_requested_families.<locals>.<genexpr> at 0x000001FCA787B280>)
```
