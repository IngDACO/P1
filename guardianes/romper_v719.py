# -*- coding: utf-8 -*-
"""Batería de roturas de v719 (WhatsApp → COPEX, etapa 1: el puente, lo que se tacha y la señal de vida).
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
G = "verif_v719"
TOPE_S = 600
WA = "core/whatsapp.py"
WP = "whatsapp_puente.py"
HU = "core/home_ui.py"
HJ = "core/hojas.py"

ROTURAS = [
    ("⚠️ lo que llega tras hablar de una clave ya no se tapa", WA,
     [('        elif contexto:\n',
       '        elif False:\n')]),
    ("⚠️ se tapan los códigos de FALLA («code» a secas)", WA,
     [('r"(?<!fault\\s)(?<!error\\s)codes?\\s+(?:for|to|of)\\s+(?:the\\s+)?" + _SITIO + "|"', 'r"codes?|"')]),
    ("los enlaces ya no se protegen", WA,
     [('    s = _URL.sub(_guarda, s)\n', '')]),
    ("«clave: X» ya no tapa la X", WA,
     [('    for exp in (_CLAVE_VALOR, _CLAVE_ES, _PIN_CIFRAS, _PASS):\n',
       '    for exp in (_PIN_CIFRAS, _PASS):\n')]),
    ("⚠️ la fila sube el texto SIN tachar", WA,
     [("        texto = tachar(texto, contexto)\n", "        texto = texto\n")]),
    ("el nombre del archivo sin tachar", WA,
     [('        extra["fileName"] = tachar(extra["fileName"])  ', '        extra["fileName"] = str(extra["fileName"])  ')]),
    ("⚠️ subir en USER_ENTERED (una celda «=…» sería una fórmula)", WA,
     # ⚠️ v722 · RE-ANCLADA (misma rotura): `anotar` escribe igual; se ancla con la línea de `subir`
     [('        ws = timeclock.get_sheet(SHEET, tuple(HEADERS))\n        ws.append_rows(filas, value_input_option="RAW")\n',
       '        ws = timeclock.get_sheet(SHEET, tuple(HEADERS))\n'
       '        ws.append_rows(filas, value_input_option="USER_ENTERED")\n')]),
    ("⚠️ la señal pisa la CABECERA (fila 1)", WA,
     [('        ws.update(range_name="A2", values=', '        ws.update(range_name="A1", values=')]),
    ("subir en el libro equivocado (sin la empresa del chat)", WA,
     [("    with tenant.como_grupo(grupo):\n        ws = timeclock.get_sheet(SHEET, tuple(HEADERS))\n",
       "    with tenant.como_grupo(\"\"):\n        ws = timeclock.get_sheet(SHEET, tuple(HEADERS))\n")]),
    ("la alerta tarda 5 horas en salir", WA,
     [("SIN_SENAL_MIN = 30 ", "SIN_SENAL_MIN = 300 ")]),
    ("⚠️ una captura DESVINCULADA no avisa", WA,
     [('    if conexion == "logged_out":\n', '    if conexion == "logged_out-x":\n')]),
    ("la hora del aviso en UTC", WA,
     [("        loc = d.astimezone(zona)\n", "        loc = d\n")]),
    ("⚠️ la campana de la oficina sin la alerta de WhatsApp", HU,
     [("            if _aw:\n                out.append({\"texto\": _aw, \"destino\": None})\n",
       "            if False:\n                out.append({\"texto\": _aw, \"destino\": None})\n")]),
    ("la señal fuera del lote (leería vacío para siempre)", HJ,
     [('    "WhatsAppStatus",\n', "")]),
    ("⚠️ un chat SIN empresa sube a cliente1", WP,
     [('    de = {g: [n for n, c in chats.items() if str(c.get("grupo") or "") == g] for g in grupos}\n', '    for c in chats.values():\n        c.setdefault("grupo", "cliente1")\n    de = {g: [n for n, c in chats.items() if str(c.get("grupo") or "") == g] for g in grupos}\n')]),
    ("⚠️ el puente ignora el contexto de la clave", WP,
     # ⚠️ v722 · RE-ANCLADA (misma rotura): la obra sale ahora de COPEX (`pid`, E1)
     [('filas.append(W.fila(ev, grupo, pid, contexto(ev), fid))\n',
       'filas.append(W.fila(ev, grupo, pid, False, fid))\n')]),
    ("el contexto también hacia el futuro lejano", WP,
     [("        return any(t - W.CONTEXTO_MIN * 60000 <= c < t for c in claves.get(ev.get(\"chat\"), []))\n",
       "        return any(c < t for c in claves.get(ev.get(\"chat\"), []))\n")]),
    ("⚠️ avanza aunque la hoja falle (se perderían mensajes)", WP,
     [('            atasco[grupo] = int(atasco.get(grupo, 0) or 0) + 1\n            continue\n', '            atasco[grupo] = int(atasco.get(grupo, 0) or 0) + 1\n')]),
    ("⚠️ al reintentar vuelve a subir a Drive", WP,
     [('        if clave not in est["subidos"]:\n', '        if True:\n')]),
    ("la foto de un chat sin obra se pierde (no espera)", WP,
     [('                if not fid:\n                    sigue.append(', '                if False:\n                    sigue.append(')]),
    ("sin nada nuevo, no deja la señal de vida", WP,
     # ⚠️ v722 · RE-ANCLADA (misma rotura): las empresas salen ahora de `grupos`
     [('    # 4) La señal de vida, en el libro de cada empresa con chats (aunque no haya nada nuevo).\n    for grupo in grupos:\n',
       '    # 4) La señal de vida, en el libro de cada empresa con chats (aunque no haya nada nuevo).\n'
       '    for grupo in (sorted(por_grupo) if evs else []):\n')]),
    ("la base de la captura se abre para escribir", WP,
     # ⚠️ v722 · RE-ANCLADA (misma rotura): el agente abre la base otra vez; se ancla con la de los eventos
     [('    con = sqlite3.connect("file:%s?mode=ro" % os.path.join(carpeta, "local", "live.sqlite"), uri=True)\n    con.row_factory = sqlite3.Row\n    try:\n        tope = ',
       '    con = sqlite3.connect("file:%s?mode=rwc" % os.path.join(carpeta, "local", "live.sqlite"), uri=True)\n    con.row_factory = sqlite3.Row\n    try:\n        tope = ')]),
    ("⚠️ el nombre en Drive sale de la ruta local (con el id: «[hidden].jpg»)", WP,
     [('"WhatsApp %s %s" % (cuando, original or ev.get("sender") or "photo")',
       '"WhatsApp %s %s" % (cuando, W.tachar(os.path.basename(ruta)))')]),
    ("el nombre original del archivo, sin tachar", WP,
     [('    original = W.tachar(extra.get("fileName") or "")\n', '    original = extra.get("fileName") or ""\n')]),
    ("⚠️ la ristra larga vuelve a 24 (se come códigos de obra)", WA,
     [("[A-Za-z0-9_-]{32,}(?![\\w-])", "[A-Za-z0-9_-]{24,}(?![\\w-])")]),
    ("⚠️ dos pasadas a la vez (sin cerrojo): repiten filas", WP,
     [("    if cerrojo is None:\n        return dict(", "    if False:\n        return dict(")]),
    ("un cerrojo colgado no se quita nunca (el puente se para para siempre)", WP,
     [('CERROJO_S = 3600 ', 'CERROJO_S = 10 ** 9 ')]),
    ("⚠️ el cerrojo se queda puesto al acabar (la siguiente pasada no sube nada)", WP,
     [('                os.remove(cerrojo)\n', '                pass\n')]),
    ("imprime el mensaje del error (puede llevar datos)", WP,
     [('no se pudo: %s" % (datetime.now().isoformat(timespec="seconds"), type(e).__name__))',
       'no se pudo: %s" % (datetime.now().isoformat(timespec="seconds"), str(e)))')]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo", WA,
           [("def menciona_clave(texto) -> bool:\n", "# (control) comentario inocuo\ndef menciona_clave(texto) -> bool:\n")])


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
