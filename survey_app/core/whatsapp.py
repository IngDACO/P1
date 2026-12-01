"""WhatsApp → COPEX, etapa 1 (v719).

La CAPTURA vive en el PC de la oficina (`D:\\CopeX\\whatsapp`, Baileys, fuera del repo: allí está la llave de la
sesión de WhatsApp) y SOLO lee. El PUENTE (`whatsapp_puente.py`, una tarea de Windows cada 5 min) sube lo nuevo a la
hoja `WhatsApp` del libro de la empresa y su señal de vida a `WhatsAppStatus`. Este módulo es lo común: las hojas,
lo que se TACHA antes de que nada salga del PC, y la alerta de la campana si la captura deja de dar señales.

Decisiones del usuario (01/12/2026): D1 su número de momento, solo los chats configurados en `chats.json`; D2 fotos y
PDF a la carpeta de la obra en Drive; D3 cada 5 minutos; D4 tachar contraseñas, PIN y claves, y nada más.

⚠️ La hoja `WhatsApp` es un REGISTRO de eventos (mensaje, edición, borrado, reacción, archivo), solo se le añaden filas:
el puente nunca la lee para decidir dónde escribir (cuota, v339), y si un lote se reintenta puede repetir filas, que
se reconocen por `Seq`. La app aún no la lee (etapa 2): por eso NO está en `hojas.HOJAS_LECTURA`; `WhatsAppStatus`
sí (su lector va sin cabeceras, regla v461).
"""
import json
import logging
import re
from datetime import datetime, timedelta, timezone

import streamlit as st

from core import timeclock
from core.i18n import t

logger = logging.getLogger(__name__)

SHEET = "WhatsApp"
HEADERS = ["Seq", "Group", "Date", "Chat", "ProjectID", "Event", "MessageID", "Target", "Sender", "SenderPhone",
           "Kind", "Text", "ReplyTo", "File", "Extra"]
SHEET_ESTADO = "WhatsAppStatus"
HEADERS_ESTADO = ["Updated", "CaptureAlive", "Connection", "Since", "Chats", "Pending", "Note"]

SIN_SENAL_MIN = 30          # sin noticias del PC (o de la captura) más de esto → alerta en la campana
CONTEXTO_MIN = 15           # tras hablar de una clave, lo que llega en este rato también se tacha
OCULTO = "[hidden]"

# ── D4: lo que nunca sale del PC ───────────────────────────────────────────────────────────────
# ⚠️ «code»/«código» a secas NO: un «fault code 0412» es información de obra. Sí los de ENTRAR (puerta, acceso,
# alarma, caja de llaves). «clave» solo como la clave de algo («la clave», «clave del wifi», «clave:»), no «punto
# clave»; y «pass» solo con su valor detrás («pass: X»): «I'll pass by at 1400» no es una contraseña.
_FUERTE = (r"password|passwd|pwd|contrase(?:ñ|n)a|passcode|pin|token|api[\s_-]?key|secret|otp|"
           r"(?:access|door|gate|alarm|entry|lockbox|key\s*safe)\s+code|"
           r"c(?:ó|o)digo\s+(?:de\s+(?:la\s+)?)?(?:acceso|puerta|entrada|alarma)|"
           r"(?:la|tu|su|mi|una|nueva|the)\s+clave|clave(?=\s*(?:[:=]|es\b|de\b|del\b|wifi\b|acceso\b))")
_CLAVE = re.compile(r"(?i)(?<![\w])(?:" + _FUERTE + r")(?![\w])")
# «clave: X», «la clave es X», «password is X», «pass: X»: lo de DESPUÉS del conector, aunque no lleve números.
_CLAVE_VALOR = re.compile(r"(?i)((?<![\w])(?:" + _FUERTE + r"|pass|clave)(?![\w])\s*(?:[:=]\s*|(?:es|is|was|era)\s+))"
                          r"(\S+)")
_URL = re.compile(r"(?i)(?:https?://|www\.)\S+")
_SECRETO = re.compile(r"(?<![\w-])(?:sk-[A-Za-z0-9_-]{10,}|ghp_[A-Za-z0-9]{20,}|github_pat_[A-Za-z0-9_]{20,}|"
                      r"AIza[0-9A-Za-z_-]{20,}|xox[abpr]-[A-Za-z0-9-]{10,}|"
                      r"eyJ[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{10,}\.[A-Za-z0-9_-]{5,})")
# Una ristra larga de letras Y números (una clave de API sin prefijo conocido). ⚠️ 32, no 24: con 24 se comía códigos
# largos de obra (planos, pedidos) y, en la 1ª prueba real, el nombre entero de un archivo (`[hidden].jpg`, 01/12).
_LARGO = re.compile(r"(?<![\w-])(?=[A-Za-z0-9_-]*\d)(?=[A-Za-z0-9_-]*[A-Za-z])[A-Za-z0-9_-]{32,}(?![\w-])")
# Con una clave en el mensaje (o justo antes): toda palabra de 4+ caracteres con un número.
_CON_NUMERO = re.compile(r"(?<!\S)(?=\S*\d)\S{4,}")


def menciona_clave(texto) -> bool:
    return bool(_CLAVE.search(str(texto or "")))


def tachar(texto, contexto: bool = False) -> str:
    """El texto con contraseñas, PIN y claves cambiados por «[hidden]» (D4). `contexto`: el mensaje llega justo después
    de otro que hablaba de una clave (en el piloto: «¿cómo es la clave?» y, aparte, «prueba 789456»).

    Los enlaces se dejan enteros (un enlace de Drive tiene un identificador largo y es útil en la obra)."""
    s = str(texto or "")
    if not s:
        return s
    con_clave = contexto or menciona_clave(s)
    out, pos = [], 0
    for m in list(_URL.finditer(s)) + [None]:
        tramo = s[pos:m.start()] if m else s[pos:]
        tramo = _SECRETO.sub(OCULTO, tramo)
        tramo = _LARGO.sub(OCULTO, tramo)
        tramo = _CLAVE_VALOR.sub(lambda x: x.group(1) + OCULTO, tramo)     # exige el conector: siempre
        if con_clave:
            tramo = _CON_NUMERO.sub(OCULTO, tramo)
        out.append(tramo)
        if m:
            out.append(m.group(0))
            pos = m.end()
    return "".join(out)


# ── Lo que sube el puente ──────────────────────────────────────────────────────────────────────
def fecha_local(ms, grupo=None) -> str:
    """«YYYY-MM-DD HH:MM:SS» en la hora del grupo, como el resto de la app."""
    from core import clock
    return datetime.fromtimestamp(int(ms) / 1000, clock._zone(grupo)).strftime("%Y-%m-%d %H:%M:%S")


def fila(ev: dict, grupo: str, proyecto: str, contexto: bool = False, archivo: str = "") -> list:
    """Una fila de `HEADERS` para un evento de la captura. El texto (y el nombre de un archivo) va tachado."""
    extra = ev.get("extra") or {}
    if isinstance(extra, str):
        try:
            extra = json.loads(extra or "{}")
        except Exception:
            extra = {}
    extra = dict(extra)
    if extra.get("fileName"):
        extra["fileName"] = tachar(extra["fileName"], contexto)
    texto = ev.get("text") or ""
    if ev.get("event") in ("message", "edit", "media"):
        texto = tachar(texto, contexto)
    return [str(ev.get("seq", "")), grupo, fecha_local(ev.get("time") or 0, grupo), str(ev.get("chat", "")),
            proyecto or "", str(ev.get("event", "")), str(ev.get("id", "")), str(ev.get("target", "") or ""),
            str(ev.get("sender", "") or ""), str(ev.get("phone", "") or ""), str(ev.get("kind", "") or ""), texto,
            str(ev.get("reply_to", "") or ""), archivo or "",
            json.dumps(extra, ensure_ascii=False) if extra else ""]


def subir(grupo: str, filas: list) -> None:
    """Añade las filas a `WhatsApp` en el libro de `grupo` (una escritura; `get_sheet` crea la hoja si falta)."""
    if not filas:
        return
    from core import tenant
    with tenant.como_grupo(grupo):
        ws = timeclock.get_sheet(SHEET, tuple(HEADERS))
        ws.append_rows(filas, value_input_option="RAW")


def marcar_estado(grupo: str, valores: list) -> None:
    """La señal de vida: SIEMPRE la fila 2 de `WhatsAppStatus` (sin leer la hoja para buscarla)."""
    from core import tenant
    with tenant.como_grupo(grupo):
        ws = timeclock.get_sheet(SHEET_ESTADO, tuple(HEADERS_ESTADO))
        ws.update(range_name="A2", values=[[str(v) for v in valores]], value_input_option="RAW")


# ── La alerta de la campana ────────────────────────────────────────────────────────────────────
@st.cache_data(ttl=60, show_spinner=False)
def _estado_cached(libro: str):
    """⚠️ SIN cabeceras, y por eso va en `hojas.HOJAS_LECTURA` (regla v461). None = la hoja no existe."""
    from core import hojas
    return hojas.registros(SHEET_ESTADO)


def estado(grupo=None):
    """La fila de `WhatsAppStatus` del grupo, o None si ese grupo no tiene captura."""
    try:
        recs = _estado_cached(timeclock.sheet_id_para(SHEET_ESTADO, grupo))
    except Exception as e:
        logger.warning("whatsapp: no se pudo leer %s: %s", SHEET_ESTADO, e)
        return None
    return recs[0] if recs else None


def _instante(v):
    try:
        d = datetime.fromisoformat(str(v).strip().replace("Z", "+00:00"))
        return d if d.tzinfo else d.replace(tzinfo=timezone.utc)
    except Exception:
        return None


def aviso(grupo=None, ahora=None) -> str:
    """El texto de la alerta de la campana, o "" si la captura va bien (o el grupo no tiene captura)."""
    e = estado(grupo)
    if not e:
        return ""
    from core import clock
    ahora = ahora or datetime.now(timezone.utc)
    zona = clock._zone(grupo)
    hoy = ahora.astimezone(zona).date()

    def cuando(d):
        loc = d.astimezone(zona)
        return loc.strftime("%H:%M") if loc.date() == hoy else loc.strftime("%d/%m %H:%M")

    conexion = str(e.get("Connection", "") or "").strip()
    if conexion == "logged_out":
        return t(":red[:material/link_off:] **WhatsApp** unlinked COPEX's capture: link it again on the office PC "
                 "(WhatsApp → Linked devices).")
    if conexion == "replaced":
        return t(":red[:material/link_off:] **WhatsApp**: the capture stopped because the same session was opened "
                 "somewhere else.")
    limite = ahora - timedelta(minutes=SIN_SENAL_MIN)
    puente = _instante(e.get("Updated"))
    if puente is None or puente < limite:
        return t(":orange[:material/sync_problem:] **WhatsApp**: no news from the office PC since {x} — is it on?",
                 x=cuando(puente) if puente else "—")
    viva = _instante(e.get("CaptureAlive"))
    if viva is None or viva < limite:
        return t(":orange[:material/sync_problem:] **WhatsApp**: the capture on the office PC is not running "
                 "since {x}.", x=cuando(viva) if viva else "—")
    desde = _instante(e.get("Since"))
    if conexion.startswith("closed") and desde is not None and desde < limite:
        return t(":orange[:material/sync_problem:] **WhatsApp**: the capture can't connect since {x}.",
                 x=cuando(desde))
    return ""
