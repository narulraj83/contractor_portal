"""Local, deterministic 'AI' provider: regex extraction over text pulled from PDFs.
Works offline with no external service; low-confidence results are flagged."""

from __future__ import annotations

import re
from datetime import datetime

from app.services.ai.base import AIProvider, ExtractionResult, FieldSuggestion

_DATE = r"(\d{1,2}[./-]\d{1,2}[./-]\d{2,4}|\d{4}-\d{2}-\d{2}|\d{1,2}\s+[A-Za-z]{3,9}\s*,?\s+\d{4})"
_DATE_FORMATS = ("%d/%m/%Y", "%d-%m-%Y", "%d.%m.%Y", "%Y-%m-%d", "%d/%m/%y", "%d-%m-%y", "%d %B %Y", "%d %b %Y",
                 "%d %B, %Y", "%d %b, %Y")


def parse_date(raw: str) -> str | None:
    raw = re.sub(r"\s+", " ", raw.strip())
    for fmt in _DATE_FORMATS:
        try:
            return datetime.strptime(raw, fmt).date().isoformat()  # noqa: DTZ007
        except ValueError:
            continue
    return None


def _find(pattern: str, text: str, flags=re.IGNORECASE) -> re.Match | None:
    return re.search(pattern, text, flags)


def _snip(text: str, m: re.Match) -> str:
    return text[max(0, m.start() - 20): m.end() + 20].replace("\n", " ").strip()


class RulesProvider(AIProvider):
    name = "rules"

    def extract_licence(self, text: str) -> ExtractionResult:
        res = ExtractionResult(provider=self.name)
        if not text.strip():
            res.text_available = False
            res.warnings.append("No text could be read from the document (it may be a scanned image).")
            return res
        m = _find(r"licen[cs]e\s*(?:no\.?|number|#)\s*[:\-]?\s*([A-Z0-9][A-Z0-9/\-.]{3,40})", text)
        if m:
            res.fields.append(FieldSuggestion("licence_number", m.group(1).strip(" .").upper(), 0.85, _snip(text, m)))
        for key, label in (("issue_date", r"(?:date\s+of\s+issue|issue\s*date|issued\s+on)"),
                           ("expiry_date", r"(?:valid\s+(?:up\s*to|till|until)|expiry\s*date|date\s+of\s+expiry|expires\s+on)")):
            m = _find(label + r"\s*[:\-]?\s*" + _DATE, text)
            if m and (d := parse_date(m.group(1))):
                res.fields.append(FieldSuggestion(key, d, 0.8, _snip(text, m)))
        m = _find(r"(?:maximum\s+number\s+of\s+(?:workmen|employees)|approved\s+manpower|no\.?\s+of\s+workmen)"
                  r"[^0-9]{0,40}(\d{1,6})", text)
        if m:
            res.fields.append(FieldSuggestion("approved_manpower", int(m.group(1)), 0.7, _snip(text, m)))
        m = _find(r"(?:issued\s+by|issuing\s+authority|licensing\s+officer)\s*[:\-]?\s*([^\n]{5,120})", text)
        if m:
            res.fields.append(FieldSuggestion("issuing_authority", m.group(1).strip(), 0.5, _snip(text, m)))
        if not res.fields:
            res.warnings.append("No licence details were recognised. Please enter them manually.")
        return res

    def extract_employee(self, text: str) -> ExtractionResult:
        res = ExtractionResult(provider=self.name)
        if not text.strip():
            res.text_available = False
            res.warnings.append("No text could be read from the document (it may be a scanned image).")
            return res
        m = _find(r"(?:name)\s*[:\-]\s*([A-Za-z][A-Za-z .]{2,80})", text)
        if m:
            res.fields.append(FieldSuggestion("name", " ".join(m.group(1).split()).title(), 0.6, _snip(text, m)))
        m = _find(r"(?:d\.?o\.?b\.?|date\s+of\s+birth|year\s+of\s+birth)\s*[:\-]?\s*" + _DATE, text)
        if m and (d := parse_date(m.group(1))):
            res.fields.append(FieldSuggestion("date_of_birth", d, 0.75, _snip(text, m)))
        m = _find(r"\b(male|female|transgender)\b", text)
        if m:
            g = {"male": "Male", "female": "Female"}.get(m.group(1).lower(), "Other")
            res.fields.append(FieldSuggestion("gender", g, 0.7, _snip(text, m)))
        m = _find(r"(?:father|husband|s/o|d/o|w/o)\s*(?:'s\s*name)?\s*[:\-]?\s*([A-Za-z][A-Za-z .]{2,80})", text)
        if m:
            res.fields.append(FieldSuggestion("father_spouse_name", " ".join(m.group(1).split()).title(), 0.5, _snip(text, m)))
        m = _find(r"\b([6-9]\d{9})\b", text, 0)
        if m:
            res.fields.append(FieldSuggestion("mobile", m.group(1), 0.5, ""))
        m = _find(r"\bUAN\s*(?:no\.?|number)?\s*[:\-]?\s*(\d{12})\b", text)
        if m:
            res.fields.append(FieldSuggestion("uan", m.group(1), 0.8, ""))
        if not res.fields:
            res.warnings.append("No employee details were recognised. Please enter them manually.")
        return res


class NoneProvider(AIProvider):
    name = "none"
    available = False

    def _off(self) -> ExtractionResult:
        return ExtractionResult(provider=self.name, warnings=["AI features are disabled (AI_PROVIDER=none)."],
                                text_available=False)

    def extract_licence(self, text: str) -> ExtractionResult:
        return self._off()

    def extract_employee(self, text: str) -> ExtractionResult:
        return self._off()
