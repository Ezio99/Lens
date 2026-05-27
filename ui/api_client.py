"""HTTP client for the Lens API.

All UI code talks to the API through this module — nothing else imports httpx.
"""

from __future__ import annotations

import json
import os
from typing import Generator

import httpx

API_BASE_URL = os.getenv("API_BASE_URL", "http://localhost:8000")
_EXPLORE_SECRET = os.getenv("EXPLORE_SECRET", "")


def stream_query(question: str, session_id: str | None = None) -> Generator[str | dict, None, None]:
    """Yield narrator tokens (str), then a final dict {"confidence": float, "error": str|None}."""
    confidence = None
    error = None

    try:
        with httpx.Client(base_url=API_BASE_URL, timeout=120) as client:
            with client.stream(
                "POST",
                "/query",
                json={"question": question, "session_id": session_id},
            ) as response:
                for line in response.iter_lines():
                    if not line.startswith("data: "):
                        continue
                    try:
                        data = json.loads(line[6:])
                    except json.JSONDecodeError:
                        continue

                    if "token" in data:
                        yield data["token"]
                    elif "confidence" in data:
                        confidence = data["confidence"]
                        error = data.get("error")
    except Exception as exc:
        error = str(exc)

    yield {"confidence": confidence, "error": error}


def get_insights(limit: int = 20) -> list[dict]:
    """Fetch the Explorer insight feed."""
    try:
        with httpx.Client(base_url=API_BASE_URL, timeout=10) as client:
            response = client.get("/insights", params={"limit": limit})
            response.raise_for_status()
            return response.json()
    except httpx.HTTPError:
        return []


def get_explorer_status() -> bool:
    """Returns True if Explorer is currently running."""
    try:
        with httpx.Client(base_url=API_BASE_URL, timeout=3) as client:
            return client.get("/explore/status").json().get("running", False)
    except httpx.HTTPError:
        return False


def trigger_explore() -> str:
    """Fire POST /explore. Returns 'queued', 'running', or 'error'."""
    try:
        headers = {"X-Explore-Secret": _EXPLORE_SECRET} if _EXPLORE_SECRET else {}
        with httpx.Client(base_url=API_BASE_URL, timeout=10) as client:
            response = client.post("/explore", headers=headers)
            if response.status_code == 202:
                return "queued"
            if response.status_code == 409:
                return "running"
            return "error"
    except httpx.HTTPError:
        return "error"


def health_check() -> bool:
    try:
        with httpx.Client(base_url=API_BASE_URL, timeout=3) as client:
            return client.get("/health").status_code == 200
    except httpx.HTTPError:
        return False
