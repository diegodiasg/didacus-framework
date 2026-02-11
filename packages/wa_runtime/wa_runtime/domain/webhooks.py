"""Webhook payload models."""

from __future__ import annotations

from typing import Any

from pydantic import BaseModel, Field


class TemplateLanguage(BaseModel):
    code: str


class TemplateStatusUpdate(BaseModel):
    id: str | None = None
    name: str
    language: str | TemplateLanguage
    status: str
    category: str | None = None
    components: list[dict[str, Any]] | None = None

    @property
    def language_code(self) -> str:
        if isinstance(self.language, str):
            return self.language
        return self.language.code


class TemplateStatusBatch(BaseModel):
    templates: list[TemplateStatusUpdate] = Field(default_factory=list, alias="message_templates")
