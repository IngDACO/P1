# -*- coding: utf-8 -*-
"""Batería de roturas de v732 (Planning: sábado, domingo y copiar A LA VISTA en la barra; los cuatro avances que la red
de v731 no veía —`pct`, `d['pv']`, `d['ev']`— y el detalle «Ana · » de «Needs you today»).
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
G = "verif_v732"
TOPE_S = 600
RU = "core/roster_ui.py"
OU = "core/operaciones_ui.py"
SU = "core/stage_progress_ui.py"
PU = "core/projects_ui.py"

ROTURAS = [
    # ── B2: los cuatro avances ──
    ("⚠️ Home → Next 7 days vuelve a «0% done» con 0,5 (`int(pct)`)", OU,
     [('t("{a} should finish · {p}% done", a=a["nombre"], p=_pct(pct))',
       't("{a} should finish · {p}% done", a=a["nombre"], p=int(pct))')]),
    ("Stage progress, a medias con niveles: «(100%)» con 99,6", SU,
     [('t("levels {l} done ({p}%)", l=_lv.replace(",", ", "), p=_pct_txt(pct))',
       't("levels {l} done ({p}%)", l=_lv.replace(",", ", "), p="%.0f" % _num(pct))')]),
    ("Stage progress, sin niveles: «0% done» con 0,5", SU,
     [('else t("{p}% done", p=_pct_txt(pct)))', 'else t("{p}% done", p="%.0f" % _num(pct)))')]),
    ("«Should be at» vuelve a `:.0f`", PU,
     [("f\"{_pct(d['pv'])}%\"", "f\"{d['pv']:.0f}%\"")]),
    ("«… still to complete» vuelve a «**0%**» con 99,6 hecho", PU,
     [("**{_pct(100 - d['ev'])}%** still to complete.", "**{100 - d['ev']:.0f}%** still to complete.")]),
    # ── la red: un sitio nuevo con los nombres que v731 no veía ──
    ("un `int(round(pv))` nuevo en un texto (la red tiene que verlo)", PU,
     [("tarj = [_kpi_card(t(\"Should be at\"), f\"{_pct(d['pv'])}%\"),",
       "tarj = [_kpi_card(t(\"Should be at\"), f\"{int(round(d['pv']))}%\"),")]),
    # ── H: el detalle sin partes vacías ──
    ("⚠️ el detalle de una corrección sin obra vuelve a «Ana · »", OU,
     [("_co = [(\" · \".join(x for x in (str(r.get('Name') or r.get('User', '')), str(r.get('Project', '')).strip()) if x), None,",
       "_co = [(f\"{r.get('Name') or r.get('User', '')} · {r.get('Project', '')}\", None,")]),
    # ── P1: la barra de Planning ──
    ("⚠️ sábado, domingo y copiar vuelven al «⋯»", RU,
     [("        _control_dias(lunes, datos, dias, cols=(b6, b7))\n"
       "        if b8.button(t(':material/assignment: Copy previous week'), key='ros_copy', width='stretch',",
       "        with b6.popover(\"⋯\", key=\"ros_mas\", width=\"stretch\"):\n"
       "            _control_dias(lunes, datos, dias)\n"
       "        if b8.button(t(':material/assignment: Copy previous week'), key='ros_copy', width='stretch',")]),
    ("`_control_dias` ignora las columnas que le pasan (pinta las suyas)", RU,
     [("    cols = cols or st.columns(len(R.DIAS_EXTRA))", "    cols = st.columns(len(R.DIAS_EXTRA))")]),
    ("copiar, dentro de un desplegable otra vez", RU,
     [("        if b8.button(t(':material/assignment: Copy previous week'), key='ros_copy', width='stretch',",
       "        if b8.popover('⋯').button(t(':material/assignment: Copy previous week'), key='ros_copy', width='stretch',")]),
    ("la barra vuelve a 7 columnas (sin la de copiar)", RU,
     [("        b1, b2, b3, b4, b5, b6, b7, b8 = st.columns([0.4, 1.1, 0.4, 0.7, 1.7, 0.75, 0.75, 1.7], gap=\"xxsmall\")",
       "        b1, b2, b3, b4, b5, b6, b7 = st.columns([0.4, 1.3, 0.4, 0.75, 2.1, 0.75, 2.3], gap=\"xxsmall\")\n"
       "        b8 = b7")]),
    ("⚠️ en el móvil, Sat y Sun ocultos", RU,
     [("  .st-key-ros_barra [data-testid=\"stColumn\"]:nth-child(6),\n"
       "  .st-key-ros_barra [data-testid=\"stColumn\"]:nth-child(7) { flex: 1 1 calc(25% - 6px) !important; }",
       "  .st-key-ros_barra [data-testid=\"stColumn\"]:nth-child(6),\n"
       "  .st-key-ros_barra [data-testid=\"stColumn\"]:nth-child(7) { display: none !important; }")]),
    ("en el móvil, copiar oculto", RU,
     [("  .st-key-ros_barra [data-testid=\"stColumn\"]:nth-child(8) { flex: 1 1 calc(50% - 6px) !important; }",
       "  .st-key-ros_barra [data-testid=\"stColumn\"]:nth-child(8) { display: none !important; }")]),
    ("⚠️ a media anchura (≤840 px de barra) la fila ya no baja: «Sun» y «Copy…» se parten en dos líneas", RU,
     [("@container (max-width: 840px) {\n  .st-key-ros_barra [data-testid=\"stHorizontalBlock\"] { flex-wrap: wrap !important;",
       "@container (max-width: 840px) {\n  .st-key-ros_barra [data-testid=\"stHorizontalBlock\"] { flex-wrap: nowrap !important;")]),
    ("a media anchura, copiar se encoge a lo que quede", RU,
     [("  .st-key-ros_barra [data-testid=\"stColumn\"]:nth-child(8) { flex: 0 0 220px !important; }",
       "  .st-key-ros_barra [data-testid=\"stColumn\"]:nth-child(8) { flex: 1 1 0 !important; }")]),
    ("en el móvil, Week | Day vuelve a compartir fila con un hueco de 74 px", RU,
     [("  .st-key-ros_barra [data-testid=\"stColumn\"]:nth-child(5) { flex: 1 1 100% !important; }",
       "  .st-key-ros_barra [data-testid=\"stColumn\"]:nth-child(5) { flex: 1 1 calc(100% - 74px) !important; }")]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo", RU,
           [("def _control_dias(lunes, datos, dias, cols=None):\n",
             "# (control) comentario inocuo\ndef _control_dias(lunes, datos, dias, cols=None):\n")])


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
