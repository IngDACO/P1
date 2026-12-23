# -*- coding: utf-8 -*-
"""La tarifa por hora de cada persona, CON SU FECHA (v774 · GAS-05, D3 del usuario: «que la tarifa nueva valga desde una fecha»).

Las horas se valoraban siempre con la tarifa de HOY: subirla a alguien reescribía el coste de las obras terminadas, y las que van
a costo volvían a «facturar» horas ya facturadas ($500 de más en una obra cobrada entera).

`Login.RateHistory` guarda los tramos, `[{"from": "", "rate": 45}, {"from": "2026-12-01", "rate": 50}]`: cada uno vale desde su día
hasta el siguiente, y el primero (sin fecha) desde siempre. Vacía, solo hay una tarifa, `HourlyRate`, y vale para todo: lo de antes.
`HourlyRate` sigue siendo la de HOY (se ve en la lista y la lee quien solo quiere esa).

Quien multiplica horas por dinero pregunta aquí por el DÍA de cada hora (`Tarifas.importe`): la obra, la curva de gasto, la
conciliación, Horas y la nómina. Módulo HOJA (solo `core.num`)."""
import json

from core.num import num as _num, parse_date as _pdt


def leer(celda, actual=0.0) -> list:
    """`[(día | None, tarifa)]`, en orden; `None` = desde siempre. Sin historial (o ilegible), la tarifa de hoy para todo."""
    try:
        crudo = json.loads(str(celda or "").strip() or "[]")
    except ValueError:
        crudo = []
    out = []
    for x in crudo if isinstance(crudo, list) else []:
        if isinstance(x, dict) and "rate" in x:
            out.append((_pdt(x.get("from")) if str(x.get("from", "") or "").strip() else None, max(0.0, _num(x.get("rate")))))
    if not out:
        return [(None, max(0.0, _num(actual)))]
    out.sort(key=lambda x: (x[0] is not None, x[0] or _pdt("1900-01-01")))
    return out


def en(tramos, dia) -> float:
    """La tarifa de ese día."""
    t_ = tramos[0][1] if tramos and tramos[0][0] is None else 0.0
    for d, r in tramos or []:
        if d is not None and dia is not None and d <= dia:
            t_ = r
    return t_


def poner(celda, actual, nueva, desde=None) -> str:
    """El historial con la tarifa `nueva` desde ese día (sin día: desde SIEMPRE, sustituye a todo). Lo que hubiera de ese día en
    adelante lo sustituye; lo anterior se queda como estaba."""
    if desde is None:
        return json.dumps([{"from": "", "rate": round(_num(nueva), 4)}])
    antes = [(d, r) for d, r in leer(celda, actual) if d is None or d < desde]
    if not antes:                                   # no se sabía nada de antes de ese día: 0, como estaba
        antes = [(None, 0.0)]
    if abs(antes[-1][1] - _num(nueva)) > 1e-9:
        antes.append((desde, _num(nueva)))
    return json.dumps([{"from": d.isoformat() if d else "", "rate": round(r, 4)} for d, r in antes])


class Tarifas:
    """Las tarifas de un grupo: `{clave: tramos}` (clave = login, y el nombre de respaldo para los fichajes viejos)."""

    def __init__(self, por_clave):
        self._t = dict(por_clave or {})

    def tramos_de(self, clave) -> list:
        return self._t.get(clave) or [(None, 0.0)]

    def en(self, clave, dia) -> float:
        return en(self.tramos_de(clave), dia)

    def por_tarifa(self, clave, segmentos) -> list:
        """`[(tarifa, horas, primer día, último día)]` de `[(día, horas)]`, un renglón por tarifa, en orden."""
        out = []
        for d, h in sorted(segmentos, key=lambda x: x[0]):
            if h <= 0:
                continue
            r = self.en(clave, d)
            if out and abs(out[-1][0] - r) < 1e-9:
                out[-1] = (r, out[-1][1] + h, out[-1][2], d)
            else:
                out.append((r, h, d, d))
        return out

    def importe(self, clave, segmentos) -> float:
        """Horas × la tarifa de su día, SIN redondear."""
        return sum(r * h for r, h, _a, _b in self.por_tarifa(clave, segmentos))
