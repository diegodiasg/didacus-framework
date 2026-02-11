"""Pydantic models for media APIs."""

from __future__ import annotations

from pydantic import BaseModel


class MediaUploadResponse(BaseModel):
    id: str

