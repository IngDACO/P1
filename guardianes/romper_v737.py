# -*- coding: utf-8 -*-
"""Batería de roturas de v737 (el nombre de la obra entero en la tabla + la atribución del mapa a 11 px).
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
G = "verif_v737"
TOPE_S = 300
OU = "core/operaciones_ui.py"
_BTN = 'if c1.button(f["nombre"], key=f"opsp_{i}", type="tertiary",\n'
_ATR = ('"<style>@media (max-width:480px){.ops-lbl{display:none!important}}"\n'
        '                f".leaflet-control-attribution{{font-size:{_ATRIB_PX}px!important}}</style>"))')

ROTURAS = [
    # ── A · el nombre ──
    ("⚠️ vuelve `wrap=False` (una línea con «…»)", OU,
     [(_BTN, _BTN.replace('type="tertiary",', 'type="tertiary", wrap=False,'))]),
    ("⚠️ sin `vertical-align:top` (la fila a 43 px en el móvil)", OU,
     [('.st-key-ops_tabla [class*="st-key-opsp_"] button{{vertical-align:top!important}}\n', "")]),
    ("⚠️ hasta DOS líneas (a 641, los nombres largos con «…»)", OU,
     [("_NOMBRE_LINEAS = 3\n", "_NOMBRE_LINEAS = 2\n")]),
    ("hasta CUATRO líneas (un nombre larguísimo estira la fila)", OU,
     [("_NOMBRE_LINEAS = 3\n", "_NOMBRE_LINEAS = 4\n")]),
    ("⚠️ el interlineado de siempre (1,6: dos líneas no caben en 36 y la fila crece)", OU,
     [("_NOMBRE_LH = 1.25\n", "_NOMBRE_LH = 1.6\n")]),
    ("sin `white-space:normal` en el texto", OU,
     [("p{{white-space:normal!important;display:-webkit-box!important;", "p{{display:-webkit-box!important;")]),
    ("sin `display:-webkit-box` (el corte en N líneas no funciona)", OU,
     [("display:-webkit-box!important;-webkit-box-orient", "-webkit-box-orient")]),
    ("sin `text-align:left` (las dos líneas centradas)", OU,
     [("overflow-wrap:anywhere!important;text-align:left!important}}", "overflow-wrap:anywhere!important}}")]),
    ("sin `overflow-wrap` (una palabra larga se sale de la columna)", OU,
     [("overflow-wrap:anywhere!important;text-align", "text-align")]),
    ("la letra del nombre a FS_LG (se midió con 13)", OU,
     [('[class*="st-key-opsp_"] button p{{font-size:{T.FS_MD}px', '[class*="st-key-opsp_"] button p{{font-size:{T.FS_LG}px')]),
    ("el nombre recortado en el servidor (20 caracteres)", OU,
     [('c1.button(f["nombre"], key=f"opsp_{i}"', 'c1.button(f["nombre"][:20], key=f"opsp_{i}"')]),
    # ── B · el mapa ──
    ("⚠️ sin la regla de la atribución (16 px, dos líneas)", OU,
     [(_ATR, '"<style>@media (max-width:480px){.ops-lbl{display:none!important}}</style>"))')]),
    ("la atribución a 16 px", OU, [("_ATRIB_PX = 11\n", "_ATRIB_PX = 16\n")]),
    ("la atribución DENTRO de la consulta del móvil (en la tableta, a 16 otra vez)", OU,
     [(_ATR, '"<style>@media (max-width:480px){.ops-lbl{display:none!important}"\n'
             '                f".leaflet-control-attribution{{font-size:{_ATRIB_PX}px!important}}}}</style>"))')]),
    ("la atribución escondida (la licencia de OpenStreetMap la pide)", OU,
     [(_ATR, '"<style>@media (max-width:480px){.ops-lbl{display:none!important}}"\n'
             '                ".leaflet-control-attribution{display:none!important}"\n'
             '                f".leaflet-control-attribution{{font-size:{_ATRIB_PX}px!important}}</style>"))')]),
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
