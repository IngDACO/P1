# -*- coding: utf-8 -*-
"""Batería de roturas de v729 (las cifras de Planning → Panel por el SITIO: 3 + 2 bajo 1000 px, de dos en dos bajo 600
con «Projects with nobody» la última; los anchos fijos de WhatsApp → Chats). ⚠️ Verde de BASE primero (v459) y NO en
paralelo con la suite (v455)."""
__import__("bateria_segura").proteger(__name__, __file__)
import io
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
SCRW = os.path.dirname(os.path.abspath(__file__))
RAIZ = r"C:\Users\diego\P1\survey_app"
ENV = dict(os.environ, PYTHONIOENCODING="utf-8")
G = "verif_v729"
TOPE_S = 600
RU = "core/roster_ui.py"
WU = "core/whatsapp_ui.py"

ROTURAS = [
    # ── Planning → Panel ──
    ("⚠️ las cifras vuelven a medir la PANTALLA (sin `container-type`)", RU,
     [('+ ".st-key-pnl_kpis{container-type:inline-size}"\n', '+ ""\n')]),
    ("⚠️ el corte de tres a 900 px (a 950 las cinco no caben: «Projects wi…»)", RU,
     [('"@container (max-width:1000px){', '"@container (max-width:900px){')]),
    ("el corte de dos a 500 px (de tres en tres a 550, «Projects with nobody» no cabe)", RU,
     [('"@container (max-width:600px){', '"@container (max-width:500px){')]),
    ("sin el corte de tres (vuelven las cinco en una fila a 800 px)", RU,
     [('"@container (max-width:1000px){.st-key-pnl_kpis [data-testid=\'stHorizontalBlock\']{flex-wrap:wrap!important}"\n'
       '          ".st-key-pnl_kpis [data-testid=\'stColumn\']{flex:0 1 calc((100% - 2rem) / 3)!important;"\n'
       '          "min-width:calc((100% - 2rem) / 3)!important}}"\n', '')]),
    ("de tres en tres la última fila se ESTIRA (no como el Home ni `por_fila`)", RU,
     [("{flex:0 1 calc((100% - 2rem) / 3)!important;", "{flex:1 1 calc((100% - 2rem) / 3)!important;")]),
    ("⚠️ en el móvil «Projects with nobody» deja de ir la última (172 px: «Projects wi…»)", RU,
     [('"\n          ".st-key-pnl_kpis [data-testid=\'stColumn\']:has(.st-key-cpxkpi_pnl_sinnadie){order:9}}"',
       '}"')]),
    ("el `:has` busca una clave que no existe", RU,
     [(":has(.st-key-cpxkpi_pnl_sinnadie)", ":has(.st-key-cpxkpi_sinnadie)")]),
    ("⚠️ lo del móvil de v725 se pierde (su hueco de 8 px)", RU,
     [('        + "@media (max-width: 640px){.st-key-pnl_kpis [data-testid=\'stHorizontalBlock\']{flex-wrap:wrap!important;"\n'
       '          "gap:8px!important}.st-key-pnl_kpis [data-testid=\'stColumn\']{min-width:calc(50% - 4px)!important;"\n'
       '          "flex:1 1 calc(50% - 4px)!important}}</style>"',
       '        + "</style>"')]),
    # ── WhatsApp → Chats ──
    ("⚠️ «Kind» sin ancho («Project gro…» a 800 px)", WU,
     [("                                                                     width=120,\n", "")]),
    ("«Kind» demasiado estrecho (60 px)", WU,
     [("                                                                     width=120,\n",
       "                                                                     width=60,\n")]),
    ("⚠️ «Person» sin ancho («campo000 · hjg,uj…» a 1024)", WU,
     [("                                                                       width=200,\n", "")]),
    ("«Project» vuelve a «large» (400: a 1024 no caben las cinco)", WU,
     [('options=[""] + list(obras), width=300,', 'options=[""] + list(obras), width="large",')]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo", RU,
           [("def _confirmar_copia(grupo, lunes, staff, datos):\n",
             "# (control) comentario inocuo\ndef _confirmar_copia(grupo, lunes, staff, datos):\n")])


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
