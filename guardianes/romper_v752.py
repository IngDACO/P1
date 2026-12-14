# -*- coding: utf-8 -*-
"""Bateria de roturas de v752 (el tracker validado el 14/12, 2ª tanda: Buffers y los dibujos).
⚠️ Verde de BASE primero (v459) y NO en paralelo con la suite (v455). Con TOPE de tiempo (v522). Cada rotura es una
LISTA de cambios (v526).

⚠️ Las marcadas son las que harían daño de verdad: un buffer hidráulico con la orden de CORTARLO, los HGPR del
contrapeso tomados de los buffers de la cabina, o un dibujo cuya cifra queda tachada por una línea.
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
G = "verif_v752"
TOPE_S = 900
BC = "core/buffer_cut.py"
BU = "core/buffer_cut_ui.py"
SG = "core/svg_geom.py"
DG = "core/diagrams.py"
PB = "core/plumb.py"
RC = "core/rail_cut.py"
PLU = "core/plan_ui.py"
EV = "core/estado_vivo.py"
TS = "core/tool_save_ui.py"
CT = "core/chat_tools.py"


def corre(g=G):
    """True = verde, False = rojo, None = COLGADO (supero el tope)."""
    try:
        r = subprocess.run([sys.executable, os.path.join(SCRW, g + ".py")],
                           cwd=RAIZ, capture_output=True, env=ENV, timeout=TOPE_S)
    except subprocess.TimeoutExpired:
        return None
    return r.returncode == 0


ROTURAS = [
    # ── D4 / #46 ──
    ("⚠️ un buffer hidráulico se CORTA (la cuenta ignora el tipo)", BC,
     [("    if hidraulico:\n        return \"quitar\"", "    if False:\n        return \"quitar\"")]),
    ("el hidráulico también pide «revisar en obra»", BC,
     [('                        "warn": (not hidraulico) and cut < -_TOL})', '                        "warn": cut < -_TOL})')]),
    ("⚠️ un corte negativo vuelve a ser «cortar»", BC,
     [('    return "cortar" if cut > _TOL else ("debajo" if cut < -_TOL else "ok")',
       '    return "cortar" if abs(cut) > _TOL else "ok"')]),
    # ── D2 ──
    ("⚠️ la pantalla calcula siempre como cabina estándar", BU,
     [("            st.session_state[_K] = dict(compute_buffer_cut(hkp, hkpr_list, contrapeso=_cw, hidraulico=_hyd),",
       "            st.session_state[_K] = dict(compute_buffer_cut(hkp, hkpr_list),")]),
    ("⚠️ el contrapeso usa la tabla y el número de la cabina", BU,
     [('    _kn, _kdf = ("bc_cw_n", "bc_cw_df") if _cw else ("bc_n", "bc_df")', '    _kn, _kdf = ("bc_n", "bc_df")')]),
    ("la firma sin el buffer ni el tipo (lo de abajo parece seguir valiendo)", BU,
     [('    _ahora = _firma(hkp, n, hkpr_list, "cw" if _cw else "car", "hyd" if _hyd else "std")',
       '    _ahora = _firma(hkp, n, hkpr_list)')]),
    ("el HGP no sale del plano de la obra", BU,
     [('        plan_ui.aplicar(_plano, {"hkp": "bc_hkp", "hgp": "bc_hgp"})',
       '        plan_ui.aplicar(_plano, {"hkp": "bc_hkp"})')]),
    ("el PDF a mano lee el HGP con otra regla que el plano de la obra", BU,
     [('else {"HGP": extract_belting(pdf).get("HGP")}', 'else {"HGP": extract_hkp(pdf).get("HGP")}')]),
    ("D3: la cota del HKP sin su (?)", BU,
     [('                              help=t("The car striker is the plate under the car that lands on the buffer. HKP is the "\n'
       '                                     "clearance from it to the top of the car buffer with the car at the 1st level, "\n'
       '                                     "from the drawing."))',
       '                              help=None)')]),
    ("la tabla sin «What to do»", BU,
     [('        d("What to do"): BC.que_hacer(b, res),\n', '')]),
    ("el hidráulico dice «OK» con suplementos por cambiar", BU,
     [('(d("Adjust") if BC.accion(b, res) in ("quitar", "poner") else "OK")', '"OK"')]),
    ("un cálculo de antes de v752 se reabre con el tipo que haya en pantalla", TS,
     [('_DE_ANTES = {"buffers": {"bc_tipo": "car", "bc_clase": "std"}}', '_DE_ANTES = {}')]),
    ("el buffer y su tipo se olvidan al cambiar de obra (asignarlos con el control pintado tumba la pantalla)", EV,
     [('NO_OLVIDAR = frozenset({"belt_caso", "bc_tipo", "bc_clase"})', 'NO_OLVIDAR = frozenset({"belt_caso"})')]),
    ("la tabla del contrapeso no se olvida al cambiar de obra", EV,
     [('"bc": ("bc_df", "bc_cw_df")}', '"bc": ("bc_df",)}')]),
    ("la guía del asistente vuelve a decir solo «cortar» (también un hidráulico)", "core/chat_agent.py",
     [("  buffer ya está por debajo: no se corta, revisar en obra. Uno **hidráulico NUNCA se corta**: la misma\n"
       "  diferencia son mm de suplementos que quitar (positiva) o poner (negativa) por debajo.",
       "  buffer ya está por debajo: no se corta, revisar en obra.")]),
    ("el asistente no sabe qué hacer con cada buffer", CT,
     [('                                         "what_to_do": _BC.que_hacer(b, res)}', '                                         }')]),
    # ── la cabecera ──
    ("la cabecera vuelve a decir todo lo que falta del plano", PLU,
     [('        _faltan = faltan_para(datos, usa)', '        _faltan = list(datos.get("faltan") or [])')]),
    ("Buffers no le dice al selector lo que usa", BU,
     [('    _prj, _plano = plan_ui.selector_proyecto("bc", usa=["hgp" if _cw else "hkp"])',
       '    _prj, _plano = plan_ui.selector_proyecto("bc")')]),
    # ── #47: la medida ──
    ("la medida no mira los textos girados en su marco", SG,
     [("    if not giro:\n        return _corta(seg, caja)", "    if True:\n        return _corta(seg, caja)")]),
    ("la medida no ve una cara opaca que tapa la línea de debajo", SG,
     [("        return pz[2] and _dentro_pol(caja, pz[1])", "        return False")]),
    ("la medida no ve un texto tapado por una forma pintada después", SG,
     [('            elif ps[j][0] in ("rect", "poly") and ps[j][3] and _toca(ps[j], caja):',
       '            elif False:')]),
    ("⚠️ `colocar` pone el rótulo en el primer sitio aunque choque", SG,
     [("        if libre(parcial, caja_texto(x, y, texto, tam, negrita, ancla), margen):\n            return x, y",
       "        return x, y")]),
    # ── #47: los dibujos ──
    ("⚠️ el eje de la cabina atraviesa otra vez «CAR»", DG,
     [("    _g0, _g1 = cy0 + ch / 2 - 12, cy0 + ch / 2 + 15", "    _g0, _g1 = cy0 + ch / 2, cy0 + ch / 2 + 0.5")]),
    ("las P de la isométrica, otra vez bajo las losas", DG,
     [("        lx, ly = min((A(0, 0, z), A(W, 0, z), A(W, D, z), A(0, D, z)), key=lambda q: q[0])",
       "        lx, ly = A(0, 0, z)"),
      ('        p.append(f\'<text x="{lx-8:.1f}" y="{ly+3:.1f}" text-anchor="end" font-size="8.5" \'',
       '        p.append(f\'<text x="{lx-12:.1f}" y="{ly+4:.1f}" text-anchor="end" font-size="8.5" \'')]),
    ("la planta no coloca sus rótulos (DESIGN POS., AXIS OFFSET)", DG,
     [("    G.poner(p, _rot)                      # v752 · #47: los rótulos que dependen de dónde caen las formas",
       "    pass")]),
    ("la cota vertical con el texto de fuera al revés (sobre su propia cota)", DG,
     [('        yt = (y2 + 8) if hacia == "abajo" else (y1 - 8)', '        yt = (y1 - 8) if hacia == "abajo" else (y2 + 8)')]),
    ("⚠️ la plomada no pinta sus rótulos (C1, C2, las cuerdas)", PB,
     [("    G.poner(p, _rot)                      # v752 · #47: los rótulos, al final, donde no tocan nada",
       "    pass")]),
    ("DBPW y RW otra vez en la misma línea (se cruzan)", PB,
     [('    p.append(_dim_v(SY(dbpw), py1, xd - 22, f"DBPW {_n(dbpw)}", ext_desde=px0 - mur))',
       '    p.append(_dim_v(SY(dbpw), py1, xd, f"DBPW {_n(dbpw)}", ext_desde=px0 - mur))')]),
    ("«standard stack» otra vez en una línea sobre su barra", RC,
     [("            if _caben:\n                for _j, _l in enumerate(_lineas):",
       "            if False:\n                for _j, _l in enumerate(_lineas):"),
      ('                p.append(f\'<text x="48" y="{base+14:.1f}" text-anchor="middle" \'',
       '                p.append(f\'<text x="48" y="{(yA+base)/2+10:.1f}" text-anchor="middle" \'')]),
    ("⚠️ las anclas vuelven a leerse normalizadas (un fichero en CRLF mata anclas sin que se vea)",
     "../guardianes/anclas_lectura.py",
     [('                with io.open(c, encoding="utf-8", newline="") as f:\n                    return f.read(), rel',
       '                with io.open(c, encoding="utf-8") as f:\n                    return f.read(), rel')]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo",
           BU, [("# v752 · D2/D4 del tracker: qué buffer", "# v752 · (c) D2/D4 del tracker: qué buffer")])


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
