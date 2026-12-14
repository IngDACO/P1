# -*- coding: utf-8 -*-
"""Batería de roturas de v715 (los tres del manual: la cabecera del menú lateral, el icono y el Home a 36 px).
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
G = "verif_v715"
TOPE_S = 300
AP, IC, HO, MF = "app.py", "core/iconos.py", "core/operaciones_ui.py", "static/manifest.webmanifest"

ROTURAS = [
    ("⚠️ el subtítulo del menú lateral vuelve a #b0c8e8 (3.2:1)", AP,
     [('<div style="color:{_cpx_theme.SOBRE_MARCA};font-size:{_cpx_theme.FS_SM}px;margin-top:2px;">',
       '<div style="color:#b0c8e8;font-size:{_cpx_theme.FS_SM}px;margin-top:2px;">')]),
    ("⚠️ vuelve 'Segoe UI' al menú lateral", AP,
     [("                    letter-spacing:0.18em;line-height:1.1;\">COPEX</div>",
       "                    letter-spacing:0.18em;font-family:'Segoe UI',sans-serif;line-height:1.1;\">COPEX</div>")]),
    ("el menú lateral con otro degradado", AP,
     [('<div style="background:{_cpx_theme.DEGRADADO_MARCA};', '<div style="background:linear-gradient(90deg,#1a3a5c,#2e6da4);')]),
    ("⚠️ el icono vuelve a decir ELEVATOR (el dibujo ya no es el fichero)", IC,
     [('def marca(lado, fondo=True, sub="LIFT", escala=1.0)', 'def marca(lado, fondo=True, sub="ELEVATOR", escala=1.0)')]),
    ("las letras del icono, más separadas (el dibujo ya no es el fichero)", IC,
     [('_espaciado(d, lado / 2, _base, "COPEX", grande, (255, 255, 255, 255), 0.14)',
       '_espaciado(d, lado / 2, _base, "COPEX", grande, (255, 255, 255, 255), 0.30)')]),
    ("⚠️ Android vuelve a recortar «COPEX» (el primer plano a tamaño completo)", IC,
     [("ESCALA_ANDROID = 0.72 ", "ESCALA_ANDROID = 1.0 ")]),
    ("el icono con otra letra (la del sistema, no la de la app)", IC,
     [('f = sorted(glob.glob(os.path.join(d, "**", "SourceSansVF-Upright*"), recursive=True))[0]',
       'f = "arialbd.ttf"')]),
    ("la web instalable vuelve a llamarse «Elevator Survey Analyzer»", MF,
     [('"name": "COPEX — Lift installation management",', '"name": "COPEX Elevator Survey Analyzer",')]),
    ("⚠️ el Home vuelve a 28 px", HO, [("ALTO_TOQUE = 36\n", "ALTO_TOQUE = 28\n")]),
    ("los botones-verbo vuelven a 28 px", HO,
     [('[class*="st-key-opsn_v_"] button{{min-height:{ALTO_TOQUE}px!important;',
       '[class*="st-key-opsn_v_"] button{{min-height:28px!important;')]),
    ("las filas de «Next 7 days» sin alto mínimo", HO,
     [("  text-align:left!important;width:100%!important;padding:5px 2px!important;min-height:{ALTO_TOQUE}px!important}}",
       "  text-align:left!important;width:100%!important;padding:5px 2px!important;min-height:0!important}}")]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo", IC,
           [("def degradado(lado) -> Image.Image:\n", "# (control) comentario inocuo\ndef degradado(lado) -> Image.Image:\n")])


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
