# -*- coding: utf-8 -*-
"""Buscar sin acentos ni mayúsculas: UNA regla para todos los buscadores de la app (v743, A7 de la validación del 13/12).

Había cuatro: el buscador global (`home_ui._norm_busq`) y Library (`library._norm`, que solo conocía siete letras)
quitaban los acentos, y cinco pantallas (Contacts, Inventory, Files de la obra, la cartera de Projects y Catalogue)
solo pasaban a minúsculas: «alamo» no encontraba «Álamo» (Q07 de Codex). Ahora todos pasan por aquí.
Lo que se ENSEÑA no pasa por aquí: en pantalla, el texto tal como está escrito.
"""
import unicodedata


def normalizar(s) -> str:
    """«Álamo» → «alamo», «GRÚA» → «grua», «Peñalolén» → «penalolen», «Straße» → «strasse».

    `casefold` ANTES de descomponer: algunas letras se pliegan con una marca (la «İ» turca da «i» + punto), y
    así esa marca también se quita. No recorta espacios (quien busca decide)."""
    _s = unicodedata.normalize("NFD", ("" if s is None else str(s)).casefold())
    return "".join(c for c in _s if unicodedata.category(c) != "Mn")


def contiene(q, *textos) -> bool:
    """¿Está lo buscado en alguno de los textos (juntos, separados por un espacio)? Los dos lados normalizados.
    Una búsqueda vacía lo encuentra todo."""
    qn = normalizar(q).strip()
    if not qn:
        return True
    return qn in normalizar(" ".join("" if x is None else str(x) for x in textos))
