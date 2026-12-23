# -*- coding: utf-8 -*-
"""Bateria de roturas de v766 (informes de Codex del 21/12, 6ª de v761–v769: nóminas, horas y previsión A12, y la regla
del 10 % en todas partes D5).
⚠️ Verde de BASE primero (v459) y NO en paralelo con la suite (v455). Con TOPE de tiempo (v522). Cada rotura es una
LISTA de cambios (v526).

⚠️ Las marcadas son las que harían daño de verdad: una cifra de cierre al 5 % en la cartera o el asistente, un exceso de
presupuesto dicho «within the budget», un día con obra y sin jornada tapado por el periodo, dinero de horas redondeadas,
un pago tardío que paga dos veces el mismo día (horas + ausencia), un super o una retención al % equivocado y la
conciliación sin los bonos.
⚠️ Trampa 55: la ficha solo LEE `prematuro` (la regla vive en `publica_prevision`): cada rotura, por el camino donde es
la ÚNICA.
"""
__import__("bateria_segura").proteger(__name__, __file__)
import io
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
SCRW = os.path.dirname(os.path.abspath(__file__))
RAIZ = r"C:\Users\diego\P1\survey_app"
ENV = dict(os.environ, PYTHONIOENCODING="utf-8")
G = "verif_v766"
TOPE_S = 600
EX = "core/expenses.py"
PU = "core/projects_ui.py"
TC = "core/timeclock.py"
PJ = "core/projects.py"
PR = "core/payroll.py"
NU = "core/payroll_ui.py"
FI = "core/finance.py"
CH = "core/chat_tools.py"


def corre(g=G):
    """True = verde, False = rojo, None = COLGADO (supero el tope)."""
    try:
        r = subprocess.run([sys.executable, os.path.join(SCRW, g + ".py")],
                           cwd=RAIZ, capture_output=True, env=ENV, timeout=TOPE_S)
    except subprocess.TimeoutExpired:
        return None
    return r.returncode == 0


ROTURAS = [
    # ── D5 · la regla del 10 % ──
    ("⚠️ `publica_prevision` publica siempre (la cifra de cierre al 1 %)", EX,
     [("    return _num(av) >= AVANCE_MIN_PROYECCION or (pres > 0 and _num(total) > pres)",
       "    return True")]),
    ("`publica_prevision` esconde también lo ya pasado del presupuesto", EX,
     [("    return _num(av) >= AVANCE_MIN_PROYECCION or (pres > 0 and _num(total) > pres)",
       "    return _num(av) >= AVANCE_MIN_PROYECCION")]),
    ("⚠️ `cost_projection` marca `prematuro` pero publica la cifra igual (el asistente y la ficha)", EX,
     [('    if _ct["proyectado"] is None or out["prematuro"]:',
       '    if _ct["proyectado"] is None:')]),
    ("⚠️ `group_expenses` no aplica la regla (Expenses y el Home: «$1,700 at risk» al 5 %)", EX,
     [("        if _prem:\n            proyectado = None\n",
       "        if False:\n            proyectado = None\n")]),
    ("la ficha ignora `prematuro` (no dice «Too early»)", PU,
     [('    elif cp.get("prematuro"):\n', '    elif False:\n')]),
    ("el asistente no sabe que es pronto", CH,
     [('"cost_at_completion_too_early": bool(_cp.get("prematuro")),', '"cost_at_completion_too_early": False,')]),
    # ── A12 · ASL05 y ASL02 ──
    ("⚠️ lo gastado por encima del presupuesto vuelve a la tolerancia del 2 % («within the budget» con 1,010 de 1,000)",
     PU, [('    elif pres > 0 and cp["total"] > pres:\n', '    elif pres > 0 and cp["total"] > pres * 1.02:\n')]),
    ("el titular del exceso desaparece (cae en la proyección)", PU,
     [('    elif pres > 0 and cp["total"] > pres:\n', '    elif False:\n')]),
    ("el exceso no dice lo que costará al ritmo", PU,
     [('        if proy and proy > cp["total"] + 0.005:\n', '        if False:\n')]),
    ("⚠️ «% used» con lo de las obras SIN presupuesto y las compras sin obra (85 % en vez de 45 %)", PU,
     [("    pct_grupo = (100.0 * tot_con_pres / tot_pres) if tot_pres > 0 else None",
       "    pct_grupo = (100.0 * tot / tot_pres) if tot_pres > 0 else None")]),
    ("el «—» de Forecast con avance no se explica", PU,
     [('        if any(f.get("prematuro") for f in con_pres):\n', '        if False:\n')]),
    # ── A12 · AYL04 ──
    ("⚠️ Horas mira solo el PERIODO (el día con obra y sin jornada, tapado)", TC,
     [("        indet = indet or bool(_dias_indet)\n", "        indet = indet\n")]),
    ("la cifra es la diferencia del periodo, no el exceso de esos días", TC,
     [('            "exceso_obra": _exceso if _dias_indet else round(max(0.0, pro + itn - gen), 2),',
       '            "exceso_obra": round(max(0.0, pro + itn - gen), 2),')]),
    ("el aviso de Horas vuelve a `tot_proy - tot_jorn`", PU,
     [('                   d=f"+{_exc:.2f}", n="; ".join(_etiqueta(d) + _dias_de(d) for d in _dudoso)))',
       '                   d=f"{tot_proy - tot_jorn:+.2f}", n="; ".join(_etiqueta(d) + _dias_de(d) for d in _dudoso)))')]),
    ("el aviso de Horas sin los días", PU,
     [('                   d=f"+{_exc:.2f}", n="; ".join(_etiqueta(d) + _dias_de(d) for d in _dudoso)))',
       '                   d=f"+{_exc:.2f}", n="; ".join(_etiqueta(d) for d in _dudoso)))')]),
    # ── A12 · AYL05 ──
    ("⚠️ una fila de UN día vuelve a sus `Hours` guardadas (7.52 en vez de 451 min)", TC,
     # v767 · re-anclada: detrás va `_segmentos_como_antes`; la misma rotura
     [('    return _segmentos_dia(ci, fin, _z)\n\n\ndef _segmentos_como_antes',
       '    segs = _segmentos_dia(ci, fin, _z)\n    if len(segs) == 1:\n        h = _num(r.get("Hours"))\n        return [(segs[0][0], h)] if h > 0 else []\n    return segs\n\n\ndef _segmentos_como_antes')]),
    ("⚠️ el coste de la obra con las `Hours` guardadas", EX,
     [("        segs = timeclock._row_segmentos(r)\n", "        segs = [(str(r.get(\"Date\"))[:10], P._num(r.get(\"Hours\")))]\n")]),
    ("las horas de la obra con las `Hours` guardadas", PJ,
     [("        total += timeclock.horas_fila(r, abiertas=False)", "        total += _num(r.get(\"Hours\"))")]),
    ("las horas de la cartera con las `Hours` guardadas", PJ,
     [("out.get(pid, 0.0) + timeclock.horas_fila(r, abiertas=False)", "out.get(pid, 0.0) + _num(r.get(\"Hours\"))")]),
    ("`horas_fila(abiertas=False)` cuenta lo transcurrido de una abierta", TC,
     [('    if not abiertas and str(r.get("Status", "")).strip().upper() == "ABIERTO":\n        return 0.0\n',
       '    if False:\n        return 0.0\n')]),
    ("`exactas` redondeadas a 2 decimales", TC,
     # v767 · re-anclada: detrás va `guardadas`; la misma rotura
     [('"horas": round(v["horas"], 2), "exactas": v["horas"],', '"horas": round(v["horas"], 2), "exactas": round(v["horas"], 2),')]),
    ("`jornada_y_proyecto(exactas=True)` redondea igual", TC,
     [("    if not exactas:\n        for a in out.values():", "    if True:\n        for a in out.values():")]),
    ("⚠️ la nómina paga las horas redondeadas", PR,
     [('dias = timeclock.horas_por_usuario_dia(grupo, d0, d1, solo_cerradas=True, exactas=True)', 'dias = timeclock.horas_por_usuario_dia(grupo, d0, d1, solo_cerradas=True)')]),
    ("la nómina nueva no guarda el % de la retención", PR,
     [('"monto": _redondeo(bruto * ret_pct / 100.0), "pct": float(ret_pct)})',
       '"monto": _redondeo(bruto * ret_pct / 100.0)})')]),
    ("la ausencia de la nómina no guarda sus horas", PR,
     [('"origen": "ausencia", "horas": _ah})', '"origen": "ausencia"})')]),
    # ── A12 · ATL03 ──
    ("⚠️ `horas_sin_pagar` no ve la ausencia recortada (paga el mismo día dos veces)", PR,
     [("        if _aus_now is not None and aus_en > 0:\n", "        if False:\n")]),
    ("⚠️ el pago tardío SIN pagar suma las horas y deja la ausencia entera (550 en vez de 400)", PR,
     [("        quitadas = _recortar_ausencia(con, aus_h, tarifa) if aus_h > 0 else 0.0",
       "        quitadas = 0.0")]),
    # v768 · D3: re-anclada: lo que rompe va ahora bajo el cerrojo de su hoja o la reserva de su alta (`hojas.cerrojo`/`hojas.en_curso`), +4 de sangría; la misma rotura
    ("⚠️ el ajuste de una PAGADA no resta la ausencia (150 de más)", PR,
     [('        if aus_h > 0:\n            # en el ajuste', '        if False:\n            # en el ajuste')]),
    ("el pago tardío redondea las horas a 2 decimales", PR,
     [("    h = round(_num(horas), 4)                 # v766", "    h = round(_num(horas), 2)                 # v766")]),
    # v768 · D3: re-anclada: «Settle» pasa también lo que se vio (`en_colilla=`, en otra línea); la misma rotura
    ("el botón «Settle» no pasa la ausencia", NU,
     [('aus_horas=_acc.get("aus", 0),',
       'aus_horas=0,')]),
    # v768 · D3: re-anclada: la acción lleva también lo que se vio (`"en"`, en otra línea); la misma rotura
    ("el botón «Settle» paga las horas redondeadas", NU,
     [('"horas": x.get("dif_exactas", x["dif"]), "aus": _aus,',
       '"horas": x["dif"], "aus": _aus,')]),
    ("la pantalla no dice que la ausencia baja", NU,
     [("        if _aus < 0:\n", "        if False:\n")]),
    # ── A12 · ATL04 / ATL05 ──
    ("⚠️ el super vuelve a sumar TODOS los aportes (un fijo de 25 lo hace 18.25 %)", PR,
     [('    return str(c.get("tipo", "")).lower() == "aporte" and str(c.get("concepto", "")) == "Superannuation"',
       '    return str(c.get("tipo", "")).lower() == "aporte"')]),
    ("⚠️ el % guardado no manda (se deduce del importe redondeado)", PR,
     [('            ret = _num(c["pct"]) if "pct" in c else', '            ret = _num(c["pct"]) if False else')]),
    ("el % del lote no se mira", PR,
     [("                                                              _pct_lote(n, es_retencion))",
       "                                                              ())")]),
    ("`_redondeo` a la par (0.125 → 0.12)", PR,
     [("rounding=ROUND_HALF_UP))", "rounding=ROUND_HALF_EVEN))"),
      ("    from decimal import Decimal, ROUND_HALF_UP\n", "    from decimal import Decimal, ROUND_HALF_EVEN\n")]),
    # ── A12 · ADL03, AT12 y el PDF ──
    ("⚠️ el editor de conceptos pierde `origen` (la ausencia deja de serlo)", NU,
     [('                for _k in ("origen", "pct", "horas"):', '                for _k in ():')]),
    ("el editor deja el `pct` de un importe cambiado a mano", NU,
     [('                    _c.pop("pct", None)\n', '                    pass\n')]),
    ("el editor no escala las horas de la ausencia", NU,
     [('                        _c["horas"] = round(_num(_o["horas"]) * mon / _num(_o.get("monto")), 4)',
       '                        pass')]),
    ("⚠️ AT12: «Paid» acusa de no tener colilla a quien la tiene sin pagar", NU,
     [('            _con = {str(x.get("User", "")) for x in noms if _estado(x) != "anulada"',
       '            _con = {str(x.get("User", "")) for x in _rows if _estado(x) != "anulada"')]),
    ("la colilla y su ajuste se descargan con el mismo nombre", NU,
     [("file_name=f\"Payslip_{f.get('Name', '')}_{f.get('PeriodTo', '')}_{nid}.pdf\",",
       "file_name=f\"Payslip_{f.get('Name', '')}_{f.get('PeriodTo', '')}.pdf\",")]),
    # ── A12 · ADL04 ──
    ("⚠️ la conciliación sin los demás devengos (504 → 454, el P&L dice 504)", FI,
     [('        "costo_real":         round(base_nom + ausencias + otros + aportes, 2),',
       '        "costo_real":         round(base_nom + ausencias + aportes, 2),')]),
    ("la conciliación con las horas redondeadas", 'core/timeclock.py',
     [('            _im[_que] += tarifas.importe(clave, _segs)\n',
       '            _im[_que] += tarifas.importe(clave, [(d, round(hh, 2)) for d, hh in _segs])\n')]),
    ("la línea «+ other earnings» no se pinta", PU,
     [('    if abs(cc.get("otros_devengos", 0.0)) >= 0.005:\n', '    if False:\n')]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo",
           PR, [("def horas_ausencia(n: dict) -> float:", "def horas_ausencia(n: dict) -> float:  # control")])


def aplica(rel, cambios):
    p = os.path.join(RAIZ, rel)
    bak = io.open(p, encoding="utf-8", newline="").read()
    txt = bak
    crlf = "\r\n" in txt
    for viejo, nuevo in cambios:
        if crlf:
            viejo, nuevo = viejo.replace("\n", "\r\n"), nuevo.replace("\n", "\r\n")
        if txt.count(viejo) != 1:
            return None, bak, p, "x%d: %s" % (txt.count(viejo), viejo[:50])
        txt = txt.replace(viejo, nuevo, 1)
    io.open(p, "w", encoding="utf-8", newline="").write(txt)
    return True, bak, p, ""


if __name__ == "__main__":
    print("0. Verde de base")
    if not corre():
        print("  ⚠️ el guardián NO está en verde sin roturas: la batería no prueba nada")
        sys.exit(1)
    print("  ok")
    print("")
    print("1. Roturas (deben poner ROJO al guardián)")
    cazadas, total, saltadas, colgadas = 0, len(ROTURAS), [], []
    for desc, rel, cambios in ROTURAS:
        ok, bak, p, det = aplica(rel, cambios)
        if ok is None:
            saltadas.append(desc)
            print("  ??       %s  (ancla %s)" % (desc, det))
            continue
        try:
            verde = corre()
        finally:
            io.open(p, "w", encoding="utf-8", newline="").write(bak)
        if verde is None:
            colgadas.append(desc)
            print("  COLGADA  %s" % desc)
            continue
        if not verde:
            cazadas += 1
        print("  %s %s" % ("CAZADA  " if not verde else "ESCAPADA", desc))

    print("")
    print("2. Control (debe seguir VERDE)")
    _d, _r, _c = CONTROL
    _ok, bak, p, det = aplica(_r, _c)
    control_ok = False
    if _ok is None:
        print("  ??      ancla del control %s" % det)
    else:
        try:
            control_ok = corre()
        finally:
            io.open(p, "w", encoding="utf-8", newline="").write(bak)
        print("  %s %s" % ("ok     " if control_ok else "MAL    ", _d))

    print("")
    print("=== %d de %d roturas cazadas ===" % (cazadas, total))
    if saltadas:
        print("⚠️ %d rotura(s) NO se pudieron aplicar: la bateria no las ha probado" % len(saltadas))
    if colgadas:
        print("⚠️ %d rotura(s) COLGADAS (superaron %d s)" % (len(colgadas), TOPE_S))
    sys.exit(0 if (cazadas == total and control_ok and not saltadas and not colgadas) else 1)
