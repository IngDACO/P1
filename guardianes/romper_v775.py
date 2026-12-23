# -*- coding: utf-8 -*-
"""Batería de roturas de v775 (7ª de la auditoría del 22/12/2026: el Survey y el lector de planos). ⚠️ Verde de BASE primero (v459).
Cada rotura es una LISTA de cambios (v526).

⚠️ Las marcadas son las que harían daño de verdad: una cota mal leída con su ✓, las cotas del ascensor de al lado, un corte que
desaparece, un muro que no cabe dado por bueno y la solución que no es la que eligió el ingeniero.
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
G = "verif_v775"
TOPE_S = 900
SC, LM, CA, OP, XL = "extractors/schindler.py", "core/limites.py", "core/calculations.py", "core/optimizer.py", "core/excel_io.py"
IT, DG, UR, RP, SV = "core/interpretation.py", "core/diagrams.py", "core/user_report.py", "core/report.py", "core/survey_ui.py"
PD, PU, PJ, KC, AG = "core/plan_data.py", "core/plan_ui.py", "core/projects_ui.py", "core/survey_calc.py", "core/chat_agent.py"
CT, EM, RC = "core/chat_tools.py", "core/email_notify.py", "core/rail_cut_ui.py"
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
    ('⚠️ SUR-02 · el número de la línea de abajo se pega a la cota', SC,
     [("    normalized = re.sub(r'  +', ' ', text)\n",
       "    normalized = re.sub(r'  +', ' ', re.sub(r'(\\d)\\n(\\d)', r'\\1\\2', text))\n"),
      ("        tx = re.sub(r'\\bTOTAL\\s+BS\\s*=', 'TOTAL =', ",
       "        tx = re.sub(r'(\\d)\\n(\\d)', r'\\1\\2', tx)\n        tx = re.sub(r'\\bTOTAL\\s+BS\\s*=', 'TOTAL =', ")]),
    ('⚠️ SUR-02 · el de al lado, también', SC,
     [('if gap > _GAP_TH or (out[-1:].isdigit() and txt[:1].isdigit() and max(len(txt), prev_len) > 1):',
       'if gap > _GAP_TH:')]),
    ('SUR-02 · un PDF letra a letra se rompe en cifras', SC,
     [('and max(len(txt), prev_len) > 1):',
       '):')]),
    ('⚠️ SUR-02 · con las dos lecturas delante, gana la pegada', SC,
     [('        limpios = [x for x in unicos if not any(',
       '        limpios = [x for x in unicos if True or not any(')]),
    ('⚠️ SUR-02 · una recortada se da por leída', SC,
     [('                dudosas[k] = limpios[0]\n',
       '                pass\n')]),
    ('SUR-02 · la puerta de 2100, a 210', SC,
     [('    "BT":   (200,  3000),',
       '    "BT":   (200,  2000),')]),
    ('⚠️ SUR-13 · el hueco doble, como si fuera uno', SC,
     [('                return c if any(x != c[0] for x in c) else []\n',
       '                return []\n')]),
    ('SUR-13 · y si son iguales, también pregunta', SC,
     [('                return c if any(x != c[0] for x in c) else []\n',
       '                return c\n')]),
    ('⚠️ el total del hueco doble es el BS', SC,
     [("'TOTAL =', tx",
       "'BS=', tx")]),
    ('la cota con dos valores, callada', SC,
     [('                distintas[k] = [float(x) for x in bien]\n',
       '                pass\n')]),
    ('⚠️ SUR-14 · «BS 4449» es una cota', SC,
     [('{"=" if param in _CON_IGUAL else "=?"}',
       '=?')]),
    ('SUR-14 · ni «200 BKF1» detrás', SC,
     [('{"" if param in _CON_IGUAL else chr(92) + "s*"}{re.escape(param)}\\b\', stripped)',
       "{re.escape(param)}ZZ', stripped)")]),
    ('⚠️ «All 17 dimensions read» con dudas dentro', PD,
     [('    if _dud:\n        return "aviso",',
       '    if False:\n        return "aviso",')]),
    ('la suma del ancho no se mira al leer', PD,
     [('        _s = suma_ancho(p, d.get("rail_altura"))\n',
       '        _s = ""\n')]),
    ('cada herramienta avisa de lo de todas', PD,
     [('si = lambda k: usa is None or k in usa ',
       'si = lambda k: True ')]),
    ('⚠️ elegido el ascensor, las cotas siguen siendo las del otro', PD,
     [('    d["params"] = {**(d.get("params") or {}), **cs[int(i)]}\n',
       '')]),
    ('elegido, se sigue preguntando', PD,
     [('    d["cabina"] = int(i)\n',
       '')]),
    ('con 4 de 17, un plano normal', PD,
     [('        if n < 8:\n',
       '        if False:\n')]),
    ('lo dudoso no se guarda con el plano de la obra', PD,
     [('            for _k in ("dudosas", "distintas", "cabinas"):\n',
       '            for _k in ():\n')]),
    ('⚠️ la obra no pregunta cuál es', PJ,
     [('    _nuevo = _cual_ascensor_obra(datos, pid)\n',
       '    _nuevo = None\n')]),
    ('el Survey no pregunta cuál es', SV,
     [('        plan_ui.cual_ascensor(_det_act or _plano_sv, "sv_cabina",',
       '        (lambda *a: None)(_det_act or _plano_sv, "sv_cabina",')]),
    ('elegido en el Survey, los campos no cambian', PU,
     [('                st.session_state[destino[s]] = float(v)\n',
       '                pass\n')]),
    ('⚠️ SUR-04 · el plano viejo rellena lo que el nuevo no trae', SV,
     [('                _mapa_sv = {"ns": "ns"}\n',
       '                pass\n')]),
    ('SUR-04 · y en las otras herramientas', RC,
     [(', a_mano=("rc_pdf_name", _prj))',
       ')')]),
    ('SUR-04 · un PDF de otra obra también manda', PU,
     [('    return bool(st.session_state.get(clave)) and st.session_state.get(clave + "_obra") == str((prj or {}).get("ID", ""))',
       '    return bool(st.session_state.get(clave))')]),
    ('SUR-01 · la cota ya tecleada sigue como no leída', SV,
     [('_miss  = [p for p, v in _ext.items() if v is None and not float(st.session_state.get(f"inp_{p}") or 0)]',
       '_miss  = [p for p, v in _ext.items() if v is None]')]),
    ('⚠️ SUR-01 · con BT a 0 se calcula («no opening needs to be cut»)', CA,
     [('"RAIL", "BS", "BT", "TSW", "FS", "SG"]',
       '"RAIL", "BS", "TSW", "FS", "SG"]')]),
    ('⚠️ SUR-01 · con BS a 0 se calcula', CA,
     [('"RAIL", "BS", "BT", "TSW", "FS", "SG"]',
       '"RAIL", "BT", "TSW", "FS", "SG"]')]),
    ('SUR-01 · FRAME a 0, sin una palabra', CA,
     [('        if float(p.get("FRAME") or 0) <= 0:\n',
       '        if False:\n')]),
    ('⚠️ SUR-03 · una OR vacía es «dentro de límite»', CA,
     [('                if _vacia:\n',
       '                if False:\n')]),
    ('SUR-03 · una OR a 0 no deja calcular', CA,
     [('                    _vacia = _x is None or float(_x) != float(_x)\n',
       '                    _vacia = not float(_x or 0)\n')]),
    ('⚠️ SUR-16 · la errata, sin aviso', CA,
     [('abs(v - m) > RAREZA_MM]',
       'False]')]),
    ('⚠️ SUR-07 · el Excel, por posición', XL,
     [('    pos = {c: nombres.index(c) for c in SURVEY_COLS}\n',
       '    pos = {c: j + 1 for j, c in enumerate(SURVEY_COLS)}\n')]),
    ('SUR-07 · de arriba abajo, al revés', XL,
     [('        datos.sort(key=lambda x: x[1])\n',
       '        pass\n')]),
    ('SUR-07 · si falta una columna, no se dice cuál', XL,
     [('    if faltan:\n        raise ValueError',
       '    if False:\n        raise ValueError')]),
    ('⚠️ SUR-03 · una celda vacía del Excel es un 0', XL,
     [('    if v is None or isinstance(v, bool):\n        return float("nan")\n',
       '    if v is None or isinstance(v, bool):\n        return 0.0\n')]),
    ('SUR-03 · «210,5» no es un número', XL,
     [('        return num(s, float("nan"))\n',
       '        return float("nan")\n')]),
    ('⚠️ «1,250» del Excel es 1.25', XL,
     [('        return num(s, float("nan"))\n',
       '        return float(s.replace(",", ".", 1).replace(",", ""))\n')]),
    ('SUR-17 · las columnas enteras recortan los decimales', XL,
     [('columns=SURVEY_COLS).astype(float)',
       'columns=SURVEY_COLS).convert_dtypes()')]),
    ('⚠️ SUR-05 · los pasos salen del extremo y no pasan por el 0', OP,
     [('    v = [i * 0.5 for i in range(-k, k + 1)] + [-r, r]',
       '    v = [-r + i * 0.5 for i in range(int(4 * r) + 1)] + [r]')]),
    ('⚠️ SUR-05 · sin los valores justos', OP,
     [('    return [] if mejor is None or (m is not None and mejor >= m) else [x for x in cand if con[x] == mejor]',
       '    return []')]),
    ('SUR-05 · sin tolerancia', LM,
     [('EPS = 1e-6 ',
       'EPS = 0.0 ')]),
    ('⚠️ SUR-08 · el radio no sabe del controlador', CA,
     [('                base_rl.append(_pasa)\n',
       '                pass\n')]),
    ('SUR-08 · el estado inicial no lo cuenta', CA,
     [('len(LM.resumen_columna(values, col, lim, params)["pisos"])',
       'len(LM.resumen_columna(values, col, lim)["pisos"])')]),
    ('⚠️ SUR-09 · el muro de la última parada, contra el límite normal', OP,
     [('        wall_lim_val = LM.efectivo(wall_lim_val, wall_check_col, wall_stop_idx, len(survey_adjusted), params)\n',
       '')]),
    ('⚠️ SUR-10 · recalcular la obra da la recomendada', KC,
     [('        best = _suya or best\n',
       '')]),
    ('SUR-10 · si ya no está, callado', KC,
     [('"sol_perdida": _hay and _suya is None}',
       '"sol_perdida": False}')]),
    ('⚠️ SUR-10 · reabierta y calculada, la recomendada', SV,
     [('                opt_result["best"] = best_sol = _suya\n',
       '                pass\n')]),
    ('SUR-10 · no se guarda cuál era', SV,
     [('ap.update({"SOL_RL": _b10.get("rl"),',
       'ap.update({"SOL_X": _b10.get("rl"),')]),
    ('SUR-10 · el asistente no lo dice', CT,
     [('if rc.get("sol_perdida") else {}),',
       'if False else {}),')]),
    ('⚠️ SUR-06 · la posición de diseño, al otro lado', DG,
     [('gx0, gy0 = cx0 + _rl * esc, cy0 + _fb * esc',
       'gx0, gy0 = cx0 - _rl * esc, cy0 + _fb * esc')]),
    ('⚠️ SUR-12 · el muro librado, en rojo', DG,
     [('        if librado and librado == (floor_idx + 1, col):\n',
       '        if False:\n')]),
    ('SUR-12 · y como piso con problemas', DG,
     [('            if _lib == (i + 1, col):\n                continue\n',
       '')]),
    ('SUR-12 · el informe del cliente no lo sabe', UR,
     [(', librado=muro_librado(p, best))',
       ')')]),
    ('⚠️ SUR-15 · la celda del controlador, sin marcar', UR,
     [('LM.fuera(v, LM.efectivo(lim, c, i, len(best["matrix"]), p), c)',
       'LM.fuera(v, lim, c)')]),
    ('SUR-15 · el resumen por columna no la cuenta', LM,
     [('        e = efectivo(lim, col, i, n, params)\n',
       '        e = lim\n')]),
    ('SUR-16 · miles de tablas en el informe', RP,
     [('TOPE_SOLUCIONES, TOPE_PASOS = 15, 200',
       'TOPE_SOLUCIONES, TOPE_PASOS = 1500, 200')]),
    ('SUR-18 · «0.0 mm to the right»', UR,
     [('if _sl == "none" and _sf == "none" else',
       'if False else'),
      ('dir_frt=_df) if _sl == "none" else',
       'dir_frt=_df) if False else'),
      ('dir_lat=_dl) if _sf == "none" else',
       'dir_lat=_dl) if False else')]),
    ('SUR-18 · la matriz de campo, toda en rojo', RP,
     [('_survey_table(survey_original, {}, {}, styles)',
       '_survey_table(survey_original, {c: 9999 for c in survey_cols}, {}, styles)')]),
    ('SUR-18 · en español en el informe', RP,
     [('[Case 2: OR/OL do not count as OFF]',
       '[Caso 2: OR/OL no cuentan como OFF]'),
      ('"         SKIP                 VALID                 SKIP"',
       '"         SKIP                VALIDO                 SKIP"')]),
    ('⚠️ SUR-11 · el asistente, sin saber hacia qué lado', AG,
     [('lines.append(f"- Lateral shift (RL): {_txt_lateral(best[\'rl\'])}")',
       'lines.append(f"- RL = {best[\'rl\']} mm")')]),
    ('SUR-11 · la guía vuelve a definirlo mal', AG,
     [('RL positivo = a la IZQUIERDA',
       'RL positivo = a un lado')]),
    ('SUR-18 · el correo redondea el RL', EM,
     [("{cota(best['rl'], 1, signo=True)} mm",
       "{best['rl']:+.1f} mm")]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo",
           LM, [('un MÁXIMO. Módulo HOJA.', 'un MÁXIMO. Módulo HOJA (control).')])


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
