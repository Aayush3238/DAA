"""
serve.py
========
Deployment launcher for the ambulance navigation app.

It starts the normal Streamlit app (app.py) and adds a tiny HTTP health
endpoint. Render's HTTP health checks send a GET request every few seconds;
those requests count as inbound traffic, so a Free web service stays awake
instead of spinning down after 15 idle minutes.

Endpoints
---------
GET /health   -> 200 {"status": "ok", "service": "ambulance-nav"}
GET /healthz  -> same (common alternative path)

Run locally:  python serve.py
Run on Render: python serve.py          (Render supplies the PORT variable)

Requires streamlit>=1.66 (uses the st.App custom-route API).
"""

from __future__ import annotations

import os

import streamlit as st

if not hasattr(st, "App"):
    raise SystemExit(
        "This launcher needs streamlit>=1.66 for custom routes. "
        "Upgrade with: pip install -r requirements.txt"
    )

from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route


async def health(_request: Request) -> JSONResponse:
    """Return a cheap 200 response used by Render's health check (O(1))."""
    return JSONResponse({"status": "ok", "service": "ambulance-nav"})


app = st.App(
    "app.py",
    routes=[
        Route("/health", health),
        Route("/healthz", health),
    ],
)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", "8501"))
    app.run(
        config={
            "server.port": port,
            "server.address": "0.0.0.0",
            "server.headless": True,
        }
    )
