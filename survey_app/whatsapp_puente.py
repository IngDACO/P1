# -*- coding: utf-8 -*-
"""Puente WhatsApp → COPEX (v719, etapa 1). Corre en el PC de la oficina cada 5 minutos (D3), por una tarea de Windows,
junto a la captura de `D:\\CopeX\\whatsapp` (Baileys; FUERA del repo, porque allí está la llave de la sesión).

    py -3.12 whatsapp_puente.py [--carpeta D:/CopeX/whatsapp] [--gdrive ~/gdrive_para_streamlit.toml]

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

CARPETA = os.environ.get("COPEX_WHATSAPP", r"D:\CopeX\whatsapp")
GDRIVE = os.path.join(os.path.expanduser("~"), "gdrive_para_streamlit.toml")
LOTE = 2000
CUENTAS = ("eventos", "filas", "archivos", "archivos_pendientes", "sin_grupo", "fallos", "ocupado")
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
    return {"seq": int(est.get("seq", 0) or 0), "media": list(est.get("media") or []),
            "subidos": dict(est.get("subidos") or {})}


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
        fid = dr.upload(pid, nombre, datos, mime)
        P.add_document(pid, nombre, "foto" if mime.startswith("image/") else "otro", fid,
                       subido_por="WhatsApp · %s" % (ev.get("sender") or ""))
    return fid


def correr(carpeta=CARPETA, subir=None, marcar=None, archivo=None, gdrive=GDRIVE) -> dict:
    """Una pasada (una sola a la vez: `_cerrojo`). `subir(grupo, filas)`, `marcar(grupo, valores)` y
    `archivo(grupo, pid, ruta, ev)` se pueden sustituir (el guardián lo hace); por defecto, la hoja y Drive de verdad."""
    cerrojo = _cerrojo(carpeta)
    if cerrojo is None:
        return dict(dict.fromkeys(CUENTAS, 0), ocupado=1)
    try:
        return _pasada(carpeta, subir, marcar, archivo, gdrive)
    finally:
        try:
            os.remove(cerrojo)
        except OSError:
            pass


def _pasada(carpeta, subir, marcar, archivo, gdrive) -> dict:
    from core import whatsapp as W
    subir = subir or W.subir
    marcar = marcar or W.marcar_estado
    archivo = archivo or (lambda g, p, r, e: subir_archivo(g, p, r, e, gdrive))
    cuentas = dict.fromkeys(CUENTAS, 0)
    with open(os.path.join(carpeta, "chats.json"), encoding="utf-8") as fh:
        chats = {c["name"]: c for c in json.load(fh)}
    est = leer_estado(carpeta)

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
    finally:
        con.close()

    def contexto(ev):
        t = int(ev.get("time") or 0)
        return any(t - W.CONTEXTO_MIN * 60000 <= c < t for c in claves.get(ev.get("chat"), []))

    def subir_media(ev, cfg):
        """El id de Drive, o "" si se queda pendiente (chat sin obra, o falló)."""
        pid = str(cfg.get("project") or "")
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
        except Exception:
            cuentas["fallos"] += 1
            return ""

    por_grupo = {}
    # 1) Archivos que esperaban (su chat no tenía obra, o falló la subida): si ya se puede, van con una fila nueva.
    sigue = []
    for ev in est["media"]:
        cfg = chats.get(ev.get("chat")) or {}
        fid = subir_media(ev, cfg) if cfg.get("grupo") else ""
        if fid:
            por_grupo.setdefault(cfg["grupo"], []).append(
                W.fila(ev, cfg["grupo"], cfg.get("project", ""), contexto(ev), fid))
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
        fid = ""
        if ev.get("event") == "media":
            fid = subir_media(ev, cfg)
            if not fid:
                sigue.append({k: ev.get(k) for k in ("seq", "event", "chat", "id", "target", "time", "sender",
                                                      "phone", "kind", "text", "extra", "media_path")})
        por_grupo.setdefault(grupo, []).append(W.fila(ev, grupo, cfg.get("project", ""), contexto(ev), fid))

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

    # 3) La señal de vida, en el libro de cada empresa con chats (aunque no haya nada nuevo).
    ahora = datetime.now(timezone.utc).isoformat(timespec="seconds")
    for grupo in sorted({str(c.get("grupo")) for c in chats.values() if c.get("grupo")}):
        nombres = ", ".join(n for n, c in chats.items() if c.get("grupo") == grupo)
        try:
            marcar(grupo, [ahora, _iso(captura.get("alive")), captura.get("connection", ""),
                           _iso(captura.get("since")), nombres, max(0, quedan) + len(est["media"]),
                           "" if ok else "upload failed, retrying"])
        except Exception:
            cuentas["fallos"] += 1
    guardar_estado(carpeta, est)
    return cuentas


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
