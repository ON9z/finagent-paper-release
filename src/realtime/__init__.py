"""Intraday anomaly watch (phase 3, S3)."""
from .watch import apply_dedup, scan_once  # noqa: F401

__all__ = ["apply_dedup", "scan_once"]
