# -*- coding: utf-8 -*-
"""Buscar sin acentos ni mayúsculas: UNA regla para todos los buscadores de la app (v743, A7 de la validación del 13/12).

Había cuatro: el buscador global (`home_ui._norm_busq`) y Library (`library._norm`, que solo conocía siete letras)
quitaban los acentos, y cinco pantallas (Contacts, Inventory, Files de la obra, la cartera de Projects y Catalogue)
solo pasaban a minúsculas: «alamo» no encontraba «Álamo» (Q07 de Codex). Ahora todos pasan por aquí.
Lo que se ENSEÑA no pasa por aquí: en pantalla, el texto tal como está escrito.
"""
import unicodedata

# v744 · la puntuación TIPOGRÁFICA cuenta como la recta (lo visto al medir v743): el teclado del iPhone pone «’» al
# escribir un apóstrofo, y «o’brien» no encontraba a «O'Brien» (ni «o'brien» a un nombre guardado con «’»). Igual las
# comillas y los guiones largos, y el espacio que no parte (U+00A0, el que deja copiar de una web o de un PDF).
_TIPOGRAFICA = str.maketrans({
    # en escapes, no los caracteres: un espacio que no parte o un guion largo escritos tal cual no se distinguen al leer
    "\u2019": "'", "\u2018": "'", "\u201b": "'", "\u02bc": "'", "\u2032": "'", "\u00b4": "'", "`": "'",
    "\u201c": '"', "\u201d": '"', "\u201e": '"', "\u2033": '"',
    "\u2010": "-", "\u2011": "-", "\u2012": "-", "\u2013": "-", "\u2014": "-", "\u2212": "-",
    "\u00a0": " ", "\u202f": " ",
})


def normalizar(s) -> str:
    """«Álamo» → «alamo», «GRÚA» → «grua», «Peñalolén» → «penalolen», «Straße» → «strasse», «O’Brien» → «o'brien».

    `casefold` ANTES de descomponer: algunas letras se pliegan con una marca (la «İ» turca da «i» + punto), y
    así esa marca también se quita. No recorta espacios (quien busca decide)."""
    _s = unicodedata.normalize("NFD", ("" if s is None else str(s)).translate(_TIPOGRAFICA).casefold())
    return "".join(c for c in _s if unicodedata.category(c) != "Mn")


def contiene(q, *textos) -> bool:
    """¿Está lo buscado en alguno de los textos (juntos, separados por un espacio)? Los dos lados normalizados.
    Una búsqueda vacía lo encuentra todo."""
    qn = normalizar(q).strip()
    if not qn:
        return True
    # v782 · B17 (AK06 de Codex): cada palabra, en cualquier orden, como la biblioteca («park hotel» encuentra «Hotel Park»)
    _donde = normalizar(" ".join("" if x is None else str(x) for x in textos))
    return all(p in _donde for p in qn.split())
