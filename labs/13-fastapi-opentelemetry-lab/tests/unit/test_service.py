from __future__ import annotations

import pytest
from fastapi_opentelemetry_lab import service


@pytest.mark.unit
def test_do_work_returns_done() -> None:
    assert service.do_work().result == "done"
