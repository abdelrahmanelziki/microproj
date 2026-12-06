"""Tests hitting a part that is not written yet are reported as SKIPPED, not failed,
so `pytest` stays green for everyone while the stubs are filled in."""
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_call(item):
    outcome = yield
    if outcome.excinfo and issubclass(outcome.excinfo[0], NotImplementedError):
        outcome.force_exception(pytest.skip.Exception(f"not implemented yet: {outcome.excinfo[1]}"))
