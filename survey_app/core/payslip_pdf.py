"""Colilla de pago (payslip) en PDF para el usuario.

Una página: empleador (grupo) + «COLILLA DE PAGO / PAYSLIP», datos del empleado
y periodo, base (horas × tarifa), devengos, deducciones, neto a pagar, y los
aportes patronales (super) como informativo.
"""
import io as _io
import json

from reportlab.lib import colors
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.platypus import Paragraph, SimpleDocTemplate, Spacer, Table, TableStyle
from core import i18n
from core.i18n import d
from core.num import num as _num, dmy

C_BRAND = colors.HexColor("#1a3a5c")
C_LIGHT = colors.HexColor("#e8f1fb")
C_MUTE  = colors.HexColor("#7a8699")


from core.pdf_texto import esc_pdf       # v653 · el texto de la hoja, escapado
from core.fallos import LecturaFallida


def _money(v) -> str:
    return f"${_num(v):,.2f}"


def _conceptos(nom):
    try:
        return json.loads(nom.get("ConceptsJSON", "") or "[]")
    except Exception:
        return []


def fondo_super(nomina: dict) -> str:
    """El fondo de super de la persona de la colilla (`Login.SuperFund`, v671), o "" si no está puesto."""
    try:
        from core import auth
        return str((auth.get_user(str(nomina.get("User", ""))) or {}).get("SuperFund", "") or "").strip()
    except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
        raise
    except Exception:
        return ""


def generate_payslip_pdf(nomina: dict, grupo_nombre: str = "") -> bytes:
    ss = getSampleStyleSheet()
    H  = ParagraphStyle("H",  parent=ss["Normal"], fontSize=9, leading=12)
    Hb = ParagraphStyle("Hb", parent=ss["Normal"], fontSize=9, leading=12, fontName="Helvetica-Bold")
    sm = ParagraphStyle("sm", parent=ss["Normal"], fontSize=8, textColor=C_MUTE, leading=11)
    mk = ParagraphStyle("mk", parent=ss["Normal"], fontSize=14, fontName="Helvetica-Bold", textColor=C_BRAND)
    ti = ParagraphStyle("ti", parent=ss["Normal"], fontSize=16, fontName="Helvetica-Bold", textColor=C_BRAND)

    buf = _io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=16 * mm, rightMargin=16 * mm,
                            topMargin=16 * mm, bottomMargin=16 * mm,
                            title=d("Payslip {n}", n=nomina.get("Name", "")))
    story = []

    # ⚠️ v574 · el EMPLEADOR con su nombre legal y su ABN (lo que ya lleva la factura,
    # v483): la cabecera decía «cliente1», el identificador INTERNO del grupo. Se lee del
    # grupo de la propia colilla; un fallo leyendo la identidad no impide la colilla.
    _grp = str(nomina.get("Group", "")) or grupo_nombre
    _ident = {}
    try:
        from core import contable
        _ident = contable.identidad(_grp)
    except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
        raise
    except Exception:
        _ident = {}
    marca = str(_ident.get("legal") or "").strip() or grupo_nombre or _grp
    _emisor = [Paragraph(esc_pdf(marca), mk)]
    if str(_ident.get("abn") or "").strip():
        _emisor.append(Paragraph(f"{d('ABN')} {esc_pdf(_ident['abn'])}", sm))
    head = Table([[_emisor, Paragraph(d("PAYSLIP"), ti)]],
                 colWidths=[90 * mm, 88 * mm])
    head.setStyle(TableStyle([("ALIGN", (1, 0), (1, 0), "RIGHT"), ("VALIGN", (0, 0), (-1, -1), "TOP")]))
    story += [head, Spacer(1, 10)]

    # ⚠️ v574 · el estado TRADUCIDO también cuando está pagada: se armaba «pagada (fecha)» y
    # `etiqueta` no reconoce esa cadena compuesta, así que el PDF decía «pagada (2026-10-13)».
    # ⚠️ v672 · en PALABRAS para la persona (H11 del ciclo 2: «Status | issued» es un estado interno): pagada →
    # «Paid on 13/10/2026»; anulada → «Void, not payable»; emitida → «Not paid yet».
    est = str(nomina.get("Status", "emitida") or "emitida").lower()
    if est == "pagada":
        _pago_lbl = d("Paid on")
        _pago_txt = dmy(nomina.get("PaymentDate")) if str(nomina.get("PaymentDate", "")).strip() else d("Paid")
    elif est == "anulada":
        _pago_lbl, _pago_txt = d("Payment"), d("Void, not payable")
    else:
        _pago_lbl, _pago_txt = d("Payment"), d("Not paid yet")
    emp = Table([
        [Paragraph(d("Employee"), sm), Paragraph(esc_pdf(nomina.get("Name", "")), Hb),
         Paragraph(d("Period"), sm),
         Paragraph(f"{dmy(nomina.get('PeriodFrom'))} → {dmy(nomina.get('PeriodTo'))}", H)],
        [Paragraph(d("Hours"), sm), Paragraph(f"{_num(nomina.get('Hours')):.2f} h", H),
         Paragraph(_pago_lbl, sm), Paragraph(esc_pdf(_pago_txt), H)],
    ], colWidths=[22 * mm, 67 * mm, 22 * mm, 67 * mm])
    emp.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "TOP"),
                             ("TOPPADDING", (0, 0), (-1, -1), 2), ("BOTTOMPADDING", (0, 0), (-1, -1), 2)]))
    story += [emp, Spacer(1, 12)]

    conceptos = _conceptos(nomina)
    base = _num(nomina.get("Base"))
    data = [[Paragraph(f"<b>{d('Item')}</b>", ParagraphStyle("hh", parent=Hb, textColor=colors.white)),
             Paragraph(f"<b>{d('Type')}</b>", ParagraphStyle("ht", parent=Hb, textColor=colors.white)),
             Paragraph(f"<b>{d('Amount')}</b>", ParagraphStyle("hr", parent=Hb, textColor=colors.white))]]
    # v774 · GAS-05/GAS-17: un renglón por tarifa (si cambió en el periodo), y horas × tarifa = importe, tal como se lee
    from core import payroll as _PR
    _tr = _PR.tramos_de(nomina)
    _acum = 0.0
    for i, x in enumerate(_tr or [{"horas": nomina.get("Hours"), "tarifa": nomina.get("HourlyRate")}]):
        _v = base if not _tr else round(base - _acum, 2) if i == len(_tr) - 1 else round(_num(x["horas"]) * _num(x["tarifa"]), 2)
        _acum += _v
        _que = (d("Labour from {a} to {b} ({h} h × {r})", a=dmy(x["desde"]), b=dmy(x["hasta"]), h=_PR.horas_txt(x["horas"]),
                  r=_money(x["tarifa"])) if _tr else
                d("Labour ({h} h × {r})", h=_PR.horas_txt(x["horas"]), r=_money(x["tarifa"])))
        data.append([Paragraph(_que, H), Paragraph(d("Earning"), H), Paragraph(_money(_v), H)])
    for c in conceptos:   # v672 · el tipo con mayúscula en su celda (H5): «Deduction», «Contribution»
        data.append([Paragraph(esc_pdf(c.get("concepto", "")), H),
                     Paragraph(esc_pdf(i18n.estado(c.get("tipo", ""))), H), Paragraph(_money(c.get("monto")), H)])
    t = Table(data, colWidths=[110 * mm, 30 * mm, 38 * mm])
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), C_BRAND),
        ("ALIGN", (2, 0), (2, -1), "RIGHT"),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, C_LIGHT]),
        ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#c3ccd8")),
        ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("TOPPADDING", (0, 0), (-1, -1), 4), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
    story += [t, Spacer(1, 8)]

    dev = sum(_num(c.get("monto")) for c in conceptos if str(c.get("tipo", "")).lower() == "devengo")
    ded = sum(_num(c.get("monto")) for c in conceptos if str(c.get("tipo", "")).lower() == "deduccion")
    ap  = sum(_num(c.get("monto")) for c in conceptos if str(c.get("tipo", "")).lower() == "aporte")
    tot = Table([
        [d("Gross (base + earnings)"), _money(base + dev)],
        [d("Deductions"), _money(ded)],
        [d("NET PAY"), _money(nomina.get("Net"))],
    ], colWidths=[50 * mm, 40 * mm], hAlign="RIGHT")
    tot.setStyle(TableStyle([
        ("ALIGN", (0, 0), (-1, -1), "RIGHT"), ("FONTSIZE", (0, 0), (-1, -1), 9),
        ("LINEABOVE", (0, 2), (-1, 2), 0.6, C_BRAND),
        ("FONTNAME", (0, 2), (-1, 2), "Helvetica-Bold"), ("TEXTCOLOR", (0, 2), (-1, 2), C_BRAND),
        ("TOPPADDING", (0, 0), (-1, -1), 3), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
    story += [tot]
    if ap > 0:
        story += [Spacer(1, 6),
                  Paragraph(d("Employer contributions (not deducted from the employee)") + f": {_money(ap)}", sm)]
        # v671 · A QUÉ fondo va el super (H25 del ciclo 2: «Superannuation $0.98» sin fondo). Se lee de la persona.
        story += [Paragraph(d("Super fund") + ": " + esc_pdf(fondo_super(nomina) or d("not set")), sm)]
    story += [Spacer(1, 6),
              Paragraph(d("Generated by the app; statutory amounts must be validated."), sm)]

    doc.build(story)
    return buf.getvalue()
