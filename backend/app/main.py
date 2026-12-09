
from fastapi import FastAPI, HTTPException
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.core.config import settings
from app.db.session import engine

from app.api.auth import router as auth_router
from app.api.users import router as users_router
from app.api.materials import router as materials_router
from app.api.inventory import router as inventory_router
from app.api.material_requests import router as material_requests_router
from app.api.consolidated_requests import router as consolidated_requests_router
from app.api.reports import router as reports_router


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    description="API para la gestión de activos empresariales",
    debug=settings.app_debug,
)


app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/", tags=["General"])
def root():
    return {
        "message": "Asset Management API",
        "version": "1.0.0",
        "environment": settings.app_env,
    }


@app.get("/health", tags=["Health"])
def health_check():
    try:
        with engine.connect() as connection:
            connection.execute(text("SELECT 1"))

        return {
            "status": "healthy",
            "database": "connected",
        }

    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=503,
            detail={
                "status": "unhealthy",
                "database": "disconnected",
            },
        ) from exc


app.include_router(auth_router, prefix="/api/v1")
app.include_router(users_router, prefix="/api/v1")
app.include_router(materials_router, prefix="/api/v1")
app.include_router(inventory_router, prefix="/api/v1")
app.include_router(material_requests_router, prefix="/api/v1")
app.include_router(consolidated_requests_router, prefix="/api/v1")
app.include_router(reports_router, prefix="/api/v1")
