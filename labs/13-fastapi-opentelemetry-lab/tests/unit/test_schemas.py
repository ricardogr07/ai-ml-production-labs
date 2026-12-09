from __future__ import annotations

import pytest
from fastapi_opentelemetry_lab.schemas import WorkResponse


@pytest.mark.unit
def test_work_response_valid() -> None:
    response = WorkResponse(result="done")
    assert response.result == "done"
