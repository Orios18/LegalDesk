"""FastAPI app factory."""

from collections.abc import Awaitable, Callable

from fastapi import FastAPI, Request, Response
from fastapi.responses import JSONResponse

from app.api import assistant, audit, auth, cases, health, users
from app.config import get_settings
from app.errors import install_error_handlers

UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}
API_PREFIX = "/api"
# Every router the app serves. Tests walk this list to check each route is guarded.
ROUTERS = [health.router, auth.router, users.router, audit.router, assistant.router, cases.router]


def create_app() -> FastAPI:
    app = FastAPI(
        title="LegalDesk",
        openapi_url="/api/openapi.json",
        docs_url="/api/docs",
        redoc_url=None,
    )

    @app.middleware("http")
    async def check_origin(
        request: Request, call_next: Callable[[Request], Awaitable[Response]]
    ) -> Response:
        """CSRF protection (research R8): state changes only from our own frontend."""
        if request.method in UNSAFE_METHODS:
            if request.headers.get("origin") != get_settings().frontend_origin:
                return JSONResponse(
                    status_code=403,
                    content={
                        "code": "bad_origin",
                        "message": "הבקשה נדחתה (מקור לא מורשה).",
                        "details": None,
                    },
                )
        return await call_next(request)

    install_error_handlers(app)
    for router in ROUTERS:
        app.include_router(router, prefix=API_PREFIX)
    return app


app = create_app()
