"""Real-time US Power Prices Dashboard - Main Application."""

import json
import logging
import os

import aiohttp
from aiohttp import web

from config import HOST, PORT, REFRESH_INTERVAL
from data_fetcher import fetch_all_data

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)
logger = logging.getLogger(__name__)

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
STATIC_DIR = os.path.join(BASE_DIR, "static")
TEMPLATE_DIR = os.path.join(BASE_DIR, "templates")


async def index_handler(request: web.Request) -> web.Response:
    """Serve the main dashboard page."""
    index_path = os.path.join(TEMPLATE_DIR, "index.html")
    with open(index_path) as f:
        html = f.read()
    html = html.replace("{{REFRESH_INTERVAL}}", str(REFRESH_INTERVAL))
    return web.Response(text=html, content_type="text/html")


async def api_data_handler(request: web.Request) -> web.Response:
    """API endpoint returning current power prices and grid data."""
    session = request.app["http_session"]
    data = await fetch_all_data(session)
    return web.json_response(data)


async def api_health_handler(request: web.Request) -> web.Response:
    """Health check endpoint."""
    return web.json_response({"status": "ok"})


async def on_startup(app: web.Application) -> None:
    """Create shared HTTP session on startup."""
    app["http_session"] = aiohttp.ClientSession()
    logger.info("Dashboard starting on http://%s:%d", HOST, PORT)


async def on_cleanup(app: web.Application) -> None:
    """Close shared HTTP session on cleanup."""
    await app["http_session"].close()


def create_app() -> web.Application:
    """Create and configure the aiohttp application."""
    app = web.Application()

    app.on_startup.append(on_startup)
    app.on_cleanup.append(on_cleanup)

    # Routes
    app.router.add_get("/", index_handler)
    app.router.add_get("/api/data", api_data_handler)
    app.router.add_get("/api/health", api_health_handler)
    app.router.add_static("/static", STATIC_DIR, name="static")

    return app


if __name__ == "__main__":
    app = create_app()
    web.run_app(app, host=HOST, port=PORT)
