# -*- coding: utf-8 -*-
"""Batería de roturas de v735 (el verbo de las filas de «Needs you today», estrecho por el ancho del CUADRO).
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
G = "verif_v735"
TOPE_S = 300
OU = "core/operaciones_ui.py"
NU = "core/necesita_ui.py"

ROTURAS = [
    # ── el contenedor y su consulta ──
    ("⚠️ el cuadro deja de ser contenedor (el verbo nunca se estrecha)", NU,
     [(".st-key-ops_necesita{{container:opsbox/inline-size}}\n", "")]),
    ("⚠️ vuelve la consulta por la PANTALLA (a 768, el verbo de 118 junto a un texto de 100)", NU,
     [("@container opsbox (max-width:{_VERBO_ESTRECHO_PX}px){{\n", "@media (max-width:640px){{\n")]),
    ("la consulta sin nombre (la captura el contenedor más cercano: el panel abierto)", NU,
     [("@container opsbox (max-width:", "@container (max-width:")]),
    ("⚠️ el umbral a 300 (a 1024 y a 375 el verbo ancho otra vez)", NU,
     [("_VERBO_ESTRECHO_PX = 360\n", "_VERBO_ESTRECHO_PX = 300\n")]),
    ("el umbral a 440 (a 1280 también el estrecho)", NU,
     [("_VERBO_ESTRECHO_PX = 360\n", "_VERBO_ESTRECHO_PX = 440\n")]),
    # ── lo de dentro ──
    ("el verbo estrecho, sin su ancho de 86", NU,
     [(' [class*="st-key-opsn_fila_"] [data-testid="stColumn"]:last-child{{flex:0 0 86px!important}}\n', "")]),
    ("el icono sigue en el verbo estrecho", NU,
     [(' [class*="st-key-opsn_v_"] button span:has(> [data-testid="stIconMaterial"]){{display:none!important}}\n', "")]),
    ("sin el relleno de 6 px («Schedule» no cabría)", NU,
     [(' [class*="st-key-opsn_v_"] button{{padding-left:6px!important;padding-right:6px!important}}\n', "")]),
    ("la regla de 118 DESPUÉS de la consulta (pisa a la de 86)", NU,
     [('[class*="st-key-opsn_fila_"] [data-testid="stColumn"]:last-child{{flex:0 0 118px!important}}\n'
       ".st-key-ops_necesita{{container:opsbox/inline-size}}\n",
       ".st-key-ops_necesita{{container:opsbox/inline-size}}\n"),
      ("</style>\"\"\"\n\n\ndef _paginador",
       '[class*="st-key-opsn_fila_"] [data-testid="stColumn"]:last-child{{flex:0 0 118px!important}}\n'
       "</style>\"\"\"\n\n\ndef _paginador")]),
    # ── los verbos y el Home ──
    ("un verbo de 11 caracteres («Reschedule…»)", OU,
     [('"{n} jobs to schedule"), t("Schedule")', '"{n} jobs to schedule"), t("Reschedule!")')]),
    ("el verbo puede partirse en dos líneas (el corte no se vería)", OU,
     [("font-weight:700!important;white-space:nowrap!important}}", "font-weight:700!important}}")]),
    ("otro estilo del Home le pone `container` al cuadro", OU,
     [(".st-key-ops_equipo,.st-key-ops_tabla,.st-key-ops_necesita,.st-key-ops_proximos{{gap:0!important}}",
       ".st-key-ops_equipo,.st-key-ops_tabla,.st-key-ops_necesita,.st-key-ops_proximos{{gap:0!important}}\n"
       ".st-key-ops_necesita{{container-type:inline-size}}")]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo", NU,
           [("def _txt(x) -> str:\n", "# (control) comentario inocuo\ndef _txt(x) -> str:\n")])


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
