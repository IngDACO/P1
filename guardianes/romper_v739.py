# -*- coding: utf-8 -*-
"""Batería de roturas de v739 (lo visto al medir v738: el dibujo del caso II con piezas finas, la tabla a 375 px, el
título de la tabla en el PDF y los chips de Drawing data).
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
G = "verif_v739"
TOPE_S = 300
BL = "core/belting.py"
UI = "core/belting_ui.py"
TB = "core/tabla.py"
TP = "core/tool_pdf.py"
PD = "core/plan_data.py"
PU = "core/projects_ui.py"

ROTURAS = [
    # ── el dibujo ──
    ("⚠️ sin mínimos: las piezas finas otra vez a escala (1–14 px)", BL,
     [("_MIN_PED, _MIN_BUF, _MIN_SOBRE, _MIN_A = 12.0, 12.0, 26.0, 20.0",
       "_MIN_PED, _MIN_BUF, _MIN_SOBRE, _MIN_A = 0.0, 0.0, 0.0, 0.0")]),
    ("⚠️ sin la pila: cada etiqueta en su sitio aunque se monten", BL,
     [("    _ys = _pila_etiquetas([(y, tam) for y, tam, *_ in _et], min(yP, yS) + 10, yF - 3)\n",
       "    _ys = [y for y, *_ in _et]\n")]),
    ("la pila con una separación de media letra", BL,
     [("    sep = [0.212 * items[i - 1][1] + 0.905 * items[i][1] + 1.0 for i in range(1, len(items))]",
       "    sep = [0.5 * items[i][1] for i in range(1, len(items))]")]),
    ("⚠️ el reparto sin descontar: con A diminuta el striker sube por encima del FFL del foso", BL,
     [("    if exceso > 0 and sum(holgura) > 0:\n", "    if False:\n")]),
    ("el reparto con las medidas a escala (sin mínimos)", BL,
     [("    h = [max(v, m) if v > 0 else 0.0 for v, m in zip(reales, minimos)]\n",
       "    h = [float(v) for v in reales]\n")]),
    ("el subtítulo no dice que hay piezas ampliadas", BL,
     [("    if ampliado:                                      # p[3]", "    if False:                                      # p[3]")]),
    ("sin las guías de HP y HSS2", BL,
     [("        if y1 - y0 > 0:                               # la guía", "        if False:                               # la guía")]),
    ("la línea del striker empieza otra vez a la derecha de la de A", BL,
     [("    p.append(f'<line x1=\"{xA}\" y1=\"{yS}\" x2=\"{xb+26}\"", "    p.append(f'<line x1=\"{xb-26}\" y1=\"{yS}\" x2=\"{xb+26}\"")]),
    ("⚠️ las etiquetas donde estaba HP (cruzan la línea de A)", BL,
     [("    xT = xA - 6\n", "    xT = xb - 18\n")]),
    # ── la tabla ──
    # v753 · re-anclada: los nombres del plano (#36/#40) cambiaron la forma; la misma rotura
    ("⚠️ sin anchos: a 375 px se sale", UI,
     [('d("Lift"): st.column_config.Column(t("Lift"), width=_ancho_lift(_nom2)),', 'd("Lift"): st.column_config.Column(t("Lift")),')]),
    ("la cabecera larga en pantalla («With HGP −30 (mm)», ~129 px)", UI,
     [('_c_tol: tabla.mm1(t("HGP −{x} (mm)", x=_x), width=108,', '_c_tol: tabla.mm1(t("With HGP −{x} (mm)", x=_x), width=108,')]),
    ("sin la ayuda de la cabecera corta", UI,
     [('width=108,\n                                       help=t("DTFFLCWS with the HGP at its minimum (HGP −{x})", x=_x))}))',
       'width=108)}))')]),
    ("`tabla.mm1` se traga el ancho", TB,
     # v763 · re-anclada: `mm1` es texto a la derecha (las celdas, `cota`); la misma rotura (se traga el ancho)
     [('width=width, help=help, alignment="right")', 'alignment="right")')]),
    # ── el PDF ──
    ("⚠️ el título de la tabla suelto otra vez (sin KeepTogether)", TP,
     [("            story.append(KeepTogether(bloque))\n", "            story += bloque\n")]),
    ("una tabla larga también «junta»: salta de página y deja la primera en blanco", TP,
     [("        if t is not None and t.wrap(W, doc.height)[1] <= doc.height - 30:\n", "        if t is not None:\n")]),
    # ── Drawing data ──
    # v753 · re-anclada: Belting lista también los ascensores del plano, opcional; la misma rotura
    ("⚠️ el Belting sin opcionales: HSG/HSS2/HP «⚠ missing» otra vez", PD,
     [('"opcionales": {"HSG", "HSS2", "HP", _et_lifts},', '"opcionales": {_et_lifts},')]),
    ("el chip gris no se pinta (los opcionales en rojo)", PU,
     [('            elif label in (h.get("opcionales") or ()):', "            elif False:")]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo", BL,
           [("def _alturas_foso(reales, minimos, total: float) -> list:\n",
             "# (control) comentario inocuo\ndef _alturas_foso(reales, minimos, total: float) -> list:\n")])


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
