
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from html import escape
from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.enums import TA_LEFT, TA_CENTER
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    LongTable,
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
    InventoryMovement,
    Material,
    MaterialRequest,
    RequestItem,
    User,
    UserReporting,
)


REPORTS = {
    "my-requests": {
        "title": "Reporte de solicitudes",
        "columns": [
            ("request", "Solicitud", 0.9),
            ("date", "Fecha", 1.1),
            ("requester", "Solicitante", 1.3),
            ("purpose", "Finalidad", 2.0),
            ("status", "Estado", 1.2),
            ("approved_by", "Aprobado por", 1.3),
            ("code", "Código", 0.8),
            ("material", "Material", 1.4),
            ("unit", "Unidad", 0.7),
            ("requested", "Solicitado", 0.9),
            ("approved", "Aprobado", 0.9),
            ("delivered", "Entregado", 0.9),
            ("notes", "Observaciones", 1.5),
        ],
    },
    "secretary-consolidations": {
        "title": "Reporte de gestión de Secretaría",
        "columns": [
            ("request", "Solicitud", 0.9),
            ("consolidation", "Consolidación", 1.0),
            ("created_at", "Fecha solicitud", 1.1),
            ("requester", "Solicitante", 1.3),
            ("purpose", "Finalidad", 1.8),
            ("request_status", "Estado solicitud", 1.2),
            ("consolidation_status", "Estado consolidación", 1.2),
            ("code", "Código", 0.8),
            ("material", "Material", 1.3),
            ("unit", "Unidad", 0.7),
            ("requested", "Solicitado", 0.9),
            ("approved", "Aprobado", 0.9),
            ("delivered", "Entregado", 0.9),
        ],
    },
    "supervisor-consolidations": {
        "title": "Reporte de supervisión",
        "columns": [
            ("consolidation", "Consolidación", 1.0),
            ("created_at", "Creación", 1.1),
            ("approved_at", "Decisión", 1.1),
            ("secretary", "Secretaría", 1.2),
            ("approved_by", "Aprobado por", 1.2),
            ("consolidation_status", "Estado", 1.1),
            ("request", "Solicitud", 0.9),
            ("requester", "Solicitante", 1.2),
            ("purpose", "Finalidad", 1.6),
            ("code", "Código", 0.8),
            ("material", "Material", 1.2),
            ("unit", "Unidad", 0.7),
            ("requested", "Solicitado", 0.9),
            ("approved", "Aprobado", 0.9),
            ("delivered", "Entregado", 0.9),
        ],
    },
    "warehouse-inventory": {
        "title": "Reporte de existencias de almacén",
        "columns": [
            ("code", "Código", 1.0),
            ("material", "Material", 1.7),
            ("description", "Descripción", 2.5),
            ("unit", "Unidad", 0.8),
            ("quantity", "Existencia", 1.0),
            ("minimum", "Mínimo", 1.0),
            ("status", "Estado", 1.1),
        ],
    },
    "warehouse-deliveries": {
        "title": "Reporte de entregas de almacén",
        "columns": [
            ("request", "Solicitud", 0.9),
            ("date", "Fecha entrega", 1.1),
            ("warehouse_user", "Responsable almacén", 1.3),
            ("requester", "Solicitante", 1.3),
            ("code", "Código", 0.8),
            ("material", "Material", 1.3),
            ("unit", "Unidad", 0.7),
            ("requested", "Solicitado", 0.9),
            ("approved", "Aprobado", 0.9),
            ("delivered", "Entrega registrada", 1.0),
            ("total_delivered", "Total entregado", 1.0),
            ("remaining", "Stock posterior", 1.0),
            ("reason", "Observaciones", 1.5),
        ],
    },
}


# ============================================================
# UTILIDADES
# ============================================================

def _roles(user: User) -> set[str]:
    return {role.name for role in user.roles}


def _is_admin(user: User) -> bool:
    return "ADMIN" in _roles(user)


def _date_filter(statement, column, date_from, date_to):
    if date_from:
        start = datetime.combine(
            date_from,
            time.min,
            tzinfo=timezone.utc,
        )
        statement = statement.where(column >= start)

    if date_to:
        end = datetime.combine(
            date_to + timedelta(days=1),
            time.min,
            tzinfo=timezone.utc,
        )
        statement = statement.where(column < end)

    return statement


def _date_text(value):
    if value is None:
        return "—"

    return value.strftime("%d/%m/%Y %H:%M")


def _quantity(value):
    if value is None:
        value = Decimal("0")

    return f"{Decimal(str(value)):,.2f}"


def _short_id(value):
    return str(value)[:8].upper() if value else "—"


def _status_text(value):
    if value is None:
        return "—"

    labels = {
        "PENDING_SECRETARY": "Pendiente de Secretaría",
        "IN_CONSOLIDATION": "En consolidación",
        "CONSOLIDATED": "Consolidada",
        "CORRECTION_REQUESTED": "Corrección solicitada",
        "PENDING_APPROVAL": "Pendiente de aprobación",
        "DRAFT": "Borrador",
        "APPROVED": "Aprobada",
        "REJECTED": "Rechazada",
        "PARTIALLY_DELIVERED": "Entrega parcial",
        "DELIVERED": "Entregada",
        "CANCELLED": "Cancelada",
        "SENT_TO_WAREHOUSE": "Enviada a almacén",
        "COMPLETED": "Completada",
    }

    return labels.get(
        str(value),
        str(value).replace("_", " ").title(),
    )


def _empty_result(report_key, current_user, date_from, date_to):
    return {
        "report_key": report_key,
        "title": REPORTS[report_key]["title"],
        "generated_at": _date_text(datetime.now()),
        "generated_by": (
            current_user.full_name or current_user.email
        ),
        "date_from": date_from.isoformat() if date_from else None,
        "date_to": date_to.isoformat() if date_to else None,
        "total_records": 0,
        "summary": {
            "requested": "0.00",
            "approved": "0.00",
            "delivered": "0.00",
        },
        "columns": [
            {"key": key, "label": label}
            for key, label, _ in REPORTS[report_key]["columns"]
        ],
        "rows": [],
    }


def _summary(rows, report_key):
    requested = Decimal("0")
    approved = Decimal("0")
    delivered = Decimal("0")

    # Las entregas pueden tener varias filas para un mismo artículo.
    # Solicitado y aprobado se cuentan una sola vez por artículo.
    counted_items = set()

    for row in rows:
        item_id = row.get("_request_item_id")

        if report_key == "warehouse-deliveries":
            if item_id not in counted_items:
                requested += Decimal(str(row.get("_requested_raw", 0)))
                approved += Decimal(str(row.get("_approved_raw", 0)))
                counted_items.add(item_id)

            delivered += Decimal(str(row.get("_delivered_raw", 0)))

        else:
            requested += Decimal(str(row.get("_requested_raw", 0)))
            approved += Decimal(str(row.get("_approved_raw", 0)))
            delivered += Decimal(str(row.get("_delivered_raw", 0)))

    return {
        "requested": _quantity(requested),
        "approved": _quantity(approved),
        "delivered": _quantity(delivered),
    }


def _public_row(row):
    return {
        key: value
        for key, value in row.items()
        if not key.startswith("_")
    }


def _request_options():
    return (
        selectinload(MaterialRequest.requester),
        selectinload(MaterialRequest.approved_by),
        selectinload(MaterialRequest.items).selectinload(
            RequestItem.material
        ),
    )


def _request_rows(request, consolidation=None):
    rows = []

    for item in request.items:
        material = item.material

        rows.append({
            "request": _short_id(request.id),
            "date": _date_text(request.created_at),
            "requester": request.requester.full_name,
            "purpose": request.purpose or "—",
            "status": _status_text(request.status),
            "approved_by": (
                request.approved_by.full_name
                if request.approved_by else "—"
            ),
            "code": material.code,
            "material": material.name,
            "unit": material.unit,
            "requested": _quantity(item.quantity_requested),
            "approved": _quantity(item.quantity_approved),
            "delivered": _quantity(item.quantity_delivered),
            "notes": item.notes or "—",
            "_request_item_id": item.id,
            "_requested_raw": item.quantity_requested or 0,
            "_approved_raw": item.quantity_approved or 0,
            "_delivered_raw": item.quantity_delivered or 0,
        })

    return rows


# ============================================================
# GENERACIÓN DE DATOS
# ============================================================

def get_report_data(
    db: Session,
    report_key: str,
    current_user: User,
    date_from: date | None = None,
    date_to: date | None = None,
) -> dict:

    if report_key not in REPORTS:
        raise ValueError("Tipo de reporte no válido.")

    if date_from and date_to and date_from > date_to:
        raise ValueError(
            "La fecha inicial no puede ser posterior a la final."
        )

    result = _empty_result(
        report_key,
        current_user,
        date_from,
        date_to,
    )

    rows = []
    admin = _is_admin(current_user)

    # --------------------------------------------------------
    # 1. SOLICITUDES PERSONALES
    # ADMIN: todas las solicitudes.
    # RESTO: solamente las propias.
    # --------------------------------------------------------

    if report_key == "my-requests":

        statement = (
            select(MaterialRequest)
            .options(*_request_options())
            .order_by(MaterialRequest.created_at.desc())
        )

        if not admin:
            statement = statement.where(
                MaterialRequest.requester_id == current_user.id
            )

        statement = _date_filter(
            statement,
            MaterialRequest.created_at,
            date_from,
            date_to,
        )

        requests = db.scalars(statement).unique().all()

        for request in requests:
            rows.extend(_request_rows(request))

    # --------------------------------------------------------
    # 2. SECRETARÍA
    # Incluye solicitudes asignadas aunque todavía no estén
    # dentro de una consolidación.
    # ADMIN: todas las solicitudes.
    # --------------------------------------------------------

    elif report_key == "secretary-consolidations":

        consolidation_map = {}

        consolidation_statement = (
            select(ConsolidatedRequestItem)
            .join(
                ConsolidatedRequest,
                ConsolidatedRequest.id
                == ConsolidatedRequestItem.consolidated_request_id,
            )
            .options(
                selectinload(
                    ConsolidatedRequestItem.consolidated_request
                )
            )
        )

        if not admin:
            consolidation_statement = consolidation_statement.where(
                ConsolidatedRequest.secretary_id == current_user.id
            )

        consolidation_items = db.scalars(
            consolidation_statement
        ).unique().all()

        for consolidated_item in consolidation_items:
            consolidation_map[
                consolidated_item.request_item_id
            ] = consolidated_item.consolidated_request

        if admin:
            requests_statement = (
                select(MaterialRequest)
                .options(*_request_options())
                .order_by(MaterialRequest.created_at.desc())
            )

        else:
            assigned_user_ids = set(
                db.scalars(
                    select(UserReporting.user_id).where(
                        UserReporting.secretary_id == current_user.id
                    )
                ).all()
            )

            linked_request_ids = set(
                db.scalars(
                    select(RequestItem.request_id)
                    .join(
                        ConsolidatedRequestItem,
                        ConsolidatedRequestItem.request_item_id
                        == RequestItem.id,
                    )
                    .join(
                        ConsolidatedRequest,
                        ConsolidatedRequest.id
                        == ConsolidatedRequestItem.consolidated_request_id,
                    )
                    .where(
                        ConsolidatedRequest.secretary_id
                        == current_user.id
                    )
                ).all()
            )

            if not assigned_user_ids and not linked_request_ids:
                requests_statement = (
                    select(MaterialRequest)
                    .where(False)
                    .options(*_request_options())
                )
            else:
                from sqlalchemy import or_

                conditions = []

                if assigned_user_ids:
                    conditions.append(
                        MaterialRequest.requester_id.in_(
                            assigned_user_ids
                        )
                    )

                if linked_request_ids:
                    conditions.append(
                        MaterialRequest.id.in_(linked_request_ids)
                    )

                requests_statement = (
                    select(MaterialRequest)
                    .where(or_(*conditions))
                    .options(*_request_options())
                    .order_by(MaterialRequest.created_at.desc())
                )

        requests_statement = _date_filter(
            requests_statement,
            MaterialRequest.created_at,
            date_from,
            date_to,
        )

        requests = db.scalars(
            requests_statement
        ).unique().all()

        for request in requests:
            for item in request.items:
                consolidation = consolidation_map.get(item.id)

                rows.append({
                    "request": _short_id(request.id),
                    "consolidation": (
                        _short_id(consolidation.id)
                        if consolidation else "Sin consolidar"
                    ),
                    "created_at": _date_text(request.created_at),
                    "requester": request.requester.full_name,
                    "purpose": request.purpose or "—",
                    "request_status": _status_text(request.status),
                    "consolidation_status": (
                        _status_text(consolidation.status)
                        if consolidation else "Sin consolidar"
                    ),
                    "code": item.material.code,
                    "material": item.material.name,
                    "unit": item.material.unit,
                    "requested": _quantity(item.quantity_requested),
                    "approved": _quantity(item.quantity_approved),
                    "delivered": _quantity(item.quantity_delivered),
                    "_request_item_id": item.id,
                    "_requested_raw": item.quantity_requested or 0,
                    "_approved_raw": item.quantity_approved or 0,
                    "_delivered_raw": item.quantity_delivered or 0,
                })

    # --------------------------------------------------------
    # 3. SUPERVISIÓN
    # Incluye consolidaciones asignadas al supervisor y las
    # que aprobó. ADMIN: todas.
    # --------------------------------------------------------

    elif report_key == "supervisor-consolidations":

        statement = (
            select(ConsolidatedRequest)
            .options(
                selectinload(ConsolidatedRequest.secretary),
                selectinload(ConsolidatedRequest.approved_by),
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
            )
            .order_by(ConsolidatedRequest.created_at.desc())
        )

        if not admin:
            from sqlalchemy import or_

            statement = statement.where(
                or_(
                    ConsolidatedRequest.primary_supervisor_id
                    == current_user.id,
                    ConsolidatedRequest.alternate_supervisor_id
                    == current_user.id,
                    ConsolidatedRequest.approved_by_id
                    == current_user.id,
                )
            )

        statement = _date_filter(
            statement,
            ConsolidatedRequest.created_at,
            date_from,
            date_to,
        )

        consolidations = db.scalars(
            statement
        ).unique().all()

        for consolidation in consolidations:
            for consolidated_item in consolidation.items:
                item = consolidated_item.request_item
                request = item.request

                rows.append({
                    "consolidation": _short_id(consolidation.id),
                    "created_at": _date_text(consolidation.created_at),
                    "approved_at": _date_text(consolidation.approved_at),
                    "secretary": (
                        consolidation.secretary.full_name
                        if consolidation.secretary else "—"
                    ),
                    "approved_by": (
                        consolidation.approved_by.full_name
                        if consolidation.approved_by else "Pendiente"
                    ),
                    "consolidation_status": _status_text(
                        consolidation.status
                    ),
                    "request": _short_id(request.id),
                    "requester": request.requester.full_name,
                    "purpose": request.purpose or "—",
                    "code": item.material.code,
                    "material": item.material.name,
                    "unit": item.material.unit,
                    "requested": _quantity(item.quantity_requested),
                    "approved": _quantity(item.quantity_approved),
                    "delivered": _quantity(item.quantity_delivered),
                    "_request_item_id": item.id,
                    "_requested_raw": item.quantity_requested or 0,
                    "_approved_raw": item.quantity_approved or 0,
                    "_delivered_raw": item.quantity_delivered or 0,
                })

    # --------------------------------------------------------
    # 4. INVENTARIO
    # Incluye materiales activos e inactivos.
    # Materiales sin fila de inventario aparecen con existencia 0.
    # --------------------------------------------------------

    elif report_key == "warehouse-inventory":

        statement = (
            select(Material)
            .options(selectinload(Material.inventory))
            .order_by(Material.code)
        )

        materials = db.scalars(statement).unique().all()

        for material in materials:
            inventory = material.inventory

            quantity = (
                inventory.quantity
                if inventory else Decimal("0")
            )

            minimum = (
                inventory.min_quantity
                if inventory else Decimal("0")
            )

            if not material.is_active:
                status = "Inactivo"
            elif quantity <= minimum:
                status = "Stock bajo"
            else:
                status = "Disponible"

            rows.append({
                "code": material.code,
                "material": material.name,
                "description": material.description or "—",
                "unit": material.unit,
                "quantity": _quantity(quantity),
                "minimum": _quantity(minimum),
                "status": status,
            })

    # --------------------------------------------------------
    # 5. ENTREGAS DE ALMACÉN
    # Cada movimiento EXIT representa una entrega real.
    # Se conserva el historial de entregas parciales.
    # --------------------------------------------------------

    elif report_key == "warehouse-deliveries":

        statement = (
            select(InventoryMovement)
            .options(
                selectinload(InventoryMovement.inventory)
                .selectinload(Inventory.material),
                selectinload(InventoryMovement.request)
                .selectinload(MaterialRequest.requester),
                selectinload(InventoryMovement.request_item)
                .selectinload(RequestItem.material),
            )
            .where(
                InventoryMovement.movement_type == "EXIT",
                InventoryMovement.request_id.is_not(None),
                InventoryMovement.request_item_id.is_not(None),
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

        user_ids = {
            movement.user_id
            for movement in movements
        }

        users_by_id = {}

        if user_ids:
            users = db.scalars(
                select(User).where(User.id.in_(user_ids))
            ).all()

            users_by_id = {
                user.id: user
                for user in users
            }

        for movement in movements:
            request = movement.request
            item = movement.request_item
            material = movement.inventory.material

            if request is None or item is None:
                continue

            warehouse_user = users_by_id.get(movement.user_id)

            rows.append({
                "request": _short_id(request.id),
                "date": _date_text(movement.created_at),
                "warehouse_user": (
                    warehouse_user.full_name
                    if warehouse_user else "Usuario desconocido"
                ),
                "requester": request.requester.full_name,
                "code": material.code,
                "material": material.name,
                "unit": material.unit,
                "requested": _quantity(item.quantity_requested),
                "approved": _quantity(item.quantity_approved),
                "delivered": _quantity(movement.quantity),
                "total_delivered": _quantity(item.quantity_delivered),
                "remaining": _quantity(movement.new_quantity),
                "reason": movement.reason or "—",
                "_request_item_id": item.id,
                "_requested_raw": item.quantity_requested or 0,
                "_approved_raw": item.quantity_approved or 0,
                "_delivered_raw": movement.quantity or 0,
            })

    result["rows"] = [_public_row(row) for row in rows]
    result["total_records"] = len(rows)
    result["summary"] = _summary(rows, report_key)

    return result


# ============================================================
# PDF
# ============================================================

def _pdf_styles():
    styles = getSampleStyleSheet()

    styles.add(ParagraphStyle(
        name="ReportHeading",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=16,
        leading=20,
        alignment=TA_LEFT,
        textColor=colors.HexColor("#1E3558"),
        spaceAfter=5,
    ))

    styles.add(ParagraphStyle(
        name="ReportMeta",
        parent=styles["Normal"],
        fontSize=8,
        leading=11,
        textColor=colors.HexColor("#64748B"),
        spaceAfter=3,
    ))

    styles.add(ParagraphStyle(
        name="ReportCell",
        parent=styles["Normal"],
        fontName="Helvetica",
        fontSize=6.5,
        leading=8,
        textColor=colors.HexColor("#263449"),
        wordWrap="CJK",
        splitLongWords=1,
    ))

    styles.add(ParagraphStyle(
        name="ReportHeaderCell",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=6.5,
        leading=8,
        alignment=TA_CENTER,
        textColor=colors.white,
        wordWrap="CJK",
    ))

    styles.add(ParagraphStyle(
        name="ReportSummary",
        parent=styles["Normal"],
        fontSize=8,
        leading=11,
        textColor=colors.HexColor("#334155"),
    ))

    return styles


def _safe_paragraph(value, style):
    text = "—" if value is None or value == "" else str(value)
    return Paragraph(escape(text), style)


def _draw_page(canvas, document):
    canvas.saveState()

    page_width, _ = landscape(A4)

    canvas.setStrokeColor(colors.HexColor("#DCE3EC"))
    canvas.setLineWidth(0.5)
    canvas.line(
        12 * mm,
        10 * mm,
        page_width - 12 * mm,
        10 * mm,
    )

    canvas.setFont("Helvetica", 7)
    canvas.setFillColor(colors.HexColor("#64748B"))

    canvas.drawString(
        12 * mm,
        6 * mm,
        "AssetFlow | Reporte generado por el sistema",
    )

    canvas.drawRightString(
        page_width - 12 * mm,
        6 * mm,
        f"Página {document.page}",
    )

    canvas.restoreState()


def report_pdf(report_data: dict) -> bytes:
    report_key = report_data["report_key"]
    definition = REPORTS[report_key]

    buffer = BytesIO()

    document = SimpleDocTemplate(
        buffer,
        pagesize=landscape(A4),
        rightMargin=10 * mm,
        leftMargin=10 * mm,
        topMargin=12 * mm,
        bottomMargin=17 * mm,
        title=report_data["title"],
        author="AssetFlow",
        pageCompression=1,
    )

    styles = _pdf_styles()

    story = [
        Paragraph(
            escape(report_data["title"]),
            styles["ReportHeading"],
        ),
        Paragraph(
            f"Responsable: {escape(report_data['generated_by'])}",
            styles["ReportMeta"],
        ),
        Paragraph(
            f"Generado: {escape(report_data['generated_at'])}",
            styles["ReportMeta"],
        ),
    ]

    if report_data["date_from"] or report_data["date_to"]:
        period = (
            f"Período: {report_data['date_from'] or 'Inicio'} "
            f"al {report_data['date_to'] or 'Actualidad'}"
        )
    else:
        period = "Período: Todo el historial disponible"

    story.append(Paragraph(escape(period), styles["ReportMeta"]))
    story.append(Spacer(1, 4 * mm))

    summary_data = [[
        _safe_paragraph(
            f"Registros: {report_data['total_records']}",
            styles["ReportSummary"],
        ),
        _safe_paragraph(
            f"Solicitado: {report_data['summary']['requested']}",
            styles["ReportSummary"],
        ),
        _safe_paragraph(
            f"Aprobado: {report_data['summary']['approved']}",
            styles["ReportSummary"],
        ),
        _safe_paragraph(
            f"Entregado: {report_data['summary']['delivered']}",
            styles["ReportSummary"],
        ),
    ]]

    summary_table = Table(
        summary_data,
        colWidths=[document.width * 0.25] * 4,
    )

    summary_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F1F5F9")),
        ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#DCE3EC")),
        ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#DCE3EC")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 6),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 6),
    ]))

    story.append(summary_table)
    story.append(Spacer(1, 4 * mm))

    columns = definition["columns"]

    headers = [
        _safe_paragraph(label, styles["ReportHeaderCell"])
        for _, label, _ in columns
    ]

    table_data = [headers]

    if report_data["rows"]:
        for row in report_data["rows"]:
            table_data.append([
                _safe_paragraph(
                    row.get(key, "—"),
                    styles["ReportCell"],
                )
                for key, _, _ in columns
            ])
    else:
        empty_cell = Paragraph(
            "No existen registros para el período seleccionado.",
            styles["ReportCell"],
        )
        table_data.append(
            [empty_cell] + [""] * (len(columns) - 1)
        )

    total_weight = sum(weight for _, _, weight in columns)

    widths = [
        document.width * (weight / total_weight)
        for _, _, weight in columns
    ]

    table = LongTable(
        table_data,
        colWidths=widths,
        repeatRows=1,
        hAlign="LEFT",
        splitByRow=1,
    )

    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#263D63")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#DCE3EC")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
        ("TOPPADDING", (0, 0), (-1, -1), 4),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [
            colors.white,
            colors.HexColor("#F7F9FC"),
        ]),
    ]))

    story.append(table)

    document.build(
        story,
        onFirstPage=_draw_page,
        onLaterPages=_draw_page,
    )

    buffer.seek(0)
    return buffer.getvalue()
