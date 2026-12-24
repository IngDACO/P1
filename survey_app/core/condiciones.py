# -*- coding: utf-8 -*-
"""Las condiciones de trabajo de cada persona (v785 · D3 y D4 de Absences, decisión del usuario, 24/12).

- **Casual, con su fecha**: a un casual no se le paga el festivo que no trabaja. Va por TRAMOS, como la tarifa (`tarifas`): si se
  guardara solo lo de hoy, pasar a alguien a casual dejaría «pagado de más» cada colilla vieja con un festivo dentro.
- **Los días de vacaciones y de baja al año**: vacío = los de la empresa (20 y 10, `ausencias.TIPOS`); un 0 escrito es un 0.
- **El último día** (`LeftOn`): lo pone la app al desactivar la cuenta. Sin él, el festivo de la última quincena de quien se fue
  dejaría de pagarse el día que se le quita el acceso.

Son columnas de `Login`. Aquí solo se LEEN de una ficha ya leída y se arma lo que se guarda: módulo HOJA (solo `core.num`)."""
import json

from core.num import parse_date as _pdt

# la columna de Login que lleva los días al año de cada tipo de ausencia
COLUMNA_DIAS = {"vacaciones": "AnnualLeaveDays", "enfermedad": "SickLeaveDays"}


def _tramos(celda) -> list:
    """`[(día | None, ¿casual?)]`, en orden; `None` = desde siempre."""
    try:
        crudo = json.loads(str(celda or "").strip() or "[]")
    except ValueError:
        crudo = []
    out = [(_pdt(x.get("from")) if str(x.get("from", "") or "").strip() else None, bool(x.get("casual")))
           for x in (crudo if isinstance(crudo, list) else []) if isinstance(x, dict) and "casual" in x]
    return sorted(out, key=lambda x: (x[0] is not None, x[0] or _pdt("1900-01-01")))


def es_casual(u, dia) -> bool:
    """¿Era casual ese día? Sin nada escrito, no (D3: se paga a todos salvo a quien esté marcado)."""
    v = False
    for d, c in _tramos((u or {}).get("CasualHistory")):
        if d is None or (dia is not None and d <= dia):
            v = c
    return v


def poner_casual(celda, casual, desde=None) -> str:
    """El historial con el cambio desde ese día (sin día: desde siempre). Lo de antes se queda como estaba."""
    if desde is None:
        return json.dumps([{"from": "", "casual": bool(casual)}])
    antes = [(d, c) for d, c in _tramos(celda) if d is None or d < desde] or [(None, False)]
    if antes[-1][1] != bool(casual):
        antes.append((desde, bool(casual)))
    return json.dumps([{"from": d.isoformat() if d else "", "casual": c} for d, c in antes])


def dias_al_anio(u, tipo, defecto) -> float:
    """Los días al año de esa persona para ese tipo: lo suyo si está escrito (un 0 vale), o `defecto`."""
    v = str((u or {}).get(COLUMNA_DIAS.get(str(tipo), ""), "") or "").strip().replace(",", ".")
    try:
        return max(0.0, float(v)) if v else float(defecto)
    except ValueError:
        return float(defecto)


def en_plantilla(u, dia, activo) -> bool:
    """¿Trabajaba en la empresa ese día? `activo` = si la cuenta puede entrar hoy (`auth.activo`)."""
    ini, fin = _pdt((u or {}).get("StartedOn")), _pdt((u or {}).get("LeftOn"))
    if ini and dia < ini:
        return False
    return bool(activo) if fin is None else (dia <= fin or bool(activo))
