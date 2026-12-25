from fastapi import FastAPI

from app.api.router import api_router
from app.core.errors import register_exception_handlers


def create_app() -> FastAPI:
    app = FastAPI(
        title="petshopSaas API",
        version="0.1.0",
        description="Backend multi-tenant do petshopSaas MVP.",
    )
    register_exception_handlers(app)
    app.include_router(api_router)
    return app


app = create_app()
