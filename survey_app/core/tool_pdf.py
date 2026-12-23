"""
PDF de resultado para las herramientas de cálculo.

Un único generador para Plomadas, Corte de rieles, Corte de buffers y Belting:
así las cuatro salen con la misma cara en vez de que cada una invente la suya.

Estructura: cabecera + ficha del proyecto + dibujos + tabla de resultados +
notas. Los dibujos entran como SVG vía `report._svg_flowable` (svglib), así que
valen los mismos SVG que ya se muestran en pantalla.
"""
import io as _io
import logging

from reportlab.lib.pagesizes import A4
from reportlab.lib import colors
from reportlab.lib.units import mm
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_LEFT
from reportlab.platypus import (SimpleDocTemplate, Paragraph, Spacer, Table,
                                TableStyle, KeepTogether, CondPageBreak)

from core.report import _svg_flowable
from core import clock
from core import glosario                # v753 · la tabla «Abbreviations» (tracker #34/#37/#39/#44)
from core.i18n import d as _doc         # texto de DOCUMENTO, en el idioma base (⚠️ `d` ya es una variable en `tool_pdf`)

C_COPEX = colors.HexColor("#1a3a5c")
C_LIGHT = colors.HexColor("#e8f1fb")
C_ZEBRA = colors.HexColor("#f4f7fb")


from core.pdf_texto import esc_pdf       # v653 · el texto de la hoja, escapado
from core.num import cota                  # v763 · un float de una tabla, como cota (A4)

logger = logging.getLogger(__name__)


# v739 · lo que pide libre en la página una tabla larga para empezar en ella: su título, la cabecera y ~2 filas (pt)
_TITULO_Y_FILAS = 72


def _estilos():
    s = getSampleStyleSheet()
    def add(n, **kw):
        if n not in s:
            s.add(ParagraphStyle(n, **kw))
    add("TTit",  fontSize=18, textColor=C_COPEX, fontName="Helvetica-Bold",
        alignment=TA_LEFT, leading=21)
    add("TSub",  fontSize=9, textColor=colors.HexColor("#7a8699"),
        fontName="Helvetica", leading=12)
    add("TCell", fontSize=8.5, textColor=colors.black, fontName="Helvetica")
    add("THead", fontSize=8.5, textColor=colors.white, fontName="Helvetica-Bold")
    add("TNota", fontSize=8, textColor=colors.HexColor("#7a8699"),
        fontName="Helvetica", leading=11)
    return s


def _tabla(filas, ss, W, anchos=None):
    """filas = lista de dicts (misma forma que las tablas de la app). `anchos` (v753): la parte de W de cada
    columna; sin él, todas iguales."""
    if not filas:
        return None
    cols = list(filas[0].keys())
    data = [[Paragraph(esc_pdf(c), ss["THead"]) for c in cols]]
    for f in filas:
        # ⚠️ v763 · un FLOAT de una tabla es una cota en mm de las herramientas: con `cota(v, 1)` («20.0», «19.75»).
        # `str()` daba «1512.4999999» o «-650.0», según viniera, y el que llegaba redondeado a 1 decimal perdía la
        # centésima (visto al medir v762). Un entero o un texto, tal cual.
        data.append([Paragraph(esc_pdf(cota(f.get(c), 1) if isinstance(f.get(c), float) else f.get(c, "")),
                               ss["TCell"]) for c in cols])
    _an = ([W * a for a in anchos] if anchos and len(anchos) == len(cols) else [W / len(cols)] * len(cols))
    t = Table(data, colWidths=_an, repeatRows=1)
    cmds = [("BACKGROUND", (0, 0), (-1, 0), C_COPEX),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("GRID", (0, 0), (-1, -1), 0.3, colors.HexColor("#c3ccd8"))]
    for i in range(1, len(data)):
        if i % 2 == 0:
            cmds.append(("BACKGROUND", (0, i), (-1, i), C_ZEBRA))
    t.setStyle(TableStyle(cmds))
    return t


def _alto(flujo, W) -> float:
    """Lo que ocupa una lista de elementos, por arriba. `KeepTogether` no lo dice (pide partirse): se suma lo que lleva dentro."""
    h = 0.0
    for f in flujo:
        if isinstance(f, KeepTogether):
            h += _alto(f._content, W)
        elif not isinstance(f, CondPageBreak):
            h += f.wrap(W, 1e5)[1] + f.getSpaceBefore() + f.getSpaceAfter()
    return h


# Hasta dónde se encoge el dibujo para que todo quepa en una hoja: por debajo, sus cotas ya no se leen bien
_ENCOGE_MIN = 0.6


def tool_pdf(titulo: str, meta: dict = None, svgs: list = None,
             tablas: list = None, notas: list = None,
             ancho_svg: float = 0.92, siglas: list = None) -> bytes | None:
    """Arma el PDF de una herramienta.

    svgs   : lista de strings SVG (o (svg, ancho_relativo))
    tablas : lista de (subtitulo, filas)
    notas  : lista de strings al pie
    siglas : (v753) las siglas que salen en el PDF: al final, la tabla «Abbreviations» con su nombre, del glosario
             (quien lo recibe no tiene el (?) de la pantalla)
    """
    meta = meta or {}
    ss = _estilos()
    buf = _io.BytesIO()
    doc = SimpleDocTemplate(buf, pagesize=A4, leftMargin=15 * mm,
                            rightMargin=15 * mm, topMargin=14 * mm,
                            bottomMargin=14 * mm, title=titulo)
    W = doc.width

    story = [Paragraph(titulo, ss["TTit"]), Spacer(1, 2),
             Paragraph("COPEX · " + clock.now().strftime("%d/%m/%Y %H:%M"),
                       ss["TSub"]), Spacer(1, 10)]

    ficha = [(k, v) for k, v in meta.items() if str(v or "").strip()]
    if ficha:
        t = Table([[Paragraph(f"<b>{k}</b>", ss["TCell"]),
                    Paragraph(esc_pdf(v), ss["TCell"])] for k, v in ficha],
                  colWidths=[W * 0.26, W * 0.74])
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (0, -1), C_LIGHT),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 4),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 4),
            ("LEFTPADDING", (0, 0), (-1, -1), 7),
            ("LINEBELOW", (0, 0), (-1, -2), 0.4, colors.white),
        ]))
        story += [t, Spacer(1, 12)]

    _dib = None
    for item in (svgs or []):
        svg, rel = item if isinstance(item, (tuple, list)) else (item, ancho_svg)
        d = _svg_flowable(svg, W * rel)
        if d is not None:
            _dib = d
            story += [d, Spacer(1, 10)]

    for sub, filas in (tablas or []):
        # ⚠️ v739 · el título se quedaba SOLO al pie de una página y su tabla en la siguiente (visto en el PDF
        # del belting caso II; pasa en las 4 herramientas): una tabla que cabe en una página va ENTERA con su
        # título; una más larga, con el título, la cabecera y ~2 filas juntos (sin dejar media página en blanco).
        bloque = [Paragraph(f"<b>{sub}</b>", ss["TCell"]), Spacer(1, 4)] if sub else []
        t = _tabla(filas, ss, W)
        if t is not None:
            bloque.append(t)
        if t is not None and t.wrap(W, doc.height)[1] <= doc.height - 30:
            story.append(KeepTogether(bloque))
        else:
            story += [CondPageBreak(_TITULO_Y_FILAS)] + bloque
        if t is not None:
            story.append(Spacer(1, 10))

    for n in (notas or []):
        story.append(Paragraph(n, ss["TNota"]))

    _abr = glosario.para_el_pdf(siglas or [])
    if _abr:
        _ta = _tabla([{_doc("Abbreviation"): s, _doc("Meaning"): n} for s, n in _abr], ss, W, anchos=(0.24, 0.76))
        story += [Spacer(1, 10), KeepTogether([Paragraph(f"<b>{_doc('Abbreviations')}</b>", ss["TCell"]),
                                               Spacer(1, 4), _ta])]

    # v782 · B24 (AZ20 de Codex): con UN ascensor el dibujo es alto y estrecho, se llevaba al ancho de la hoja y mandaba la tabla a la
    # segunda; con tres cabía todo en una. Si encogiéndolo un poco cabe, se encoge.
    if _dib is not None and len(svgs) == 1:
        k = (doc.height - 14 - (_alto(story, W) - _dib.height)) / _dib.height          # 14 = el margen del marco (6 + 6) y un respiro
        if _ENCOGE_MIN <= k < 1:
            _dib.width, _dib.height = _dib.width * k, _dib.height * k
            _dib.scale(k, k)

    try:
        doc.build(story)
    except Exception as e:
        logger.warning("tool_pdf(%s): no se pudo generar: %r", titulo, e)       # v776 · HER-15: no quedaba ni una línea
        return None
    return buf.getvalue()
