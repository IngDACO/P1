# -*- coding: utf-8 -*-
"""Batería de roturas de v738 (Belting case II: el contrapeso arriba; la cuenta, la tabla de E, el dibujo, los lectores
del plano, la pantalla, el estado y el asistente).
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
G = "verif_v738"
TOPE_S = 300
BL = "core/belting.py"
UI = "core/belting_ui.py"
SX = "extractors/schindler.py"
PD = "core/plan_data.py"
EV = "core/estado_vivo.py"
CT = "core/chat_tools.py"
CA = "core/chat_agent.py"

ROTURAS = [
    # ── la cuenta y la tabla de E ──
    ("⚠️ la tabla de E con un tramo cambiado (≤ 120 m → 95)", BL,
     [("TABLA_E = ((30, 45), (60, 70), (90, 95), (120, 115), (150, 140))",
       "TABLA_E = ((30, 45), (60, 70), (90, 95), (120, 95), (150, 140))")]),
    ("⚠️ A sin el HGP", BL, [("    a = b - (e + hgp)\n", "    a = b - e\n")]),
    ("⚠️ la tolerancia RESTA (el HGP en su mínimo baja el striker, no lo sube)", BL,
     [("    a_tol = a + tol ", "    a_tol = a - tol ")]),
    ("⚠️ «debajo» suma", BL, [('_SIGNO = {"Above": 1, "Level": 0, "Below": -1}',
                               '_SIGNO = {"Above": 1, "Level": 0, "Below": 1}')]),
    ("⚠️ a nivel cuenta lo que traiga la casilla", BL,
     [('    return 0.0 if pos == "Level" else abs(float(dcs or 0))\n', '    return abs(float(dcs or 0))\n')]),
    ("⚠️ pasados 150 m, el último tramo (decidido: a mano)", BL,
     [("        if hq_m <= tope:\n            return float(e), tope\n    return None, None\n",
       "        if hq_m <= tope:\n            return float(e), tope\n    return float(TABLA_E[-1][1]), TABLA_E[-1][0]\n")]),
    # ── el dibujo ──
    ("⚠️ el nombre de la obra SIN escapar en el dibujo", BL,
     [("        _nom = texto_svg.cabe(proyecto, VW - 36, 9, True)", "        _nom = proyecto")]),
    ("el cuadro de arriba con todos los ascensores (pisa el corte del recorrido)", BL,
     [('_LINEAS_CUADRO = 3 ', '_LINEAS_CUADRO = 8 ')]),
    ("la línea «HGP −…» también sin tolerancia", BL,
     [("    if tol > 0:\n        p.append(f'<text x=\"{XR+8}\" y=\"159\"",
       "    if True:\n        p.append(f'<text x=\"{XR+8}\" y=\"159\"")]),
    # ── los lectores ──
    ("⚠️ la fila «HKP/HGP 70 85» sin tolerancia vuelve a no leerse", SX,
     [("    m = _DOS_NUM_RE.match(resto)                      # «70 85»", "    m = None                      # «70 85»")]),
    ("la tabla de buffers sin tolerancia vuelve a no leerse", SX,
     [('        if re.fullmatch(r"\\d+(?:\\.\\d+)?", x.strip()):\n            return float(x.strip()), None\n',
       '        if False:\n            return float(x.strip()), None\n')]),
    ("⚠️ el HQ en metros de la hoja de datos no se lee", SX,
     [('    m = _HQ_M_RE.search(txt or "")\n', '    m = None\n')]),
    ("⚠️ el HP pegado con mitades distintas se parte igual", SX,
     [("            if lineas[j][:mitad] == lineas[j][mitad:]:\n", "            if True:\n")]),
    ("⚠️ «(HP) … HSG=1817» coge el número de al lado", SX,
     [(r'm = re.search(r"\(HP\)\s*(?:\[MM\])?((?:\s*\d+(?:\.\d+)?)+)(?![\d.])", x.upper())',
       r'm = re.search(r"\(HP\)\s*(?:\[MM\])?(.*)", x.upper()); m = m if m and re.findall(r"\d+", m.group(1)) else None')]),
    ("el HKP de Buffers en la fila sin tolerancia, otra vez None", SX,
     [("                    if not vals:                      # v738", "                    if False:                      # v738")]),
    # ── el plano guardado ──
    ("⚠️ el HSG entra en «faltan» (todo plano sin él saldría «a medias»)", PD,
     [('    for k in ("ns", "rail", "hq", "hgp", "hkp", "lfkk", "lfgk"):\n',
       '    for k in ("ns", "rail", "hq", "hgp", "hkp", "lfkk", "lfgk", "hsg"):\n')]),
    ("lo que el plano da al Belting, sin el HSG", PD, [('("HGP", _v("hgp")), ("HSG", _v("hsg")), ', '("HGP", _v("hgp")), ')]),
    # ── el estado ──
    ("⚠️ el caso se olvida al cambiar de obra (tumba la pantalla)", EV,
# v752 · CADUCADO por D2/D4/#47 del tracker (re-anclada a la forma nueva; la misma rotura)
     [('NO_OLVIDAR = frozenset({"belt_caso", "bc_tipo", "bc_clase"})', 'NO_OLVIDAR = frozenset({"bc_tipo", "bc_clase"})')]),
    ("⚠️ la posición del sill nace «a nivel»… como 0", EV,
     [('("belt_pos_", None))\n# ⚠️ v738', '("belt_pos_", 0.0))\n# ⚠️ v738')]),
    ("el caso fuera de la lista (ni se guarda ni se reabre)", EV,
     [('"belt_ns", "belt_caso", "belt_hsg"', '"belt_ns", "belt_hsg"')]),
    # ── la pantalla ──
    ("⚠️ sin la caja de ancho mínimo (en el móvil la letra a ~5 px)", UI,
     [("'<div style=\"min-width:{w}px\">{svg}</div></div></body></html>')", "'<div>{svg}</div></div></body></html>')")]),
    # v753 · re-anclada: el aviso tiene dos ramas (con y sin los nombres del plano); se vacía la lista, la misma rotura
    ("⚠️ calcula sin la posición del sill", UI,
     [("        _sinpos = [i for i, (p, _v) in enumerate(lifts) if p not in BL.POSICIONES]\n", "        _sinpos = []\n")]),
    # v753 · re-anclada: `medida()` en vez de `float(x or 0)` (una celda vacía es NaN, tracker); la misma rotura
    ("⚠️ calcula con el HQ en metros", UI, [("        if 0 < medida(hq2) < 1000:\n", "        if False:\n")]),
    # v753 · re-anclada: `medida()` en vez de `float(x or 0)` (una celda vacía es NaN, tracker); la misma rotura
    ("⚠️ pasados 150 m, ni aviso ni E a mano", UI,
     [("    elif medida(hq2) > BL.HQ_MAX_TABLA_M * 1000:\n", "    elif False:\n")]),
    ("a nivel, el DCSFFLP sigue encendido", UI, [('disabled=(_pos == "Level"),', "disabled=False,")]),
    ("⚠️ la tabla vuelve a más columnas (en el móvil se desplazaba)", UI,
     # v763 · re-anclada: la celda es `cota(…, 1)` (A4); la misma rotura
     [('_sill(f["pos"], f["dcs"]), "DTFFLCWS (mm)": cota(f["dtf"], 1)}', '_sill(f["pos"], f["dcs"]), "DCSFFLP (mm)": f["dcs"], '
                                                                      '"DTFFLCWS (mm)": cota(f["dtf"], 1)}')]),
    ("⚠️ las cifras de dos líneas (el número como un pie, trampa 49)", UI,
     [('if _col.button(f"{_l}\\n\\n{_v}\\n\\n{_p}", key=f"cpxkpi_belt2_{_s}"',
       'if _col.button(f"{_l}\\n\\n{_v}", key=f"cpxkpi_belt2_{_s}"')]),
    ("el tramo de E marcado en ROJO (el rojo es para lo urgente)", UI,
     [('est = f"border:1.5px solid {T.AZUL};background:{T.FONDO_SUAVE}',
       'est = f"border:1.5px solid {T.ROJO};background:{T.FONDO_SUAVE}')]),
    # v753 · re-anclada: los nombres del plano (#36/#40) cambiaron la forma; la misma rotura
    ("⚠️ el caso II sigue con el caso I debajo", UI,
     [("        _render_caso2(_prj, _pr, _lifts)\n        return\n", "        _render_caso2(_prj, _pr, _lifts)\n")]),
    ("⚠️ descarga y guarda con datos cambiados", UI,
     [('key="belt2", obra_id=str((_prj or {}).get("ID", "")), vigente=_vig2)',
       'key="belt2", obra_id=str((_prj or {}).get("ID", "")))')]),
    ("lo guardado no dice que es el caso II", UI, [('datos={"caso": 2, "hsg"', 'datos={"hsg"')]),
    ("⚠️ el plano de la obra no rellena lo del caso II", UI,
     [('"hsg": "belt_hsg", "hss2": "belt_hss2", "hp": "belt_hp", "hgp_tol": "belt_hgptol"}', '}')]),
    ("el PDF subido no rellena lo del caso II", UI,
     [("                    st.session_state[_kw] = float(ex[_cl])\n", "                    pass\n")]),
    ("el aviso del plano del caso II no sale", UI,
     [('_mapa if _c2 else {k: _mapa[k] for k in ("hq", "hgp")}', '{k: _mapa[k] for k in ("hq", "hgp")}')]),
    # ── el asistente ──
    ("⚠️ la oficina sin calc_belting_case2", CT,
     [("    \"for anything about a project's survey, setting out, plumb lines or cuts.\"},\n    _BELTING2,",
       "    \"for anything about a project's survey, setting out, plumb lines or cuts.\"},")]),
    ("⚠️ el asistente calcula con la obra de OTRO", CT,
     [("        prj = _obra(e_in, ctx)                              # ⚠️",
       "        prj = (_mis_obras(ctx) or [{}])[0]                  # ⚠️")]),
    ("⚠️ el asistente calcula sin lo medido", CT, [("    if not lifts:\n", "    if False:\n")]),
    # v753 · re-anclada: el bloque lo escribe el glosario («- **X**: …», #34); la rotura le quita la sigla en negrita
    ("las siglas del caso II fuera del bloque del asistente", "core/glosario.py",
     [('        filas.append(f"- **{s}**: {nombre}. {como} ({f}.)")', '        filas.append(f"- {s}: {nombre}. {como} ({f}.)")')]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo", UI,
           [("def _sill(pos, dcs) -> str:\n", "# (control) comentario inocuo\ndef _sill(pos, dcs) -> str:\n")])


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
