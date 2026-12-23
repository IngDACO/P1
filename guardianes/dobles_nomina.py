# -*- coding: utf-8 -*-
"""Los dobles de la nómina para los guardianes (v774). No es un guardián.

La nómina lee la jornada DÍA A DÍA (`timeclock.horas_por_usuario_dia`), la tarifa CON SU FECHA (`auth.tarifas`) y la ausencia pagada
día a día (`ausencias.horas_pagadas_dia`). Los guardianes de antes sustituyen `horas_por_usuario_rango`, `rate_map` y
`horas_pagadas_grupo`: de esos dobles salen aquí los nuevos, que los leen al llamarlos (cambiar el viejo cambia los dos)."""
from core.num import parse_date
from core.tarifas import Tarifas


def dias(TC):
    """`horas_por_usuario_dia` con todas las horas en el primer día del periodo."""
    return lambda g, a, b, **k: {u: {parse_date(a): float(v.get("exactas", v["horas"]))}
                                 for u, v in TC.horas_por_usuario_rango(g, a, b, solo_cerradas=True).items()}


def tarifas(auth):
    """`auth.tarifas` con UNA tarifa por persona, la de `rate_map`."""
    return lambda g=None: Tarifas({k: [(None, float(v or 0))] for k, v in auth.rate_map(g).items()})


def ausencias(AU):
    """`horas_pagadas_dia` con toda la ausencia en el primer día del periodo."""
    return lambda g, a, b: {u: {"nombre": v.get("nombre", u), "dias": {parse_date(a): {"vacaciones": float(v.get("horas", 0))}},
                                "por_tipo": dict(v.get("por_tipo") or {}), "dias_contados": v.get("dias", 0),
                                "recortados": list(v.get("recortados") or [])}
                            for u, v in AU.horas_pagadas_grupo(g, a, b).items()}


def importes(hp, rates):
    """`jornada_y_proyecto` con sus `importes`: cada hora a la tarifa de esa persona."""
    return {u: {**v, "importes": {q: float(v.get(q) or 0) * float(rates.get(u) or 0) for q in ("jornada", "proyecto", "interno")}}
            for u, v in hp.items()}
