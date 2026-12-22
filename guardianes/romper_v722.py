# -*- coding: utf-8 -*-
"""Batería de roturas de v722 (WhatsApp etapa 2: el agente parametrizado, chats y personas, lo que se confirma, el Home).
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
G = "verif_v722"
TOPE_S = 600
WA = "core/whatsapp.py"
AG = "core/whatsapp_agente.py"
WP = "whatsapp_puente.py"
WU = "core/whatsapp_ui.py"
OP = "core/operaciones_ui.py"
CT = "core/chat_tools.py"
RD = "core/resumen_dia.py"
HJ = "core/hojas.py"
PU = "core/projects_ui.py"
DL = "core/daily_log.py"

ROTURAS = [
    # ── los ajustes y las propuestas ──
    ("⚠️ los ajustes de la hoja no mandan (el agente no se parametriza)", WA,
     [("        if k in a:\n            a[k] = str(r.get(\"Value\", \"\") or \"\")\n",
       "        if False:\n            a[k] = str(r.get(\"Value\", \"\") or \"\")\n")]),
    ("un tipo que no existe cuenta como activo", WA,
     [('if x.strip() in TIPOS}', 'if x.strip()}')]),
    ("⚠️ manda la PRIMERA versión de una propuesta (un parte confirmado volvería a esperar)", WA,
     [("        if k:\n            out[k] = r\n", "        if k:\n            out.setdefault(k, r)\n")]),
    ("lo confirmado sigue «esperando»", WA,
     [('    return [r for r in propuestas(grupo) if r.get("Type") in ESPERAN_CONFIRM and r.get("Status") == PENDIENTE\n',
       '    return [r for r in propuestas(grupo) if r.get("Type") in ESPERAN_CONFIRM\n')]),
    ("⚠️ la noche cuenta como horas de obra", WA,
     [("        a, b = max(ini, desde), min(fin, hasta)\n", "        a, b = desde, hasta\n")]),
    ("⚠️ una pregunta va a Home sin esperar las 2 h", WA,
     [("        if h >= lim:\n", "        if h >= 0:\n")]),
    ("un compromiso descartado sigue en Next 7 days", WA,
     [('        if r.get("Type") != "commitment" or r.get("Status") in (DESCARTADA,):\n',
       '        if r.get("Type") != "commitment":\n')]),
    # ── el agente ──
    ("⚠️ al modelo van los IDs largos de WhatsApp", AG,
     [('            alias[m["id"]] = "m%d" % n\n', '            alias[m["id"]] = m["id"]\n')]),
    ("⚠️ el glosario de la empresa no llega al modelo", AG,
     [('    if str(aj.get("glossary") or "").strip():\n', '    if False:\n')]),
    ("el esquema deja TODOS los tipos (aunque la oficina apague alguno)", AG,
     [("    tipos = [x for x in W.TIPOS if x in set(tipos)] or list(W.TIPOS)\n", "    tipos = list(W.TIPOS)\n")]),
    ("⚠️ se acepta una propuesta que cita un ID que no se le dio", AG,
     [("        if tp not in tipos or not ids or any(x not in alias_todos for x in ids):\n",
       "        if tp not in tipos or not ids:\n")]),
    ("se acepta lo que no cita ningún mensaje NUEVO", AG,
     [("        if not any(x in alias_nuevos for x in ids) or not resumen:\n", "        if not resumen:\n")]),
    ("una «respuesta» a algo que no era pregunta cierra… nada", AG,
     [("        if q in preguntas and a in alias_nuevos:\n", "        if a in alias_nuevos:\n")]),
    ("sin memoria de lo que la oficina decidió", AG,
     [("        if len(out) >= maximo:\n            break\n    return out\n",
       "        if len(out) >= maximo:\n            break\n    return []\n")]),
    ("el día sin el mes en letras (trampa 54)", AG,
     [('hoy.strftime("%A"), hoy.day, hoy.strftime("%B %Y")', 'hoy.strftime("%A"), hoy.day, hoy.strftime("%m %Y")')]),
    ("el modelo, escrito a mano (no el de los ajustes)", AG,
     [('            model=str(aj.get("model") or W.AJUSTES_POR_DEFECTO["model"]),\n',
       '            model="claude-sonnet-5-5",\n')]),
    # ── el puente ──
    ("⚠️ el cursor del agente se pierde (vuelve a leer y a gastar)", WP,
     [("    return dict(est, seq=int(est.get(\"seq\", 0) or 0),", "    return dict(seq=int(est.get(\"seq\", 0) or 0),")]),
    ("⚠️ los chats nuevos no se dan de alta en COPEX (E1)", WP,
     [("            if altas:\n                ofi.anotar(", "            if False:\n                ofi.anotar(")]),
    ("⚠️ el agente lee un chat que la oficina apagó", WP,
     [('str(fila.get("Active", "YES")).strip().upper() != "YES"', 'False')]),
    ("⚠️ D4: al modelo le llega SIN tachar", WP,
     [('            "kind": r["kind"] or "", "text": W.tachar(r["text"] or "", ctx),\n',
       '            "kind": r["kind"] or "", "text": r["text"] or "",\n')]),
    ("⚠️ el chat de persona no busca la obra de esa persona ese día", WP,
     [('        return (_dias[(login, dia)] or [""])[0]\n', '        return ""\n')]),
    ("⚠️ el tope de gasto no para al agente", WP,
     [("                if gasto[clave_dia] >= tope:\n", "                if False:\n")]),
    ("⚠️ lo ya decidido se vuelve a proponer", WP,
     [("                    if iid in vistos:\n                        continue", "                    if False:\n                        continue")]),
    ("un fallo del modelo avanza el cursor (se perderían mensajes)", WP,
     [('                    cuentas["agente_fallos"] += 1\n                    break\n',
       '                    cuentas["agente_fallos"] += 1\n                    cursores[chat] = int(nev[-1]["seq"])\n'
       '                    break\n')]),
    ("el agente APAGADO sigue leyendo", WP,
     [('    if str(aj.get("enabled", "YES")).strip().upper() != "YES" or not W.tipos_activos(aj):\n',
       '    if not W.tipos_activos(aj):\n')]),
    ("⚠️ una pregunta respondida después se queda abierta", WP,
     [("                    if p and q not in ya_respondidas:\n", "                    if False:\n")]),
    # ── lo que se confirma ──
    ("el parte confirmado no dice que vino de WhatsApp", WU,
     [("autor, dia=dia, origen=DL.WHATSAPP)\n", "autor, dia=dia, origen=DL.MANUAL)\n")]),
    # v723 · re-anclada: el autor puede venir de la tarjeta (`elegido`) o del teléfono/nombre (`_autor`)
    ("⚠️ un parte se confirma sin saber quién es su autor en COPEX", WU,
     [('                apagado = (acc in ("log", "todo", "files") and not pid) or (acc == "log" and not autor)\n',
       '                apagado = (acc in ("log", "todo", "files") and not pid)\n')]),
    ("«Add to To-do» no marca la propuesta (seguiría esperando)", WU,
     [('            if not _apuntado(item, grupo, pid, t("The task is on the list")):\n                return\n            flash.exito(t("Added to the project\'s To-do."))\n',
       '            flash.exito(t("Added to the project\'s To-do."))\n')]),
    # ── el Home, el asistente y las piezas ──
    ("⚠️ las preguntas sin respuesta no llegan a Home (E4)", OP,
     # v733 · re-anclada: las preguntas se leen una vez (`_src`), que son también los casos de su panel; la misma rotura
     [("        _src = list(WA.sin_respuesta(grupo))\n", "        _src = []\n")]),
    ("lo rojo de WhatsApp no sube arriba", OP,
     # v756 · re-anclada: el orden tiene tres niveles (rojo, ámbar, gris del nivel bajo de #16); la misma rotura
     [('    out.sort(key=lambda x: {"rojo": 0, "gris": 2}.get(x["tono"], 1))\n', "")]),
    ("tocar la fila no abre la pestaña WhatsApp de la obra", OP,
     [('        st.session_state["_prj_sec_pending"] = "💬 WhatsApp"\n', "")]),
    ("los compromisos no llegan a Next 7 days", OP,
     [("        for p in WA.compromisos(grupo, hoy, lim):\n", "        for p in []:\n")]),
    ("⚠️ la bandeja del asistente y del resumen sin WhatsApp", CT,
     [('        "whatsapp": _whatsapp_bandeja(g, _obras)}\n', '        }\n')]),
    ("el resumen de la mañana no puede llevar a WhatsApp", RD,
     [('            "whatsapp": ("proyectos", "💬 WhatsApp"), "none": None}\n', '            "none": None}\n')]),
    ("⚠️ las propuestas fuera del lote (se leerían vacías para siempre)", HJ,
     [('"WhatsAppChats", "WhatsAppPeople", "WhatsAppAgent", "WhatsAppItems",', '"WhatsAppChats", "WhatsAppPeople", "WhatsAppAgent",')]),
    ("⚠️ E3: la pestaña WhatsApp también al campo", PU,
     [('    if str((st.session_state.get("auth") or {}).get("rol", "")).lower() == "administrator":\n        try:\n            from core import whatsapp_ui as _WAU',
       '    if str((st.session_state.get("auth") or {}).get("rol", "")).lower() in ("administrator", "field"):\n        try:\n            from core import whatsapp_ui as _WAU')]),
    ("el parte no guarda su origen", DL,
     [("str(origen or MANUAL)", "MANUAL")]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo", AG,
           [("def esquema(tipos) -> dict:\n", "# (control) comentario inocuo\ndef esquema(tipos) -> dict:\n")])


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
