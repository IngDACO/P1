# -*- coding: utf-8 -*-
"""Batería de roturas de v724 (WhatsApp, lo visto midiendo v723: nombres repetidos, la obra que llega después, la
obra de una persona un día y la conversación, y lo que se veía mal).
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
G = "verif_v724"
TOPE_S = 600
WA = "core/whatsapp.py"
WP = "whatsapp_puente.py"
WU = "core/whatsapp_ui.py"
TH = "core/theme.py"

ROTURAS = [
    # ── los nombres repetidos ──
    ("⚠️ dos archivos con el mismo nombre en la misma obra (no se busca uno libre)", WP,
     [("        nombre = nombre_libre(nombre, usados)\n", "")]),
    ("el nombre libre no salta los que ya existen («(2)» ocupado)", WP,
     [('    while ("%s (%d)%s" % (base, n, ext)).lower() in usados:\n', "    while False:\n")]),
    ("sin poder leer la lista de la obra, el archivo no se sube", WP,
     [("            usados = []                  # sin la lista, se sube igual: un nombre repetido no pierde nada\n",
       "            raise\n")]),
    # ── la obra que llega después ──
    ("⚠️ lo que espera sin obra no recibe la de su chat", WP,
     [('            cuentas["con_obra"] += _dar_obra(g, ofi, chats, obra, ahora)\n', '            cuentas["con_obra"] += 0\n')]),
    ("⚠️ también se reescribe lo ya decidido", WP,
     [("        if p.get(\"ProjectID\") or p.get(\"Status\") not in (W.PENDIENTE, W.ABIERTA, W.INFO):\n",
       "        if p.get(\"ProjectID\"):\n")]),
    ("⚠️ la obra de la persona se busca HOY, no el día del mensaje", WP,
     [("int(cuando.timestamp() * 1000)", "int(datetime.now(timezone.utc).timestamp() * 1000)")]),
    ("⚠️ al darle obra, se CONFIRMA (sin el Confirm de la oficina)", WP,
     [("ProjectID=pid, Updated=ahora)))\n", "ProjectID=pid, Updated=ahora, Status=\"confirmed\")))\n")]),
    # ── la obra de una persona un día y la conversación ──
    ("sin tablero, no se mira dónde fichó", WA,
     [("    if not pids:\n        pids = [pid for (f, pid), info in _tc.obras_por_dia(",
       "    if False:\n        pids = [pid for (f, pid), info in _tc.obras_por_dia(")]),
    ("⚠️ la conversación de la obra no trae lo de un chat de persona", WU,
     # v767 · re-anclada: el día se lee con `num.parse_date` (A15); la misma rotura (sin la persona del chat)
     [('        login, dia = de_persona.get(str(r.get("Chat", ""))), (_dd.isoformat() if _dd else "")\n',
       '        login, dia = None, (_dd.isoformat() if _dd else "")\n')]),
    ("la conversación pone un mensaje en TODAS las obras de ese día (el puente, en la primera)", WU,
     [("        return str(pid) in dias[(login, dia)][:1]      # la PRIMERA, como el puente (un mensaje, una obra)\n",
       "        return str(pid) in dias[(login, dia)]\n")]),
    ("una edición de otro día no llega a su mensaje", WU,
     [('        elif r.get("Target") in vivos and r.get("Event") == "edit":\n',
       '        elif r.get("Target") in vivos and r.get("Event") == "edit" and r.get("ProjectID") == str(pid):\n')]),
    # ── lo que se veía mal ──
    ("el pie de «From WhatsApp», largo otra vez", WU,
     [('t("proposals for this project")', 't("proposals · the conversation is below")')]),
    ("la columna de la obra, estrecha", WU,
     [('options=[""] + list(obras), width=300,', 'options=[""] + list(obras),')]),   # v729: era "large"
    ("el botón sigue diciendo el remitente con otro autor elegido", WU,
     [('                if acc == "log" and elegido:', "                if False:")]),
    ("el título de una sección se parte en dos (toda la app)", TH,
     [("display: flex; flex-wrap: wrap; align-items: baseline; gap: 0 9px;",
       "display: flex; align-items: baseline; gap: 9px;")]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo", WP,
           [("def nombre_libre(nombre, usados) -> str:\n",
             "# (control) comentario inocuo\ndef nombre_libre(nombre, usados) -> str:\n")])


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
