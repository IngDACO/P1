# -*- coding: utf-8 -*-
"""Batería de roturas de v723 (WhatsApp etapa 2, lo medido en producción: el libro de la empresa, las personas de lo
guardado, lo de un chat de obra sin obra, «To confirm», el autor elegido, las cifras que se pulsan y lo que se veía mal).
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
G = "verif_v723"
TOPE_S = 600
WA = "core/whatsapp.py"
WP = "whatsapp_puente.py"
WU = "core/whatsapp_ui.py"
OP = "core/operaciones_ui.py"

ROTURAS = [
    # ── el libro de la empresa ──
    ("⚠️ las hojas de WhatsApp se leen sin la empresa (fuera de una sesión, del maestro)", WA,
     [("    return hojas.registros(hoja, grupo=grupo) or []\n", "    return hojas.registros(hoja) or []\n")]),
    ("la señal del PC se lee sin la empresa", WA,
     [("    return hojas.registros(SHEET_ESTADO, grupo=grupo)\n", "    return hojas.registros(SHEET_ESTADO)\n")]),
    # ── las personas ──
    ("⚠️ las personas solo salen de lo NUEVO (las de antes de la etapa 2, nunca)", WP,
     [("            for chat, tel, nombre in fuentes + remitentes:\n", "            for chat, tel, nombre in fuentes:\n")]),
    ("⚠️ un mensaje sin teléfono no toma el papel por el nombre", WP,
     [('    p = of["personas"].get(W.telefono_limpio(r["phone"])) or W.por_nombre(of["personas"], r["sender"])\n',
       '    p = of["personas"].get(W.telefono_limpio(r["phone"])) or {}\n')]),
    ("⚠️ con dos personas del mismo nombre se ADIVINA (la primera)", WA,
     [("    return iguales[0] if len(iguales) == 1 else {}\n", "    return iguales[0] if iguales else {}\n")]),
    ("el autor del parte no se busca por el nombre", WU,
     [('        p = ps.get(W.telefono_limpio(item.get("SenderPhone"))) or W.por_nombre(ps, item.get("Sender"))\n',
       '        p = ps.get(W.telefono_limpio(item.get("SenderPhone")))\n')]),
    ("⚠️ el autor elegido en la tarjeta se ignora", WU,
     [("            autor = autor or _autor(item, grupo)\n", "            autor = _autor(item, grupo)\n")]),
    # ── lo de un chat de obra sin obra ──
    ("⚠️ lo que llegó de un chat de obra antes de tener obra sigue sin obra (no se ve en ningún sitio)", WA,
     [("    obra_de = obra_de_chats(grupo) if any(not r.get(\"ProjectID\") for r in vivas) else {}\n",
       "    obra_de = {}\n")]),
    ("⚠️ un chat de PERSONA también da su obra (depende del día)", WA,
     [('            if str(c.get("Kind", "") or "group") in ("group", "test") and str(c.get("ProjectID", "") or "")}\n',
       '            if str(c.get("Kind", "") or "group") in ("group", "test", "person") and str(c.get("ProjectID", "") or "")}\n')]),
    # v724 · re-anclada: la conversación pasó a `_de_la_obra` (también los chats de persona); la misma rotura
    ("la conversación de la obra no incluye lo de su chat de antes de tener obra", WU,
     [('        if r.get("Chat") in del_chat:\n            return True\n',
       '        if False:\n            return True\n')]),
    # ── «To confirm» ──
    ("⚠️ lo informativo sin obra no sale en «To confirm»", WA,
     [('            or (not p.get("ProjectID") and p.get("Status") == INFO)]\n', '            ]\n')]),
    ("lo informativo CON obra también sale en «To confirm» (ya se ve en la suya)", WA,
     [('            or (not p.get("ProjectID") and p.get("Status") == INFO)]\n',
       '            or (p.get("Status") == INFO)]\n')]),
    ("la página abre en Chats, no en «To confirm»", WU,
     [('["inbox", "chats", "people", "settings"]', '["chats", "people", "settings", "inbox"]')]),
    ("«Waiting for the office» lleva a Chats", WU,
     [('            T.AMBAR if lista else T.GRIS_TXT, "inbox")]\n', '            T.AMBAR if lista else T.GRIS_TXT, "chats")]\n')]),
    ("⚠️ el Home lleva una propuesta sin obra a la pestaña de Chats", OP,
     [('        _ir("proyectos", "💬 WhatsApp", cpxseg_wa_sec="inbox")\n', '        _ir("proyectos", "💬 WhatsApp")\n')]),
    ("el selector de obra sale también en las tarjetas que YA tienen obra", WU,
     [('        if obras is not None and not item.get("ProjectID"):\n', '        if obras is not None:\n')]),
    # ── lo que se veía mal ──
    ("«last signal» otra vez en UTC", WU,
     [('x=_hora_local(e.get("Updated", ""), grupo))', 'x=_dmy(str(e.get("Updated", "")).replace("T", " ")))')]),
    ("el parte en la tarjeta, aplanado con «· ·»", WU,
     [('            st.caption(_lineas(d["text"]))\n',
       '            st.caption(literal_md(str(d["text"]).replace("\\n", " · ")))\n')]),
    ("la cifra de preguntas vuelve a «N answered» (partida en dos líneas)", WU,
     [('        ("questions", t("Builder questions"), str(len(abiertas)),\n',
       '        ("questions", t("Builder questions"), t("{n} answered", n=len(resp)),\n')]),
    ("vuelve la etiqueta interna «(E1)»", WU,
     [('t("which project each chat belongs to")', 't("which job each chat belongs to (E1)")')]),
    ("el modelo con su nombre técnico", WU,
     [("format_func=lambda m: _NOMBRE_MODELO.get(m, m))", "format_func=lambda m: m)")]),
    ("la columna de obra con los IDs sueltos", WU,
     [("format_func=lambda p: obras.get(p, p),", "format_func=lambda p: p,")]),
    ("⚠️ «25:00» en los ajustes revienta las horas de obra", WA,
     [('    t0, t1 = hora_hhmm(aj.get("work_from", "06:00"), 6), hora_hhmm(aj.get("work_to", "18:00"), 18)\n'
       '    h0, m0, h1, m1 = t0.hour, t0.minute, t1.hour, t1.minute\n',
       '    h0, m0 = (int(x) for x in str(aj.get("work_from", "06:00")).split(":")[:2])\n'
       '    h1, m1 = (int(x) for x in str(aj.get("work_to", "18:00")).split(":")[:2])\n')]),
    ("las horas de obra otra vez en texto libre", WU,
     [('        wf = w1.time_input(t("Site hours from"), value=W.hora_hhmm(a["work_from"], 6), step=1800)\n',
       '        wf = w1.text_input(t("Site hours from"), value=a["work_from"])\n')]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo", WA,
           [("def bandeja(grupo=None) -> list:\n", "# (control) comentario inocuo\ndef bandeja(grupo=None) -> list:\n")])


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
