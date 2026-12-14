# -*- coding: utf-8 -*-
"""Bateria de roturas de v751 (el tracker validado el 14/12, 1ª tanda: las herramientas y el plano).
⚠️ Verde de BASE primero (v459) y NO en paralelo con la suite (v455). Con TOPE de tiempo (v522). Cada rotura es una
LISTA de cambios (v526).

⚠️ Las marcadas son las que harían daño de verdad: un Survey que «empieza de cero» y se rellena solo con el plano de
antes, unas paradas que se quedan en 2 con la obra en 10, un plano ilegible que parece leído, o pedir otra vez un
plano que la obra ya tiene.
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
G = "verif_v751"
TOPE_S = 900
SU = "core/survey_ui.py"
PLU = "core/plan_ui.py"
PLD = "core/plan_data.py"
PB = "core/plumb_ui.py"
BU = "core/buffer_cut_ui.py"
SCH = "extractors/schindler.py"


def corre(g=G):
    """True = verde, False = rojo, None = COLGADO (supero el tope)."""
    try:
        r = subprocess.run([sys.executable, os.path.join(SCRW, g + ".py")],
                           cwd=RAIZ, capture_output=True, env=ENV, timeout=TOPE_S)
    except subprocess.TimeoutExpired:
        return None
    return r.returncode == 0


ROTURAS = [
    # ── #31 ──
    ("el Omega del Survey otra vez con R/L", SU,
     [('key="cfg_omega_side", format_func=_ui.lado)', 'key="cfg_omega_side")')]),
    ("el Omega de Plumb otra vez con R/L", PB,
     [('key="plb_omega",\n                         format_func=_ui.lado)', 'key="plb_omega")')]),
    # ── #33 ──
    ("⚠️ limpiar no renueva el subidor (el PDF se vuelve a leer)", SU,
     [('    st.session_state["_sv_pdf_gen"] = int(st.session_state.get("_sv_pdf_gen", 0)) + 1\n', '')]),
    ("⚠️ el subidor con clave FIJA (sin la generación)", SU,
     [("        _k_pdf = f\"sv_pdf_{int(st.session_state.get('_sv_pdf_gen', 0))}\"", '        _k_pdf = "sv_pdf_0"')]),
    ("⚠️ empezar de cero no suelta la obra (su plano lo rellena otra vez)", SU,
     [('        if st.session_state.get("pl_prj_sv") not in (None, plan_ui.SIN_PROYECTO):\n'
       '            st.session_state["pl_prj_sv"] = plan_ui.SIN_PROYECTO\n', '')]),
    ("el campo no dice que su obra sigue", SU,
     [('        if st.session_state.get("_sv_de_cero") and _prj_sv:', '        if False:')]),
    ("el aviso del campo se quita ANTES de redimensionar la matriz (se pierde en el relanzado)", SU,
     [('        if st.session_state.get("_sv_de_cero") and _prj_sv:',
       '        if st.session_state.pop("_sv_de_cero", False) and _prj_sv:')]),
    # ── #32 ──
    ("⚠️ las paradas sin la obra (el Survey en 2 con la obra en 10)", PLD,
     [("    if prj and 2 <= _ob <= 50:", "    if False:")]),
    ("las paradas no dicen de dónde salieron", SU,
     [("        elif _ns_sv and int(st.session_state.get(\"ns\") or 0) == _ns_sv:", "        elif False:")]),
    # ── #28 ──
    ("⚠️ el PDF del Survey a la vista con el plano de la obra", SU,
     [('        if _plano_sv and plan_data.calidad(_plano_sv) != "nada":', '        if False:')]),
    ("plegado también con un plano ilegible", SU,
     [('        if _plano_sv and plan_data.calidad(_plano_sv) != "nada":', '        if _plano_sv:')]),
    # ── #35 ──
    ("⚠️ un plano del que no se leyó nada vuelve a «0/17 parameters»", PLU,
     [('    if datos and plan_data.calidad(datos) == "nada":', '    if False:')]),
    # ── #38 ──
    ("⚠️ «Does the project have no drawing?» siempre (con el plano completo)", PLU,
     [("    falta = falta_del_plano(datos, claves)\n    if not falta:\n        return None",
       "    falta = falta_del_plano(datos, claves)\n    if False:\n        return None")]),
    ("Buffers pide una cota que el plano no da", BU,
# v752 · CADUCADO por D2/D4/#47 del tracker (re-anclada a la forma nueva; la misma rotura)
     [('    _et_plano = plan_ui.etiqueta_otro_plano(_prj, _plano, ["hgp" if _cw else "hkp"])',
       '    _et_plano = plan_ui.etiqueta_otro_plano(_prj, _plano, ["hgp" if _cw else "hkp", "hkp2"])')]),
    ("`falta_del_plano` no mira las cotas", PLU,
     [('        v = p.get(c.split(".", 1)[1]) if c.startswith("params.") else d.get(c)',
       '        v = d.get(c)')]),
    # ── D1 ──
    ("⚠️ el lector toma «SIDE (LEFT)» de cualquier página (sin la etiqueta del contrapeso)", SCH,
     [('            if "COUNTERWEIGHT LOCATION" not in todo:\n                continue\n', '')]),
    ("⚠️ un DUPLEX elige el lado del 1er ascensor para todos", SCH,
     [('    return {"lado": lados[0] if len(lados) == 1 else None, "lados": lados}',
       '    return {"lado": lados[0] if lados else None, "lados": lados}')]),
    ("⚠️ el Survey no pone el lado del plano", SU,
     [('            st.session_state["cfg_omega_side"] = _cw_sv\n', '            pass\n')]),
    ("⚠️ el lado del plano en CADA pasada (pisa lo cambiado a mano y lo cargado)", SU,
     [('        if _prj_sv and _cw_sv in ("R", "L") and st.session_state.get("_sv_omega_obra") != str(_prj_sv.get("ID", "")):',
       '        if _prj_sv and _cw_sv in ("R", "L"):')]),
    ("cargar un survey no marca la obra (el plano pisa su lado)", "core/projects_ui.py",
     [('    st.session_state["_sv_omega_obra"] = str(pid)\n', '')]),
    ("Plumb no pone el lado del plano", PB,
     [('            st.session_state["plb_omega"] = _cw\n', '            pass\n')]),
    ("el Survey no dice que el lado salió del plano", SU,
     [('        plan_ui.lado_contrapeso(c1, st.session_state.get("_sv_cw_pdf") or _plano_sv,   # v751 · D1: de dónde salió\n'
       '                                "cfg_omega_side")\n', '')]),
    ("⚠️ el PDF subido A MANO en el Survey no pone el lado", SU,
     [('                st.session_state["cfg_omega_side"] = st.session_state["_sv_cw_pdf"]["cw_lado"]\n',
       '                pass\n')]),
    ("empezar de cero no olvida el lado del PDF subido a mano", SU,
     [('               "_sv_cw_pdf"):', '               ):')]),
    ("el PDF subido a mano en Plumb no pone el lado", PB,
     [('                st.session_state["plb_omega"] = st.session_state["_plb_cw_pdf"]["cw_lado"]\n',
       '                pass\n')]),
    # ── D5 ──
    ("⚠️ la pasada única pierde el texto plano", SCH,
     [('    return _agrupar_posicional(elements), plano', '    return _agrupar_posicional(elements), ""')]),
    ("`page_texts` vuelve a las dos pasadas (el doble de tiempo)", SCH,
     [('                out.append(_page_texts_una_pasada(page))\n                continue\n', '')]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo",
           SU, [("        # v751 · #32: de dónde salió el número", "        # v751 · (c) #32: de dónde salió el número")])


def aplica(rel, cambios):
    """Aplica TODOS los cambios o ninguno. Devuelve (ok, bak, p, detalle). Respeta el final de línea del fichero."""
    p = os.path.normpath(os.path.join(RAIZ, rel.replace("/", os.sep)))
    bak = io.open(p, encoding="utf-8", newline="").read()
    txt = bak
    crlf = "\r\n" in bak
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
        print("  MAL    el guardián NO está en verde sin roturas: no se sigue")
        sys.exit(1)
    print("  ok")
    print("")
    print("1. Roturas (cada una debe ponerlo ROJO)")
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
        print("⚠️ %d rotura(s) NO se pudieron aplicar: la bateria no las ha probado"
              % len(saltadas))
    if colgadas:
        print("⚠️ %d rotura(s) COLGARON el guardian (tope %d s): no son detecciones"
              % (len(colgadas), TOPE_S))
    sys.exit(0 if cazadas == total and not saltadas and not colgadas and control_ok else 1)
