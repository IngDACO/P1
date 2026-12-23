# -*- coding: utf-8 -*-
"""Texto de la hoja dentro de un PDF de reportlab (v653).

Un `Paragraph` de reportlab lee su texto como MARCADO (`<b>`, `<font>`, `<img>`…). Un nombre,
una nota o una dirección que traiga «<b>» sin cerrar hacía fallar el PDF entero (medido: la
factura no se generaba), y un «<img src=…>» le hacía intentar abrir un fichero o una URL.
Todo lo que escribe una PERSONA (o llega de la hoja) entra por `esc_pdf`; el marcado que pone
el código (`<b>{d('Note:')}</b>`) se queda como está.

v773 · y dos reglas más, para los tres papeles que piden dinero (cotización, factura y certificación): `parrafos_pdf` (los
renglones de una nota llegan como renglones) y `dinero` (el signo delante: «-$2,500.00»).

Módulo HOJA: solo la biblioteca estándar y `core.num`.
"""
from xml.sax.saxutils import escape

from core.num import num as _num


def esc_pdf(v) -> str:
    """`v` como TEXTO para un `Paragraph`: «<», «>» y «&» escapados (se ven tal cual)."""
    return escape("" if v is None else str(v))


def parrafos_pdf(v) -> str:
    """Como `esc_pdf`, con sus saltos de línea. ⚠️ v773 · XER-13: las condiciones escritas una por renglón le llegaban al
    cliente seguidas («1. Payment 30 days 2. Excludes scaffolding»): un `Paragraph` junta los espacios."""
    return esc_pdf(str(v or "").replace("\r\n", "\n").replace("\r", "\n").strip()).replace("\n", "<br/>")


def dinero(v) -> str:
    """«$1,234.50» y «-$2,500.00» (v773 · COB-14: salía «$-2,500.00» en toda certificación con retención)."""
    x = round(_num(v), 2)
    return ("-" if x < 0 else "") + f"${abs(x):,.2f}"
