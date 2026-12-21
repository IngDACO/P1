# -*- coding: utf-8 -*-
"""Lo PREPARADO (un ZIP, un lote de etiquetas) se guarda con la HUELLA de lo que entró en él (v761, A1).

⚠️ Hallazgo de los informes de Codex del 21/12 (T, V, AG, AH, AW y BG, más de 20 casos, varios en producción): el
expediente de entrega y el lote de etiquetas de Inventory se generaban UNA vez y el botón seguía ofreciendo ESE
archivo aunque la lista hubiera cambiado (un anexo nuevo que no salía, una revisión vieja, un documento ya borrado,
un equipo dado de baja). Ahora lo preparado va con una huella de sus entradas, que es barata (lecturas ya cacheadas,
nada de Drive): en cada pasada se vuelve a calcular y, si no coincide, el botón de descarga desaparece y se dice.

- `huella(*partes)`: sha1 de las partes (JSON con claves ordenadas). Lo que entra en ella es lo que decide el
  contenido: documentos vigentes con su DriveID, obras y pesos, actas, credenciales, la fecha del índice…
- `guardar(clave, datos, huella)`: guarda lo preparado con su huella y la hora (la del grupo).
- `vigente(clave, calcular)`: `(datos, False, hora)` si la huella de AHORA es la misma; `(None, True, hora)` si cambió
  (o si no se pudo comprobar: ofrecer un archivo que puede estar mal es lo que se arregla); `(None, False, "")` si no
  hay nada preparado.
  Al caducar se libera la memoria y queda solo la marca, para que el aviso siga hasta volver a prepararlo.
⚠️ Módulo HOJA: no importa nada de la app salvo `clock` (y solo al guardar).
"""
import hashlib
import json
import logging

import streamlit as st

logger = logging.getLogger(__name__)


def huella(*partes) -> str:
    """La huella de lo que entra en algo preparado: igual entrada, igual huella (orden de claves fijo)."""
    s = json.dumps(partes, sort_keys=True, default=str, ensure_ascii=False)
    return hashlib.sha1(s.encode("utf-8")).hexdigest()


def guardar(clave, datos, huella_, grupo=None) -> None:
    hora = ""
    try:
        from core import clock
        hora = clock.now(grupo).strftime("%H:%M")
    except Exception:
        pass
    st.session_state[clave] = {"datos": datos, "huella": huella_, "hora": hora}


def vigente(clave, calcular) -> tuple:
    """`(datos, False, hora)` si lo preparado sigue valiendo; `(None, True, hora)` si lo de dentro cambió desde la
    `hora` en que se preparó; `(None, False, "")` si no hay nada preparado. `calcular()` da la huella de AHORA."""
    g = st.session_state.get(clave)
    if not isinstance(g, dict) or not g:
        return None, False, ""
    if "caducado" in g:
        return None, True, str(g.get("caducado") or "")
    try:
        ahora = calcular()
    except Exception as e:                      # sin poder comprobarlo, no se ofrece
        logger.warning("preparado.vigente %s: %s", clave, e)
        ahora = None
    if not ahora or ahora != g.get("huella"):
        st.session_state[clave] = {"caducado": str(g.get("hora") or "")}
        return None, True, str(g.get("hora") or "")
    return g.get("datos"), False, str(g.get("hora") or "")
