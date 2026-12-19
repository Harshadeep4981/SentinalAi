"""Only process/configuration liveness is implemented in Phase 0."""
from contextlib import asynccontextmanager
import json
import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException

from . import __version__
from .config import Settings
from .schemas import HealthResponse

logger = logging.getLogger("uvicorn.error")


def create_app(settings: Settings | None = None) -> FastAPI:
    config = settings if settings is not None else Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        logger.info(json.dumps({"event": "startup", "application": "Sentinel AI",
                               "version": __version__, "build_id": config.build_id,
                               "environment": config.environment, "scope": "process_and_config"}))
        yield
        logger.info(json.dumps({"event": "shutdown", "build_id": config.build_id}))

    app = FastAPI(title="Sentinel AI", version=__version__, lifespan=lifespan)
    app.state.settings = config

    @app.get("/health", response_model=HealthResponse)
    def health():
        return HealthResponse(version=__version__, build_id=config.build_id)

    @app.exception_handler(HTTPException)
    async def http_error(request: Request, exc: HTTPException):
        return JSONResponse(status_code=exc.status_code,
                            content={"error": {"code": f"http_{exc.status_code}", "message": str(exc.detail)}},
                            headers=exc.headers)

    @app.exception_handler(RequestValidationError)
    async def validation_error(request: Request, exc: RequestValidationError):
        # Do not echo rejected input: future requests may contain secrets/untrusted text.
        return JSONResponse(status_code=422, content={"error": {"code": "invalid_request",
            "message": "Request validation failed", "fields": [
                {"location": list(e["loc"]), "type": e["type"]} for e in exc.errors()]}})

    @app.exception_handler(Exception)
    async def unexpected_error(request: Request, exc: Exception):
        logger.error(json.dumps({"event": "request_failed", "exception_type": type(exc).__name__}))
        return JSONResponse(status_code=500, content={"error": {"code": "internal_error",
            "message": "The request failed. Check server logs; no success was recorded."}})

    return app
