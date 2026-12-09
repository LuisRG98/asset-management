
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from io import BytesIO

from fastapi import HTTPException
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    Paragraph,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

from sqlalchemy import select
from sqlalchemy.orm import Session, selectinload

from app.models import (
    ConsolidatedRequest,
    ConsolidatedRequestItem,
    Inventory,
    Material,
    MaterialRequest,
    RequestItem,
    User,
)


def _date_filter(
    statement,
    column,
    date_from: date | None,
    date_to: date | None,
):
    if date_from:
        start = datetime.combine(
            date_from,
            time.min,
            tzinfo=timezone.utc,
        )
        statement = statement.where(column >= start)

    if date_to:
        end_exclusive = datetime.combine(
            date_to + timedelta(days=1),
            time.min,
            tzinfo=timezone.utc,
        )
        statement = statement.where(column < end_exclusive)

    return statement


def _pdf_document(title: str, subtitle: str = ""):
    buffer = BytesIO()

    document = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        rightMargin=12 * mm,
        leftMargin=12 * mm,
        topMargin=15 * mm,
        bottomMargin=15 * mm,
        title=title,
        author="AssetFlow",
    )

    styles = getSampleStyleSheet()

    styles.add(
        ParagraphStyle(
            name="ReportTitle",
            parent=styles["Title"],
            fontName="Helvetica-Bold",
            fontSize=17,
            leading=21,
            alignment=TA_LEFT,
            textColor=colors.HexColor("#1F365C"),
            spaceAfter=5,
        )
    )

    styles.add(
        ParagraphStyle(
            name="ReportSubtitle",
            parent=styles["Normal"],
            fontSize=9,
            leading=13,
            textColor=colors.HexColor("#64748B"),
            spaceAfter=12,
        )
    )

    styles.add(
        ParagraphStyle(
            name="SmallCell",
            parent=styles["Normal"],
            fontSize=7,
            leading=9,
            wordWrap="CJK",
        )
    )

    styles.add(
        ParagraphStyle(
            name="SmallCellCenter",
            parent=styles["SmallCell"],
            alignment=TA_CENTER,
        )
    )

    story = [
        Paragraph(title, styles["ReportTitle"]),
    ]

    if subtitle:
        story.append(
            Paragraph(subtitle, styles["ReportSubtitle"])
        )

    return buffer, document, story, styles


def _build_table(headers, rows, widths):
    data = [headers]

    for row in rows:
        data.append(row)

    table = Table(
        data,
        colWidths=widths,
        repeatRows=1,
        hAlign="LEFT",
    )

    table.setStyle(
        TableStyle(
            [
                (
                    "BACKGROUND",
                    (0, 0),
                    (-1, 0),
                    colors.HexColor("#263D63"),
                ),
                (
                    "TEXTCOLOR",
                    (0, 0),
                    (-1, 0),
                    colors.white,
                ),
                (
                    "FONTNAME",
                    (0, 0),
                    (-1, 0),
                    "Helvetica-Bold",
                ),
                (
                    "FONTSIZE",
                    (0, 0),
                    (-1, 0),
                    8,
                ),
                (
                    "FONTSIZE",
                    (0, 1),
                    (-1, -1),
                    7,
                ),
                (
                    "GRID",
                    (0, 0),
                    (-1, -1),
                    0.35,
                    colors.HexColor("#DCE3EC"),
                ),
                (
                    "VALIGN",
                    (0, 0),
                    (-1, -1),
                    "MIDDLE",
                ),
                (
                    "LEFTPADDING",
                    (0, 0),
                    (-1, -1),
                    5,
                ),
                (
                    "RIGHTPADDING",
                    (0, 0),
                    (-1, -1),
                    5,
                ),
                (
                    "TOPPADDING",
                    (0, 0),
                    (-1, -1),
                    5,
                ),
                (
                    "BOTTOMPADDING",
                    (0, 0),
                    (-1, -1),
                    5,
                ),
                (
                    "ROWBACKGROUNDS",
                    (0, 1),
                    (-1, -1),
                    [
                        colors.white,
                        colors.HexColor("#F4F7FB"),
                    ],
                ),
            ]
        )
    )

    return table


def _finish_pdf(buffer, document, story) -> bytes:
    document.build(story)
    buffer.seek(0)
    return buffer.getvalue()


def _format_date(value):
    if value is None:
        return "—"

    return value.strftime("%d/%m/%Y %H:%M")


def _format_quantity(value):
    if value is None:
        return "0"

    return f"{Decimal(value):,.2f}"


def _paragraph(value, styles):
    safe_value = (
        str(value)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
    )

    return Paragraph(
        safe_value,
        styles["SmallCell"],
    )


# ============================================================
# 1. REPORTE PERSONAL DE SOLICITUDES
# ============================================================

def personal_requests_pdf(
    db: Session,
    current_user: User,
    date_from: date | None = None,
    date_to: date | None = None,
) -> bytes:

    statement = (
        select(MaterialRequest)
        .options(
            selectinload(MaterialRequest.items).selectinload(
                RequestItem.material
            ),
            selectinload(MaterialRequest.approved_by),
        )
        .where(
            MaterialRequest.requester_id == current_user.id
        )
        .order_by(MaterialRequest.created_at.desc())
    )

    statement = _date_filter(
        statement,
        MaterialRequest.created_at,
        date_from,
        date_to,
    )

    requests = db.scalars(statement).unique().all()

    buffer, document, story, styles = _pdf_document(
        "Reporte personal de solicitudes",
        (
            f"Usuario: {current_user.full_name} | "
            f"Generado: {_format_date(datetime.now())}"
        ),
    )

    rows = []

    for request in requests:
        for item in request.items:
            rows.append(
                [
                    str(request.id)[:8].upper(),
                    _format_date(request.created_at),
                    request.status,
                    item.material.code,
                    item.material.name,
                    item.material.unit,
                    _format_quantity(item.quantity_requested),
                    _format_quantity(item.quantity_approved),
                    _format_quantity(item.quantity_delivered),
                ]
            )

    if not rows:
        rows.append(["No existen solicitudes para el período seleccionado"] + [""] * 8)

    story.append(
        _build_table(
            [
                "Solicitud",
                "Fecha",
                "Estado",
                "Código",
                "Material",
                "Unidad",
                "Solicitado",
                "Aprobado",
                "Entregado",
            ],
            rows,
            [
                22 * mm,
                28 * mm,
                25 * mm,
                20 * mm,
                45 * mm,
                15 * mm,
                20 * mm,
                20 * mm,
                20 * mm,
            ],
        )
    )

    return _finish_pdf(buffer, document, story)


# ============================================================
# 2. REPORTE DE CONSOLIDACIONES DE SECRETARÍA
# ============================================================

def secretary_consolidations_pdf(
    db: Session,
    current_user: User,
    date_from: date | None = None,
    date_to: date | None = None,
) -> bytes:

    statement = (
        select(ConsolidatedRequest)
        .options(
            selectinload(ConsolidatedRequest.items)
            .selectinload(
                ConsolidatedRequestItem.request_item
            )
            .selectinload(RequestItem.material),

            selectinload(ConsolidatedRequest.items)
            .selectinload(
                ConsolidatedRequestItem.request_item
            )
            .selectinload(RequestItem.request)
            .selectinload(MaterialRequest.requester),

            selectinload(ConsolidatedRequest.approved_by),
        )
        .where(
            ConsolidatedRequest.secretary_id == current_user.id
        )
        .order_by(ConsolidatedRequest.created_at.desc())
    )

    statement = _date_filter(
        statement,
        ConsolidatedRequest.created_at,
        date_from,
        date_to,
    )

    consolidations = db.scalars(statement).unique().all()

    buffer, document, story, styles = _pdf_document(
        "Reporte de consolidaciones de secretaría",
        (
            f"Secretario/a: {current_user.full_name} | "
            f"Generado: {_format_date(datetime.now())}"
        ),
    )

    rows = []

    for consolidation in consolidations:
        for consolidated_item in consolidation.items:
            item = consolidated_item.request_item
            request = item.request

            rows.append(
                [
                    str(consolidation.id)[:8].upper(),
                    _format_date(consolidation.created_at),
                    _format_date(consolidation.approved_at),
                    consolidation.status,
                    request.requester.full_name,
                    item.material.code,
                    item.material.name,
                    item.material.unit,
                    _format_quantity(item.quantity_requested),
                    _format_quantity(item.quantity_approved),
                ]
            )

    if not rows:
        rows.append(["No existen consolidaciones para el período seleccionado"] + [""] * 9)

    story.append(
        _build_table(
            [
                "Consolidación",
                "Creación",
                "Aprobación",
                "Estado",
                "Solicitante",
                "Código",
                "Material",
                "Unidad",
                "Solicitado",
                "Aprobado",
            ],
            rows,
            [
                19 * mm,
                25 * mm,
                25 * mm,
                23 * mm,
                32 * mm,
                17 * mm,
                35 * mm,
                13 * mm,
                20 * mm,
                20 * mm,
            ],
        )
    )

    return _finish_pdf(buffer, document, story)


# ============================================================
# 3. REPORTE DE CONSOLIDACIONES APROBADAS POR SUPERVISOR
# ============================================================

def supervisor_consolidations_pdf(
    db: Session,
    current_user: User,
    date_from: date | None = None,
    date_to: date | None = None,
) -> bytes:

    statement = (
        select(ConsolidatedRequest)
        .options(
            selectinload(ConsolidatedRequest.items)
            .selectinload(
                ConsolidatedRequestItem.request_item
            )
            .selectinload(RequestItem.material),

            selectinload(ConsolidatedRequest.items)
            .selectinload(
                ConsolidatedRequestItem.request_item
            )
            .selectinload(RequestItem.request)
            .selectinload(MaterialRequest.requester),

            selectinload(ConsolidatedRequest.secretary),
        )
        .where(
            ConsolidatedRequest.approved_by_id == current_user.id,
            ConsolidatedRequest.status.in_(
                [
                    "APPROVED",
                    "SENT_TO_WAREHOUSE",
                    "COMPLETED",
                ]
            ),
        )
        .order_by(ConsolidatedRequest.approved_at.desc())
    )

    statement = _date_filter(
        statement,
        ConsolidatedRequest.approved_at,
        date_from,
        date_to,
    )

    consolidations = db.scalars(statement).unique().all()

    buffer, document, story, styles = _pdf_document(
        "Reporte de consolidaciones aprobadas",
        (
            f"Supervisor: {current_user.full_name} | "
            f"Generado: {_format_date(datetime.now())}"
        ),
    )

    rows = []

    for consolidation in consolidations:
        for consolidated_item in consolidation.items:
            item = consolidated_item.request_item
            request = item.request

            rows.append(
                [
                    str(consolidation.id)[:8].upper(),
                    _format_date(consolidation.approved_at),
                    consolidation.secretary.full_name
                    if consolidation.secretary
                    else "—",
                    request.requester.full_name,
                    item.material.code,
                    item.material.name,
                    item.material.unit,
                    _format_quantity(item.quantity_requested),
                    _format_quantity(item.quantity_approved),
                ]
            )

    if not rows:
        rows.append(["No existen consolidaciones aprobadas para el período seleccionado"] + [""] * 8)

    story.append(
        _build_table(
            [
                "Consolidación",
                "Aprobación",
                "Secretaría",
                "Solicitante",
                "Código",
                "Material",
                "Unidad",
                "Solicitado",
                "Aprobado",
            ],
            rows,
            [
                20 * mm,
                27 * mm,
                30 * mm,
                32 * mm,
                18 * mm,
                40 * mm,
                13 * mm,
                20 * mm,
                20 * mm,
            ],
        )
    )

    return _finish_pdf(buffer, document, story)


# ============================================================
# 4. REPORTE DE EXISTENCIAS DE ALMACÉN
# ============================================================

def warehouse_inventory_pdf(db: Session) -> bytes:

    statement = (
        select(Inventory)
        .options(
            selectinload(Inventory.material)
        )
        .join(Material)
        .order_by(Material.code)
    )

    inventories = db.scalars(statement).unique().all()

    buffer, document, story, styles = _pdf_document(
        "Reporte de materiales disponibles",
        f"Generado: {_format_date(datetime.now())}",
    )

    rows = []

    for inventory in inventories:
        material = inventory.material

        if not material.is_active:
            continue

        rows.append(
            [
                material.code,
                material.name,
                material.description or "—",
                material.unit,
                _format_quantity(inventory.quantity),
                _format_quantity(inventory.min_quantity),
                (
                    "STOCK BAJO"
                    if inventory.quantity <= inventory.min_quantity
                    else "DISPONIBLE"
                ),
            ]
        )

    if not rows:
        rows.append(["No existen materiales disponibles"] + [""] * 6)

    story.append(
        _build_table(
            [
                "Código",
                "Material",
                "Descripción",
                "Unidad",
                "Existencia",
                "Mínimo",
                "Estado",
            ],
            rows,
            [
                25 * mm,
                45 * mm,
                75 * mm,
                20 * mm,
                25 * mm,
                25 * mm,
                30 * mm,
            ],
        )
    )

    return _finish_pdf(buffer, document, story)


# ============================================================
# 5. REPORTE DE MATERIALES ENTREGADOS
# ============================================================


def warehouse_deliveries_pdf(
    db: Session,
    date_from: date | None = None,
    date_to: date | None = None,
) -> bytes:

    from app.models import InventoryMovement

    statement = (
        select(InventoryMovement)
        .options(
            selectinload(InventoryMovement.inventory)
            .selectinload(Inventory.material),

            selectinload(InventoryMovement.request)
            .selectinload(MaterialRequest.requester),

            selectinload(InventoryMovement.request_item),
        )
        .where(
            InventoryMovement.request_id.is_not(None),
            InventoryMovement.request_item_id.is_not(None),
            InventoryMovement.movement_type == "EXIT",
        )
        .order_by(InventoryMovement.created_at.desc())
    )

    statement = _date_filter(
        statement,
        InventoryMovement.created_at,
        date_from,
        date_to,
    )

    movements = db.scalars(statement).unique().all()

    buffer, document, story, styles = _pdf_document(
        "Reporte de materiales entregados",
        f"Generado: {_format_date(datetime.now())}",
    )

    rows = []

    for movement in movements:
        request = movement.request
        request_item = movement.request_item
        material = movement.inventory.material

        rows.append(
            [
                str(request.id)[:8].upper(),
                _format_date(movement.created_at),
                request.requester.full_name,
                material.code,
                material.name,
                material.unit,
                _format_quantity(request_item.quantity_requested),
                _format_quantity(request_item.quantity_approved),
                _format_quantity(movement.quantity),
                _format_quantity(movement.new_quantity),
            ]
        )

    if not rows:
        rows.append(
            ["No existen entregas para el período seleccionado"]
            + [""] * 9
        )

    story.append(
        _build_table(
            [
                "Solicitud",
                "Fecha entrega",
                "Solicitante",
                "Código",
                "Material",
                "Unidad",
                "Solicitado",
                "Aprobado",
                "Entregado",
                "Stock restante",
            ],
            rows,
            [
                19 * mm,
                26 * mm,
                32 * mm,
                17 * mm,
                35 * mm,
                13 * mm,
                20 * mm,
                20 * mm,
                20 * mm,
                23 * mm,
            ],
        )
    )

    return _finish_pdf(buffer, document, story)

