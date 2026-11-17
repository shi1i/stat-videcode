# Test Report

**Summary:** 19/22 passed, 3 failed

## Failures

### tests/invalidation/test_rerun_general.py::test_input_hash_changes_when_alpha_changes FAILED

```python
tests\invalidation\test_rerun_general.py:72: in test_input_hash_changes_when_alpha_changes
    assert state_after.results[StageId.S10].input_hash != s10_before
E   AssertionError: assert '3aa047fec21bd638399f38ba4a776362c73513396efa35d05e532db30a19f6e8' != '3aa047fec21bd638399f38ba4a776362c73513396efa35d05e532db30a19f6e8'
E    +  where '3aa047fec21bd638399f38ba4a776362c73513396efa35d05e532db30a19f6e8' = StageResult(stage_id=<StageId.S10: 'S10'>, status=<StageStatus.STALE: 'stale'>, outputs={}, control_point=ControlPoint...ale': ''}, timestamp=datetime.datetime(2026, 11, 17, 14, 2, 5, 161351, tzinfo=datetime.timezone.utc), duration_ms=None).input_hash
```

### tests/invalidation/test_rerun_s9_keep_downstream.py::test_rerun_s9_unchanged_reuses_downstream FAILED

```python
tests\invalidation\test_rerun_s9_keep_downstream.py:23: in test_rerun_s9_unchanged_reuses_downstream
    assert completed_session.status(stage_id) is StageStatus.DONE, stage_id
E   AssertionError: S10
E   assert <StageStatus.STALE: 'stale'> is <StageStatus.DONE: 'done'>
E    +  where <StageStatus.STALE: 'stale'> = status(<StageId.S10: 'S10'>)
E    +    where status = <core.pipeline.session.Session object at 0x000002C16CE1A2A0>.status
E    +  and   <StageStatus.DONE: 'done'> = StageStatus.DONE
```

### tests/invalidation/test_rerun_s9_keep_downstream.py::test_rerun_s9_changed_alpha_invalidates_downstream FAILED

```python
tests\invalidation\test_rerun_s9_keep_downstream.py:49: in test_rerun_s9_changed_alpha_invalidates_downstream
    assert state_after.results[StageId.S10].input_hash != hash_before
E   AssertionError: assert '3aa047fec21bd638399f38ba4a776362c73513396efa35d05e532db30a19f6e8' != '3aa047fec21bd638399f38ba4a776362c73513396efa35d05e532db30a19f6e8'
E    +  where '3aa047fec21bd638399f38ba4a776362c73513396efa35d05e532db30a19f6e8' = StageResult(stage_id=<StageId.S10: 'S10'>, status=<StageStatus.STALE: 'stale'>, outputs={}, control_point=ControlPoint...ale': ''}, timestamp=datetime.datetime(2026, 11, 17, 14, 2, 5, 406307, tzinfo=datetime.timezone.utc), duration_ms=None).input_hash
```
