
from datetime import date, datetime, time, timedelta, timezone
from decimal import Decimal
from html import escape
from io import BytesIO

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_LEFT
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import (
    LongTable,
    PageBreak,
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


REPORTS = {
    "my-requests": {
        "title": "Reporte personal de solicitudes",
        "columns": [
            ("request", "Solicitud", 0.9),
            ("date", "Fecha", 1.2),
            ("status", "Estado", 1.1),
            ("code", "Código", 0.9),
            ("material", "Material", 1.8),
            ("unit", "Unidad", 0.7),
            ("requested", "Solicitado", 0.9),
            ("approved", "Aprobado", 0.9),
            ("delivered", "Entregado", 0.9),
        ],
    },
    "secretary-consolidations": {
        "title": "Reporte de consolidaciones de Secretaría",
        "columns": [
            ("consolidation", "Consolidación", 1.0),
            ("created_at", "Creación", 1.1),
            ("approved_at", "Aprobación", 1.1),
            ("status", "Estado", 1.0),
            ("requester", "Solicitante", 1.4),
            ("code", "Código", 0.8),
            ("material", "Material", 1.5),
            ("unit", "Unidad", 0.7),
            ("requested", "Solicitado", 0.9),
            ("approved", "Aprobado", 0.9),
        ],
    },
    "supervisor-consolidations": {
        "title": "Reporte de consolidaciones aprobadas",
        "columns": [
            ("consolidation", "Consolidación", 1.0),
            ("approved_at", "Aprobación", 1.1),
            ("secretary", "Secretaría", 1.3),
            ("requester", "Solicitante", 1.3),
            ("code", "Código", 0.8),
            ("material", "Material", 1.5),
            ("unit", "Unidad", 0.7),
            ("requested", "Solicitado", 0.9),
            ("approved", "Aprobado", 0.9),
        ],
    },
    "warehouse-inventory": {
        "title": "Reporte de existencias de almacén",
        "columns": [
            ("code", "Código", 1.0),
            ("material", "Material", 1.8),
            ("description", "Descripción", 2.5),
            ("unit", "Unidad", 0.8),
            ("quantity", "Existencia", 1.0),
            ("minimum", "Mínimo", 1.0),
            ("status", "Estado", 1.1),
        ],
    },
    "warehouse-deliveries": {
        "title": "Reporte de materiales entregados",
        "columns": [
            ("request", "Solicitud", 0.9),
            ("date", "Fecha entrega", 1.1),
            ("requester", "Solicitante", 1.3),
            ("code", "Código", 0.8),
            ("material", "Material", 1.4),
            ("unit", "Unidad", 0.7),
            ("requested", "Solicitado", 0.9),
            ("approved", "Aprobado", 0.9),
            ("delivered", "Entregado", 0.9),
            ("remaining", "Stock restante", 1.0),
        ],
    },
}


def _date_filter(statement, column, date_from, date_to):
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


def _date_text(value):
    if value is None:
        return "—"

    return value.strftime("%d/%m/%Y %H:%M")


def _quantity(value):
    if value is None:
        return "0"

    return f"{Decimal(str(value)):,.2f}"


def _sum_quantity(rows, key):
    total = Decimal("0")

    for row in rows:
        value = str(row.get(key, "0")).replace(",", "")
        total += Decimal(value)

    return _quantity(total)


def _short_id(value):
    return str(value)[:8].upper() if value else "—"


def _status_text(value):
    if value is None:
        return "—"

    value = str(value)

    labels = {
        "PENDING_SECRETARY": "Pendiente de Secretaría",
        "IN_CONSOLIDATION": "En consolidación",
        "PENDING_APPROVAL": "Pendiente de aprobación",
        "APPROVED": "Aprobada",
        "REJECTED": "Rechazada",
        "PARTIALLY_DELIVERED": "Entrega parcial",
        "DELIVERED": "Entregada",
        "CANCELLED": "Cancelada",
        "SENT_TO_WAREHOUSE": "Enviada a almacén",
        "COMPLETED": "Completada",
    }

    return labels.get(value, value.replace("_", " ").title())


def _empty_result(report_key, current_user, date_from, date_to):
    return {
        "report_key": report_key,
        "title": REPORTS[report_key]["title"],
        "generated_at": _date_text(datetime.now()),
        "generated_by": current_user.full_name,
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


def get_report_data(
    db: Session,
    report_key: str,
    current_user: User,
    date_from: date | None = None,
    date_to: date | None = None,
) -> dict:
    if report_key not in REPORTS:
        raise ValueError("Tipo de reporte no válido.")

    result = _empty_result(
        report_key,
        current_user,
        date_from,
        date_to,
    )

    rows = []

    # --------------------------------------------------------
    # 1. SOLICITUDES PERSONALES
    # --------------------------------------------------------

    if report_key == "my-requests":
        statement = (
            select(MaterialRequest)
            .options(
                selectinload(MaterialRequest.items).selectinload(
                    RequestItem.material
                )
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

        for request in requests:
            for item in request.items:
                rows.append({
                    "request": _short_id(request.id),
                    "date": _date_text(request.created_at),
                    "status": _status_text(request.status),
                    "code": item.material.code,
                    "material": item.material.name,
                    "unit": item.material.unit,
                    "requested": _quantity(item.quantity_requested),
                    "approved": _quantity(item.quantity_approved),
                    "delivered": _quantity(item.quantity_delivered),
                })

    # --------------------------------------------------------
    # 2. CONSOLIDACIONES DE SECRETARÍA
    # --------------------------------------------------------

    elif report_key == "secretary-consolidations":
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

        for consolidation in consolidations:
            for consolidated_item in consolidation.items:
                item = consolidated_item.request_item
                request = item.request

                rows.append({
                    "consolidation": _short_id(consolidation.id),
                    "created_at": _date_text(consolidation.created_at),
                    "approved_at": _date_text(consolidation.approved_at),
                    "status": _status_text(consolidation.status),
                    "requester": request.requester.full_name,
                    "code": item.material.code,
                    "material": item.material.name,
                    "unit": item.material.unit,
                    "requested": _quantity(item.quantity_requested),
                    "approved": _quantity(item.quantity_approved),
                })

    # --------------------------------------------------------
    # 3. CONSOLIDACIONES APROBADAS POR SUPERVISIÓN
    # --------------------------------------------------------

    elif report_key == "supervisor-consolidations":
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
                ConsolidatedRequest.status.in_([
                    "APPROVED",
                    "SENT_TO_WAREHOUSE",
                    "COMPLETED",
                ]),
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

        for consolidation in consolidations:
            for consolidated_item in consolidation.items:
                item = consolidated_item.request_item
                request = item.request

                rows.append({
                    "consolidation": _short_id(consolidation.id),
                    "approved_at": _date_text(consolidation.approved_at),
                    "secretary": (
                        consolidation.secretary.full_name
                        if consolidation.secretary
                        else "—"
                    ),
                    "requester": request.requester.full_name,
                    "code": item.material.code,
                    "material": item.material.name,
                    "unit": item.material.unit,
                    "requested": _quantity(item.quantity_requested),
                    "approved": _quantity(item.quantity_approved),
                })

    # --------------------------------------------------------
    # 4. EXISTENCIAS DE ALMACÉN
    # --------------------------------------------------------

    elif report_key == "warehouse-inventory":
        statement = (
            select(Inventory)
            .options(selectinload(Inventory.material))
            .join(Material)
            .order_by(Material.code)
        )

        inventories = db.scalars(statement).unique().all()

        for inventory in inventories:
            material = inventory.material

            if not material.is_active:
                continue

            rows.append({
                "code": material.code,
                "material": material.name,
                "description": material.description or "—",
                "unit": material.unit,
                "quantity": _quantity(inventory.quantity),
                "minimum": _quantity(inventory.min_quantity),
                "status": (
                    "Stock bajo"
                    if inventory.quantity <= inventory.min_quantity
                    else "Disponible"
                ),
            })

    # --------------------------------------------------------
    # 5. ENTREGAS DE ALMACÉN
    # --------------------------------------------------------

    elif report_key == "warehouse-deliveries":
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

        for movement in movements:
            request = movement.request
            item = movement.request_item
            material = movement.inventory.material

            rows.append({
                "request": _short_id(request.id),
                "date": _date_text(movement.created_at),
                "requester": request.requester.full_name,
                "code": material.code,
                "material": material.name,
                "unit": material.unit,
                "requested": _quantity(item.quantity_requested),
                "approved": _quantity(item.quantity_approved),
                "delivered": _quantity(movement.quantity),
                "remaining": _quantity(movement.new_quantity),
            })

    result["rows"] = rows
    result["total_records"] = len(rows)

    
    result["summary"] = {
        "requested": _sum_quantity(rows, "requested"),
        "approved": _sum_quantity(rows, "approved"),
        "delivered": _sum_quantity(rows, "delivered"),
    }


    return result


def _pdf_styles():
    styles = getSampleStyleSheet()

    styles.add(ParagraphStyle(
        name="ReportHeading",
        parent=styles["Title"],
        fontName="Helvetica-Bold",
        fontSize=17,
        leading=21,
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
        fontSize=7,
        leading=9,
        textColor=colors.HexColor("#263449"),
        wordWrap="CJK",
        splitLongWords=1,
    ))

    styles.add(ParagraphStyle(
        name="ReportHeaderCell",
        parent=styles["Normal"],
        fontName="Helvetica-Bold",
        fontSize=7,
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

    page_width, page_height = landscape(A4)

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
        rightMargin=12 * mm,
        leftMargin=12 * mm,
        topMargin=13 * mm,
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
    story.append(Spacer(1, 5 * mm))

    summary_data = [[
        _safe_paragraph(
            f"Registros: {report_data['total_records']}",
            styles["ReportSummary"],
        ),
        _safe_paragraph(
            f"Cantidad solicitada: {report_data['summary']['requested']}",
            styles["ReportSummary"],
        ),
        _safe_paragraph(
            f"Cantidad aprobada: {report_data['summary']['approved']}",
            styles["ReportSummary"],
        ),
        _safe_paragraph(
            f"Cantidad entregada: {report_data['summary']['delivered']}",
            styles["ReportSummary"],
        ),
    ]]

    summary_table = Table(
        summary_data,
        colWidths=[
            document.width * 0.25,
            document.width * 0.25,
            document.width * 0.25,
            document.width * 0.25,
        ],
    )

    summary_table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), colors.HexColor("#F1F5F9")),
        ("BOX", (0, 0), (-1, -1), 0.5, colors.HexColor("#DCE3EC")),
        ("INNERGRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#DCE3EC")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 8),
        ("RIGHTPADDING", (0, 0), (-1, -1), 8),
        ("TOPPADDING", (0, 0), (-1, -1), 7),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
    ]))

    story.append(summary_table)
    story.append(Spacer(1, 5 * mm))

    columns = definition["columns"]

    headers = [
        _safe_paragraph(label, styles["ReportHeaderCell"])
        for _, label, _ in columns
    ]

    table_data = [headers]

    if report_data["rows"]:
        for row in report_data["rows"]:
            table_data.append([
                _safe_paragraph(row.get(key, "—"), styles["ReportCell"])
                for key, _, _ in columns
            ])
    else:
        empty_cell = Paragraph(
            "No existen registros para el período seleccionado.",
            styles["ReportCell"],
        )
        table_data.append([empty_cell] + [""] * (len(columns) - 1))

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
        repeatCols=0,
    )

    table.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#263D63")),
        ("TEXTCOLOR", (0, 0), (-1, 0), colors.white),
        ("GRID", (0, 0), (-1, -1), 0.35, colors.HexColor("#DCE3EC")),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("LEFTPADDING", (0, 0), (-1, -1), 5),
        ("RIGHTPADDING", (0, 0), (-1, -1), 5),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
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
