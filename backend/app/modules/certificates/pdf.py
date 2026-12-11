"""Draws a certificate as a one-page landscape A4 PDF (Section 15.3).

The renderer works from a plain `CertificateArt` value, so issued certificates and template
previews share one layout.
"""

import io
import logging
from dataclasses import dataclass, field
from datetime import date
from pathlib import Path

from reportlab.graphics import renderPDF
from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A4, landscape
from reportlab.lib.utils import ImageReader, simpleSplit
from reportlab.pdfbase.pdfmetrics import stringWidth
from reportlab.pdfgen import canvas

from app.core.config import settings
from app.core.pdf import qr_drawing
from app.modules.certificates.models import CertificateType
from app.modules.certificates.schemas import TemplateLayout

logger = logging.getLogger(__name__)

DEFAULT_TITLES = {
    CertificateType.COURSE_COMPLETION: "Certificate of Completion",
    CertificateType.TEST_ACHIEVEMENT: "Certificate of Achievement",
    CertificateType.MERIT: "Certificate of Merit",
    CertificateType.PARTICIPATION: "Certificate of Participation",
}

# Standard PDF fonts: (regular, bold, italic). They cover Latin script only.
FONTS = {
    "Helvetica": ("Helvetica", "Helvetica-Bold", "Helvetica-Oblique"),
    "Times-Roman": ("Times-Roman", "Times-Bold", "Times-Italic"),
    "Courier": ("Courier", "Courier-Bold", "Courier-Oblique"),
}


@dataclass
class CertificateArt:
    number: str
    type: CertificateType
    title: str
    student_name: str
    issued_on: date
    verify_url: str
    teacher_name: str | None = None
    score_text: str | None = None
    grade: str | None = None
    rank: int | None = None
    period_start: date | None = None
    period_end: date | None = None
    revoked: bool = False
    layout: TemplateLayout = field(default_factory=TemplateLayout)
    background: Path | None = None
    logo: Path | None = None
    authorised_signature: Path | None = None
    teacher_signature: Path | None = None


def format_day(value: date) -> str:
    return f"{value.day} {value.strftime('%b %Y')}"


def ordinal(n: int) -> str:
    suffix = "th" if 10 <= n % 100 <= 20 else {1: "st", 2: "nd", 3: "rd"}.get(n % 10, "th")
    return f"{n}{suffix}"


def body_lines(art: CertificateArt) -> list[str]:
    """The sentences under the student's name."""
    if art.type == CertificateType.COURSE_COMPLETION:
        lines = [f"has successfully completed {art.title}"]
    elif art.type == CertificateType.TEST_ACHIEVEMENT:
        lines = [f"has passed the test \u201c{art.title}\u201d"]
    elif art.type == CertificateType.MERIT:
        place = ordinal(art.rank) if art.rank else "a top"
        lines = [f"has secured the {place} rank in \u201c{art.title}\u201d"]
    else:
        lines = [f"has participated in {art.title}"]

    if art.score_text:
        lines.append(
            f"with a score of {art.score_text}" + (f", grade {art.grade}" if art.grade else "")
        )
    elif art.grade:
        lines.append(f"with grade {art.grade}")
    if art.period_start and art.period_end:
        lines.append(f"from {format_day(art.period_start)} to {format_day(art.period_end)}")
    elif art.period_start:
        lines.append(f"from {format_day(art.period_start)}")
    return lines


def _draw_image(
    pdf: canvas.Canvas, path: Path | None, x: float, y: float, w: float, h: float
) -> bool:
    """Draw an image fitted inside the box (x, y, w, h), centred. A broken file is skipped."""
    if path is None:
        return False
    try:
        reader = ImageReader(str(path))
        iw, ih = reader.getSize()
        scale = min(w / iw, h / ih)
        dw, dh = iw * scale, ih * scale
        pdf.drawImage(reader, x + (w - dw) / 2, y + (h - dh) / 2, dw, dh, mask="auto")
    except Exception:  # an unreadable image must not stop the certificate
        logger.warning("Could not draw certificate image %s", path, exc_info=True)
        return False
    return True


def _fit_font_size(text: str, font: str, start: float, minimum: float, max_width: float) -> float:
    size = start
    while size > minimum and stringWidth(text, font, size) > max_width:
        size -= 1
    return size


def render_certificate(art: CertificateArt) -> bytes:
    regular, bold, italic = FONTS.get(art.layout.font, FONTS["Helvetica"])
    primary = HexColor(art.layout.primary_color)
    accent = HexColor(art.layout.accent_color)
    text = HexColor(art.layout.text_color)
    page_w, page_h = landscape(A4)
    title_text = art.layout.title or DEFAULT_TITLES[art.type]

    buffer = io.BytesIO()
    pdf = canvas.Canvas(buffer, pagesize=(page_w, page_h))
    pdf.setTitle(f"{title_text} - {art.student_name}")
    pdf.setAuthor(settings.platform_name)
    pdf.setSubject(f"Certificate {art.number}")

    if art.background:
        _draw_image(pdf, art.background, 0, 0, page_w, page_h)
    if art.layout.show_border:
        pdf.setStrokeColor(primary)
        pdf.setLineWidth(4)
        pdf.rect(22, 22, page_w - 44, page_h - 44)
        pdf.setLineWidth(1)
        pdf.rect(32, 32, page_w - 64, page_h - 64)

    # Logo and platform name (without a logo the block starts lower, to stay balanced)
    y = page_h - 92
    if _draw_image(pdf, art.logo, page_w / 2 - 90, page_h - 112, 180, 56):
        y = page_h - 132
    pdf.setFillColor(primary)
    pdf.setFont(bold, 13)
    pdf.drawCentredString(page_w / 2, y, settings.platform_name.upper())

    # Title
    y -= 52
    title_size = _fit_font_size(title_text, bold, 34, 20, page_w - 160)
    pdf.setFont(bold, title_size)
    pdf.drawCentredString(page_w / 2, y, title_text)

    # "This is to certify that" + name
    y -= 38
    pdf.setFillColor(text)
    pdf.setFont(italic, 14)
    pdf.drawCentredString(page_w / 2, y, "This is to certify that")
    y -= 44
    name_size = _fit_font_size(art.student_name, bold, 30, 16, page_w - 200)
    pdf.setFillColor(accent)
    pdf.setFont(bold, name_size)
    pdf.drawCentredString(page_w / 2, y, art.student_name)
    pdf.setStrokeColor(accent)
    pdf.setLineWidth(0.8)
    pdf.line(page_w / 2 - 230, y - 10, page_w / 2 + 230, y - 10)

    # Body
    y -= 38
    pdf.setFillColor(text)
    pdf.setFont(regular, 15)
    for sentence in body_lines(art):
        for line in simpleSplit(sentence, regular, 15, page_w - 220):
            pdf.drawCentredString(page_w / 2, y, line)
            y -= 21

    # Signatures: teacher on the left, authorised signatory on the right
    sig_y = 118
    if art.teacher_name:
        _draw_image(pdf, art.teacher_signature, 120, sig_y, 150, 46)
        pdf.setStrokeColor(text)
        pdf.line(110, sig_y - 4, 280, sig_y - 4)
        pdf.setFont(bold, 12)
        pdf.drawCentredString(195, sig_y - 20, art.teacher_name)
        pdf.setFont(regular, 10)
        pdf.drawCentredString(195, sig_y - 34, "Teacher")
    if art.authorised_signature:
        _draw_image(pdf, art.authorised_signature, page_w - 270, sig_y, 150, 46)
        pdf.setStrokeColor(text)
        pdf.line(page_w - 280, sig_y - 4, page_w - 110, sig_y - 4)
        pdf.setFont(regular, 10)
        pdf.drawCentredString(page_w - 195, sig_y - 20, "Authorised signatory")
        pdf.drawCentredString(page_w - 195, sig_y - 34, settings.platform_name)

    # QR code, number and date in the middle
    qr_size_mm = 24
    qr = qr_drawing(art.verify_url, qr_size_mm)
    qr_x = page_w / 2 - qr.width / 2
    renderPDF.draw(qr, pdf, qr_x, 70)
    pdf.setFillColor(text)
    pdf.setFont(regular, 9)
    pdf.drawCentredString(
        page_w / 2, 60, f"Certificate No. {art.number}  |  Issued on {format_day(art.issued_on)}"
    )
    pdf.setFont(regular, 7)
    pdf.drawCentredString(page_w / 2, 50, f"Verify at {art.verify_url}")
    if art.layout.footer_text:
        pdf.setFont(italic, 8)
        pdf.drawCentredString(page_w / 2, 40, art.layout.footer_text)

    if art.revoked:
        pdf.saveState()
        pdf.translate(page_w / 2, page_h / 2)
        pdf.rotate(25)
        pdf.setFillColor(HexColor("#dc2626"))
        pdf.setFillAlpha(0.28)
        pdf.setFont(bold, 96)
        pdf.drawCentredString(0, -30, "REVOKED")
        pdf.restoreState()

    pdf.showPage()
    pdf.save()
    return buffer.getvalue()
