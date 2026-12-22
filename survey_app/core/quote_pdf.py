"""PDF de cotización para enviar al cliente (texto en INGLÉS, v436) (v353).

Misma cara que `invoice_pdf` a propósito: quien recibe la cotización y luego la factura
tiene que ver dos documentos de la misma casa. Una página A4: marca del grupo +
«COTIZACIÓN», datos (Nº/fecha/**validez**/estado), «Para», tabla de líneas y totales.

⚠️ El cliente NO ve el costo ni el margen. Solo concepto, cantidad y precio — el desglose
de lo que te cuesta es tuyo. Es la diferencia entre una cotización y una hoja de cálculo
interna, y por eso las columnas se arman aquí y no se vuelca la línea entera.
"""
import io as _io

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle

from core import quotes as Q
from core.i18n import d
from core.num import num as _num, dmy

C_BRAND = colors.HexColor("#1a3a5c")
C_LIGHT = colors.HexColor("#e8f1fb")
C_MUTE = colors.HexColor("#7a8699")


from core.pdf_texto import esc_pdf       # v653 · el texto de la hoja, escapado
from core.fallos import LecturaFallida


def _money(v) -> str:
    return f"${_num(v):,.2f}"


def generate_quote_pdf(cot: dict, cliente: dict = None, grupo_nombre: str = "") -> bytes:
    ss = getSampleStyleSheet()
    H = ParagraphStyle("H", parent=ss["Normal"], fontSize=9, leading=12)
    Hb = ParagraphStyle("Hb", parent=ss["Normal"], fontSize=9, leading=12, fontName="Helvetica-Bold")
    sm = ParagraphStyle("sm", parent=ss["Normal"], fontSize=8, textColor=C_MUTE, leading=11)
    mk = ParagraphStyle("mk", parent=ss["Normal"], fontSize=14, fontName="Helvetica-Bold", textColor=C_BRAND)
    ti = ParagraphStyle("ti", parent=ss["Normal"], fontSize=18, fontName="Helvetica-Bold", textColor=C_BRAND)

    buf = _io.BytesIO()
    num = str(cot.get("Number", ""))
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm,
                            topMargin=16 * mm, bottomMargin=16 * mm,
                            title=d("Quote {n}", n=num))
    story = []

    # ⚠️ v575 · el emisor con su nombre LEGAL y su ABN, como la factura (v483) y la colilla
    # (v574): la cabecera decía «cliente1», el identificador INTERNO del grupo. Un fallo
    # leyendo la identidad no impide la cotización.
    _grp = str(cot.get("Group", "")) or grupo_nombre
    try:
        from core import contable
        _ident = contable.identidad(_grp)
    except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
        raise
    except Exception:
        _ident = {}
    marca = str(_ident.get("legal") or "").strip() or grupo_nombre or _grp
    from core.invoice_pdf import emisor_parrafos       # v672 · con su contacto (H24)
    _emisor = emisor_parrafos(_ident, marca, mk, sm)
    head = Table([[_emisor, Paragraph(d("QUOTE"), ti)]],
                 colWidths=[90 * mm, 88 * mm])
    head.setStyle(TableStyle([("ALIGN", (1, 0), (1, 0), "RIGHT"),
                              ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    story += [head, Spacer(1, 10)]

    _ver = int(_num(cot.get("Version"), 1))
    meta = Table([
        [Paragraph(d("Quote no."), sm), Paragraph(esc_pdf(num) + (f"  ·  v{_ver}" if _ver > 1 else ""), Hb)],
        # v575 · DD/MM/YYYY (iban en ISO)
        [Paragraph(d("Date"), sm), Paragraph(dmy(cot.get("Date")), H)],
        [Paragraph(d("Valid until"), sm), Paragraph(dmy(cot.get("ValidUntil")), Hb)],
        # ⚠️ v672 · sin «Status» (H11): «draft» o «sent» es un estado INTERNO, no algo que el cliente deba leer
    ], colWidths=[26 * mm, 34 * mm])
    meta.setStyle(TableStyle([("TOPPADDING", (0, 0), (-1, -1), 1),
                              ("BOTTOMPADDING", (0, 0), (-1, -1), 1)]))

    cli = cliente or {}
    para = [Paragraph(f"<b>{d('To')}</b>", Hb),
            Paragraph(esc_pdf(cot.get("ClientName", "") or cli.get("Name", "") or "—"), H)]
    for k in ("ContactName", "Address", "Email", "Phone"):
        v = str(cli.get(k, "") or "").strip()
        if v:
            para.append(Paragraph(esc_pdf(v), sm))
    bloque = Table([[para, meta]], colWidths=[102 * mm, 76 * mm])
    bloque.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP")]))
    story += [bloque, Spacer(1, 12)]

    # ── Líneas: SIN costo ni margen (ver el módulo) ──────────────
    filas = [[Paragraph(f"<b>{d('Description')}</b>", Hb), Paragraph(f"<b>{d('Qty')}</b>", Hb),
              Paragraph(f"<b>{d('Amount')}</b>", Hb)]]
    for l in Q.lineas_de(cot):
        txt = str(l.get("concepto", ""))
        desc = str(l.get("descripcion", "") or "").strip()
        celda = [Paragraph(esc_pdf(txt), H)] + ([Paragraph(esc_pdf(desc), sm)] if desc else [])
        cant = _num(l.get("cantidad"))
        uni = str(l.get("unidad", "") or "")
        # v582 · un SERVICIO no lleva unidad (cuesta horas × tarifa × cantidad): las líneas
        # viejas traían «hora», en español, y salía «1 hora» por un montaje de 8 h
        if str(l.get("tipo", "")) == "service":
            uni = ""
        cant_txt = f"{cant:g}" + (f" {uni}" if uni and uni != "unit" else "")
        # ⚠️ v664 · un servicio con horas se cuenta en HORAS: salía «Installation labour · 1 ·
        # $10,560» por 160 h de montaje (ciclo 1). `horas` ya es el total de la línea.
        if str(l.get("tipo", "")) == "service" and _num(l.get("horas")) > 0:
            cant_txt = f"{_num(l.get('horas')):g} h"
        filas.append([celda, Paragraph(esc_pdf(cant_txt), H),
                      Paragraph(_money(l.get("precio_total")), H)])
    tab = Table(filas, colWidths=[112 * mm, 24 * mm, 42 * mm], repeatRows=1)
    tab.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), C_LIGHT),
        ("LINEBELOW", (0, 0), (-1, 0), 0.6, C_BRAND),
        ("LINEBELOW", (0, 1), (-1, -1), 0.25, colors.HexColor("#dfe4ec")),
        ("ALIGN", (1, 0), (-1, -1), "RIGHT"),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    story += [tab, Spacer(1, 10)]

    imp_pct = _num(cot.get("TaxPct"))
    tot = [[d("Subtotal"), _money(cot.get("Subtotal"))]]
    if imp_pct > 0:
        tot.append([d("Tax ({pct}%)", pct=f"{imp_pct:g}"), _money(cot.get("Tax"))])
    tot.append([d("TOTAL"), _money(cot.get("Total"))])
    _ult = len(tot) - 1
    t = Table([[Paragraph(a, Hb if i == _ult else H),
                Paragraph(b, Hb if i == _ult else H)] for i, (a, b) in enumerate(tot)],
              colWidths=[42 * mm, 34 * mm], hAlign="RIGHT")
    t.setStyle(TableStyle([("ALIGN", (1, 0), (1, -1), "RIGHT"),
                           ("LINEABOVE", (0, len(tot) - 1), (-1, len(tot) - 1), 0.6, C_BRAND),
                           ("TOPPADDING", (0, 0), (-1, -1), 3),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
    story += [t, Spacer(1, 14)]

    nota = str(cot.get("Note", "") or "").strip()
    if nota:
        story += [Paragraph(f"<b>{d('Notes')}</b>", Hb), Paragraph(esc_pdf(nota), H), Spacer(1, 8)]
    story += [Paragraph(
        d("This quote is valid until {v}. Prices are subject to written "
          "confirmation after that date.", v=dmy(cot.get("ValidUntil"))), sm)]

    doc.build(story)
    return buf.getvalue()
