# -*- coding: utf-8 -*-
"""Batería de roturas de v776 (8ª de la auditoría del 22/12/2026: Rails, Buffers, Belting y Plumb line). ⚠️ Verde de BASE primero (v459).
Cada rotura es una LISTA de cambios (v526).

⚠️ Las marcadas son las que harían daño de verdad: un riel cortado de menos o de más, una cota vieja con su ✓, una plantilla que
no cabe dada por buena y lo medido en otra obra.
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
G = "verif_v776"
TOPE_S = 900
PU, RU, RC, GL, CT = "core/plan_ui.py", "core/rail_cut_ui.py", "core/rail_cut.py", "core/glosario.py", "core/chat_tools.py"
BL, BU, BC, PL, TS = "core/belting.py", "core/belting_ui.py", "core/buffer_cut_ui.py", "core/plumb_ui.py", "core/tool_save_ui.py"
TP, PD, DM, SV, PJ = "core/tool_pdf.py", "core/plan_data.py", "core/donde_se_mide.py", "core/survey_ui.py", "core/projects_ui.py"
_RED = os.environ.get("COPEX_RED", "")
INTENTOS = []        # lo que el arnés paró en la ÚLTIMA pasada («host MÉTODO»), para decir QUÉ rotura abre el camino


def _tam_red():
    try:
        return os.path.getsize(_RED) if _RED else 0
    except OSError:
        return 0


def _intentos(desde):
    if not _RED:
        return []
    try:
        with open(_RED, "rb") as f:
            f.seek(desde)
            texto = f.read().decode("utf-8", "replace")
    except OSError:
        return []
    return [l.strip() for l in texto.splitlines() if l.rstrip().endswith("BLOQUEADA")]


def corre(g=G):
    """True = verde, False = rojo, None = COLGADO (supero el tope). En `INTENTOS`, lo que el arnés paró en ella."""
    desde = _tam_red()
    try:
        r = subprocess.run([sys.executable, os.path.join(SCRW, g + ".py")],
                           cwd=RAIZ, capture_output=True, env=ENV, timeout=TOPE_S)
    except subprocess.TimeoutExpired:
        INTENTOS[:] = _intentos(desde)
        return None
    INTENTOS[:] = _intentos(desde)
    return r.returncode == 0


def di_intentos():
    if INTENTOS:
        print("           ↳ el arnés paró %d intento(s) de escribir: %s" % (len(INTENTOS), "; ".join(sorted(set(INTENTOS)))))


ROTURAS = [
    ('⚠️ HER-03 · el plano nuevo no actualiza lo que puso el viejo', PU,
     [('        if vacio or forzar or _otro:\n',
       '        if vacio or forzar:\n')]),
    ('⚠️ HER-03 · y pisa lo tecleado', PU,
     [('_era[0] == _pid and _igual(actual, _era[1]) and not _igual(val, _era[1])',
       '_era[0] == _pid and not _igual(val, _era[1])')]),
    ('HER-03 · se actualiza sin decirlo', PU,
     [('    if _cambiados:\n',
       '    if False:\n')]),
    ('⚠️ HER-03 · el rótulo no mira el campo', PU,
     [('(bien if _igual(st.session_state.get(destino), val) else mal)',
       '(bien if True else mal)')]),
    ('HER-03 · el botón no pone el valor del plano', PU,
     [('                st.session_state[k] = float(v)                        # aún',
       '                pass                        # aún')]),
    ('HER-03 · Rails, sin rótulo', RU,
     [('        plan_ui.procedencia(_plano, _mapa, _prj, "rc", "rc_pdf_name")',
       '        pass')]),
    ('HER-03 · Buffers, sin rótulo', BC,
     [('        plan_ui.procedencia(_plano, {"hgp": "bc_hgp"} if _cw else {"hkp": "bc_hkp"}, _prj, "bc", "bc_pdf_name")',
       '        pass')]),
    ('HER-03 · Belting, sin rótulo', BU,
     [('        plan_ui.procedencia(_plano, _mapa if _c2 else {k: _mapa[k] for k in ("hq", "hgp")}, _prj, "belt", "belt_pdf_name")',
       '        pass')]),
    ('HER-03 · el caso II no mira lo suyo', BU,
     [('_mapa if _c2 else {k: _mapa[k] for k in ("hq", "hgp")}',
       '{k: _mapa[k] for k in ("hq", "hgp")}')]),
    ('HER-03 · Plumb, sin rótulo', PL,
     [('        plan_ui.procedencia(_plano, _mapa, _prj, "plb", "plb_pdf_name", medidos=True)',
       '        pass')]),
    ('HER-03 · el Survey no recuerda de qué obra es', SV,
     [('neutros=_neutro_sv, prj=_prj_sv)',
       'neutros=_neutro_sv)')]),
    ('HER-08 · el survey reabierto, encima de lo que hubiera', PJ,
     [('    _ev.olvidar("sv")\n',
       '')]),
    ('⚠️ HER-04 · la pantalla vuelve a decir «cut»', RU,
     [('**Cut the top rail of each line TO this length**: it is what must be LEFT, not what to take off. Car RZ, ',
       'The cut (mm) goes on the TOP rail of each line: car RZ, ')]),
    ('HER-04 · el título de la tabla', RU,
     [('t("Result — length the top rail must have (mm)")',
       't("Result — cuts (mm)")')]),
    ('⚠️ HER-04 · el PDF vuelve a decir «Cuts per lift»', RU,
     [('d("Length of the top rail, per lift (mm)")',
       'd("Cuts per lift")')]),
    ('HER-04 · la columna, «CutRZ»', RU,
     [('                                       (_LARGO[k], cota(',
       '                                       (k, cota(')]),
    ('HER-04 · la nota del PDF', RU,
     [('it is what must be left, not "\n                         "what to take off.")]',
       'the "\n                         "top one.")]')]),
    ('⚠️ HER-04 · en negativo, «falls short»', RU,
     [('the second-to-last rail ALREADY passes the design end ',
       'that top rail falls SHORT ')]),
    ('HER-04 · lo guardado no dice qué es', RU,
     [(', "es": "largo"},',
       '},')]),
    ('⚠️ HER-04 · el dibujo', RC,
     [('mm = the length the TOP rail must have',
       'the cut (mm) goes on the TOP rail')]),
    ('HER-04 · la franja de la punta', RC,
     [('    cutH = 44 ',
       '    cutH = 15 ')]),
    ('HER-04 · un riel donde no va ninguno', RC,
     [('            _hay = v >= 0\n',
       '            _hay = True\n')]),
    ('⚠️ HER-04 · el glosario', GL,
     [('"CutRF": ("Length the top RF rail must have (Rails, Case 2)"',
       '"CutRF": ("Cut on the top RF rail (Rails, Case 2)"')]),
    ('⚠️ HER-04 · el asistente', CT,
     [('each number is the LENGTH the top rail ',
       'each number is the cut of the top rail ')]),
    ('⚠️ HER-05 · «1,250» es 1,25', RU,
     [('        v = num(v, None)\n',
       '        v = float(v.replace(",", ".", 1).replace(",", ""))\n')]),
    ('HER-05 · cualquier texto, lo que se pueda', RU,
     [('        if not v or not _NUMERO.fullmatch(v):\n',
       '        if not v:\n')]),
    ('HER-05 · en el plano', RC,
     [('result[key] = num(m.group(1), None)',
       'result[key] = float(m.group(1).replace(",", "."))')]),
    ('HER-05 · el PDF sin la lectura', RU,
     [('cota(_lecturas[i].get(r) or 0) if i < len(_lecturas) else',
       'cota(0) if i < len(_lecturas) else')]),
    ('⚠️ HER-06 · un hueco estrecho, sin pedir TG', PL,
     [('        if _sin2:\n',
       '        if False:\n')]),
    ('HER-06 · SG menor que media TG', PL,
     [('        elif medida(sg) <= medida(tg) / 2:\n',
       '        elif False:\n')]),
    ('HER-06 · los pide siempre', PL,
     [('any(0 < medida(x) < medida(bs) for x in bsr_list)',
       'bool(bsr_list)')]),
    ('⚠️ HER-07 · la plantilla del primero para todos', PL,
     [('plumb_table_doc(rr))\n',
       'plumb_table_doc(r0))\n')]),
    ('HER-07 · sin el nombre', PL,
     [('(" · " + _lift_doc(i + 1) if len(results) > 1 else "")',
       '""')]),
    ('⚠️ HER-08 · reabrir encima de lo que hubiera', TS,
     [('    estado_vivo.olvidar(_PREFIJO.get(herramienta, "").rstrip("_"))\n',
       '')]),
    ('⚠️ HER-08 · un belting viejo, en el caso II', TS,
     [(', "belting": {"belt_caso": "Case I"}}',
       '}')]),
    ('HER-08 · un plano nuevo pisa lo reabierto', TS,
     [('    _PU.olvidar_puesto(_PREFIJO.get(herramienta, "").rstrip("_"))',
       '    pass')]),
    ('⚠️ HER-11 · el asistente calcula con la tolerancia mal', CT,
     [('    if BL.tolerancia_mal(hgp, tol): ',
       '    if False: ')]),
    ('⚠️ HER-11 · y da un negativo como una cota más', CT,
     [('    _neg = BL.por_encima(r)\n    if _neg: ',
       '    _neg = []\n    if _neg: ')]),
    ('HER-11 · la regla, al revés en el límite', BL,
     [('medida(tol) >= medida(hgp)',
       'medida(tol) > medida(hgp)')]),
    ('⚠️ HER-12 · guardado en otra obra, con el PDF de la primera', TS,
     [('            _pdf = rehacer(str(prj.get("Name", ""))) or pdf_bytes\n',
       '')]),
    ('HER-12 · y el nombre del archivo', TS,
     [('            _arch = _arch.replace(_na(',
       '            _na and _arch.replace(_na(')]),
    ('HER-12 · el dibujo de dentro', BC,
     [('svgs=[buffer_cut_svg(res, proyecto=pr)]',
       'svgs=[svg]')]),
    ('⚠️ HER-15 · sin PDF, ni una palabra ni guardar', TS,
     [('    st.markdown("---")\n    if not vigente:\n',
       '    if not pdf_bytes:\n        return\n    st.markdown("---")\n    if not vigente:\n')]),
    ('HER-15 · y culpa a Drive', TS,
     [('"drive": bool(res.get("drive_id")) or not _pdf,',
       '"drive": bool(res.get("drive_id")),')]),
    ('HER-15 · con el nombre de un archivo que no existe', TS,
     [('filename=_arch if _pdf else "")',
       'filename=_arch)')]),
    ('HER-15 · el motivo no queda en ningún sitio', TP,
     [('        logger.warning("tool_pdf(%s): no se pudo generar: %r", titulo, e)',
       '        pass')]),
    ('HER-13 · 1985.25 es «1985.2»', DM,
     [('    return cota(medida(v))\n',
       '    return "%g" % round(medida(v), 1)\n')]),
    ('HER-13 · RAIL 88.9 es 89', PD,
     [('riel = (f"{rail} · RAIL {cota(ralt)}"',
       'riel = (f"{rail} · RAIL {ralt:.0f}"')]),
    ('HER-13 · el replanteo del asistente', CT,
     [('"between_plumbs_dbp_mm": round(_num(pl.get("dbp")), 2)',
       '"between_plumbs_dbp_mm": round(_num(pl.get("dbp")), 1)')]),
    ('⚠️ HER-14 · el cuadro tapa «CW striker»', BL,
     [('_LINEAS_CUADRO = 3 ',
       '_LINEAS_CUADRO = 4 ')]),
    ('HER-14 · la cota cruza «FFL top floor»', BL,
     [('<text x="37" y="50" font-size="8.5" fill="{RED}" ',
       '<text x="{ML+2}" y="{y_ffl-4}" font-size="8.5" fill="{RED}" ')]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo",
           BL, [('La pantalla y el asistente."""', 'La pantalla y el asistente (control)."""')])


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
    _base = corre()
    di_intentos()
    if not _base:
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
        di_intentos()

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
        di_intentos()

    print("")
    print("=== %d de %d roturas cazadas ===" % (cazadas, total))
    if saltadas:
        print("⚠️ %d rotura(s) NO se pudieron aplicar: la bateria no las ha probado" % len(saltadas))
    if colgadas:
        print("⚠️ %d rotura(s) COLGADAS (superaron %d s)" % (len(colgadas), TOPE_S))
    sys.exit(0 if (cazadas == total and control_ok and not saltadas and not colgadas) else 1)
