"""Shared UI utilities."""

from __future__ import annotations

import re


def clean_narrative(text: str) -> str:
    """Strip trailing CONFIDENCE line and escape $ to prevent Streamlit LaTeX rendering."""
    text = re.sub(r"\nCONFIDENCE:.*$", "", text, flags=re.DOTALL).rstrip()
    return text.replace("$", r"\$")
