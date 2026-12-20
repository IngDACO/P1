# -*- coding: utf-8 -*-
"""Bateria de roturas de v548. ⚠️ Verde de BASE primero (v459) y NO en paralelo con la
suite (v455). Con TOPE de tiempo (v522). Cada rotura es una LISTA de cambios (v526).

⚠️ La primera devuelve lo visto en producción tras v547: «Create field user» sin clave,
con sus controles dentro de `_crear_usuario_form` (el barrido solo miraba llamadas directas).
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
G = "verif_v548"
AU = "core/auth_ui.py"
PL = "core/plumb_ui.py"
PU = "core/projects_ui.py"
CL = "core/claims_ui.py"
HO = "core/handover_ui.py"
TOPE_S = 420


def corre(g=G):
    """True = verde, False = rojo, None = COLGADO (supero el tope)."""
    try:
        r = subprocess.run([sys.executable, os.path.join(SCRW, g + ".py")],
                           cwd=RAIZ, capture_output=True, env=ENV, timeout=TOPE_S)
    except subprocess.TimeoutExpired:
        return None
    return r.returncode == 0


ROTURAS = [
    ("⚠️ «Create field user» vuelve a ir sin clave (controles en una función auxiliar)",
     # v756 · re-anclada: el desplegable se llama «Add a worker» (#24 del tracker); la misma rotura
     AU, [('with st.expander(t("Add a worker"), icon=":material/person_add:", key="exp_campo_nuevo"):',
           'with st.expander(t("Add a worker"), icon=":material/person_add:"):')]),

    ("el «Upload drawing» de la plomada sin clave (controles dentro de `selector`)",
     PL, [(', icon=":material/description:", key="exp_plb_plano"):', ', icon=":material/description:"):')]),

    ("la ganancia sin su condición en la clave (dejaría de abrirse sola)",
     PU, [("key=f\"exp_ganancia_{pid}_{bool(rev.get('sin_ganancia')) or _a_costo}\"",
           'key=f"exp_ganancia_{pid}"')]),

    ("«Progress claims» y la entrega con el mismo esquema de clave",
     CL, [('key=f"{key_prefix}_exp_claims_{pid}"', 'key=f"{key_prefix}_exp_ho_{pid}"')]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo",
           # (v751 · re-anclado: #38 del tracker, la etiqueta sale de `plan_ui.etiqueta_otro_plano`)
           PL, [('      with st.expander(_et_plano, icon=":material/description:", key="exp_plb_plano")',
                 '      # comentario inocuo del control\n'
                 '      with st.expander(_et_plano, icon=":material/description:", key="exp_plb_plano")')])


def aplica(rel, cambios):
    """Aplica TODOS los cambios o ninguno. Devuelve (ok, bak, p, detalle)."""
    p = os.path.join(RAIZ, rel.replace("/", os.sep))
    bak = io.open(p, encoding="utf-8").read()
    txt = bak
    for viejo, nuevo in cambios:
        if txt.count(viejo) != 1:
            return None, bak, p, "x%d: %s" % (txt.count(viejo), viejo[:50])
        txt = txt.replace(viejo, nuevo, 1)
    io.open(p, "w", encoding="utf-8", newline="").write(txt)
    return True, bak, p, ""


print("0. Verde de base")
_base = corre()
if not _base:
    print("   ⚠️ el guardian YA esta %s: la tanda saldria «cazada» sin probar nada"
          % ("COLGADO" if _base is None else "rojo"))
    sys.exit(1)
print("   verde")

print("")
print("1. Roturas (cada una debe ponerse ROJA)")
cazadas = total = 0
saltadas, colgadas = [], []
for desc, rel, cambios in ROTURAS:
    _ok, bak, p, det = aplica(rel, cambios)
    if _ok is None:
        print("  ??      ancla %s en %s -> %s" % (det, rel, desc))
        saltadas.append(desc)
        continue
    total += 1
    try:
        verde = corre()
    finally:
        io.open(p, "w", encoding="utf-8", newline="").write(bak)   # ⚠️ SIEMPRE
    if verde is None:
        colgadas.append(desc)
        print("  COLGADA  %s" % desc)
        continue
    cazadas += (not verde)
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
