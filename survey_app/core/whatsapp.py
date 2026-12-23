"""WhatsApp → COPEX, etapa 1 (v719) y etapa 2 (v722: el agente, los chats y personas, y lo que se confirma).

La CAPTURA vive en el PC de la oficina (`C:\\CopeX\\whatsapp`, Baileys, fuera del repo: allí está la llave de la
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

# ── Etapa 2 (v722). Decisiones del usuario (01/12): E1 la obra de cada chat se elige en COPEX (y un chat de PERSONA
# va a la obra de esa persona ese día); E2 se proponen parte, To-do, plano, avisos del constructor y compromisos, y
# NADA se guarda sin Confirm; E3 solo la oficina; E4 pregunta sin respuesta > 2 h → Needs you today; E5 Sonnet 5.5
# en el puente, solo mensajes nuevos de chats de obra, y el agente PARAMETRIZADO (todo lo que decide, un ajuste).
SHEET_CHATS = "WhatsAppChats"
HEADERS_CHATS = ["Chat", "Kind", "ProjectID", "Person", "Active", "UpdatedBy", "Updated"]
SHEET_PERSONAS = "WhatsAppPeople"
HEADERS_PERSONAS = ["Phone", "Name", "Role", "Login", "Note", "UpdatedBy", "Updated"]
SHEET_AJUSTES = "WhatsAppAgent"
HEADERS_AJUSTES = ["Key", "Value", "UpdatedBy", "Updated"]
# ⚠️ Un REGISTRO como `WhatsApp`: cada cambio de una propuesta es una fila nueva y manda la ÚLTIMA de su `ItemID`
# (`propuestas`). Así ni el puente ni la pantalla buscan filas para escribir (v323: decidir dónde escribir con una
# caché corrompe datos) y queda quién decidió qué.
SHEET_ITEMS = "WhatsAppItems"
HEADERS_ITEMS = ["ItemID", "Group", "ProjectID", "Chat", "Type", "Status", "Summary", "Detail", "MessageIDs",
                 "Sender", "SenderPhone", "MessageDate", "DueDate", "AnsweredBy", "AnsweredAt", "DecidedBy", "Updated"]

TIPOS_CHAT = ("group", "person", "test", "ignore")
ROLES = ("crew", "office", "builder", "client", "other")
# Lo que propone el agente (E2). `log`, `todo` y `doc` esperan un Confirm; `question` espera respuesta; `issue` y
# `commitment` informan (y el compromiso va a «Next 7 days»).
TIPOS = ("log", "todo", "doc", "issue", "question", "commitment")
ESPERAN_CONFIRM = ("log", "todo", "doc")
PENDIENTE, ABIERTA, RESPONDIDA, INFO = "pending", "open", "answered", "info"
CONFIRMADA, DESCARTADA, VISTA = "confirmed", "dismissed", "seen"

# E5 · Los ajustes del agente, por empresa (hoja `WhatsAppAgent`, Key/Value). Lo que no esté en la hoja, de aquí.
AJUSTES_POR_DEFECTO = {
    "enabled": "YES",
    "types": ",".join(TIPOS),
    "answer_hours": "2",
    "work_from": "06:00",
    "work_to": "18:00",
    "log_format": "Install Day N\n<work done, one per line>\n\nIssues:\n<problems, or Nothing>",
    "glossary": "",
    "instructions": "",
    "model": "claude-sonnet-5-5",
    "effort": "low",
    "daily_budget_usd": "1.00",
}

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
def _estado_cached(libro: str, grupo=None):
    """⚠️ SIN cabeceras, y por eso va en `hojas.HOJAS_LECTURA` (regla v461). None = la hoja no existe. Del libro de
    `grupo` (v723), como `_registros_cached`."""
    from core import hojas
    return hojas.registros(SHEET_ESTADO, grupo=grupo)


def estado(grupo=None):
    """La fila de `WhatsAppStatus` del grupo, o None si ese grupo no tiene captura."""
    recs = _estado_cached(timeclock.sheet_id_para(SHEET_ESTADO, grupo), grupo)     # v769 · no leído ≠ «sin captura»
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
    if "budget" in str(e.get("Note", "") or "").lower():
        return t(":orange[:material/savings:] **WhatsApp**: the assistant stopped reading for today — it reached its "
                 "daily budget (Projects → WhatsApp → Assistant settings).")
    return ""


# ═════════════════════════════════════════════════════════════════════════════════════════════════
# Etapa 2 (v722) · las hojas de la oficina: chats, personas, ajustes del agente y propuestas
# ═════════════════════════════════════════════════════════════════════════════════════════════════
def _ahora_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


@st.cache_data(ttl=60, show_spinner=False)
def _registros_cached(libro: str, hoja: str, grupo=None) -> list:
    """⚠️ SIN cabeceras: las cuatro van en `hojas.HOJAS_LECTURA` (regla v461), así salen en el lote (0 llamadas más).
    v723 · se lee del libro de `grupo`: sin él, fuera de una sesión o de `tenant.como_grupo`, caía en el maestro."""
    from core import hojas
    return hojas.registros(hoja, grupo=grupo) or []


def _registros(hoja, grupo=None) -> list:
    """⚠️ v769 · WHA-01: si no se puede leer, LANZA (`LecturaFallida`). Con la lista vacía el puente «daba de alta» todos los
    chats y personas encima de lo que la oficina había decidido, y un asistente APAGADO volvía a leer y a gastar."""
    return _registros_cached(timeclock.sheet_id_para(hoja, grupo), hoja, grupo)


def invalidar() -> None:
    from core import hojas
    for h in (SHEET_CHATS, SHEET_PERSONAS, SHEET_AJUSTES, SHEET_ITEMS, SHEET_ESTADO):
        hojas.invalidar(h)
    for f in (_registros_cached, _estado_cached):
        try:
            f.clear()
        except Exception as e:
            logger.warning("whatsapp.invalidar: %s", e)


def _ultimas(recs, clave) -> dict:
    """La ÚLTIMA fila de cada clave (los registros solo crecen: manda la versión más nueva)."""
    out = {}
    for r in recs:
        k = str(r.get(clave, "") or "").strip()
        if k:
            out[k] = r
    return out


def telefono_limpio(s) -> str:
    return re.sub(r"\D", "", str(s or ""))


def ajustes(grupo=None) -> dict:
    """E5 · Los ajustes del agente de ESTA empresa: los de la hoja sobre los de fábrica (`AJUSTES_POR_DEFECTO`)."""
    a = dict(AJUSTES_POR_DEFECTO)
    for k, r in _ultimas(_registros(SHEET_AJUSTES, grupo), "Key").items():
        if k in a:
            a[k] = str(r.get("Value", "") or "")
    return a


def _nombre_llano(s) -> str:
    return re.sub(r"[\s.,;:!]+$", "", re.sub(r"\s+", " ", str(s or ""))).strip().lower()


def por_nombre(personas: dict, nombre) -> dict:
    """v723 · La persona que se llama IGUAL que el remitente, y solo si es UNA: para un mensaje SIN teléfono (los
    importados del piloto no lo traen). El nombre puede repetirse y entonces no se adivina: el teléfono es la identidad."""
    n = _nombre_llano(nombre)
    if not n:
        return {}
    iguales = [p for p in (personas or {}).values() if _nombre_llano(p.get("Name")) == n]
    return iguales[0] if len(iguales) == 1 else {}


def tipos_activos(aj) -> set:
    return {x.strip() for x in str(aj.get("types", "") or "").split(",") if x.strip() in TIPOS}


def num(v, defecto=0.0) -> float:
    try:
        return float(str(v).replace(",", ".").strip())
    except Exception:
        return defecto


def chats(grupo=None) -> list:
    return list(_ultimas(_registros(SHEET_CHATS, grupo), "Chat").values())


def chat(nombre, grupo=None) -> dict:
    return _ultimas(_registros(SHEET_CHATS, grupo), "Chat").get(str(nombre), {})


def personas(grupo=None) -> dict:
    """{teléfono: fila} de quien escribe en los chats, con su papel (crew/builder/client/other) y su usuario."""
    return {telefono_limpio(k): v for k, v in _ultimas(_registros(SHEET_PERSONAS, grupo), "Phone").items()}


def obras_de_persona(login, grupo, dia) -> list:
    """v724 · Las obras de esa persona ese día: su TABLERO primero; si no tiene, donde fichó. La usan el puente (la
    obra de un mensaje de un chat de persona, E1) y la conversación de la obra."""
    from core import route_ui, timeclock as _tc
    pids = [str(p.get("ID", "")) for p in route_ui.obras_de_mi_dia(login, grupo, dia)]
    if not pids:
        pids = [pid for (f, pid), info in _tc.obras_por_dia(grupo, dia, dia).items()
                if login in (info.get("usuarios") or [])]
    return pids


def persona_de_chats(grupo=None) -> dict:
    """{chat: usuario} de los chats de PERSONA que ya dicen de quién son."""
    return {str(c.get("Chat", "")): str(c.get("Person", "") or "") for c in chats(grupo)
            if str(c.get("Kind", "") or "") == "person" and str(c.get("Person", "") or "")}


def obra_de_chats(grupo=None) -> dict:
    """{chat: obra} de los chats de OBRA (y de prueba) que ya tienen obra en COPEX. Un chat de persona no: su obra
    depende del día."""
    return {str(c.get("Chat", "")): str(c.get("ProjectID", "") or "") for c in chats(grupo)
            if str(c.get("Kind", "") or "group") in ("group", "test") and str(c.get("ProjectID", "") or "")}


def propuestas(grupo=None) -> list:
    """La versión VIGENTE de cada propuesta (la última fila de su `ItemID`), de la más nueva a la más vieja.
    v723 · Una sin obra que vino de un chat de obra al que la oficina dio obra DESPUÉS es de esa obra (no se veía en
    ningún sitio: ni en la obra ni en «No job yet»). Se resuelve al leer; se escribe al decidir."""
    vivas = list(_ultimas(_registros(SHEET_ITEMS, grupo), "ItemID").values())
    obra_de = obra_de_chats(grupo) if any(not r.get("ProjectID") for r in vivas) else {}
    vivas = [r if r.get("ProjectID") or str(r.get("Chat", "")) not in obra_de
             else dict(r, ProjectID=obra_de[str(r.get("Chat", ""))]) for r in vivas]
    return sorted(vivas, key=lambda r: str(r.get("MessageDate", "")), reverse=True)


def detalle(r) -> dict:
    try:
        return json.loads(str(r.get("Detail", "") or "{}"))
    except Exception:
        return {}


def de_obra(pid, grupo=None) -> list:
    return [r for r in propuestas(grupo) if str(r.get("ProjectID", "")) == str(pid)]


def bandeja(grupo=None) -> list:
    """v723 · Lo que espera a la oficina, de TODAS las obras: lo que pide un Confirm, las preguntas abiertas y lo
    informativo (problemas, compromisos) que aún no tiene obra (con obra se ve en la suya)."""
    return [p for p in propuestas(grupo)
            if (p.get("Type") in ESPERAN_CONFIRM and p.get("Status") == PENDIENTE)
            or (p.get("Type") == "question" and p.get("Status") == ABIERTA)
            or (not p.get("ProjectID") and p.get("Status") == INFO)]


def esperan(grupo=None, pid=None) -> list:
    """E2 · Lo que espera un Confirm de la oficina (parte, To-do, plano)."""
    return [r for r in propuestas(grupo) if r.get("Type") in ESPERAN_CONFIRM and r.get("Status") == PENDIENTE
            and (pid is None or str(r.get("ProjectID", "")) == str(pid))]


def _a_local(valor, zona):
    """«YYYY-MM-DD HH:MM:SS» de la hoja (hora del grupo) → datetime con zona."""
    try:
        return datetime.strptime(str(valor)[:19], "%Y-%m-%d %H:%M:%S").replace(tzinfo=zona)
    except Exception:
        return None


def hora_hhmm(texto, defecto_h=6):
    """«HH:MM» → `time`; lo que no sea una hora válida (vacío, «6am», «25:00»), la hora por defecto (v723)."""
    from datetime import time
    try:
        h, m = (int(x) for x in str(texto).strip().split(":")[:2])
        return time(h, m)
    except Exception:
        return time(defecto_h, 0)


def horas_de_obra(desde, hasta, aj) -> float:
    """Horas entre `desde` y `hasta` que caen DENTRO del horario de obra (E4: la noche no cuenta)."""
    if not desde or not hasta or hasta <= desde:
        return 0.0
    # v723 · validado como HORA: «25:00» pasaba el `int()` y reventaba al construir la fecha, fuera del try
    t0, t1 = hora_hhmm(aj.get("work_from", "06:00"), 6), hora_hhmm(aj.get("work_to", "18:00"), 18)
    h0, m0, h1, m1 = t0.hour, t0.minute, t1.hour, t1.minute
    total, dia = 0.0, desde.date()
    while dia <= hasta.date():
        ini = datetime(dia.year, dia.month, dia.day, h0, m0, tzinfo=desde.tzinfo)
        fin = datetime(dia.year, dia.month, dia.day, h1, m1, tzinfo=desde.tzinfo)
        a, b = max(ini, desde), min(fin, hasta)
        if b > a:
            total += (b - a).total_seconds() / 3600
        dia += timedelta(days=1)
    return total


def sin_respuesta(grupo=None, ahora=None) -> list:
    """E4 · Preguntas del constructor (o del cliente) que nadie de la cuadrilla ha contestado en `answer_hours` horas
    DE OBRA. Cada una con `horas`."""
    from core import clock
    aj = ajustes(grupo)
    if "question" not in tipos_activos(aj):
        return []
    zona = clock._zone(grupo)
    ahora = (ahora or datetime.now(timezone.utc)).astimezone(zona)
    lim = num(aj.get("answer_hours"), 2.0)
    out = []
    for r in propuestas(grupo):
        if r.get("Type") != "question" or r.get("Status") != ABIERTA:
            continue
        h = horas_de_obra(_a_local(r.get("MessageDate"), zona), ahora, aj)
        if h >= lim:
            out.append(dict(r, horas=round(h, 1)))
    return out


def compromisos(grupo=None, desde=None, hasta=None) -> list:
    """Compromisos con fecha (E2) entre `desde` y `hasta` (dates), los no descartados."""
    from core.num import parse_date
    out = []
    for r in propuestas(grupo):
        if r.get("Type") != "commitment" or r.get("Status") in (DESCARTADA,):
            continue
        f = parse_date(r.get("DueDate"))
        if f and (desde is None or f >= desde) and (hasta is None or f <= hasta):
            out.append(dict(r, fecha=f))
    return sorted(out, key=lambda r: r["fecha"])


def item_id(chat_nombre, msg_id, tipo) -> str:
    """El mismo mensaje y el mismo tipo dan SIEMPRE el mismo ID: si el agente relee, la propuesta no se duplica."""
    import hashlib
    return "WI-" + hashlib.sha1(("%s|%s|%s" % (chat_nombre, msg_id, tipo)).encode("utf-8")).hexdigest()[:10]


def fila_item(d: dict) -> list:
    return [str(d.get(h, "") if not isinstance(d.get(h), (dict, list)) else json.dumps(d.get(h), ensure_ascii=False))
            for h in HEADERS_ITEMS]


def anotar(grupo, filas, hoja=SHEET_ITEMS, cabeceras=None) -> None:
    """Añade filas a un registro (`WhatsAppItems` por defecto): UNA escritura, en crudo, sin leer."""
    if not filas:
        return
    from core import tenant
    with tenant.como_grupo(grupo):
        ws = timeclock.get_sheet(hoja, tuple(cabeceras or HEADERS_ITEMS))
        ws.append_rows(filas, value_input_option="RAW")
    invalidar()


def decidir(item: dict, estado: str, quien: str, grupo, **cambios) -> None:
    """Una versión NUEVA de la propuesta con su estado y quién lo decidió (la oficina, E3)."""
    d = {h: item.get(h, "") for h in HEADERS_ITEMS}
    d.update(cambios)
    d.update({"Status": estado, "DecidedBy": quien, "Updated": _ahora_iso()})
    anotar(grupo, [fila_item(d)])


def vigente(item_id, grupo) -> dict:
    """La versión de AHORA de esa propuesta, leída de la hoja (no de la caché), o {} (v770, WHA-05). Lanza si no se puede leer."""
    from core import hojas, tenant
    with tenant.como_grupo(grupo):
        ws = timeclock.get_sheet(SHEET_ITEMS, tuple(HEADERS_ITEMS))
        recs = hojas.filas_para_id(ws)
    return _ultimas(recs, "ItemID").get(str(item_id), {})


def _guardar_tabla(grupo, hoja, cabeceras, clave, filas, quien) -> None:
    """Guarda una tabla de la oficina (chats, personas, ajustes) por su `clave`: lee FRESCO (v323), mezcla y escribe
    entera. Lo que la tabla no trae se conserva (el puente pudo añadir un chat o una persona mientras tanto)."""
    from core import hojas, tenant
    with tenant.como_grupo(grupo):
        ws = timeclock.get_sheet(hoja, tuple(cabeceras))
        with hojas.cerrojo(ws):
            actual = ws.get_all_values()
            cab = actual[0] if actual else list(cabeceras)
            idx = {str(f[cab.index(clave)]).strip(): f for f in actual[1:] if clave in cab and len(f) > cab.index(clave)}
            idx.pop("", None)
            for fila in filas:
                k = str(fila.get(clave, "")).strip()
                if not k:
                    continue
                # v771 · sobre la fila de AHORA: la pantalla manda solo lo que se tocó
                nueva = {**dict(zip(cab, idx.get(k) or [])), **fila, "UpdatedBy": quien, "Updated": _ahora_iso()}
                idx[k] = [str(nueva.get(h, "")) for h in cab]
            nuevas = [cab] + list(idx.values())
            # ⚠️ v769 · WHA-01: las filas que SOBRAN debajo se vacían. La tabla se compacta (una fila por clave) y, si el
            # puente había añadido otra versión, las viejas se quedaban al final… que son las que mandan: la oficina
            # guardaba, la app decía «saved» y no cambiaba nada, nunca.
            nuevas += [[""] * len(cab) for _ in range(len(actual) - len(nuevas))]
            ws.update(range_name="A1", values=nuevas, value_input_option="RAW")
    invalidar()


def guardar_chats(grupo, filas, quien) -> None:
    _guardar_tabla(grupo, SHEET_CHATS, HEADERS_CHATS, "Chat", filas, quien)


def guardar_personas(grupo, filas, quien) -> None:
    _guardar_tabla(grupo, SHEET_PERSONAS, HEADERS_PERSONAS, "Phone",
                   [dict(f, Phone=telefono_limpio(f.get("Phone"))) for f in filas], quien)


def guardar_ajustes(grupo, valores: dict, quien) -> None:
    _guardar_tabla(grupo, SHEET_AJUSTES, HEADERS_AJUSTES, "Key",
                   [{"Key": k, "Value": str(v)} for k, v in valores.items() if k in AJUSTES_POR_DEFECTO], quien)
