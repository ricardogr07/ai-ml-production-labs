from __future__ import annotations

import pytest
from fastapi_opentelemetry_lab.config import Settings


@pytest.mark.unit
def test_settings_defaults() -> None:
    config = Settings()
    assert config.service_name == "fastapi-opentelemetry-lab"
    assert config.service_version == "0.1.0"
    assert config.log_level == "INFO"
