# -*- coding: utf-8 -*-
"""Puente WhatsApp → COPEX (v719, etapa 1). Corre en el PC de la oficina cada 5 minutos (D3), por una tarea de Windows,
junto a la captura de `C:\\CopeX\\whatsapp` (Baileys; FUERA del repo, porque allí está la llave de la sesión).

    py -3.12 whatsapp_puente.py [--carpeta C:/CopeX/whatsapp] [--gdrive ~/gdrive_para_streamlit.toml]

Cada pasada:
  1. lee los eventos nuevos de `local/live.sqlite` (SOLO lectura) y recuerda en `local/puente.json` hasta dónde subió;
  2. tacha contraseñas, PIN y claves (D4, `core.whatsapp.tachar`, también lo que llega justo después de hablar de una);
  3. añade las filas a la hoja `WhatsApp` del libro de la empresa de cada chat (`grupo` en `chats.json`), UNA escritura
     por empresa y sin leer la hoja;
  4. sube fotos y PDF a la carpeta de la obra en Drive y los apunta en sus documentos (D2); los de un chat sin obra se
     quedan en el PC y se suben cuando el chat la tenga;
  5. deja la señal de vida en `WhatsAppStatus` (la campana de la oficina avisa si deja de llegar).

Solo imprime cuentas. Un chat sin `grupo` no sube nada (se cuenta en «sin_grupo»).
"""
import argparse
import json
import logging
import mimetypes
import os
import re
import sqlite3
import sys
from datetime import datetime, timezone

_RAIZ = os.path.dirname(os.path.abspath(__file__))
os.chdir(_RAIZ)                         # ⚠️ `.streamlit/secrets.toml` se busca relativo al CWD (trampa 19)
sys.path.insert(0, _RAIZ)
logging.disable(logging.CRITICAL)

CARPETA = os.environ.get("COPEX_WHATSAPP", r"C:\CopeX\whatsapp")
GDRIVE = os.path.join(os.path.expanduser("~"), "gdrive_para_streamlit.toml")
LOTE = 2000
CUENTAS = ("eventos", "filas", "archivos", "archivos_pendientes", "sin_grupo", "fallos", "ocupado",
           "propuestas", "agente_centimos", "agente_fallos", "con_obra", "sin_files")


class SinFiles(Exception):
    """v742 · El archivo SUBIÓ a Drive (`fid`) y su fila de Files no se escribió: no se vuelve a subir (otra copia), se
    cuenta en `sin_files` y el chat lo enlaza igual."""

    def __init__(self, fid, motivo):
        super().__init__(motivo)
        self.fid = fid
LOTES_AGENTE = 3         # lotes del agente por chat y pasada (el resto, en la siguiente: acota tiempo y gasto)
_TIPO_CHAT = {"group": "group", "direct": "person", "self": "test"}      # de chats.json al alta en COPEX


class Oficina:
    """Lo que el puente lee y escribe de COPEX (las hojas de la empresa, el tablero, el fichaje, las obras). Por
    defecto, lo real; el guardián la sustituye entera (así ninguna prueba lee ni escribe la hoja de verdad)."""

    def _en(self, g, fn, *a):
        from core import tenant
        with tenant.como_grupo(g):
            return fn(*a)

    def chats(self, g) -> dict:
        from core import whatsapp as W
        return {str(c.get("Chat", "")): c for c in self._en(g, W.chats, g)}

    def personas(self, g) -> dict:
        from core import whatsapp as W
        return self._en(g, W.personas, g)

    def ajustes(self, g) -> dict:
        from core import whatsapp as W
        return self._en(g, W.ajustes, g)

    def propuestas(self, g) -> list:
        from core import whatsapp as W
        return self._en(g, W.propuestas, g)

    def anotar(self, g, filas, hoja, cabeceras) -> None:
        from core import whatsapp as W
        W.anotar(g, filas, hoja, cabeceras)

    def obras_de(self, login, g, dia) -> list:
        """Las obras de esa persona ese día: su TABLERO primero; si no tiene, donde fichó."""
        from core import whatsapp as W
        return self._en(g, W.obras_de_persona, login, g, dia)      # v724 · una sola definición con la conversación

    def nombre_obra(self, pid, g) -> str:
        from core import projects as P
        return str((self._en(g, P.get_project, pid) or {}).get("Name", "") or pid) if pid else ""

    def hoy(self, g):
        from core import clock
        return clock.today(g)
CERROJO_S = 600          # un cerrojo más viejo que esto es de una pasada colgada (o de un corte de luz): se quita


def _cerrojo(carpeta):
    """Una sola pasada a la vez. ⚠️ 01/12: una a mano y la programada leyeron a la vez desde el mismo punto y subieron
    los mismos 3 eventos (la tarea no se solapa consigo misma, pero sí con una pasada a mano). Devuelve la ruta del
    cerrojo, o None si ya hay otra pasada."""
    import time
    ruta = os.path.join(carpeta, "local", "puente.lock")
    try:
        if time.time() - os.path.getmtime(ruta) > CERROJO_S:
            os.remove(ruta)
    except OSError:
        pass
    try:
        fd = os.open(ruta, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        return None
    os.write(fd, str(os.getpid()).encode())
    os.close(fd)
    return ruta


def _iso(ms) -> str:
    try:
        return datetime.fromtimestamp(int(float(ms)) / 1000, timezone.utc).isoformat(timespec="seconds")
    except Exception:
        return ""


def leer_estado(carpeta) -> dict:
    try:
        with open(os.path.join(carpeta, "local", "puente.json"), encoding="utf-8") as fh:
            est = json.load(fh)
    except FileNotFoundError:
        est = {}
    # ⚠️ v722 · se conserva TODO lo guardado (el cursor del agente por chat y el gasto del día): solo con las 3 claves
    # de v719, el agente volvía a leerlo todo en cada pasada (y a gastar). Lo cazó verif_v722.
    return dict(est, seq=int(est.get("seq", 0) or 0), media=list(est.get("media") or []),
                subidos=dict(est.get("subidos") or {}))


def guardar_estado(carpeta, est) -> None:
    ruta = os.path.join(carpeta, "local", "puente.json")
    with open(ruta + ".tmp", "w", encoding="utf-8") as fh:
        json.dump(est, fh, ensure_ascii=False, indent=1)
    os.replace(ruta + ".tmp", ruta)


_DRIVE_LISTO = False


def _drive_desde(ruta_toml) -> None:
    """Las credenciales de Drive de la APP desde un .toml suelto cuando el `secrets.toml` local no trae `[gdrive]`
    (como `sueltos/importar_biblioteca.py`): solo en memoria, sin copiarlas ni imprimirlas. ⚠️ Tiene que ser el MISMO
    cliente OAuth que la app: con el alcance `drive.file`, un archivo subido con otro le sería invisible."""
    global _DRIVE_LISTO
    if _DRIVE_LISTO:
        return
    from core import drive_store as dr
    if not dr.is_configured() and ruta_toml and os.path.exists(ruta_toml):
        import tomllib
        from google.oauth2.credentials import Credentials
        with open(ruta_toml, "rb") as fh:
            g = tomllib.load(fh)["gdrive"]
        cred = Credentials(None, refresh_token=g["refresh_token"], client_id=g["client_id"],
                           client_secret=g["client_secret"], token_uri=dr._TOKEN_URI, scopes=dr.SCOPES)
        dr._credentials = lambda: cred
    _DRIVE_LISTO = True


def nombre_archivo(ev, ruta, grupo=None) -> str:
    """El nombre en Drive y en los documentos de la obra: «WhatsApp AAAA-MM-DD HH-MM <nombre original o quién>.ext».
    ⚠️ NO el de la ruta local: lleva el id del mensaje (32 letras y números) y, tachado, salía «[hidden].jpg» (1ª prueba
    real, 01/12). Solo se tacha el nombre ORIGINAL, que es lo que escribe la persona (D4)."""
    from core import whatsapp as W
    extra = ev.get("extra") or {}
    if isinstance(extra, str):
        extra = json.loads(extra or "{}")
    ext = os.path.splitext(ruta)[1]
    cuando = W.fecha_local(ev.get("time") or 0, grupo)[:16].replace(":", "-")
    original = W.tachar(extra.get("fileName") or "")
    nombre = re.sub(r'[\\/:*?"<>|]+', "_", "WhatsApp %s %s" % (cuando, original or ev.get("sender") or "photo")).strip()
    if ext and not nombre.lower().endswith(ext.lower()):
        nombre += ext
    return nombre[:150]


def nombre_libre(nombre, usados) -> str:
    """v724 · Si la obra ya tiene un documento con ese nombre, « (2)», « (3)»… antes de la extensión (como el paquete de
    entrega, v712): dos fotos de Vic del MISMO segundo (01/12 19:14:42) salieron con el mismo nombre en PRJ-0038."""
    usados = {str(u).strip().lower() for u in usados or ()}
    if nombre.strip().lower() not in usados:
        return nombre
    base, ext = os.path.splitext(nombre)
    n = 2
    while ("%s (%d)%s" % (base, n, ext)).lower() in usados:
        n += 1
    return "%s (%d)%s" % (base, n, ext)


def subir_archivo(grupo, pid, ruta, ev, gdrive=GDRIVE) -> str:
    """Sube una foto o un PDF a la carpeta de la obra y lo apunta en sus documentos. Devuelve el id de Drive."""
    from core import drive_store as dr, projects as P, tenant
    _drive_desde(gdrive)
    extra = ev.get("extra") or {}
    if isinstance(extra, str):
        extra = json.loads(extra or "{}")
    nombre = nombre_archivo(ev, ruta, grupo)
    mime = (extra.get("mimetype") or mimetypes.guess_type(nombre)[0] or "application/octet-stream").split(";")[0]
    with open(ruta, "rb") as fh:
        datos = fh.read()
    with tenant.como_grupo(grupo):
        try:
            usados = [d.get("Name", "") for d in P.list_documents(pid)]
        except Exception:
            usados = []                  # sin la lista, se sube igual: un nombre repetido no pierde nada
        nombre = nombre_libre(nombre, usados)
        fid = dr.upload(pid, nombre, datos, mime)
        _ok, _m = P.add_document(pid, nombre, "foto" if mime.startswith("image/") else "otro", fid,
                                 subido_por="WhatsApp · %s" % (ev.get("sender") or ""))
        if not _ok:   # v742 · en Drive y en su chat, pero no en Files: se cuenta; subirlo otra vez lo duplicaría
            raise SinFiles(fid, _m)
    return fid


def correr(carpeta=CARPETA, subir=None, marcar=None, archivo=None, gdrive=GDRIVE, oficina=None, leer=None) -> dict:
    """Una pasada (una sola a la vez: `_cerrojo`). `subir(grupo, filas)`, `marcar(grupo, valores)`,
    `archivo(grupo, pid, ruta, ev)`, `oficina` (`Oficina`) y `leer` (el agente, `whatsapp_agente.leer`) se pueden
    sustituir (el guardián lo hace); por defecto, la hoja, Drive y el modelo de verdad."""
    cerrojo = _cerrojo(carpeta)
    if cerrojo is None:
        return dict(dict.fromkeys(CUENTAS, 0), ocupado=1)
    try:
        return _pasada(carpeta, subir, marcar, archivo, gdrive, oficina or Oficina(), leer)
    finally:
        try:
            os.remove(cerrojo)
        except OSError:
            pass


def _pasada(carpeta, subir, marcar, archivo, gdrive, ofi, leer=None) -> dict:
    from core import whatsapp as W
    subir = subir or W.subir
    marcar = marcar or W.marcar_estado
    archivo = archivo or (lambda g, p, r, e: subir_archivo(g, p, r, e, gdrive))
    cuentas = dict.fromkeys(CUENTAS, 0)
    with open(os.path.join(carpeta, "chats.json"), encoding="utf-8") as fh:
        chats = {c["name"]: c for c in json.load(fh)}
    est = leer_estado(carpeta)
    grupos = sorted({str(c.get("grupo")) for c in chats.values() if c.get("grupo")})
    ahora = datetime.now(timezone.utc).isoformat(timespec="seconds")

    con = sqlite3.connect("file:%s?mode=ro" % os.path.join(carpeta, "local", "live.sqlite"), uri=True)
    con.row_factory = sqlite3.Row
    try:
        evs = [dict(r) for r in con.execute("SELECT * FROM events WHERE seq > ? ORDER BY seq LIMIT ?",
                                            (est["seq"], LOTE))]
        claves = {}                     # D4: cuándo se habló de una clave en cada chat
        if evs:
            desde = min(int(e["time"] or 0) for e in evs) - W.CONTEXTO_MIN * 60000
            for r in con.execute("SELECT chat, time, text FROM events WHERE event IN ('message', 'edit') "
                                 "AND time >= ?", (desde,)):
                if W.menciona_clave(r["text"]):
                    claves.setdefault(r["chat"], []).append(int(r["time"]))
        captura = {r["key"]: r["value"] for r in con.execute("SELECT key, value FROM state")}
        quedan = con.execute("SELECT COUNT(*) FROM events WHERE seq > ?", (est["seq"],)).fetchone()[0]
        remitentes = _remitentes(con, list(chats))
    finally:
        con.close()

    def contexto(ev):
        t = int(ev.get("time") or 0)
        return any(t - W.CONTEXTO_MIN * 60000 <= c < t for c in claves.get(ev.get("chat"), []))

    # E1 · La obra de cada chat se elige en COPEX (`WhatsAppChats`). Un chat que aún no está se da de alta sembrado
    # con `chats.json`. ⚠️ v769 · WHA-01: si COPEX no se puede leer, esta pasada NO avanza (lo nuevo espera a la siguiente,
    # 5 min). Valía lo de `chats.json`, que es de cuando se instaló: las fotos volvían a la obra vieja.
    oficina = {}
    for g in grupos:
        try:
            filas = ofi.chats(g)
            altas = [{"Chat": n, "Kind": _TIPO_CHAT.get(str(c.get("type", "")), "group"),
                      "ProjectID": str(c.get("project") or ""), "Person": "", "Active": "YES",
                      "UpdatedBy": "bridge", "Updated": ahora}
                     for n, c in chats.items() if c.get("grupo") == g and n not in filas]
            if altas:
                ofi.anotar(g, [[str(a.get(h, "")) for h in W.HEADERS_CHATS] for a in altas], W.SHEET_CHATS,
                           W.HEADERS_CHATS)
                for a in altas:
                    filas[a["Chat"]] = a
            oficina[g] = {"chats": filas, "personas": ofi.personas(g)}
        except Exception:
            cuentas["fallos"] += 1
            oficina[g] = None
    sin_leer = [g for g in grupos if oficina[g] is None]
    if sin_leer:
        evs = []

    _dias = {}

    def obra(ev, cfg) -> str:
        """La obra de un mensaje: la del chat (grupo de obra o prueba) o, en un chat de PERSONA, la de esa persona ese
        día (su tablero; si no, su fichaje). "" = sin obra todavía (la oficina la elige al confirmar)."""
        g = str(cfg.get("grupo") or "")
        of = oficina.get(g)
        if of is None:
            return ""                    # sin saber qué dijo la oficina, no se elige obra
        fila = of.get("chats", {}).get(ev.get("chat"))
        if not fila:
            return str(cfg.get("project") or "")
        kind = str(fila.get("Kind", "") or "")
        if kind in ("group", "test"):
            return str(fila.get("ProjectID", "") or "")
        if kind != "person":
            return ""
        login = str(fila.get("Person", "") or "")
        if not login:
            p = of["personas"].get(W.telefono_limpio(ev.get("phone")), {})
            login = str(p.get("Login", "") or "") if str(p.get("Role", "")) == "crew" else ""
        if not login or not ev.get("time"):
            return ""
        from datetime import date as _date
        dia = _date.fromisoformat(W.fecha_local(ev["time"], g)[:10])
        if (login, dia) not in _dias:
            try:
                _dias[(login, dia)] = ofi.obras_de(login, g, dia)
            except Exception:
                _dias[(login, dia)] = []
        return (_dias[(login, dia)] or [""])[0]

    def subir_media(ev, cfg, pid):
        """El id de Drive, o "" si se queda pendiente (chat sin obra, o falló)."""
        ruta = os.path.join(carpeta, ev.get("media_path") or "")
        if not pid or not ev.get("media_path") or not os.path.exists(ruta):
            return ""
        # ⚠️ Si Drive lo aceptó pero luego falló la hoja, la pasada siguiente repite el lote: sin esto, otra copia.
        if str(ev.get("seq")) in est["subidos"]:
            return est["subidos"][str(ev.get("seq"))]
        try:
            fid = archivo(cfg["grupo"], pid, ruta, ev)
            cuentas["archivos"] += 1
            est["subidos"][str(ev.get("seq"))] = fid
            return fid
        except SinFiles as e:
            cuentas["archivos"] += 1
            cuentas["sin_files"] += 1
            est["subidos"][str(ev.get("seq"))] = e.fid
            return e.fid
        except Exception:
            cuentas["fallos"] += 1
            return ""

    por_grupo = {}
    # 1) Archivos que esperaban (su chat no tenía obra, o falló la subida): si ya se puede, van con una fila nueva.
    sigue = []
    for ev in est["media"]:
        cfg = chats.get(ev.get("chat")) or {}
        pid = obra(ev, cfg) if cfg.get("grupo") else ""
        fid = subir_media(ev, cfg, pid) if cfg.get("grupo") else ""
        if fid:
            por_grupo.setdefault(cfg["grupo"], []).append(W.fila(ev, cfg["grupo"], pid, contexto(ev), fid))
        else:
            sigue.append(ev)
    # 2) Lo nuevo.
    for ev in evs:
        cuentas["eventos"] += 1
        cfg = chats.get(ev.get("chat")) or {}
        grupo = str(cfg.get("grupo") or "")
        if not grupo:
            cuentas["sin_grupo"] += 1
            continue
        pid = obra(ev, cfg)
        fid = ""
        if ev.get("event") == "media":
            fid = subir_media(ev, cfg, pid)
            if not fid:
                sigue.append({k: ev.get(k) for k in ("seq", "event", "chat", "id", "target", "time", "sender",
                                                      "phone", "kind", "text", "extra", "media_path")})
        por_grupo.setdefault(grupo, []).append(W.fila(ev, grupo, pid, contexto(ev), fid))

    ok = True
    for grupo, filas in por_grupo.items():
        try:
            subir(grupo, filas)
            cuentas["filas"] += len(filas)
        except Exception:
            cuentas["fallos"] += 1
            ok = False
    if ok:
        if evs:
            est["seq"] = int(evs[-1]["seq"])
        est["media"] = sigue
        quedan -= len(evs)
        _vivos = {str(e.get("seq")) for e in sigue}     # lo ya subido y apuntado ya no hace falta recordarlo
        est["subidos"] = {k: v for k, v in est["subidos"].items() if k in _vivos or int(k) > est["seq"]}
    cuentas["archivos_pendientes"] = len(est["media"])

    # 3) Quién escribe (para que la oficina diga quién es quién) y el agente (etapa 2).
    notas = {}
    for g in grupos:
        of = oficina.get(g)
        if not of:
            continue
        try:
            nuevas = {}
            # v723 · de lo nuevo Y de todo lo guardado: quien escribió antes de la etapa 2 no volvía a salir nunca
            fuentes = [(ev.get("chat"), ev.get("phone"), ev.get("sender")) for ev in evs if ev.get("event") == "message"]
            for chat, tel, nombre in fuentes + remitentes:
                tel = W.telefono_limpio(tel)
                if tel and tel not in of["personas"] and tel not in nuevas and (chats.get(chat) or {}).get("grupo") == g:
                    nuevas[tel] = {"Phone": tel, "Name": str(nombre or ""), "Role": "", "Login": "",
                                   "Note": "", "UpdatedBy": "bridge", "Updated": ahora}
            if nuevas:
                ofi.anotar(g, [[str(p.get(h, "")) for h in W.HEADERS_PERSONAS] for p in nuevas.values()],
                           W.SHEET_PERSONAS, W.HEADERS_PERSONAS)
                of["personas"].update(nuevas)
        except Exception:
            cuentas["fallos"] += 1
        try:
            cuentas["con_obra"] += _dar_obra(g, ofi, chats, obra, ahora)
        except Exception:
            cuentas["fallos"] += 1
        try:
            notas[g] = _agente(carpeta, est, g, chats, of, ofi, leer, cuentas, obra)
        except Exception:
            cuentas["agente_fallos"] += 1

    # 4) La señal de vida, en el libro de cada empresa con chats (aunque no haya nada nuevo).
    for grupo in grupos:
        nombres = ", ".join(n for n, c in chats.items() if c.get("grupo") == grupo)
        nota = "; ".join(x for x in ("" if ok else "upload failed, retrying",
                                     "COPEX could not be read, retrying" if sin_leer else "", notas.get(grupo, "")) if x)
        try:
            marcar(grupo, [ahora, _iso(captura.get("alive")), captura.get("connection", ""),
                           _iso(captura.get("since")), nombres, max(0, quedan) + len(est["media"]), nota])
        except Exception:
            cuentas["fallos"] += 1
    guardar_estado(carpeta, est)
    return cuentas


# ═════════════════════════════════════════════════════════════════════════════════════════════════
# Etapa 2 (v722) · el agente: los mensajes nuevos de cada chat de obra → propuestas en `WhatsAppItems`
# ═════════════════════════════════════════════════════════════════════════════════════════════════
def _dar_obra(g, ofi, chats, obra, ahora) -> int:
    """v724 · Lo que espera a la oficina y aún no tiene obra recibe la de su chat en cuanto la oficina la dice (E1): un
    chat de PERSONA, la obra de esa persona el día del mensaje. Antes se quedaba «sin obra» para siempre: el plano de
    VDCO subió a PRJ-0038 (el puente ya sabía la obra) y su propuesta seguía pidiendo una. Escribe una versión NUEVA con
    la obra (no confirma nada). Devuelve cuántas."""
    from core import clock, whatsapp as W
    zona = clock._zone(g)
    filas = []
    for p in ofi.propuestas(g):
        if p.get("ProjectID") or p.get("Status") not in (W.PENDIENTE, W.ABIERTA, W.INFO):
            continue
        cfg = chats.get(str(p.get("Chat", ""))) or {}
        cuando = W._a_local(p.get("MessageDate"), zona)
        if cfg.get("grupo") != g or cuando is None:
            continue
        pid = obra({"chat": p.get("Chat"), "time": int(cuando.timestamp() * 1000), "phone": p.get("SenderPhone")}, cfg)
        if pid:
            filas.append(W.fila_item(dict({h: p.get(h, "") for h in W.HEADERS_ITEMS}, ProjectID=pid, Updated=ahora)))
    if filas:
        ofi.anotar(g, filas, W.SHEET_ITEMS, W.HEADERS_ITEMS)
    return len(filas)


def _remitentes(con, nombres) -> list:
    """`(chat, teléfono, último nombre)` de quien ha escrito en los chats de `chats.json`, de TODO lo guardado en el PC.
    Sin la tabla `messages` (una captura de antes de v719), nada: el registro de eventos sigue subiendo."""
    if not nombres:
        return []
    try:
        return [(r["chat"], r["phone"], r["sender"]) for r in con.execute(
            "SELECT chat, phone, sender, MAX(time) AS t FROM messages WHERE phone IS NOT NULL AND phone != '' "
            "AND chat IN (%s) GROUP BY chat, phone" % ",".join("?" * len(nombres)), list(nombres))]
    except sqlite3.Error:
        return []


def _mensaje(con, r, of, g) -> dict:
    """Una fila de `messages` → lo que ve el agente, con el papel de quien escribe y el texto TACHADO (D4)."""
    from core import whatsapp as W
    t = int(r["time"] or 0)
    ctx = any(W.menciona_clave(x["text"]) for x in con.execute(
        "SELECT text FROM messages WHERE chat = ? AND time >= ? AND time < ?", (r["chat"], t - W.CONTEXTO_MIN * 60000, t)))
    ex = json.loads(r["extra"] or "{}") if r["extra"] else {}
    # v723 · sin teléfono (lo importado del piloto), por el nombre si es único
    p = of["personas"].get(W.telefono_limpio(r["phone"])) or W.por_nombre(of["personas"], r["sender"])
    loc = W.fecha_local(t, g)
    return {"id": r["id"], "time": t, "sender": r["sender"] or "", "phone": r["phone"] or "",
            "rol": str(p.get("Role", "") or "") or "unknown", "login": str(p.get("Login", "") or ""),
            "kind": r["kind"] or "", "text": W.tachar(r["text"] or "", ctx),
            "reply_to": r["reply_to"] or "", "file": W.tachar(ex.get("fileName", ""), ctx) if ex.get("fileName") else "",
            "cuando": "%s/%s/%s %s" % (loc[8:10], loc[5:7], loc[0:4], loc[11:16]), "local": loc}


def _cols(con) -> str:
    return "chat, id, time, sender, kind, text, reply_to, extra, phone, deleted_time"


def _agente(carpeta, est, g, chats, of, ofi, leer, cuentas, obra) -> str:
    """Los lotes del agente de la empresa `g`. Devuelve una nota para la señal de vida ("" o «agent budget
    reached»). E5: solo si está encendido, solo chats activos de obra, persona o prueba, y con tope de gasto al día."""
    from core import whatsapp as W, whatsapp_agente as A
    aj = ofi.ajustes(g)
    if str(aj.get("enabled", "YES")).strip().upper() != "YES" or not W.tipos_activos(aj):
        return ""
    hoy = ofi.hoy(g)
    gasto = est.setdefault("gasto", {})
    clave_dia = "%s|%s" % (g, hoy.isoformat())
    gasto_hoy = {k: v for k, v in gasto.items() if k.endswith(hoy.isoformat())}
    est["gasto"] = gasto = gasto_hoy | {clave_dia: gasto_hoy.get(clave_dia, 0.0)}
    tope = W.num(aj.get("daily_budget_usd"), 1.0)
    props = list(ofi.propuestas(g))     # copia LOCAL: lo creado en esta pasada se añade (lotes siguientes)
    vistos = {str(p.get("ItemID", "")) for p in props}
    memoria = A.memoria(props)
    cursores = est.setdefault("agente", {})
    ya_respondidas = set()
    usd_total = 0.0
    con = sqlite3.connect("file:%s?mode=ro" % os.path.join(carpeta, "local", "live.sqlite"), uri=True)
    con.row_factory = sqlite3.Row
    try:
        for chat, cfg in chats.items():
            fila = of["chats"].get(chat) or {}
            if cfg.get("grupo") != g or str(fila.get("Active", "YES")).strip().upper() != "YES" \
                    or str(fila.get("Kind", "")) not in ("group", "person", "test"):
                continue
            for _lote in range(LOTES_AGENTE):
                if gasto[clave_dia] >= tope:
                    return "agent budget reached"
                cur = int(cursores.get(chat, 0) or 0)
                nev = con.execute("SELECT seq, id FROM events WHERE event = 'message' AND chat = ? AND seq > ? "
                                  "ORDER BY seq LIMIT ?", (chat, cur, A.MAX_NUEVOS)).fetchall()
                if not nev:
                    break
                ids = [r["id"] for r in nev]
                filas_m = con.execute("SELECT %s FROM messages WHERE chat = ? AND id IN (%s) ORDER BY time"
                                      % (_cols(con), ",".join("?" * len(ids))), [chat] + ids).fetchall()
                nuevos = [_mensaje(con, r, of, g) for r in filas_m
                          if not r["deleted_time"] and r["kind"] != "reactionMessage"]
                if not nuevos:
                    cursores[chat] = int(nev[-1]["seq"])
                    continue
                t0 = min(m["time"] for m in nuevos)
                previos = con.execute("SELECT %s FROM messages WHERE chat = ? AND time < ? AND deleted_time IS NULL "
                                      "AND kind <> 'reactionMessage' ORDER BY time DESC LIMIT ?"
                                      % _cols(con), (chat, t0, A.CONTEXTO)).fetchall()
                ctx = [_mensaje(con, r, of, g) for r in reversed(previos)]
                abiertas_p = {str(p.get("MessageIDs", "")).split(",")[0]: p for p in props
                              if p.get("Chat") == chat and p.get("Type") == "question"
                              and p.get("Status") == W.ABIERTA
                              and str(p.get("MessageIDs", "")).split(",")[0] not in ya_respondidas}
                ab = []
                if abiertas_p:
                    _q = list(abiertas_p)
                    ab = [_mensaje(con, r, of, g) for r in con.execute(
                        "SELECT %s FROM messages WHERE chat = ? AND id IN (%s)" % (_cols(con), ",".join("?" * len(_q))),
                        [chat] + _q)]
                kind = str(fila.get("Kind", ""))
                obra_txt = (ofi.nombre_obra(str(fila.get("ProjectID", "") or ""), g) if kind in ("group", "test")
                            else "(a person's chat: each message belongs to the project that person is on that day)")
                try:
                    items, resp, info = (leer or A.leer)(chat, obra_txt, nuevos, ctx, ab, aj, memoria, A.hoy_txt(hoy))
                except Exception:
                    cuentas["agente_fallos"] += 1
                    break
                usd = float(info.get("usd", 0.0) or 0.0)
                gasto[clave_dia] = round(gasto[clave_dia] + usd, 5)
                usd_total += usd
                todos = {m["id"]: m for m in ab + ctx + nuevos}
                filas, vistos_lote = [], {}
                respondidas = {r["question"]: r["answer"] for r in resp}
                for it in items:
                    m0 = todos.get(it["message_ids"][0]) or {}
                    clave = (it["message_ids"][0], it["type"])
                    vistos_lote[clave] = vistos_lote.get(clave, -1) + 1
                    iid = W.item_id(chat, it["message_ids"][0],
                                    it["type"] + ("#%d" % vistos_lote[clave] if vistos_lote[clave] else ""))
                    if iid in vistos:
                        continue                # ya propuesto (y quizá decidido): no se reabre
                    vistos.add(iid)
                    estado = {"log": W.PENDIENTE, "todo": W.PENDIENTE, "doc": W.PENDIENTE,
                              "question": W.ABIERTA}.get(it["type"], W.INFO)
                    resp_por, resp_en = "", ""
                    if it["type"] == "question" and it["message_ids"][0] in respondidas:
                        a = todos.get(respondidas[it["message_ids"][0]]) or {}
                        estado, resp_por, resp_en = W.RESPONDIDA, a.get("sender", ""), a.get("local", "")
                    nueva = {
                        "ItemID": iid, "Group": g, "ProjectID": obra({"chat": chat, "time": m0.get("time"),
                                                                       "phone": m0.get("phone")}, cfg),
                        "Chat": chat, "Type": it["type"], "Status": estado, "Summary": it["summary"],
                        "Detail": {"text": it["text"], "day": it["day"] or str(m0.get("local", ""))[:10],
                                   "who": it["who"] or m0.get("sender", ""), "author_login": m0.get("login", ""),
                                   "file": m0.get("file", ""), "prompt_v": A.PROMPT_V},
                        "MessageIDs": ",".join(it["message_ids"]), "Sender": m0.get("sender", ""),
                        "SenderPhone": m0.get("phone", ""), "MessageDate": m0.get("local", ""),
                        "DueDate": it["due"], "AnsweredBy": resp_por, "AnsweredAt": resp_en, "DecidedBy": "",
                        "Updated": datetime.now(timezone.utc).isoformat(timespec="seconds")}
                    filas.append(W.fila_item(nueva))
                    props.append(nueva)          # una pregunta de este lote, abierta para el siguiente
                # una pregunta que ya estaba abierta y ahora tiene respuesta: versión nueva, respondida (una sola vez:
                # sin tocar el dict de la propuesta, que es de quien lo leyó)
                for q, a_id in respondidas.items():
                    p = abiertas_p.get(q)
                    if p and q not in ya_respondidas:
                        ya_respondidas.add(q)
                        a = todos.get(a_id) or {}
                        d = {h: p.get(h, "") for h in W.HEADERS_ITEMS}
                        d.update({"Status": W.RESPONDIDA, "AnsweredBy": a.get("sender", ""),
                                  "AnsweredAt": a.get("local", ""),
                                  "Updated": datetime.now(timezone.utc).isoformat(timespec="seconds")})
                        filas.append(W.fila_item(d))
                if filas:
                    ofi.anotar(g, filas, W.SHEET_ITEMS, W.HEADERS_ITEMS)
                    cuentas["propuestas"] += len(filas)
                cursores[chat] = int(nev[-1]["seq"])
    finally:
        con.close()
        cuentas["agente_centimos"] += int(round(usd_total * 100))
    return ""


def main(argv) -> int:
    ap = argparse.ArgumentParser()
    ap.add_argument("--carpeta", default=CARPETA)
    ap.add_argument("--gdrive", default=GDRIVE, help=".toml con [gdrive] si secrets.toml no lo trae")
    a = ap.parse_args(argv)
    try:
        c = correr(a.carpeta, gdrive=a.gdrive)
    except Exception as e:
        print("%s · no se pudo: %s" % (datetime.now().isoformat(timespec="seconds"), type(e).__name__))
        return 1
    print("%s · %s" % (datetime.now().isoformat(timespec="seconds"),
                       " | ".join("%s %d" % (k, c.get(k, 0)) for k in CUENTAS)))
    return 1 if c.get("fallos") else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
