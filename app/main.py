"""Compatibility shim: the ASGI app lives in the repo-root `main.py`.

Run: ``uvicorn main:app`` (or ``uvicorn app.main:app`` — both resolve the same app).
"""

from main import app

__all__ = ["app"]
