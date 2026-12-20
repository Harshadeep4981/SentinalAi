"""FastAPI application lifecycle, bounded storage API, replay manager and health."""
from contextlib import asynccontextmanager
import json
import logging
import sqlite3

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.exceptions import HTTPException
from starlette.staticfiles import StaticFiles

from . import __version__
from .config import ROOT, Settings
from .schemas import HealthResponse
from .api import router
from .errors import DomainError
from .store import Store
from .ingestion.limits import BodyLimit
from .ingestion.rate_limit import ApiRateLimit
from .ingestion.session_access import DemoSessionAccess, SessionOwnerRegistry
from .ingestion.replay import DatabaseLease, ReplayManager
from .agent.manager import AgentManager

logger = logging.getLogger("uvicorn.error")


def create_app(settings: Settings | None = None) -> FastAPI:
    config = settings if settings is not None else Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        lease=DatabaseLease(config.database_path.resolve())
        lease.acquire()
        try:
            app.state.store=Store(config)
            app.state.store.reconcile()
            app.state.replay=ReplayManager(app.state.store)
            app.state.agents=AgentManager(app.state.store,config)
            app.state.agents.start()
        except BaseException:
            lease.release()
            raise
        logger.info(json.dumps({"event": "startup", "application": "Sentinel AI",
                               "version": __version__, "build_id": config.build_id,
                               "environment": config.environment, "scope": "process_and_config"}))
        try:
            yield
        finally:
            app.state.replay.shutdown()
            app.state.agents.shutdown()
            lease.release()
            logger.info(json.dumps({"event": "shutdown", "build_id": config.build_id}))

    public_demo=config.environment=='production' and config.public_demo_mode
    app = FastAPI(title="Sentinel AI", version=__version__, lifespan=lifespan,
        docs_url=None if public_demo else "/docs", redoc_url=None if public_demo else "/redoc",
        openapi_url=None if public_demo else "/openapi.json")
    app.state.settings = config
    app.state.session_owners = SessionOwnerRegistry()
    app.add_middleware(BodyLimit,max_bytes=config.max_input_bytes)
    app.add_middleware(ApiRateLimit,requests_per_minute=config.api_requests_per_minute,
        agent_requests_per_minute=config.agent_requests_per_minute,max_clients=config.rate_limit_max_clients)
    app.add_middleware(DemoSessionAccess,registry=app.state.session_owners,enabled=public_demo)
    app.include_router(router)

    @app.get("/health", response_model=HealthResponse)
    def health():
        return HealthResponse(version=__version__, build_id=config.build_id)

    @app.get('/ready')
    def ready(request:Request):
        with request.app.state.store.connection() as conn:
            conn.execute('SELECT 1').fetchone()
            version=conn.execute('SELECT MAX(version) FROM schema_versions').fetchone()[0]
        return {'status':'ready','build_id':config.build_id,'checks':{'database':'ok'},'schema_version':version}

    @app.exception_handler(DomainError)
    async def domain_error(request:Request,exc:DomainError):
        return JSONResponse(status_code=exc.status,content={'error':{'code':exc.code,'message':exc.message}})

    @app.exception_handler(sqlite3.Error)
    async def database_error(request:Request,exc:sqlite3.Error):
        logger.error(json.dumps({'event':'database_unavailable','exception_type':type(exc).__name__}))
        return JSONResponse(status_code=503,content={'error':{'code':'database_unavailable','message':'Storage operation failed; no success acknowledged. Retry after recovery.'}})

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

    if public_demo:
        dist=ROOT/'frontend'/'dist'
        if dist.is_dir():
            app.mount('/',StaticFiles(directory=dist,html=True),name='frontend')

    return app
