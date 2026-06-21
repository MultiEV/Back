"""
Legacy entrypoint kept for compatibility.

Use `uvicorn app.main:app --reload` for local development.
"""

from app.main import app
