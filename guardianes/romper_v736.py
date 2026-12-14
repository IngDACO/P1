# -*- coding: utf-8 -*-
"""Batería de roturas de v736 (el Home en la tableta a partes iguales + la fecha final bajo la barra de avance).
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
G = "verif_v736"
TOPE_S = 300
OU = "core/operaciones_ui.py"
_R11 = ' {_FILA_PAR} > [data-testid="stColumn"]{{flex:1 1 0%!important;width:auto!important;min-width:0!important}}\n'

ROTURAS = [
    # ── A · las parejas a medias ──
    ("⚠️ sin el corte de pantalla (en el móvil la tabla de obras a 144 px)", OU,
     [("@media (min-width:{_APILA_ST_PX + 1}px){{@container opsrow (max-width:{_FILA_IGUAL_PX}px){{\n",
       "@media all{{@container opsrow (max-width:{_FILA_IGUAL_PX}px){{\n")]),
    ("el corte de pantalla en 600 (a 618 de fila, apilada, también a medias)", OU,
     [("_APILA_ST_PX = 640\n", "_APILA_ST_PX = 600\n")]),
    ("⚠️ el umbral de la fila a 680 (a 768, 1,55 : 1 otra vez)", OU,
     [("_FILA_IGUAL_PX = 880\n", "_FILA_IGUAL_PX = 680\n")]),
    ("el umbral de la fila a 960 (a 1024 también a medias)", OU,
     [("_FILA_IGUAL_PX = 880\n", "_FILA_IGUAL_PX = 960\n")]),
    ("la fila deja de ser contenedor (la consulta no la ve)", OU,
     [("{_FILA_PAR}{{container:opsrow/inline-size}}\n", "")]),
    ("⚠️ la fila por cualquier columna, no la directa (casa también la de fuera y las de dentro)", OU,
     [("""'[data-testid="stHorizontalBlock"]:has(> [data-testid="stColumn"] :is('""",
       """'[data-testid="stHorizontalBlock"]:has([data-testid="stColumn"] :is('""")]),
    ("una caja menos en `_PAREJAS` (la pareja del mapa sin su par)", OU,
     [('"ops_mapa", "ops_proximos", "ops_equipo"', '"ops_mapa", "ops_equipo"')]),
    ("la regla 1 : 1 sin `min-width:0` (la tabla empuja y la otra caja se encoge)", OU,
     [(_R11, _R11.replace(";min-width:0!important", ""))]),
    ("en el escritorio también a medias (la primera pareja a [1, 1])", OU,
     [("a1, a2 = st.columns([1.55, 1], gap=\"medium\")", "a1, a2 = st.columns([1, 1], gap=\"medium\")")]),
    # ── B · la fecha final ──
    ("⚠️ la fecha bajo la barra, quitada (la tabla estrecha sin fecha final)", OU,
     [('c2.markdown(_barra(f) + _fin_html(f, "ops-end2"), unsafe_allow_html=True)',
       "c2.markdown(_barra(f), unsafe_allow_html=True)")]),
    ("⚠️ la fecha bajo la barra, siempre a la vista (en la tabla ancha, dos veces)", OU,
     [(".ops-end2,.ops-colh-end{{display:none}}\n", ".ops-colh-end{{display:none}}\n")]),
    ("la fecha bajo la barra con otro umbral que la 4ª columna (de 480 a 520, sin fecha)", OU,
     [("@container (max-width:520px){{.st-key-ops_tabla .ops-end2", "@container (max-width:480px){{.st-key-ops_tabla .ops-end2")]),
    ("la cabecera sin «· Finish»", OU,
     [("""_mas = f"<span class='ops-colh-end'> · {_esc(t('Finish'))}</span>" if j == 1 else \"\"""",
       "_mas = \"\"")]),
    ("la clase en castellano («ops-fin2»: trampa 61)", OU,
     [('_fin_html(f, "ops-end2")', '_fin_html(f, "ops-fin2")'),
      (".ops-end2,.ops-colh-end{{display:none}}", ".ops-fin2,.ops-colh-end{{display:none}}"),
      (".st-key-ops_tabla .ops-end2{{display:block", ".st-key-ops_tabla .ops-fin2{{display:block")]),
    ("`_fin_html` con la clase siempre (aunque vacía: cambia lo de v716)", OU,
     [("""_cl = f" class='{_esc(clase)}'" if clase else \"\"""", """_cl = f" class='{_esc(clase)}'\"""")]),
    ("la fecha bajo la barra en una celda aparte (la fila más alta)", OU,
     [('c2.markdown(_barra(f) + _fin_html(f, "ops-end2"), unsafe_allow_html=True)',
       'c2.markdown(_barra(f), unsafe_allow_html=True)\n                c2.markdown(_fin_html(f, "ops-end2"), '
       'unsafe_allow_html=True)')]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo", OU,
           [("def _esc(s) -> str:\n", "# (control) comentario inocuo\ndef _esc(s) -> str:\n")])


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
