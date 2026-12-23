# -*- coding: utf-8 -*-
"""Batería de roturas de v730 (la 2ª tanda de Codex: el cierre de la plomada, la matriz vacía de Rieles, la nota de
Timeclock, la fila y los céntimos de Quotes, las paradas del plano y el avance que no redondea a 0 ni a 100).
⚠️ Verde de BASE primero (v459) y NO en paralelo con la suite (v455)."""
__import__("bateria_segura").proteger(__name__, __file__)
import io
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
SCRW = os.path.dirname(os.path.abspath(__file__))
RAIZ = r"C:\Users\diego\P1\survey_app"
ENV = dict(os.environ, PYTHONIOENCODING="utf-8")
G = "verif_v730"
TOPE_S = 600
PL = "core/plumb.py"
PLU = "core/plumb_ui.py"
RC = "core/rail_cut_ui.py"
TU = "core/timeclock_ui.py"
QU = "core/quotes_ui.py"
PD = "core/plan_data.py"
PU = "core/projects_ui.py"
NU = "core/num.py"

ROTURAS = [
    # ── A1 · la plomada ──
    ("⚠️ A19: el diagrama vuelve a decir «= BSR» sin mirar si cuadra", PL,
     [("    _cok = cierre_cuadra(cierre)\n    _alto_c = 66 if _cok else 80",
       "    _cok = True\n    _alto_c = 66 if _cok else 80")]),
    ("⚠️ A19: la ficha de replanteo vuelve a decir «= BSR» sin mirar si cuadra", PL,
     [("    _cok = cierre_cuadra(cierre)           # v730", "    _cok = True           # v730")]),
    ("`cierre_cuadra` sin cierre dice que NO cuadra", PL,
     [('return bool((cierre or {}).get("ok", True))', 'return bool((cierre or {}).get("ok", False))')]),
    ("sin la línea «… mm — does not add up»", PL,
     [("""        p.append(f'<text x="{cx+6}" y="{cy+73}" font-size="8" fill="#c0392b">'\n"""
       """                 f'{_d("{x} mm — does not add up", x=_mas(cierre.get("dif", 0)))}</text>')\n""", "")]),
    ("la caja del cierre no crece (la diferencia cuelga FUERA)", PL,
     [("    _alto_c = 66 if _cok else 80", "    _alto_c = 66")]),
    ("⚠️ el rótulo «theoretical wall» vuelve a entrar en la columna derecha", PL,
     [("        _xr = min(max(xt, 4 + _tw / 2), 488 - _tw / 2)", "        _xr = xt")]),
    ("⚠️ el «⚠» vuelve al aviso del BS (en el PDF, un CUADRO)", PL,
     [('{_d("BS INCONSISTENT")}', '{_d("⚠ BS INCONSISTENT")}')]),
    ("la tabla: la fila que no cuadra ya no sale en rojo", PLU,
     [('.get("fuera_rango")\n            or not cierre_cuadra(r.get("cierre"))}', '.get("fuera_rango")}')]),
    # ── A2 · Rieles, caso 2 ──
    # v771 · re-anclada (cambió la forma, no lo que se rompe)
    ("⚠️ B17: la matriz vuelve a nacer en 0", RC,
     [('vacio=[""] * 4, medido=lambda v: any(str(x).strip() for x in v))',
       'vacio=["0"] * 4, medido=lambda v: any(str(x).strip() for x in v))')]),
    # v771 · re-anclada (cambió la forma, no lo que se rompe)
    ("⚠️ la matriz nace en NaN (Streamlit pinta «None» en cada celda: la 1ª versión de v730)", RC,
     [('vacio=[""] * 4, medido=lambda v: any(str(x).strip() for x in v))',
       'vacio=[float("nan")] * 4, medido=lambda v: any(str(x).strip() for x in v))')]),
    # v753 · re-anclada: dos ramas (con y sin los nombres del plano); se rompen las dos, la misma rotura
    ("⚠️ B17: una celda vacía de un ascensor a medias ya no se dice (calcula con lo que haya)", RC,
     [("                if 0 < len(s) < 4 and _lifts:", "                if 4 < len(s) and _lifts:"),
      ("                elif 0 < len(s) < 4:", "                elif 4 < len(s):")]),
    ("`_lect` lee el vacío (NaN) como 0", RC,
     [("    return f if finito(f) else None", "    return 0.0 if f != f else (f if finito(f) else None)")]),   # v762 · re-anclada (A5: lo no finito tampoco); la misma rotura
    ("la firma vuelve a leer el vacío como 0 (vaciar un 0 no deja el resultado viejo)", RC,
     [('tuple("—" if _lect(x) is None else round(_lect(x), 3) for x in v)', 'tuple(round(_lect(x) or 0, 3) for x in v)')]),
    # v771 · re-anclada (cambió la forma, no lo que se rompe)
    ("conservar al cambiar de ascensores vuelve el vacío 0", RC,
     [('_prev = [[_celda(x) for x in base[c]] for c',
       '_prev = [[_celda(x) or "0" for x in base[c]] for c')]),
    ("`_lect` no lee la coma decimal («12,5» → nada)", RC,
     [('        if not v or not _NUMERO.fullmatch(v):', '        if not v or "," in v:')]),
    ("el cálculo recibe el TEXTO de la celda (con «12,5» revienta)", RC,
     [('compute_case2(lfkk, lfgk, [{k: _lect(r[k]) for k in _R4} for r in rows], subcaso)',
       'compute_case2(lfkk, lfgk, rows, subcaso)')]),
    ("sin el aviso bajo la tabla («An empty cell…»)", RC,
     [('        st.caption(t("An empty cell has not been measured yet; type 0 only if the reading really is 0."))\n', "")]),
    # v753 · re-anclada: los nombres del plano (#36/#40) cambiaron la forma; la misma rotura
    ("⚠️ la columna de la matriz pasa a NÚMEROS (una celda vacía pinta «None»)", RC,
     [('tabla.derecha(_filas_n[i])', 'st.column_config.NumberColumn(_filas_n[i])')]),
    # ── A3 · Timeclock ──
    ("⚠️ C09: lo de hoy vuelve a «Nothing clocked today yet»", TU,
     [('_de_hoy = str(ult[0].get("entrada", ""))[:10] == clock.today().isoformat()', "_de_hoy = False")]),
    ("lo de AYER dice «No time on a site today yet»", TU,
     [('_de_hoy = str(ult[0].get("entrada", ""))[:10] == clock.today().isoformat()', "_de_hoy = True")]),
    # ── A4 / A5 · Quotes ──
    ("⚠️ E05: tocar solo la ganancia ya no renueva la fila (20 % y $612)", QU,
     # v764 · re-anclada: la regla es ahora `if _gan_tecleada or _cant_cambia:` (A6d); la misma rotura — tocar solo la
     # ganancia no renueva la fila
     [("        if _gan_tecleada or _cant_cambia:\n            _cambio_cant = True\n",
       "        if _cant_cambia:\n            _cambio_cant = True\n")]),
    ("⚠️ K08: el total vuelve a dólares redondos («$16»)", QU,
     [('(t("Total to client"), T.dinero(_tot["total"], 2)', '(t("Total to client"), T.dinero(_tot["total"], 0)')]),
    ("el impuesto en dólares redondos", QU,
     [('(t("Tax"), T.dinero(_tot["impuesto"], 2)', '(t("Tax"), T.dinero(_tot["impuesto"], 0)')]),
    # ── B1 · las paradas del plano ──
    ("`ns_distinto` no mira el plano recién leído", PD,
     [("_pl, _ob = ns_del_plano(prj, datos), ", "_pl, _ob = ns_del_plano(prj), ")]),
    ("`ns_distinto` avisa aunque coincidan", PD,
     [("    if _pl >= 2 and _ob >= 2 and _pl != _ob:", "    if _pl >= 2 and _ob >= 2:")]),
    ("`ns_distinto` avisa sin NS en la obra", PD,
     [("    if _pl >= 2 and _ob >= 2 and _pl != _ob:", "    if _pl >= 2 and _pl != _ob:")]),
    ("⚠️ A08: la ficha no avisa", PU,
     [("        _dif_ns = plan_data.ns_distinto(prj)\n", "        _dif_ns = None\n")]),
    ("el aviso también en una obra archivada", PU,
     [('    if _rol_ok and not (P.es_interno(prj) or P.es_completada(prj) or P.es_cancelada(prj) or est == "Archived"):\n'
       '        _dif_ns = plan_data.ns_distinto(prj)',
       '    if _rol_ok and not (P.es_interno(prj) or P.es_completada(prj) or P.es_cancelada(prj)):\n'
       '        _dif_ns = plan_data.ns_distinto(prj)')]),
    ("el botón «Set the stops in Data» ya no baja al formulario", PU,
     [('            st.session_state["_bajar_cpx_prj_ns"] = True\n            st.rerun()',
       '            st.rerun()')]),
    ("el destino del botón sin `_bajar_a`", PU,
     [('                _bajar_a("cpx_prj_ns", "_bajar_cpx_prj_ns", bloque="start")\n', "")]),
    ("⚠️ v672: guardar escribe el NS aunque nadie lo toque", PU,
     [("                    if _con_ns and int(ns_ed) != _ns_ini:", "                    if _con_ns:")]),
    ("el NS también en una ubicación interna", PU,
     [("            _con_ns = not P.es_interno(prj)", "            _con_ns = True")]),
    ("al subir el plano ya no se avisa", PU,
     [("_dif_ns = plan_data.ns_distinto(P.get_project(pid) or {}, res)", "_dif_ns = None")]),
    # ── B2 · el avance ──
    ("⚠️ H10: «<1» vuelve a «0»", NU,
     [('    if 0 < x < 1:\n        return "<1"\n', "")]),
    ("«99» vuelve a «100» sin estar terminada", NU,
     [('    if 99 < x < 100:\n        return "99"\n', "")]),
    ("la cabecera de la obra vuelve a redondear", PU,
     [('_kpi_card(t("Project progress"), f"{_pct(avance)}%")', '_kpi_card(t("Project progress"), f"{avance:.0f}%")')]),
    ("el Gantt vuelve a redondear", "core/schedule.py",
     [("{_esc(_pct(av))}%</text>", "{av:.0f}%</text>")]),      # v731 · re-anclada: el rótulo va escapado
    ("el promedio del cliente vuelve a redondear", "core/clientes_ui.py",
     [('f"{_pct(av)}%"', 'f"{av:.0f}%"')]),
    ("una variable `_pct` vuelve a sombrear la función (trampa 29)", PU,
     [("        _prc = 100.0 * val / total", "        _pct = 100.0 * val / total\n        _prc = _pct")]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo", PL,
           [("def cierre_cuadra(cierre) -> bool:\n", "# (control) comentario inocuo\ndef cierre_cuadra(cierre) -> bool:\n")])


def corre():
    try:
        r = subprocess.run([sys.executable, os.path.join(SCRW, G + ".py")], cwd=RAIZ,
                           capture_output=True, env=ENV, timeout=TOPE_S)
    except subprocess.TimeoutExpired:
        return None
    return r.returncode == 0


def aplica(rel, cambios):
    p = os.path.join(RAIZ, rel.replace("/", os.sep))
    bak = io.open(p, encoding="utf-8", newline="").read()
    txt = bak.replace("\r\n", "\n")
    for viejo, nuevo in cambios:
        if txt.count(viejo) != 1:
            return None, bak, p, "x%d: %s" % (txt.count(viejo), viejo[:50])
        txt = txt.replace(viejo, nuevo, 1)
    io.open(p, "w", encoding="utf-8", newline="").write(txt)
    return True, bak, p, ""


if __name__ == "__main__":
    if corre() is not True:
        print("⚠️ el guardian YA esta rojo: la tanda saldria «cazada» sin probar nada")
        sys.exit(1)
    print("0. Verde de base: ok")
    cazadas, malas = 0, []
    for desc, rel, cambios in ROTURAS:
        ok, bak, p, msg = aplica(rel, cambios)
        if ok is None:
            print("  ?? ancla %s: %s" % (desc, msg))
            malas.append(desc)
            continue
        try:
            r = corre()
        finally:
            io.open(p, "w", encoding="utf-8", newline="").write(bak)
        if r is False:
            cazadas += 1
            print("  ok    cazada: %s" % desc)
        else:
            print("  ESCAPA %s (%s)" % (desc, "COLGADA" if r is None else "verde"))
            malas.append(desc)
    desc, rel, cambios = CONTROL
    ok, bak, p, msg = aplica(rel, cambios)
    try:
        r = corre() if ok else None
    finally:
        io.open(p, "w", encoding="utf-8", newline="").write(bak)
    print("  %s %s" % ("ok   " if r is True else "ESCAPA", desc))
    if r is not True:
        malas.append(desc)
    if corre() is not True:
        print("⚠️ el guardian NO vuelve a verde tras restaurar")
        malas.append("restaurar")
    print("=== %d de %d roturas cazadas ===" % (cazadas, len(ROTURAS)))
    sys.exit(1 if malas else 0)
