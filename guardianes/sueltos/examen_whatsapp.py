# -*- coding: utf-8 -*-
"""Examen del agente de WhatsApp (v722, E6): le pasa los mensajes REALES de la captura y compara con lo esperado.

    py -3.12 examen_whatsapp.py ESPERADO.json SALIDA.json [--gastar]

⚠️ GASTA (llama a Sonnet 5.5 de verdad) y manda los mensajes a Anthropic: solo con permiso del usuario (dado el 01/12 para
el examen de E6) y con `--gastar`. No escribe en la hoja ni en Drive. ⚠️ El repo es PÚBLICO: nada real aquí dentro;
los nombres, los papeles y lo esperado van en ESPERADO.json, fuera del repo, y la salida también:
  {"db": "D:/CopeX/whatsapp/local/live.sqlite", "chats": {"<chat>": "<obra>"}, "roles": {"<nombre>": "crew|office|builder"},
   "esperado": [["<id corto>", "<tipo>"], ...], "respondidas": [["<id corto pregunta>", "<id corto respuesta>"], ...]}
Imprime solo cuentas, los aciertos por tipo, lo que sobra o falta (por id corto y tipo) y lo que costó.
"""
import json
import os
import sqlite3
import sys
from datetime import date, datetime

RAIZ = r"C:\Users\diego\P1\survey_app"
os.chdir(RAIZ)
sys.path.insert(0, RAIZ)
sys.stdout.reconfigure(encoding="utf-8")
import logging  # noqa: E402

logging.disable(logging.CRITICAL)
from core import whatsapp as W, whatsapp_agente as A  # noqa: E402


def mensajes(db, chat, roles):
    c = sqlite3.connect("file:%s?mode=ro" % db, uri=True)
    c.row_factory = sqlite3.Row
    out = []
    for r in c.execute("SELECT id, time, sender, kind, text, reply_to, extra, deleted_time FROM messages "
                       "WHERE chat = ? AND kind <> 'reactionMessage' ORDER BY time", (chat,)):
        if r["deleted_time"]:
            continue
        ex = json.loads(r["extra"] or "{}") if r["extra"] else {}
        out.append({"id": r["id"], "time": r["time"], "sender": r["sender"] or "",
                    "rol": roles.get(r["sender"] or "", "unknown"), "kind": r["kind"] or "", "text": r["text"] or "",
                    "reply_to": r["reply_to"] or "", "file": ex.get("fileName", ""),
                    "cuando": datetime.fromtimestamp(r["time"] / 1000).strftime("%d/%m/%Y %H:%M")})
    c.close()
    # D4: lo mismo que haría el puente
    claves = []
    for m in out:
        ctx = any(m["time"] - W.CONTEXTO_MIN * 60000 <= t < m["time"] for t in claves)
        if W.menciona_clave(m["text"]):
            claves.append(m["time"])
        m["text"] = W.tachar(m["text"], ctx)
        m["file"] = W.tachar(m["file"], ctx) if m["file"] else ""
    return out


def main(argv):
    if "--gastar" not in argv:
        print("Sin --gastar no se llama al modelo (gasta y manda los mensajes a Anthropic).")
        return 2
    esp_path, salida = argv[0], argv[1]
    cfg = json.load(open(esp_path, encoding="utf-8"))
    aj = dict(W.AJUSTES_POR_DEFECTO)
    hoy = A.hoy_txt(date.today())
    todos, total_usd, llamadas, fallos = [], 0.0, 0, []
    for chat, obra in cfg["chats"].items():
        ms = mensajes(cfg["db"], chat, cfg["roles"])
        abiertas, vistos = [], []
        for i in range(0, len(ms), A.MAX_NUEVOS):
            nuevos = ms[i:i + A.MAX_NUEVOS]
            contexto = vistos[-A.CONTEXTO:]
            try:
                items, resp, info = A.leer(chat, obra, nuevos, contexto, abiertas, aj, [], hoy)
            except A.Fallo as e:
                fallos.append("%s: %s" % (chat, e))
                continue
            llamadas += 1
            total_usd += info["usd"]
            ids_resp = {r["question"] for r in resp}
            for it in items:
                it["chat"] = chat
                todos.append(it)
                if it["type"] == "question" and it["message_ids"][0] not in ids_resp:
                    q = next((m for m in nuevos if m["id"] == it["message_ids"][0]), None)
                    if q:
                        abiertas.append(q)
            abiertas = [q for q in abiertas if q["id"] not in ids_resp]
            for r in resp:
                todos.append({"type": "_answered", "message_ids": [r["question"], r["answer"]], "chat": chat})
            vistos += nuevos
    hallado = {(it["message_ids"][0][:6], it["type"]) for it in todos if it["type"] != "_answered"}
    esperado = {tuple(x) for x in cfg["esperado"]}
    resp_h = {(it["message_ids"][0][:6], it["message_ids"][1][:6]) for it in todos if it["type"] == "_answered"}
    resp_e = {tuple(x) for x in cfg.get("respondidas", [])}
    print("llamadas %d · fallos %d · coste $%.4f" % (llamadas, len(fallos), total_usd))
    print("esperadas %d · halladas %d · acertadas %d" % (len(esperado), len(hallado), len(esperado & hallado)))
    print("faltan:", sorted(esperado - hallado))
    print("sobran:", sorted(hallado - esperado))
    print("respuestas esperadas %d · halladas %s · acertadas %d" % (len(resp_e), sorted(resp_h), len(resp_e & resp_h)))
    if fallos:
        print("fallos:", fallos)
    json.dump({"items": todos, "usd": total_usd, "llamadas": llamadas, "fallos": fallos}, open(salida, "w",
              encoding="utf-8"), ensure_ascii=False, indent=1, default=str)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
