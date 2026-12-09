
from datetime import date
from io import BytesIO

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.db.session import get_db
from app.models import User
from app.services.report_service import (
    personal_requests_pdf,
    secretary_consolidations_pdf,
    supervisor_consolidations_pdf,
    warehouse_inventory_pdf,
    warehouse_deliveries_pdf,
)

router = APIRouter(
    prefix="/reports",
    tags=["Reports"],
)


def validate_dates(
    date_from: date | None,
    date_to: date | None,
):
    if date_from and date_to and date_from > date_to:
        raise HTTPException(
            status_code=400,
            detail="La fecha inicial no puede ser posterior a la fecha final.",
        )


def pdf_response(
    content: bytes,
    filename: str,
):
    return StreamingResponse(
        BytesIO(content),
        media_type="application/pdf",
        headers={
            "Content-Disposition": (
                f'attachment; filename="{filename}"'
            ),
            "Cache-Control": "no-store",
        },
    )


# ============================================================
# REPORTE PERSONAL
# Disponible para cualquier usuario autenticado.
# La consulta se limita al ID del usuario autenticado.
# ============================================================

@router.get("/my-requests/pdf")
def get_my_requests_report(
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    validate_dates(date_from, date_to)

    content = personal_requests_pdf(
        db=db,
        current_user=current_user,
        date_from=date_from,
        date_to=date_to,
    )

    return pdf_response(
        content,
        "mis-solicitudes.pdf",
    )


# ============================================================
# REPORTE DE SECRETARÍA
# SECRETARY y ADMIN.
# Se limita a las consolidaciones creadas por esa secretaría.
# ============================================================

@router.get("/secretary/consolidations/pdf")
def get_secretary_consolidations_report(
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles("SECRETARY", "ADMIN")
    ),
):
    validate_dates(date_from, date_to)

    content = secretary_consolidations_pdf(
        db=db,
        current_user=current_user,
        date_from=date_from,
        date_to=date_to,
    )

    return pdf_response(
        content,
        "consolidaciones-secretaria.pdf",
    )


# ============================================================
# REPORTE DE SUPERVISIÓN
# SUPERVISOR y ADMIN.
# Solo consolidaciones aprobadas por el usuario autenticado.
# ============================================================

@router.get("/supervisor/consolidations/pdf")
def get_supervisor_consolidations_report(
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles("SUPERVISOR", "ADMIN")
    ),
):
    validate_dates(date_from, date_to)

    content = supervisor_consolidations_pdf(
        db=db,
        current_user=current_user,
        date_from=date_from,
        date_to=date_to,
    )

    return pdf_response(
        content,
        "consolidaciones-aprobadas.pdf",
    )


# ============================================================
# REPORTE DE EXISTENCIAS
# WAREHOUSE y ADMIN.
# ============================================================

@router.get("/warehouse/inventory/pdf")
def get_warehouse_inventory_report(
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles("WAREHOUSE", "ADMIN")
    ),
):
    content = warehouse_inventory_pdf(db)

    return pdf_response(
        content,
        "materiales-disponibles.pdf",
    )


# ============================================================
# REPORTE DE ENTREGAS
# WAREHOUSE y ADMIN.
# ============================================================

@router.get("/warehouse/deliveries/pdf")
def get_warehouse_deliveries_report(
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles("WAREHOUSE", "ADMIN")
    ),
):
    validate_dates(date_from, date_to)

    content = warehouse_deliveries_pdf(
        db=db,
        date_from=date_from,
        date_to=date_to,
    )

    return pdf_response(
        content,
        "materiales-entregados.pdf",
    )
