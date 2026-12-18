"""AI provider contract. The portal never depends on a provider being present: the default
`none` provider reports features as unavailable, and every extraction result is a suggestion
the user must confirm before anything is saved.

To add an LLM / OCR provider, implement AIProvider and register it in services/ai/__init__.py."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any


@dataclass
class FieldSuggestion:
    field: str
    value: Any
    confidence: float  # 0..1
    source: str = ""  # snippet of the document text the value came from


@dataclass
class ExtractionResult:
    provider: str
    fields: list[FieldSuggestion] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)
    text_available: bool = True
    requires_confirmation: bool = True


class AIProvider(ABC):
    name = "abstract"
    available = True

    @abstractmethod
    def extract_licence(self, text: str) -> ExtractionResult: ...

    @abstractmethod
    def extract_employee(self, text: str) -> ExtractionResult: ...
