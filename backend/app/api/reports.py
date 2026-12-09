
from datetime import date
from io import BytesIO

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.responses import StreamingResponse
from sqlalchemy.orm import Session

from app.api.deps import get_current_user, require_roles
from app.db.session import get_db
from app.models import User
from app.services.report_service import (
    get_report_data,
    report_pdf,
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


def get_report(
    report_key: str,
    db: Session,
    current_user: User,
    date_from: date | None,
    date_to: date | None,
):
    validate_dates(date_from, date_to)

    try:
        return get_report_data(
            db=db,
            report_key=report_key,
            current_user=current_user,
            date_from=date_from,
            date_to=date_to,
        )
    except ValueError as exc:
        raise HTTPException(
            status_code=400,
            detail=str(exc),
        ) from exc


def pdf_response(content: bytes, filename: str):
    return StreamingResponse(
        BytesIO(content),
        media_type="application/pdf",
        headers={
            "Content-Disposition": f'attachment; filename="{filename}"',
            "Cache-Control": "no-store",
        },
    )


def report_data_endpoint(
    report_key: str,
    filename: str,
    db: Session,
    current_user: User,
    date_from: date | None,
    date_to: date | None,
):
    return get_report(
        report_key=report_key,
        db=db,
        current_user=current_user,
        date_from=date_from,
        date_to=date_to,
    )


def report_pdf_endpoint(
    report_key: str,
    filename: str,
    db: Session,
    current_user: User,
    date_from: date | None,
    date_to: date | None,
):
    data = get_report(
        report_key=report_key,
        db=db,
        current_user=current_user,
        date_from=date_from,
        date_to=date_to,
    )

    return pdf_response(
        report_pdf(data),
        filename,
    )


# ============================================================
# REPORTE PERSONAL
# ============================================================

@router.get("/my-requests/data")
def my_requests_data(
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return report_data_endpoint(
        "my-requests",
        "mis-solicitudes.pdf",
        db,
        current_user,
        date_from,
        date_to,
    )


@router.get("/my-requests/pdf")
def my_requests_pdf(
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
):
    return report_pdf_endpoint(
        "my-requests",
        "mis-solicitudes.pdf",
        db,
        current_user,
        date_from,
        date_to,
    )


# ============================================================
# REPORTE DE SECRETARÍA
# ============================================================

@router.get("/secretary/consolidations/data")
def secretary_consolidations_data(
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles("SECRETARY", "ADMIN")
    ),
):
    return report_data_endpoint(
        "secretary-consolidations",
        "consolidaciones-secretaria.pdf",
        db,
        current_user,
        date_from,
        date_to,
    )


@router.get("/secretary/consolidations/pdf")
def secretary_consolidations_pdf(
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles("SECRETARY", "ADMIN")
    ),
):
    return report_pdf_endpoint(
        "secretary-consolidations",
        "consolidaciones-secretaria.pdf",
        db,
        current_user,
        date_from,
        date_to,
    )


# ============================================================
# REPORTE DE SUPERVISIÓN
# ============================================================

@router.get("/supervisor/consolidations/data")
def supervisor_consolidations_data(
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles("SUPERVISOR", "ADMIN")
    ),
):
    return report_data_endpoint(
        "supervisor-consolidations",
        "consolidaciones-aprobadas.pdf",
        db,
        current_user,
        date_from,
        date_to,
    )


@router.get("/supervisor/consolidations/pdf")
def supervisor_consolidations_pdf(
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles("SUPERVISOR", "ADMIN")
    ),
):
    return report_pdf_endpoint(
        "supervisor-consolidations",
        "consolidaciones-aprobadas.pdf",
        db,
        current_user,
        date_from,
        date_to,
    )


# ============================================================
# EXISTENCIAS DE ALMACÉN
# Es una fotografía del inventario actual, no histórica.
# Por eso no se filtra por fechas.
# ============================================================

@router.get("/warehouse/inventory/data")
def warehouse_inventory_data(
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles("WAREHOUSE", "ADMIN")
    ),
):
    return report_data_endpoint(
        "warehouse-inventory",
        "materiales-disponibles.pdf",
        db,
        current_user,
        None,
        None,
    )


@router.get("/warehouse/inventory/pdf")
def warehouse_inventory_pdf(
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles("WAREHOUSE", "ADMIN")
    ),
):
    return report_pdf_endpoint(
        "warehouse-inventory",
        "materiales-disponibles.pdf",
        db,
        current_user,
        None,
        None,
    )


# ============================================================
# ENTREGAS DE ALMACÉN
# ============================================================

@router.get("/warehouse/deliveries/data")
def warehouse_deliveries_data(
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles("WAREHOUSE", "ADMIN")
    ),
):
    return report_data_endpoint(
        "warehouse-deliveries",
        "materiales-entregados.pdf",
        db,
        current_user,
        date_from,
        date_to,
    )


@router.get("/warehouse/deliveries/pdf")
def warehouse_deliveries_pdf(
    date_from: date | None = Query(default=None),
    date_to: date | None = Query(default=None),
    db: Session = Depends(get_db),
    current_user: User = Depends(
        require_roles("WAREHOUSE", "ADMIN")
    ),
):
    return report_pdf_endpoint(
        "warehouse-deliveries",
        "materiales-entregados.pdf",
        db,
        current_user,
        date_from,
        date_to,
    )
