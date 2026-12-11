"""PDF helpers built on ReportLab: a plain document layout (receipts, result cards, statements)
and a download response. Certificates draw their own layout (app/modules/certificates)."""

import io
from collections.abc import Sequence

from fastapi.responses import Response
from reportlab.graphics.barcode.qr import QrCodeWidget
from reportlab.graphics.shapes import Drawing
from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from app.core.config import settings


def qr_drawing(data: str, size_mm: float = 30) -> Drawing:
    """A QR code as a ReportLab drawing (a flowable, or draw it on a canvas)."""
    widget = QrCodeWidget(data)
    x0, y0, x1, y1 = widget.getBounds()
    size = size_mm * mm
    drawing = Drawing(size, size, transform=[size / (x1 - x0), 0, 0, size / (y1 - y0), 0, 0])
    drawing.add(widget)
    return drawing


def simple_document(
    title: str,
    *,
    subtitle: str | None = None,
    details: Sequence[tuple[str, str]] = (),
    table: tuple[Sequence[str], Sequence[Sequence[str]]] | None = None,
    notes: Sequence[str] = (),
    qr_data: str | None = None,
) -> bytes:
    """Platform name, title, a two-column details block, an optional table and notes."""
    styles = getSampleStyleSheet()
    story: list = [
        Paragraph(settings.platform_name, styles["Title"]),
        Paragraph(title, styles["Heading2"]),
    ]
    if subtitle:
        story.append(Paragraph(subtitle, styles["Normal"]))
    story.append(Spacer(1, 6 * mm))

    if details:
        block = Table([[k, v] for k, v in details], colWidths=[55 * mm, 115 * mm])
        block.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (0, -1), "Helvetica-Bold"),
                    ("VALIGN", (0, 0), (-1, -1), "TOP"),
                    ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
                ]
            )
        )
        story += [block, Spacer(1, 6 * mm)]

    if table:
        headers, rows = table
        grid = Table([list(headers), *[list(r) for r in rows]], repeatRows=1)
        grid.setStyle(
            TableStyle(
                [
                    ("FONTNAME", (0, 0), (-1, 0), "Helvetica-Bold"),
                    ("BACKGROUND", (0, 0), (-1, 0), colors.HexColor("#eef5ff")),
                    ("GRID", (0, 0), (-1, -1), 0.5, colors.HexColor("#cbd5e1")),
                    ("FONTSIZE", (0, 0), (-1, -1), 9),
                ]
            )
        )
        story += [grid, Spacer(1, 6 * mm)]

    for note in notes:
        story.append(Paragraph(note, styles["Italic"]))
    if qr_data:
        story += [Spacer(1, 4 * mm), qr_drawing(qr_data, 28)]

    buffer = io.BytesIO()
    SimpleDocTemplate(buffer, pagesize=A4, title=title, author=settings.platform_name).build(story)
    return buffer.getvalue()


def pdf_response(data: bytes, filename: str, *, inline: bool = True) -> Response:
    """`filename` without extension."""
    disposition = "inline" if inline else "attachment"
    return Response(
        content=data,
        media_type="application/pdf",
        headers={"Content-Disposition": f'{disposition}; filename="{filename}.pdf"'},
    )
