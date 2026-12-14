# -*- coding: utf-8 -*-
"""Batería de roturas de v708 (lo técnico de la parte 2 del diseño visual). ⚠️ Verde de BASE primero (v459) y NO en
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
G = "verif_v708"
TOPE_S = 300
AD, TH = "core/admin_digest.py", "core/theme.py"

ROTURAS = [
    ("una obra en pausa vuelve a salir entre las vencidas", AD,
     [("    por_vencer, vencidos = [], []\n    for p in en_marcha:\n", "    por_vencer, vencidos = [], []\n    for p in activos:\n")]),
    ("una obra en pausa vuelve a salir «sin gente»", AD,
     [("                for p in en_marcha\n                if not [x for x in", "                for p in activos\n                if not [x for x in")]),
    ("«N active» vuelve a contar las de en pausa", AD,
     [('"n_activos": len(en_marcha),', '"n_activos": len(activos),')]),
    ("`en_marcha` deja de filtrar", AD,
     [("    en_marcha = [p for p in activos if P.es_activa(p)]\n", "    en_marcha = list(activos)\n")]),
    ("las alarmas de una obra en pausa se esconden", AD,
     [("          for p in activos if alarmas.get(", "          for p in en_marcha if alarmas.get(")]),
    ("`_base` cambia y el Management assistant deja de ver las de en pausa", AD,
     [('"activos": [p for p in proys if str(p.get("Status", "")) not in _DONE],',
       '"activos": [p for p in proys if P.es_activa(p)],')]),
    ("el panel del asistente vuelve sin margen abajo (la insignia tapa «Clear»)", TH,
     [('[data-testid="stDialog"] [role="dialog"]:has(.st-key-cpx_chat_hist) {{ padding-bottom: 56px !important; }}\n', "")]),
    ("v709 · el selector vuelve a `div[role=\"dialog\"]` (no encaja en el Cloud)", TH,
     [('[data-testid="stDialog"] [role="dialog"]:has(.st-key-cpx_chat_hist)', 'div[role="dialog"]:has(.st-key-cpx_chat_hist)')]),
    ("la caja de la conversación vuelve a 290 px de margen", TH,
     [("  flex: 0 0 max(220px, calc(100vh - 340px)) !important; ", "  flex: 0 0 max(220px, calc(100vh - 290px)) !important; ")]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo", AD,
           [("# v708 · las fechas, la gente y la cuenta de activas", "# v708 · las fechas, la gente y la cuenta de activas · control")])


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
