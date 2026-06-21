import logging

from fastapi import FastAPI, Request
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse

from app.routers.ai import router as ai_router
from app.routers.backend import router as backend_router
from app.routers.health import router as health_router

logger = logging.getLogger(__name__)


def create_app() -> FastAPI:
    app = FastAPI()
    app.include_router(health_router)
    app.include_router(backend_router)
    app.include_router(ai_router)

    @app.exception_handler(RequestValidationError)
    async def validation_exception_handler(request: Request, exc: RequestValidationError):
        body = await request.body()
        logger.error("422 Validation error on %s\nErrors: %s\nBody: %s", request.url.path, exc.errors(), body.decode(errors="replace"))
        return JSONResponse(status_code=422, content={"detail": exc.errors()})

    return app


app = create_app()
