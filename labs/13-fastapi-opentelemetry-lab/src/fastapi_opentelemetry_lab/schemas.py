from __future__ import annotations

from pydantic import BaseModel


class WorkResponse(BaseModel):
    result: str
