"""Read-only natural-language data service (phase 3, A1/A2)."""
from .semantic import AskRejected, answer, parse_question  # noqa: F401

__all__ = ["AskRejected", "answer", "parse_question"]
