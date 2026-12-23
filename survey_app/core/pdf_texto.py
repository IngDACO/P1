# -*- coding: utf-8 -*-
"""Texto de la hoja dentro de un PDF de reportlab (v653).

Un `Paragraph` de reportlab lee su texto como MARCADO (`<b>`, `<font>`, `<img>`…). Un nombre,
una nota o una dirección que traiga «<b>» sin cerrar hacía fallar el PDF entero (medido: la
factura no se generaba), y un «<img src=…>» le hacía intentar abrir un fichero o una URL.
Todo lo que escribe una PERSONA (o llega de la hoja) entra por `esc_pdf`; el marcado que pone
el código (`<b>{d('Note:')}</b>`) se queda como está.

v773 · y dos reglas más, para los tres papeles que piden dinero (cotización, factura y certificación): `parrafos_pdf` (los
renglones de una nota llegan como renglones) y `dinero` (el signo delante: «-$2,500.00»).

v779 · y `letras`: los nombres que la letra de los PDF (Helvetica) no sabe escribir (CAM-08, PRB-16).

Módulo HOJA: solo la biblioteca estándar, `core.num` y, al usarlo, reportlab.
"""
import functools
import logging
import re
import unicodedata
from xml.sax.saxutils import escape

from core.num import num as _num

logger = logging.getLogger(__name__)


_SUELTAS = {"Đ": "D", "đ": "d", "Ł": "L", "ł": "l", "Ħ": "H", "ħ": "h", "ı": "i", "Ŧ": "T", "ŧ": "t", "ẞ": "SS", "Ŋ": "N", "ŋ": "n", "ĸ": "k",
            "Ə": "A", "ə": "a", "\u2010": "-", "\u2011": "-", "\u2212": "-", "\u202f": " ", "\u2009": " ", "\u200b": "", "\ufeff": "", "\u200e": "", "\u200f": "", "\u2713": "\u221a", "\u2714": "\u221a", "\u2705": "\u221a",
            "\u2717": "x", "\u2718": "x", "\u2715": "x", "\u2716": "x", "\u274c": "x"}
_CIR = dict(zip("абвгдеёжзийклмнопрстуфхцчшщъыьэюяіїєґўј", "a,b,v,g,d,e,e,zh,z,i,i,k,l,m,n,o,p,r,s,t,u,f,kh,ts,ch,sh,shch,,y,,e,iu,ia,i,i,e,g,u,j".split(",")))
_ASIA = "STSong-Light"          # la letra china que ya trae reportlab: no va dentro del PDF, la pone el visor
_ES_ASIA = re.compile("[\u2e80-\u9fff\uac00-\ud7af\uf900-\ufaff\uff00-\uffef]+")


@functools.lru_cache(maxsize=4096)
def _tiene(ch) -> bool:
    """¿Helvetica (o Symbol y ZapfDingbats, que reportlab pone solas) sabe escribir esa letra?"""
    from reportlab.pdfbase import pdfmetrics
    f = pdfmetrics.getFont("Helvetica")
    return all(fuente is not getattr(f, "_notdefFont", None) for fuente, _t in pdfmetrics.unicode2T1(ch, [f] + f.substitutionFonts))


@functools.lru_cache(maxsize=4096)
def _letra(ch) -> str:
    if ch in "\n\r\t" or _tiene(ch) or _ES_ASIA.match(ch):
        return ch
    if ch in _SUELTAS:
        return _SUELTAS[ch]
    if ch.lower() in _CIR:
        x = _CIR[ch.lower()].strip(".")
        return x.capitalize() if ch.isupper() else x
    base = "".join(c for c in unicodedata.normalize("NFKD", ch) if not unicodedata.combining(c))
    if base and base != ch:
        return "".join(_letra(c) for c in base)
    # una letra que no se sabe pasar, «?»; un emoji o un adorno, nada
    return "?" if unicodedata.category(ch)[0] in "LN" else ""


def letras(v) -> str:
    """El texto con las letras que un PDF de la app sabe escribir: «Nguyễn Văn Đức» → «Nguyen Van Duc», «Łukasz Żak» → «Lukasz Zak».

    ⚠️ v779 · CAM-08: salían cuadros negros («Nguy■n V■n ■■c») en un Pre-Start firmado: no se podía leer QUIÉN asistió. En la
    pantalla y en la hoja el nombre sigue entero; en el papel, sin la tilde que Helvetica no tiene. Lo chino, japonés y coreano se
    queda (lo escribe otra letra: `esc_pdf`, `dibuja`)."""
    return "".join(_letra(c) for c in ("" if v is None else str(v)))


def _con_asia() -> str:
    from reportlab.pdfbase import pdfmetrics
    from reportlab.pdfbase.cidfonts import UnicodeCIDFont
    if _ASIA not in pdfmetrics.getRegisteredFontNames():
        pdfmetrics.registerFont(UnicodeCIDFont(_ASIA))
        pdfmetrics.registerFontFamily(_ASIA, normal=_ASIA, bold=_ASIA, italic=_ASIA, boldItalic=_ASIA)
        try:
            from svglib import fonts as _sf
            _m = _sf.get_global_font_map()._map
            for _w in ("normal", "bold"):               # `register_font` solo admite las estándar o un fichero
                _m[_sf.FontMap.build_internal_name(_ASIA, _w)] = {"svg_family": _ASIA, "svg_weight": _w, "svg_style": "normal", "rlgFont": _ASIA, "exact": True}
        except Exception:
            logger.warning("pdf_texto: los dibujos, sin la letra china", exc_info=True)
    return _ASIA


def persona_pdf(nombre, usuario="") -> str:
    """Un nombre en un documento que dice QUIÉN (Pre-Start, false car): lo chino, japonés o coreano, con su usuario detrás. Su letra no va
    dentro del PDF y un visor sin ella lo deja en blanco: el usuario se lee siempre."""
    s, u = esc_pdf(nombre), str(usuario or "").strip()
    return s + (f" ({esc_pdf(u)})" if u and _ES_ASIA.search(str(nombre or "")) else "")


def esc_pdf(v) -> str:
    """`v` como TEXTO para un `Paragraph`: «<», «>» y «&» escapados (se ven tal cual), y solo con letras que se pueden escribir."""
    s = escape(letras(v))
    return _ES_ASIA.sub(lambda m: f'<font name="{_con_asia()}">{m.group(0)}</font>', s) if _ES_ASIA.search(s) else s


def svg_letras(svg) -> str:
    """Un dibujo de la app con esas reglas, para meterlo en un PDF: el texto entre etiquetas, y lo chino con su letra."""
    s = letras(svg)
    if not _ES_ASIA.search(s):
        return s
    return re.sub(r"<text([^>]*)>([^<]*)", lambda m: (f'<text{m.group(1)} font-family="{_con_asia()}">{m.group(2)}' if _ES_ASIA.search(m.group(2)) else m.group(0)), s)


def dibuja(canv, x, y, texto) -> None:
    """`canvas.drawString` con esas mismas reglas (la portada del informe del cliente)."""
    s = letras(texto)
    if not _ES_ASIA.search(s):
        canv.drawString(x, y, s)
        return
    _f, _t = canv._fontname, canv._fontsize
    canv.setFont(_con_asia(), _t)
    canv.drawString(x, y, s)
    canv.setFont(_f, _t)


def parrafos_pdf(v) -> str:
    """Como `esc_pdf`, con sus saltos de línea. ⚠️ v773 · XER-13: las condiciones escritas una por renglón le llegaban al
    cliente seguidas («1. Payment 30 days 2. Excludes scaffolding»): un `Paragraph` junta los espacios."""
    return esc_pdf(str(v or "").replace("\r\n", "\n").replace("\r", "\n").strip()).replace("\n", "<br/>")


def dinero(v) -> str:
    """«$1,234.50» y «-$2,500.00» (v773 · COB-14: salía «$-2,500.00» en toda certificación con retención)."""
    x = round(_num(v), 2)
    return ("-" if x < 0 else "") + f"${abs(x):,.2f}"
