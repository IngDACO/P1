# -*- coding: utf-8 -*-
"""El rótulo de cada ascensor de un hueco, y lo medido en cada uno cuando los rótulos cambian (v771). Módulo HOJA: lo usan las
pantallas (`plan_ui`) y los dibujos (`rail_cut`, `belting`), que tenían la misma regla escrita tres veces."""
import re

_LIFT_N = re.compile(r"\s*lift\s*(?:no\.?|n[ºo°.])?\s*0*(\d+)\s*", re.IGNORECASE)


def rotulo(nombres, i: int, tr=None) -> str:
    """El ascensor `i` (desde 0): el nombre que le da el plano; si no lo nombra, «Lift i+1», o el primer número libre si el
    plano ya usa ese. ⚠️ v771 · HER-02: con un plano que nombra SOLO «Lift 2» (23 de los 28 con la etiqueta nombran uno) y dos
    ascensores, los dos se llamaban «Lift 2», y el segundo recibía lo medido en el primero sin que nadie lo midiera."""
    if tr is None:
        from core.i18n import d as tr
    nombres = [str(x) for x in nombres or []]
    if 0 <= i < len(nombres):
        return nombres[i]
    usados = {int(m.group(1)) for m in map(_LIFT_N.fullmatch, nombres) if m}
    n = i + 1
    for j in range(len(nombres), i + 1):
        n = j + 1
        while n in usados:
            n = min(k for k in range(1, len(usados) + 2) if k not in usados)
        usados.add(n)
    return tr("Lift {n}", n=n)


def por_ascensor(nombres_antes, valores, nombres, vacio=0.0, medido=bool) -> tuple:
    """`(valores, confirmar)` · Lo medido en cada ascensor, en la lista NUEVA: con el NOMBRE, no con la fila (v761 en Plumb;
    v771 · HER-01 en Rails y Belting, donde un plano con los ascensores en otro orden pasaba la L de uno al otro: 1300 mm).

    El que sigue conserva lo suyo; uno nuevo nace en `vacio`. Si ninguno se puede emparejar y había algo medido, se queda por
    posición y `confirmar` = True: la pantalla lo pide antes de calcular. Sin nombres antes, por posición y sin preguntar. Un
    nombre repetido se empareja UNA vez: el segundo con el segundo."""
    nombres, antes = [str(x) for x in nombres or []], list(valores or [])
    n = len(nombres)
    en_fila = (antes + [vacio] * n)[:n]
    if not nombres_antes:
        return en_fila, False
    de = {}
    for k, v in zip(nombres_antes, antes):
        de.setdefault(str(k), []).append(v)
    if any(x in de for x in nombres):
        return [de[x].pop(0) if de.get(x) else vacio for x in nombres], False
    return en_fila, any(medido(v) for v in antes)
