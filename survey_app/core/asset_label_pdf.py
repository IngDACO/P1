"""Etiqueta imprimible de un activo: QR + nombre + ID + datos, para pegar en el equipo."""
import io as _io

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Image, Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from core.i18n import d          # v436: la etiqueta va SIEMPRE en el idioma base

C_BRAND = colors.HexColor("#1a3a5c")
C_MUTE = colors.HexColor("#7a8699")


from core.pdf_texto import esc_pdf       # v653 · el texto de la hoja, escapado


def generate_label_pdf(activo: dict, qr_png: bytes, grupo_nombre: str = "") -> bytes:
    """La etiqueta de UN activo."""
    return _pdf([_tarjeta(activo, qr_png, grupo_nombre)], d("Label {id}", id=activo.get("ID", "")))


def generate_labels_pdf(activos_qr, grupo_nombre: str = "") -> bytes:
    """v744 · B5 · Las de VARIOS activos en un PDF (`[(activo, qr_png)]`), una tras otra: tras retirar una categoría, las
    pegadas en la caja dicen la vieja. La tarjeta no se parte entre páginas (una tabla de una fila salta entera)."""
    _t = []
    for activo, qr_png in activos_qr:
        if _t:
            _t.append(Spacer(1, 10 * mm))
        _t.append(_tarjeta(activo, qr_png, grupo_nombre))
    return _pdf(_t, d("Labels"))


def _pdf(story, titulo) -> bytes:
    buf = _io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                            topMargin=18 * mm, bottomMargin=18 * mm, title=titulo)
    doc.build(story)
    return buf.getvalue()


def _tarjeta(activo: dict, qr_png: bytes, grupo_nombre: str = ""):
    ss = getSampleStyleSheet()
    nom = ParagraphStyle("nom", parent=ss["Normal"], fontSize=20, leading=23,
                         fontName="Helvetica-Bold", textColor=C_BRAND)
    idst = ParagraphStyle("idst", parent=ss["Normal"], fontSize=13, leading=16,
                          fontName="Helvetica-Bold")
    sub = ParagraphStyle("sub", parent=ss["Normal"], fontSize=10, leading=14, textColor=C_MUTE)

    qr = Image(_io.BytesIO(qr_png), width=48 * mm, height=48 * mm)
    lineas = [Paragraph(esc_pdf(activo.get("Name", "")), nom),
              Paragraph(esc_pdf(activo.get("ID", "")), idst)]
    # ⚠️ Las ramas van por la CLAVE, nunca por el texto de la etiqueta: al traducir
    # «Marca/Modelo» a «Make/Model» la comparación por texto dejó de cumplirse y esa
    # línea desapareció de la etiqueta, sin ningún error. Es el modo de fallo típico
    # de una traducción, y lo cometí en el primer módulo que toqué.
    for lbl, key in ((d("Category"), "Category"), (d("Make/Model"), None), (d("Serial"), "Serial")):
        if key is None:
            v = " ".join(x for x in (str(activo.get("Brand", "")).strip(),
                                     str(activo.get("Model", "")).strip()) if x)
        else:
            v = str(activo.get(key, "")).strip()
        if v:
            lineas.append(Paragraph(f"{lbl}: {esc_pdf(v)}", sub))
    if grupo_nombre:
        lineas.append(Spacer(1, 4))
        lineas.append(Paragraph(esc_pdf(grupo_nombre), sub))

    card = Table([[qr, lineas]], colWidths=[52 * mm, 122 * mm])
    card.setStyle(TableStyle([
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("BOX", (0, 0), (-1, -1), 1.2, C_BRAND),
        ("LEFTPADDING", (0, 0), (-1, -1), 10), ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 12), ("BOTTOMPADDING", (0, 0), (-1, -1), 12)]))
    return card
