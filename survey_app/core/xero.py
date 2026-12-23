# -*- coding: utf-8 -*-
"""Conexión con Xero por su API: conectar la organización y mandarle facturas (v488).

Fase 2.3-A. La 2.1 (v483) produce un CSV que alguien importa a mano; esto quita ese
paso para las facturas. El parte de horas a Xero Payroll (2.3-B) usará la misma
conexión, por eso los permisos de nómina se piden desde el principio (decisión del
usuario): así no hay que volver a autorizar cuando llegue.

## Lo que se verificó en la documentación de Xero, no de memoria
- Autorizar en `login.xero.com/identity/connect/authorize`, canjear en
  `identity.xero.com/connect/token` con Basic auth, y `GET api.xero.com/Connections`
  (filtrable por `authEventId`) para saber qué organización se autorizó.
- ⚠️ Una app creada desde marzo de 2026 **solo** tiene los scopes GRANULARES: las
  facturas son `accounting.invoices`, no `accounting.transactions` (que la
  especificación OpenAPI todavía lista).
- El token de acceso dura 30 min; el de refresco **rota en cada uso** y caduca a los
  60 días sin usarse.
- `PUT /Invoices` crea (no actualiza) y acepta `Idempotency-Key`; el enlace directo a
  una factura necesita el `ShortCode` de la organización.

## Dónde viven los tokens, y por qué ahí
En la pestaña **`XeroConnections` del libro MAESTRO**, cifrados con Fernet
(`XERO_TOKEN_KEY`). ⚠️ No en columnas de `Groups`: esa hoja se lee en CADA pantalla y
se cachea para todos (v339), y el token rota cada media hora de uso — cada rotación
invalidaría la caché de medio mundo. Y un token no tiene nada que hacer en una caché
compartida. Esta pestaña se lee FRESCA y solo cuando se usa Xero.
"""
import base64
import datetime as _dt
import hashlib
import hmac
import json
import logging
import re as _re
import secrets as _aleatorio
import threading
import time
from urllib.parse import quote, urlencode

import streamlit as st

from core import clock, columnas, sin_cortes, timeclock
from core.i18n import t
from core.num import col_letter as _col_letter, num as _num, parse_date as _parse_date
from core.fallos import LecturaFallida

logger = logging.getLogger(__name__)

AUTH_URL = "https://login.xero.com/identity/connect/authorize"
TOKEN_URL = "https://identity.xero.com/connect/token"
CONNECTIONS_URL = "https://api.xero.com/Connections"
API_URL = "https://api.xero.com/api.xro/2.0"
PAYROLL_URL = "https://api.xero.com/payroll.xro/1.0"     # Payroll AU (v490)
_RE_FECHA = _re.compile(r"/Date\((-?\d+)")     # el formato de fecha de Xero

SCOPES = ("offline_access",
          "accounting.invoices", "accounting.payments", "accounting.contacts",
          "accounting.settings",
          "payroll.employees", "payroll.timesheets", "payroll.settings")

SHEET = "XeroConnections"
HEADERS = ["Group", "TenantID", "TenantName", "ShortCode", "ConnectionID",
           "TokenEnc", "Status", "ConnectedBy", "ConnectedAt", "RefreshedAt"]
CONECTADA, CADUCADA = "connected", "expired"
# ⚠️ v704 · H21 del ciclo 7: el acceso se renueva bien pero Xero ya no deja entrar en ESA organización (la demo se
# reinicia cada 28 días, o quitaron a COPEX en Xero). Antes la pantalla seguía «Connected… since» en verde.
RECONECTAR = "reconnect"

# Cómo llegan las facturas a Xero. El dato es el CÓDIGO de Xero; la etiqueta se
# traduce al pintar (v442: traducir la opción dejaría la comparación muerta).
BORRADOR, APROBADA = "DRAFT", "AUTHORISED"
ESTADOS_ENVIO = (BORRADOR, APROBADA)
_VIVAS = {"DRAFT", "SUBMITTED", "AUTHORISED", "PAID"}   # DELETED/VOIDED no cuentan
# ⚠️ Un pago en Xero solo se aplica a una factura APROBADA (o ya pagada). Una en
# borrador tiene AmountPaid = 0, así que sincronizar desde ella pondría a cero un cobro
# real apuntado en COPEX: por eso el cobrado solo se lee de estas dos.
_COBRABLES = {"AUTHORISED", "PAID"}
_SIN_COBRO = {"DRAFT", "SUBMITTED"}                     # todavía no pueden recibir pagos
_MUERTAS = {"VOIDED", "DELETED"}                        # ya no existen para Xero
_POR_CONSULTA = 40                  # IDs por GET: 40 × 37 caracteres cabe de sobra en la URL

_SECRETOS = ("XERO_CLIENT_ID", "XERO_CLIENT_SECRET", "XERO_TOKEN_KEY")
_STATE_MAX_S = 30 * 60          # un login con MFA puede tardar; más no hace falta
_TIMEOUT = 30
_POR_LOTE = 50                  # tope recomendado por Xero por petición
_CUPO_MIN = 55                  # Xero: 60 llamadas/min por organización; margen de 5
_ESPERA_429 = 20                # un 429 con espera corta se reintenta UNA vez


def _norm(s) -> str:
    return str(s or "").strip().casefold()


# ─────────────────────────────────────────────────────────────────────────────
# Configuración (Secrets)
# ─────────────────────────────────────────────────────────────────────────────
def _secret(nombre: str) -> str:
    try:
        return str(st.secrets.get(nombre, "") or "").strip()
    except Exception:
        return ""


def redirect_uri() -> str:
    """La dirección a la que Xero devuelve al usuario.

    ⚠️ Xero la compara CARÁCTER A CARÁCTER con la registrada en su app (sin
    comodines), así que la pantalla enseña esta cadena exacta para copiarla.
    """
    propia = _secret("XERO_REDIRECT_URI")
    if propia:
        return propia
    base = _secret("APP_URL").rstrip("/")
    return f"{base}/" if base else ""


def configuracion() -> dict:
    """{ok, faltan:[secret], problemas:[texto], redirect}. No llama a nadie."""
    faltan = [n for n in _SECRETOS if not _secret(n)]
    if not redirect_uri():
        faltan.append("XERO_REDIRECT_URI")
    problemas = []
    if _secret("XERO_TOKEN_KEY"):
        try:
            _fernet()
        except ImportError:
            problemas.append(t("The «cryptography» package is not installed."))
        except Exception:
            problemas.append(t("XERO_TOKEN_KEY is not a valid key: generate it with "
                               "Fernet.generate_key()."))
    return {"ok": not faltan and not problemas, "faltan": faltan,
            "problemas": problemas, "redirect": redirect_uri()}


# ─────────────────────────────────────────────────────────────────────────────
# Cifrado del token y firma del «state»
# ─────────────────────────────────────────────────────────────────────────────
def _fernet():
    from cryptography.fernet import Fernet
    return Fernet(_secret("XERO_TOKEN_KEY").encode())


def _cifra(paquete: dict) -> str:
    return _fernet().encrypt(json.dumps(paquete).encode()).decode()


def _descifra(texto: str):
    """El paquete del token, o None si no se puede leer (clave cambiada, dato roto)."""
    try:
        return json.loads(_fernet().decrypt(str(texto or "").encode()).decode())
    except Exception as e:
        logger.warning("xero: token ilegible (%s)", type(e).__name__)
        return None


def _b64(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).decode().rstrip("=")


def _unb64(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def _clave_state() -> bytes:
    # Derivada, no la clave de cifrado tal cual: una clave, un propósito.
    return hashlib.sha256(b"copex-xero-state|" + _secret("XERO_TOKEN_KEY").encode()).digest()


def firma_state(grupo: str, usuario: str, ahora=None) -> str:
    """El `state` de OAuth: empresa + usuario + hora, FIRMADO.

    ⚠️ La sesión de Streamlit NO sobrevive a la vuelta desde Xero (llega en una
    pestaña nueva), así que no se puede guardar nada en `session_state` para
    comprobarlo después. La firma permite verificar sin guardar: nadie puede
    fabricar un `state` para la empresa o el usuario de otro.
    """
    carga = json.dumps({"g": str(grupo or ""), "u": str(usuario or ""),
                        "ts": int(ahora if ahora is not None else time.time()),
                        "n": _aleatorio.token_urlsafe(8)},
                       separators=(",", ":")).encode()
    firma = hmac.new(_clave_state(), carga, hashlib.sha256).digest()
    return f"{_b64(carga)}.{_b64(firma)}"


def verifica_state(state: str, ahora=None) -> tuple:
    """(datos, motivo). `motivo` es "" si vale, "firma" o "caducado"."""
    try:
        a, b = str(state or "").split(".", 1)
        carga, firma = _unb64(a), _unb64(b)
    except Exception:
        return None, "firma"
    esperada = hmac.new(_clave_state(), carga, hashlib.sha256).digest()
    if not hmac.compare_digest(esperada, firma):
        return None, "firma"
    try:
        datos = json.loads(carga)
        edad = (ahora if ahora is not None else time.time()) - int(datos.get("ts", 0))
    except Exception:
        return None, "firma"
    if edad < -60 or edad > _STATE_MAX_S:
        return None, "caducado"
    return datos, ""


def url_autorizacion(grupo: str, usuario: str) -> str:
    # ⚠️ `quote`, no `quote_plus`: los scopes van separados por espacio y se envían
    # como %20, que es lo que dice la especificación de OAuth.
    return AUTH_URL + "?" + urlencode({
        "response_type": "code",
        "client_id": _secret("XERO_CLIENT_ID"),
        "redirect_uri": redirect_uri(),
        "scope": " ".join(SCOPES),
        "state": firma_state(grupo, usuario),
    }, quote_via=quote)


def de_fecha(valor):
    """`/Date(ms+0000)/` o `YYYY-MM-DD` → date (o None). Xero devuelve el primero.

    ⚠️ Una sola definición: nació en `xero_nomina` (v490) para las fechas del parte y la
    necesita también el cobrado de una factura. Dos parsers de la misma fecha es como
    empiezan las divergencias de v323.
    """
    m = _RE_FECHA.search(str(valor or ""))
    if m:
        return _dt.datetime.fromtimestamp(int(m.group(1)) / 1000, _dt.timezone.utc).date()
    return _parse_date(valor)


def url_factura(short_code: str, invoice_id: str) -> str:
    """Enlace directo a la factura en Xero (formato del servidor MCP oficial de Xero)."""
    if short_code:
        return f"https://go.xero.com/app/{short_code}/invoicing/view/{invoice_id}"
    return f"https://go.xero.com/AccountsReceivable/View.aspx?InvoiceID={invoice_id}"


# ─────────────────────────────────────────────────────────────────────────────
# HTTP
# ─────────────────────────────────────────────────────────────────────────────
def _http(metodo: str, url: str, **kw):
    """Único punto de salida a Internet: los guardianes lo sustituyen."""
    import requests
    kw.setdefault("timeout", _TIMEOUT)
    if str(metodo).upper() not in ("GET", "HEAD"):
        sin_cortes.marcar()                  # v770 · lo que se manda a Xero se apunta aquí después: no se corta en medio
    return requests.request(metodo, url, **kw)


def _json(resp):
    try:
        return resp.json()
    except Exception:
        return {}


def mensajes_error(js) -> list:
    """Los mensajes legibles de una respuesta de error de Xero, sin repetir."""
    out = []
    if isinstance(js, dict):
        for el in js.get("Elements") or []:
            for v in (el or {}).get("ValidationErrors") or []:
                if (v or {}).get("Message"):
                    out.append(str(v["Message"]))
        # ⚠️ v490 · Payroll AU devuelve los errores DENTRO de cada objeto de la lista
        # (`Timesheets[i].ValidationErrors`, `LeaveApplications[i].ValidationErrors`),
        # no en `Elements`. Sin mirar ahí, el aviso diría solo «A validation exception
        # occurred» y nadie sabría qué arreglar.
        for v in js.values():
            if isinstance(v, list):
                for el in v:
                    for ve in (el or {}).get("ValidationErrors") or [] if isinstance(el, dict) else []:
                        if (ve or {}).get("Message"):
                            out.append(str(ve["Message"]))
        for k in ("Message", "Detail", "detail", "title", "error_description", "error"):
            if not out and js.get(k):
                out.append(str(js[k]))
    return list(dict.fromkeys(out))


def _pide_token(datos: dict) -> tuple:
    """(ok, json | código de error). ⚠️ Nunca registra el token ni la respuesta."""
    basic = base64.b64encode(
        f"{_secret('XERO_CLIENT_ID')}:{_secret('XERO_CLIENT_SECRET')}".encode()).decode()
    try:
        r = _http("POST", TOKEN_URL, data=datos,
                  headers={"Authorization": f"Basic {basic}",
                           "Accept": "application/json"})
    except Exception as e:
        logger.warning("xero: no se pudo contactar el servidor de tokens: %s",
                       type(e).__name__)
        return False, "red"
    js = _json(r)
    if r.status_code != 200 or not isinstance(js, dict) or not js.get("access_token"):
        return False, str((js or {}).get("error") or f"HTTP {r.status_code}")
    return True, js


def _paquete(js: dict, previo: dict = None) -> dict:
    return {"a": js["access_token"],
            "r": js.get("refresh_token") or (previo or {}).get("r", ""),
            "e": int(time.time()) + int(js.get("expires_in") or 1800) - 60}


def _claims(jwt: str) -> dict:
    """El cuerpo del token de acceso, SIN verificar la firma: viene directo del
    servidor de tokens por TLS, y solo se lee el id del evento de autorización."""
    try:
        return json.loads(_unb64(str(jwt).split(".")[1]))
    except Exception:
        return {}


# ─────────────────────────────────────────────────────────────────────────────
# La pestaña de conexiones
# ─────────────────────────────────────────────────────────────────────────────
def _ws(crear: bool = True):
    """La pestaña. Con `crear=False` devuelve None si aún no existe.

    ⚠️ Un lector de PANTALLA no puede crearla: `get_sheet` crea la hoja que no
    encuentra, y un «lector que escribe» es la regla de v145. Solo la primera
    conexión la crea.
    """
    if crear:
        return timeclock.get_sheet(SHEET, tuple(HEADERS))
    sid = timeclock.sheet_id_para(SHEET)
    hojas, _cab = timeclock._libro(sid)
    return hojas.get(timeclock.titulo_real(SHEET, sid).strip().lower())


def _leer(ws) -> tuple:
    """(cabecera canónica, [(nº de fila, dict)]) leídos FRESCOS."""
    vals = ws.get_all_values() or []
    cab = [columnas.canon(h) for h in (vals[0] if vals else HEADERS)]
    filas = [(i, {h: (fila[j] if j < len(fila) else "") for j, h in enumerate(cab)})
             for i, fila in enumerate(vals[1:], start=2)]
    return cab, filas


def _escribe(ws, n: int, cab: list, campos: dict):
    """Escribe los campos de UNA fila por el nombre de su columna, en 1 llamada."""
    rangos = [{"range": f"{_col_letter(cab.index(k) + 1)}{n}", "values": [[str(v)]]}
              for k, v in campos.items() if k in cab]
    if rangos:
        ws.batch_update(rangos, value_input_option="RAW")


def _invalida():
    try:
        _estados_cached.clear()
    except Exception:
        pass


@st.cache_data(ttl=300, show_spinner=False)
def _estados_cached(libro: str) -> list:
    """Las conexiones SIN el token: lo que la pantalla necesita para pintar.

    ⚠️ El token no entra nunca en esta caché (se comparte por proceso). Y el
    parámetro NO empieza por «_»: Streamlit lo dejaría fuera de la clave (v378).
    """
    ws = _ws(crear=False)
    if ws is None:
        return []
    _cab, filas = _leer(ws)
    return [{k: v for k, v in r.items() if k != "TokenEnc"} | {"_con_token": bool(r.get("TokenEnc"))}
            for _n, r in filas]


def estado(grupo: str) -> dict:
    """{conectada, estado, tenant, short_code, por, desde} de la empresa. Cacheado."""
    vacio = {"conectada": False, "estado": "", "tenant": "", "tenant_id": "",
             "short_code": "", "por": "", "desde": ""}
    if not configuracion()["ok"]:
        return vacio
    try:
        filas = _estados_cached(timeclock.sheet_id_para(SHEET))
    except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
        raise
    except Exception as e:
        logger.warning("xero: no se pudo leer el estado de la conexión: %s", e)
        return vacio
    for r in filas:
        if _norm(r.get("Group")) == _norm(grupo):
            est = str(r.get("Status", "") or "")
            return {"conectada": est == CONECTADA and r.get("_con_token", False),
                    "estado": est, "tenant": r.get("TenantName", ""),
                    "tenant_id": r.get("TenantID", ""),
                    "short_code": r.get("ShortCode", ""),
                    "por": r.get("ConnectedBy", ""), "desde": r.get("ConnectedAt", "")}
    return vacio


# ─────────────────────────────────────────────────────────────────────────────
# Token vigente (con refresco y rotación)
# ─────────────────────────────────────────────────────────────────────────────
_CERROJO = threading.Lock()
_CERROJOS = {}
_PENDIENTES = {}        # token ya rotado en Xero que no se pudo guardar en la hoja
# Token vigente en memoria del proceso: sin esto, CADA llamada a la API releería la
# hoja (una factura son 3-5 llamadas) contra el techo de 60 lecturas/min de la única
# cuenta de servicio. Caduca con el propio token y se tira al desconectar o con un 401.
_VIVOS = {}


def _cerrojo(grupo: str):
    """Uno por empresa, reentrante.

    ⚠️ El token de refresco ROTA en cada uso. Dos sesiones refrescando a la vez
    usarían el mismo token viejo y una de las dos rotaciones se perdería. El
    cerrojo serializa: la segunda relee la hoja y encuentra el token nuevo.
    """
    with _CERROJO:
        return _CERROJOS.setdefault(_norm(grupo), threading.RLock())


def _token(grupo: str, forzar: bool = False) -> tuple:
    """(ok, {access, tenant_id, short_code} | mensaje)."""
    with _cerrojo(grupo):
        memo = _VIVOS.get(_norm(grupo))
        if memo and not forzar and memo["e"] > time.time():
            return True, dict(memo["vivo"], access=memo["a"])
        _VIVOS.pop(_norm(grupo), None)
        try:
            ws = _ws(crear=False)
            if ws is None:
                return False, t("This company is not connected to Xero.")
            cab, filas = _leer(ws)
        except Exception as e:
            logger.warning("xero: lectura de la conexión falló: %s", e)
            return False, t("The Xero connection could not be read. Try again.")
        n, fila = next(((i, r) for i, r in filas if _norm(r.get("Group")) == _norm(grupo)),
                       (None, {}))
        if n is None or not fila.get("TokenEnc") or not fila.get("TenantID"):
            return False, t("This company is not connected to Xero.")
        # v704 · H21: marcada «reconnect», no se usa (renovar el acceso la volvería a poner «connected» en la hoja sin
        # que la organización hubiera vuelto); solo `completar_conexion` la recupera
        if str(fila.get("Status", "") or "") == RECONECTAR:
            return False, aviso_reconectar()

        paquete = _PENDIENTES.get(_norm(grupo)) or _descifra(fila["TokenEnc"])
        if paquete is None:
            return False, t("The saved Xero connection cannot be read (did XERO_TOKEN_KEY "
                            "change?). Connect again.")
        vivo = {"tenant_id": fila["TenantID"], "short_code": fila.get("ShortCode", "")}

        if not forzar and not _PENDIENTES.get(_norm(grupo)) and paquete.get("e", 0) > time.time():
            _VIVOS[_norm(grupo)] = {"vivo": vivo, "a": paquete["a"], "e": paquete["e"]}
            return True, dict(vivo, access=paquete["a"])

        if forzar or paquete.get("e", 0) <= time.time():
            ok, js = _pide_token({"grant_type": "refresh_token",
                                  "refresh_token": paquete.get("r", "")})
            if not ok:
                if js == "invalid_grant":
                    try:
                        _escribe(ws, n, cab, {"Status": CADUCADA})
                    except Exception as e:
                        logger.error("xero: no se pudo marcar la conexión caducada: %s", e)
                    _PENDIENTES.pop(_norm(grupo), None)
                    _invalida()
                    return False, t("The Xero connection expired (unused for 60 days, or "
                                    "revoked in Xero). Connect again.")
                return False, t("Xero did not renew the access ({e}). Try again.", e=js)
            paquete = _paquete(js, paquete)

        try:
            _escribe(ws, n, cab, {"TokenEnc": _cifra(paquete), "Status": CONECTADA,
                                  "RefreshedAt": clock.now().strftime("%Y-%m-%d %H:%M:%S")})
            _PENDIENTES.pop(_norm(grupo), None)
        except Exception as e:
            # ⚠️ El token YA rotó en Xero: el viejo de la hoja deja de valer en 30 min.
            # Se guarda en memoria y se reintenta en la próxima llamada, en vez de
            # perder la conexión por un fallo de escritura puntual.
            _PENDIENTES[_norm(grupo)] = paquete
            logger.error("xero: token renovado pero NO guardado (%s); se reintentará", e)
        _invalida()
        _VIVOS[_norm(grupo)] = {"vivo": vivo, "a": paquete["a"], "e": paquete["e"]}
        return True, dict(vivo, access=paquete["a"])


_LLAMADAS = {}
_CERROJO_CUPO = threading.Lock()


def _espera_cupo(tenant_id: str, ahora=None):
    """Segundos a esperar para no pasar de `_CUPO_MIN` llamadas en 60 s a ESA
    organización, y apunta la llamada. Función separada para poder probarla.

    ⚠️ v490 · El parte de un equipo son ~4 llamadas por persona: con 15 personas ya
    se pasa de 60/min y Xero responde 429 a mitad del envío, dejando a unos con parte
    y a otros sin él. Esperar un poco es mejor que un envío a medias.
    """
    ahora = time.time() if ahora is None else ahora
    with _CERROJO_CUPO:
        marcas = [m for m in _LLAMADAS.get(tenant_id, []) if ahora - m < 60]
        espera = 0.0
        if len(marcas) >= _CUPO_MIN:
            espera = max(0.0, 60 - (ahora - marcas[0]) + 0.1)
        marcas.append(ahora + espera)
        _LLAMADAS[tenant_id] = marcas
        return espera


def _api(grupo: str, metodo: str, ruta: str, *, params=None, cuerpo=None,
         cabeceras=None, base: str = API_URL) -> tuple:
    """(status, json, cabeceras). status 0 = no se llegó a llamar (mensaje en json)."""
    ok, tok = _token(grupo)
    if not ok:
        return 0, {"Message": tok}, {}
    r = None
    refrescado = esperado = False
    while True:
        h = {"Authorization": f"Bearer {tok['access']}", "xero-tenant-id": tok["tenant_id"],
             "Accept": "application/json"}
        h.update(cabeceras or {})
        pausa = _espera_cupo(tok["tenant_id"])
        if pausa:
            time.sleep(pausa)
        try:
            r = _http(metodo, base + ruta, params=params, json=cuerpo, headers=h)
        except Exception as e:
            logger.warning("xero: %s %s falló: %s", metodo, ruta, type(e).__name__)
            return 0, {"Message": t("Xero could not be reached. Try again.")}, {}
        # ⚠️ Un 401 con un token que creíamos vigente (revocado antes de tiempo): se
        # fuerza UN refresco y se reintenta una vez; dos 401 seguidos ya son reales.
        if r.status_code == 401 and not refrescado:
            refrescado = True
            ok, tok = _token(grupo, forzar=True)
            if not ok:
                return 0, {"Message": tok}, {}
            continue
        # ⚠️ Un 429 con una espera CORTA se reintenta una vez; con una larga se devuelve
        # (colgar la pantalla un minuto sin decir nada es peor que un aviso).
        if r.status_code == 429 and not esperado:
            try:
                segundos = float(dict(getattr(r, "headers", {}) or {}).get("Retry-After") or 0)
            except (TypeError, ValueError):
                segundos = 0
            if 0 < segundos <= _ESPERA_429:
                esperado = True
                time.sleep(segundos)
                continue
        break
    # ⚠️ v704 · H21 del ciclo 7: un 401 con el acceso RECIÉN renovado (o un 403) puede ser que la organización ya no
    # esté conectada. Se pregunta a Xero; si no está, la conexión queda «reconnect» y el aviso dice por qué (antes:
    # «AuthenticationUnsuccessful» y la pantalla en verde). Si sigue, es un permiso de esa parte (p. ej. la nómina).
    if (r.status_code == 401 and refrescado) or r.status_code == 403:
        if _organizacion_sigue(tok) is False:
            _marcar_estado(grupo, RECONECTAR)
            return 0, {"Message": aviso_reconectar(), "_reconectar": True}, {}
    return r.status_code, _json(r), dict(getattr(r, "headers", {}) or {})


def aviso_reconectar() -> str:
    """Lo que se dice cuando Xero ya no acepta la conexión (v704 · H21): la causa en palabras y qué hacer."""
    return t("Xero no longer accepts this connection: the organisation was reset or removed there (a Xero demo "
             "company resets every 28 days), or COPEX's access was removed in Xero. Reconnect it in Finance → "
             "Accounting.")


def _organizacion_sigue(tok: dict):
    """¿Sigue la organización entre las conexiones de este acceso? True / False / None (no se pudo saber).

    `GET /Connections` lista las organizaciones que este acceso puede usar: si la de COPEX ya no está, ningún
    reintento la va a devolver. Un 401 aquí también es False (el acceso no vale para nada)."""
    try:
        r = _http("GET", CONNECTIONS_URL, headers={"Authorization": f"Bearer {tok['access']}",
                                                   "Accept": "application/json"})
    except Exception as e:
        logger.warning("xero: GET /Connections falló: %s", type(e).__name__)
        return None
    if r.status_code == 401:
        return False
    if r.status_code != 200:
        return None
    js = _json(r)
    return any(str((c or {}).get("tenantId", "")) == str(tok.get("tenant_id", "")) for c in (js or [])
               if isinstance(c, dict))


def _marcar_estado(grupo: str, estado: str) -> None:
    """Apunta el estado de la conexión de la empresa (v704 · H21: «reconnect»). Nunca lanza."""
    try:
        ws = _ws(crear=False)
        if ws is not None:
            cab, filas = _leer(ws)
            n = next((i for i, r in filas if _norm(r.get("Group")) == _norm(grupo)), None)
            if n is not None:
                _escribe(ws, n, cab, {"Status": estado})
    except Exception as e:
        logger.error("xero: no se pudo marcar la conexión como %s: %s", estado, e)
    _VIVOS.pop(_norm(grupo), None)
    _invalida()


# ─────────────────────────────────────────────────────────────────────────────
# Conectar y desconectar
# ─────────────────────────────────────────────────────────────────────────────
def completar_conexion(grupo: str, usuario: str, code: str, state: str) -> tuple:
    """Canjea el código de la vuelta desde Xero. (ok, mensaje, avisos)."""
    datos, motivo = verifica_state(state)
    if datos is None:
        if motivo == "caducado":
            return False, t("The Xero link expired before it was used. Connect again."), []
        return False, t("That Xero authorisation could not be verified. Connect again "
                        "from Finance → Accounting."), []
    if _norm(datos.get("g")) != _norm(grupo) or _norm(datos.get("u")) != _norm(usuario):
        return False, t("That Xero authorisation was started by another user or company. "
                        "Connect again from your own session."), []

    ok, js = _pide_token({"grant_type": "authorization_code", "code": code,
                          "redirect_uri": redirect_uri()})
    if not ok:
        if js == "red":
            return False, t("Xero could not be reached. Try again."), []
        return False, t("Xero did not accept the authorisation ({e}). Connect again.",
                        e=js), []
    paquete = _paquete(js)

    # ⚠️ Con el id del evento, Xero devuelve SOLO las organizaciones de esta
    # autorización. Sin él devolvería todas las del usuario, así que se toma la más
    # reciente.
    evento = _claims(paquete["a"]).get("authentication_event_id", "")
    try:
        r = _http("GET", CONNECTIONS_URL, params={"authEventId": evento} if evento else None,
                  headers={"Authorization": f"Bearer {paquete['a']}",
                           "Accept": "application/json"})
        conexiones = _json(r) if r.status_code == 200 else []
    except Exception as e:
        logger.warning("xero: lectura de conexiones falló: %s", type(e).__name__)
        conexiones = []
    orgs = [c for c in (conexiones if isinstance(conexiones, list) else [])
            if str(c.get("tenantType", "")).upper() == "ORGANISATION"]
    if not orgs:
        return False, t("Xero did not return any organisation for this authorisation."), []
    orgs.sort(key=lambda c: str(c.get("updatedDateUtc") or c.get("createdDateUtc") or ""),
              reverse=True)
    elegida = orgs[0]
    avisos = []
    if len(orgs) > 1:
        avisos.append(t("Several organisations were authorised; COPEX uses «{o}». Remove "
                        "the others in Xero if you do not need them.",
                        o=elegida.get("tenantName", "")))

    corto = ""
    try:
        r2 = _http("GET", API_URL + "/Organisation",
                   headers={"Authorization": f"Bearer {paquete['a']}",
                            "xero-tenant-id": elegida["tenantId"],
                            "Accept": "application/json"})
        if r2.status_code == 200:
            corto = str(((_json(r2).get("Organisations") or [{}])[0]).get("ShortCode") or "")
    except Exception as e:
        logger.warning("xero: no se pudo leer la organización: %s", type(e).__name__)
    if not corto:
        avisos.append(t("Xero did not give the organisation code; «Open in Xero» links "
                        "will go to Xero's home instead of the invoice."))

    try:
        ws = _ws(crear=True)
        from core import hojas
        with hojas.cerrojo(ws):                  # v773 · dos conectando a la vez: una fila por empresa, no dos
            cab, filas = _leer(ws)
            n, previa = next(((i, x) for i, x in filas if _norm(x.get("Group")) == _norm(grupo)),
                             (None, {}))
            campos = {"Group": grupo, "TenantID": elegida.get("tenantId", ""),
                      "TenantName": elegida.get("tenantName", ""), "ShortCode": corto,
                      "ConnectionID": elegida.get("id", ""), "TokenEnc": _cifra(paquete),
                      "Status": CONECTADA, "ConnectedBy": usuario,
                      "ConnectedAt": clock.now().strftime("%Y-%m-%d %H:%M:%S"),
                      "RefreshedAt": ""}
            if n is None:
                ws.append_row([str(campos.get(h, "")) for h in HEADERS],
                              value_input_option="RAW")
            else:
                _escribe(ws, n, cab, campos)
    except Exception as e:
        logger.error("xero: conexión autorizada pero NO guardada: %s", e)
        return False, t("Xero authorised the connection but it could not be saved. "
                        "Connect again."), avisos
    _PENDIENTES.pop(_norm(grupo), None)
    _VIVOS.pop(_norm(grupo), None)
    _invalida()

    if any(_norm(x.get("Group")) != _norm(grupo) and str(x.get("TenantID", "") or "") == str(elegida.get("tenantId", ""))
           for _i, x in filas):
        avisos.append(t("Another company in COPEX is connected to this same Xero organisation: both number their invoices "
                        "from 0001, so their numbers will clash there. Use one organisation for each company."))

    # ⚠️ v783 · si Xero ya había dicho que la de antes no existe («reconnect»: una demo reiniciada, o COPEX quitado
    # allí), no queda nada que quitar: el aviso mandaba a buscar una que no está, y con el mismo nombre que la nueva
    viejo = str(previa.get("ConnectionID", "") or "")
    if (viejo and viejo != elegida.get("id") and previa.get("TenantID") != elegida.get("tenantId")
            and str(previa.get("Status", "") or "") != RECONECTAR):
        avisos.append(t("The previous organisation «{o}» may still list COPEX as a connected "
                        "app in Xero; remove it there if it is no longer used.",
                        o=previa.get("TenantName", "")))
    return True, t("Connected to Xero: {o}.", o=elegida.get("tenantName", "")), avisos


def desconectar(grupo: str) -> tuple:
    """Quita la conexión en Xero y la borra aquí. (ok, mensaje)."""
    with _cerrojo(grupo):
        aviso = ""
        ok, tok = _token(grupo)
        try:
            ws = _ws(crear=False)
            cab, filas = _leer(ws) if ws is not None else (HEADERS, [])
        except Exception as e:
            logger.warning("xero: lectura para desconectar falló: %s", e)
            return False, t("The Xero connection could not be read. Try again.")
        n, fila = next(((i, r) for i, r in filas if _norm(r.get("Group")) == _norm(grupo)),
                       (None, {}))
        if n is None:
            return True, t("This company was not connected to Xero.")
        # ⚠️ Primero en Xero, después aquí: al revés, un fallo a mitad dejaría a COPEX
        # conectada en Xero sin forma de quitarlo desde la app.
        cid = str(fila.get("ConnectionID", "") or "")
        if ok and cid:
            try:
                r = _http("DELETE", f"{CONNECTIONS_URL}/{cid}",
                          headers={"Authorization": f"Bearer {tok['access']}"})
                if r.status_code not in (200, 204, 404):
                    aviso = t("Xero did not confirm it; remove COPEX in Xero → Settings → "
                              "Connected apps too.")
            except Exception as e:
                logger.warning("xero: DELETE de la conexión falló: %s", type(e).__name__)
                aviso = t("Xero could not be reached; remove COPEX in Xero → Settings → "
                          "Connected apps too.")
        elif cid:
            aviso = t("The connection had already lapsed; remove COPEX in Xero → Settings → "
                      "Connected apps if it is still listed.")
        try:
            _escribe(ws, n, cab, {h: "" for h in HEADERS if h != "Group"})
        except Exception as e:
            logger.error("xero: no se pudo borrar la conexión local: %s", e)
            return False, t("The connection could not be removed here. Try again.")
        _PENDIENTES.pop(_norm(grupo), None)
        _VIVOS.pop(_norm(grupo), None)
        _invalida()
        return True, " ".join(x for x in (t("Xero disconnected."), aviso) if x)


# ─────────────────────────────────────────────────────────────────────────────
# Facturas
# ─────────────────────────────────────────────────────────────────────────────
def xid_de(f: dict, grupo: str = "", tenant: str = None) -> str:
    """El InvoiceID de esa factura en la organización CONECTADA, o "" si no está en ella.

    ⚠️ v773 · XER-03: la factura guardaba el ID y no de qué organización era. Tras probar con la Demo Company y conectar la
    real (o al reiniciarse la demo, cada 28 días), COPEX decía «Every invoice is already in Xero», y en la contabilidad no
    había ninguna; mandarla contestaba «It is already in Xero». Las de antes de v773 no lo dicen: se dan por buenas, y si
    allí no están, «Bring payments» deja mandarlas otra vez."""
    xid = str((f or {}).get("XeroInvoiceID", "") or "").strip()
    suya = str((f or {}).get("XeroTenantID", "") or "").strip()
    if not xid or not suya:
        return xid
    hoy = str(estado(grupo or str((f or {}).get("Group", ""))).get("tenant_id", "") if tenant is None else tenant or "").strip()
    return "" if hoy and hoy != suya else xid


def estado_envio(grupo: str) -> str:
    """Borrador o aprobada, según los ajustes contables de la empresa."""
    from core import contable
    v = str(contable.mapa(grupo).get("xero_estado", BORRADOR) or BORRADOR).upper()
    return v if v in ESTADOS_ENVIO else BORRADOR


def payload_factura(doc: dict, *, cuenta: str, estado: str, categoria: str = "",
                    opciones: dict = None) -> dict:
    """La factura tal como la pide `PUT /Invoices`. Función PURA (sin red).

    `opciones` = {opción de COPEX: nombre EXACTO de la opción en Xero}; la línea
    solo lleva seguimiento si su opción está ahí.
    ⚠️ Importes SIEMPRE sin impuesto (`Exclusive`) y el impuesto de cada línea el
    REPARTIDO de `documento_venta` — la misma regla que el CSV (v483): así la
    factura suma en Xero lo mismo, al centavo, que la que se emitió aquí.
    """
    from core import contable
    codigo = contable.IMPUESTOS_XERO[doc["clave_impuesto"]][0]
    opciones = opciones or {}
    lineas = []
    for ln in doc["lineas"]:
        item = {"Description": ln["descripcion"], "Quantity": 1,
                "UnitAmount": round(ln["neto"], 2), "AccountCode": cuenta,
                "TaxType": codigo, "TaxAmount": round(ln["impuesto"], 2)}
        if categoria and opciones.get(ln["opcion"]):
            item["Tracking"] = [{"Name": categoria, "Option": opciones[ln["opcion"]]}]
        lineas.append(item)
    distintas = {ln["opcion"] for ln in doc["lineas"] if ln["opcion"]}
    # v773 · XER-08: el contacto de Xero de ese cliente si ya tiene uno; si no, por su nombre de hoy
    return {"Type": "ACCREC", "Contact": ({"ContactID": doc["contacto_id"]} if doc.get("contacto_id")
                                          else {"Name": doc["contacto"]}),
            "InvoiceNumber": doc["numero"],
            "Reference": (next(iter(distintas)) if len(distintas) == 1 else "")[:255],
            "Date": doc["fecha"].isoformat(), "DueDate": doc["vence"].isoformat(),
            "LineAmountTypes": "Exclusive", "Status": estado, "LineItems": lineas}


def _clave_idempotencia(grupo: str, cuerpo: dict) -> str:
    # ⚠️ Con franja de 10 minutos: si Xero guardara la respuesta de un fallo pasajero
    # con la misma clave, la factura quedaría bloqueada un día entero. Duplicados en
    # ventanas largas los evita la comprobación previa por número.
    base = json.dumps(cuerpo, sort_keys=True) + f"|{grupo}|{int(time.time() // 600)}"
    return "copex-" + hashlib.sha256(base.encode()).hexdigest()[:40]


def _contactos_en_xero(grupo: str, docs: list) -> dict:
    """{ClientID: ContactID} de los clientes de `docs` que ya tienen una factura en Xero (v773 · XER-08).

    ⚠️ Xero casa el contacto por el NOMBRE: un cliente renombrado aquí nacía allí como otro, con la deuda partida. Se coge
    el contacto de su última factura enviada, y solo si allí se llama como el cliente (hoy o en aquella factura): un enlace
    equivocado de antes no se propaga. Sin poder leerlo, por el nombre, como siempre."""
    from core import invoices
    ids = {d["cliente_id"] for d in docs if d.get("cliente_id")}
    tenant = str(estado(grupo).get("tenant_id", "") or "")
    ultima = {}
    for f in invoices.list_facturas(grupo):
        cid = str(f.get("ClientID", "") or "")
        if cid in ids and xid_de(f, grupo, tenant) and str(f.get("Created", "")) >= str((ultima.get(cid) or {}).get("Created", "")):
            ultima[cid] = f
    if not ultima:
        return {}
    en_xero, _err = _leer_facturas_xero(grupo, [xid_de(f, grupo, tenant) for f in ultima.values()])
    nombres = {d["cliente_id"]: d["contacto"] for d in docs}
    out = {}
    for cid, f in ultima.items():
        c = (en_xero.get(xid_de(f, grupo, tenant)) or {}).get("Contact") or {}
        if str(c.get("ContactID", "") or "") and _norm(c.get("Name")) in {_norm(nombres.get(cid)), _norm(f.get("ClientName"))}:
            out[cid] = str(c["ContactID"])
    return out


def es_la_misma(doc: dict, inv: dict) -> bool:
    """¿La factura de Xero con ese número es ESTA? Mismo total al céntimo y mismo cliente (v773 · XER-01)."""
    if inv.get("Total") in (None, "") or abs(round(_num(inv.get("Total")), 2) - round(_num(doc.get("total")), 2)) > 0.005:
        return False
    c = inv.get("Contact") or {}
    if doc.get("contacto_id") and str(c.get("ContactID", "") or "") == doc["contacto_id"]:
        return True
    return bool(_norm(c.get("Name"))) and _norm(c.get("Name")) in {_norm(doc["contacto"]), _norm(doc.get("contacto_emitido"))}


def _ya_en_xero(grupo: str, numeros: list) -> tuple:
    """({número: {InvoiceID, Status, Total, Contact}}, error). Solo facturas de venta vivas."""
    encontradas, error = {}, ""
    simples = [x for x in numeros if "," not in x and '"' not in x]
    raros = [x for x in numeros if x not in simples and '"' not in x]
    consultas = [{"InvoiceNumbers": ",".join(simples)}] if simples else []
    consultas += [{"where": f'InvoiceNumber=="{x}"'} for x in raros]
    for params in consultas:
        status, js, _h = _api(grupo, "GET", "/Invoices", params=params)
        if status != 200:
            error = "; ".join(mensajes_error(js)) or f"HTTP {status}"
            continue
        for inv in (js or {}).get("Invoices") or []:
            if (str(inv.get("Type", "")).upper() == "ACCREC"
                    and str(inv.get("Status", "")).upper() in _VIVAS):
                encontradas[str(inv.get("InvoiceNumber", ""))] = {
                    "InvoiceID": inv.get("InvoiceID", ""), "Status": inv.get("Status", ""),
                    "Total": inv.get("Total"), "Contact": inv.get("Contact") or {}}
    return encontradas, error


def _seguimiento(grupo: str, categoria: str, opciones: set) -> tuple:
    """(nombre EXACTO de la categoría en Xero, {opción COPEX: nombre en Xero}, avisos).

    Crea las OPCIONES que falten. ⚠️ La categoría y las opciones se casan sin
    distinguir mayúsculas, pero lo que se MANDA es el nombre tal como está en Xero:
    mandar «Project» a una organización que la tiene como «project» es apostar a
    que Xero perdone la diferencia.

    ⚠️ La CATEGORÍA no se crea: Xero admite solo dos activas, y ocupar una en la
    contabilidad del cliente sin preguntar no es cosa de COPEX. Si no existe, las
    líneas van sin seguimiento y se dice.
    """
    if not categoria or not opciones:
        return "", {}, []
    status, js, _h = _api(grupo, "GET", "/TrackingCategories")
    if status != 200:
        return "", {}, [t("The tracking categories could not be read in Xero; the invoices "
                      "go without project tracking.")]
    cat = next((c for c in (js or {}).get("TrackingCategories") or []
                if _norm(c.get("Name")) == _norm(categoria)
                and str(c.get("Status", "ACTIVE")).upper() == "ACTIVE"), None)
    if cat is None:
        return "", {}, [t("Xero has no tracking category «{c}»: create it there to get cost "
                      "and revenue per project and job. The invoices go without it.", c=categoria)]
    existentes = {_norm(o.get("Name")): o.get("Name") for o in cat.get("Options") or []
                  if str(o.get("Status", "ACTIVE")).upper() == "ACTIVE"}
    mapa, avisos = {}, []
    for op in sorted(opciones):
        if _norm(op) in existentes:
            mapa[op] = existentes[_norm(op)]
            continue
        st_, js2, _h = _api(grupo, "PUT",
                            f"/TrackingCategories/{cat.get('TrackingCategoryID')}/Options",
                            cuerpo={"Name": op})
        if st_ == 200:
            mapa[op] = op
        else:
            avisos.append(t("The tracking option «{o}» could not be created in Xero ({e}); "
                            "those lines go without it.",
                            o=op, e="; ".join(mensajes_error(js2)) or f"HTTP {st_}"))
    return str(cat.get("Name") or categoria), mapa, avisos


def enviar_facturas(grupo: str, fids: list) -> dict:
    """Manda facturas a Xero. {enviadas, vinculadas, errores, avisos}.

    - `enviadas`   [(fid, número, InvoiceID)] — creadas ahora.
    - `vinculadas` [(fid, número, InvoiceID)] — ya estaban en Xero con ese número:
      se ENLAZAN en vez de crear un duplicado.
    - `errores`    [(fid, número, [mensajes])].
    Nunca lanza: todo fallo vuelve como error legible.
    """
    from core import contable, invoices

    res = {"enviadas": [], "vinculadas": [], "errores": [], "avisos": [], "cobros": []}
    with _cerrojo(grupo):
        cfg = contable.mapa(grupo)
        cuenta = str(cfg.get("cuentas", {}).get("xero", {}).get(contable.VENTAS, "")).strip()
        estado_xero = estado_envio(grupo)
        etq = contable._etiquetas(grupo)
        fichas = contable.fichas_clientes(grupo)
        seg = bool(cfg.get("seguimiento", True))
        categoria = str(cfg.get("categoria_seguimiento", "Project") or "").strip()
        tenant = str(estado(grupo).get("tenant_id", "") or "")               # v773 · XER-03

        docs, vistos = [], set()
        for fid in dict.fromkeys(str(x) for x in (fids or [])):
            f = invoices.get_factura(fid)
            numero = str(f.get("Number", "")) if f else ""
            if not f or _norm(f.get("Group")) != _norm(grupo):
                res["errores"].append((fid, numero, [t("Invoice not found.")]))
                continue
            if xid_de(f, grupo, tenant):
                res["errores"].append((fid, numero, [t("It is already in Xero.")]))
                continue
            doc = contable.documento_venta(f, etq, fichas)
            problemas = []
            if doc is None:
                # v765 · A9, AML03: y cuál de las dos (unas líneas ilegibles no son «no tiene líneas»)
                _m = contable.motivo_fuera(f)
                problemas.append(t("It cannot be sent: {m}.", m=_m) if _m else t("It is voided or has no lines."))
            else:
                if doc.get("vence_malo"):
                    problemas.append(t("Its due date «{v}» is not a real date.", v=doc["vence_malo"]))
                if abs(doc.get("descuadre") or 0) > 0.005:
                    # v765 · A9, BFL02: en Xero saldría con otro total y su cobro ya no casaría
                    problemas.append(t("Its lines and tax do not add up to its total ({b}).",
                                       b=contable._numero(f.get("Total"))))
                if not doc["contacto"].strip():
                    problemas.append(t("It has no client name."))
                if not doc["fecha"]:
                    problemas.append(t("Its date cannot be read."))
                if doc["pct"] and abs(doc["pct"] - contable.GST_AU) > 1e-9:
                    problemas.append(t("Its tax is {p}% and Xero's «GST on Income» is 10%.",
                                       p=f"{doc['pct']:g}"))
                if not doc["numero"].strip():
                    problemas.append(t("It has no number."))
                elif '"' in doc["numero"]:
                    # ⚠️ No se puede buscar en Xero por ese número, y enviar sin
                    # comprobar es como aparecen duplicados.
                    problemas.append(t("Its number contains quotes and cannot be checked "
                                       "in Xero."))
                elif doc["numero"] in vistos:
                    problemas.append(t("Another invoice in this batch has the same number."))
            if not cuenta:
                problemas.append(t("No Xero sales account is set (Accounting → Chart of "
                                   "accounts)."))
            if problemas:
                res["errores"].append((fid, numero, problemas))
                continue
            vistos.add(doc["numero"])
            docs.append((fid, doc))
        if not docs:
            return res

        existentes, err = _ya_en_xero(grupo, [d["numero"] for _f, d in docs])
        if err:
            # ⚠️ Sin poder comprobar qué hay en Xero NO se envía: crear a ciegas es
            # como aparecen dos facturas con el mismo número en la contabilidad.
            for fid, doc in docs:
                res["errores"].append((fid, doc["numero"], [
                    t("Xero could not be checked for this number ({e}); nothing was sent.",
                      e=err)]))
            return res
        _cont = _contactos_en_xero(grupo, [d for _f, d in docs])
        marcas, nuevos = {}, []
        for fid, doc in docs:
            doc["contacto_id"] = _cont.get(doc.get("cliente_id"), "")
            if doc["numero"] in existentes:
                _x = existentes[doc["numero"]]
                if not es_la_misma(doc, _x):
                    # ⚠️ v773 · XER-01: COPEX numera desde «0001» en cada empresa. Si allí hay otra con ese número (de otra
                    # herramienta, o de otra empresa), se ENLAZABA con ella: la buena no llegaba nunca a la contabilidad, y
                    # sus cobros se apuntaban en la factura del otro cliente.
                    res["errores"].append((fid, doc["numero"], [t(
                        "Xero already has an invoice with this number, for «{c}» and {m}, and it is not this one: nothing "
                        "was linked or sent. If it IS the same, make its contact and total match there and send it again; "
                        "if not, change that number in Xero.", c=str((_x.get("Contact") or {}).get("Name", "") or "—"),
                        m="{:,.2f}".format(_num(_x.get("Total"))))]))
                    continue
                res["vinculadas"].append((fid, doc["numero"], _x["InvoiceID"]))
                marcas[fid] = _x["InvoiceID"]
            else:
                nuevos.append((fid, doc))

        cat_xero, mapa_op, avisos = "", {}, []
        if seg and nuevos:
            cat_xero, mapa_op, avisos = _seguimiento(grupo, categoria,
                                                     {ln["opcion"] for _f, d in nuevos
                                                      for ln in d["lineas"] if ln["opcion"]})
        res["avisos"] += avisos

        for i in range(0, len(nuevos), _POR_LOTE):
            lote = nuevos[i:i + _POR_LOTE]
            cuerpo = {"Invoices": [payload_factura(d, cuenta=cuenta, estado=estado_xero,
                                                   categoria=cat_xero if mapa_op else "",
                                                   opciones=mapa_op) for _f, d in lote]}
            status, js, cab = _api(grupo, "PUT", "/Invoices",
                                   params={"summarizeErrors": "false"}, cuerpo=cuerpo,
                                   cabeceras={"Idempotency-Key":
                                              _clave_idempotencia(grupo, cuerpo)})
            if status == 429:
                espera = str((cab or {}).get("Retry-After", "") or "")
                msg = t("Xero is limiting requests; try again in {s} s.", s=espera or "60")
                res["errores"] += [(fid, d["numero"], [msg]) for fid, d in lote]
                continue
            devueltas = (js or {}).get("Invoices") if isinstance(js, dict) else None
            if status not in (200, 400) or not isinstance(devueltas, list) \
                    or len(devueltas) != len(lote):
                msgs = mensajes_error(js) or [f"HTTP {status}"]
                res["errores"] += [(fid, d["numero"], msgs) for fid, d in lote]
                continue
            for (fid, doc), inv in zip(lote, devueltas):
                errs = [str(v.get("Message")) for v in inv.get("ValidationErrors") or []
                        if v.get("Message")]
                xid = str(inv.get("InvoiceID", "") or "")
                if inv.get("HasErrors") or errs or not xid \
                        or xid == "00000000-0000-0000-0000-000000000000":
                    res["errores"].append((fid, doc["numero"], errs or [t("Xero rejected it.")]))
                else:
                    res["enviadas"].append((fid, doc["numero"], xid))
                    marcas[fid] = xid

        if marcas:
            ok, msg = invoices.marcar_xero(marcas, clock.now().strftime("%Y-%m-%d %H:%M:%S"), tenant)
            if not ok:
                res["avisos"].append(t("The invoices reached Xero but could not be marked "
                                       "here ({e}); sending them again links them instead of "
                                       "duplicating.", e=msg))
            try:
                _cobros_al_enviar(grupo, marcas, estado_xero, res)
            except LecturaFallida as e:          # v769 · las facturas ya están en Xero: los cobros van después
                res["avisos"].append(t("The invoices are in Xero, but their payments could not be checked: {e} «Bring "
                                       "payments from Xero» offers to send them.", e=e))
    return res


def _cobros_al_enviar(grupo: str, marcas: dict, estado_xero: str, res: dict) -> None:
    """v704 · D4 del ciclo 7: lo cobrado en COPEX de las facturas recién enviadas (o enlazadas) va a Xero con ellas.

    La 0007 llegó a Xero sin los $10,050 cobrados aquí, y «Bring payments» la habría dejado a $0. Xero solo acepta un
    pago en una factura APROBADA: en borrador se dice y va después, desde «Bring payments»; sin la cuenta del banco
    elegida, se dice dónde elegirla."""
    from core import invoices
    from core import theme as T
    con_cobro = []
    for fid in marcas:
        f = invoices.get_factura(fid) or {}
        if round(_num(f.get("Collected")), 2) > 0.005:
            con_cobro.append((fid, f))
    if not con_cobro:
        return
    if estado_xero != APROBADA:
        for _fid, f in con_cobro:
            res["avisos"].append(t("Invoice {n} went to Xero as a draft with {m} collected in COPEX. Xero only takes "
                                   "a payment on an approved invoice: once it is approved there, «Bring payments "
                                   "from Xero» offers to send it.", n=f.get("Number", ""),
                                   m=T.dinero(_num(f.get("Collected")))))
        return
    if not cuenta_banco(grupo):
        for _fid, f in con_cobro:
            res["avisos"].append(t("Invoice {n} has {m} collected in COPEX that is not in Xero yet: choose the Xero "
                                   "bank account under «Payments» (Accounting → Xero connection) and send it from "
                                   "there.", n=f.get("Number", ""), m=T.dinero(_num(f.get("Collected")))))
        return
    rc = mandar_cobros(grupo, [fid for fid, _f in con_cobro])
    res["cobros"] += rc["mandados"]
    res["errores"] += rc["errores"]
    res["avisos"] += rc["avisos"]


# ─────────────────────────────────────────────────────────────────────────────
# v704 · D4 del ciclo 7: los cobros de COPEX van a Xero, y COPEX nunca baja uno sin preguntar
# ─────────────────────────────────────────────────────────────────────────────
def cuenta_banco(grupo: str) -> dict:
    """{id, codigo, nombre} de la cuenta del banco de Xero donde van los cobros de COPEX, o {} si no se eligió."""
    from core import contable
    v = contable.mapa(grupo).get("xero_cuenta_banco") or {}
    if not isinstance(v, dict) or not str(v.get("id", "") or "").strip():
        return {}
    # v773 · XER-03: la cuenta es de UNA organización; tras conectar otra, apuntaba a una que allí no existe.
    # ⚠️ v783 · y una guardada sin decir de cuál (antes de v773) no se da por buena: valía para cualquiera
    _suya, _hoy = str(v.get("tenant", "") or ""), str(estado(grupo).get("tenant_id", "") or "")
    return {} if _hoy and _suya != _hoy else dict(v)


def cuentas_banco(grupo: str) -> tuple:
    """([{id, codigo, nombre}], error): las cuentas de banco ACTIVAS de la organización conectada."""
    status, js, _h = _api(grupo, "GET", "/Accounts", params={"where": 'Type=="BANK"'})
    if status != 200:
        return [], "; ".join(mensajes_error(js)) or f"HTTP {status}"
    out = []
    for a in (js or {}).get("Accounts") or []:
        if str(a.get("Type", "")).upper() != "BANK" or str(a.get("Status", "ACTIVE")).upper() != "ACTIVE":
            continue
        out.append({"id": str(a.get("AccountID", "") or ""), "codigo": str(a.get("Code", "") or ""),
                    "nombre": str(a.get("Name", "") or a.get("BankAccountNumber", "") or "")})
    return [x for x in out if x["id"]], ""


def movido_en_xero(f: dict) -> float:
    """Lo cobrado que llegó de una factura ANULADA que ya estaba en Xero (`invoices.sacar_cobros`): allí se mueve a mano. ⚠️
    v773 · XER-05: se ofrecía mandarlo como un pago nuevo, y el banco de Xero acababa con el doble."""
    from core import invoices
    return round(sum(_num(c.get("monto")) for c in invoices.cobros_de(f) if isinstance(c, dict)
                     and c.get("origen") == invoices.TRASPASO_ENTRA and c.get("xero")), 2)


def cobros_para_xero(f: dict, pagado_xero, abonado=0, debe=None) -> list:
    """Los pagos que COPEX manda a Xero para que lo cobrado cuadre: [{fecha, monto}]. Función PURA.

    ⚠️ v773 · XER-04: `abonado` = lo que allí ya cubre una nota de crédito o un anticipo (un depósito que el contable metió
    como *prepayment*), y `debe` = lo que le queda por pagar: sin mirarlos, el depósito se mandaba otra vez, como un pago
    que nadie hizo. Tampoco va lo que hay que mover allí a mano (`movido_en_xero`).

    Con Xero a 0 y el historial de COPEX entero, uno por cobro con SU fecha (el contable los casa con el banco); si
    Xero ya tiene una parte, o el historial no suma lo cobrado, UNO por la diferencia, con la fecha del último cobro.
    Nunca más de lo que falta: mandar dos veces no cobra dos veces."""
    from core import invoices
    copex = round(_num(f.get("Collected")) - movido_en_xero(f), 2)
    pagado = round(_num(pagado_xero) + _num(abonado), 2)
    falta = round(copex - pagado, 2)
    if debe is not None:
        falta = round(min(falta, _num(debe)), 2)
    if falta <= 0.005:
        return []
    hist = [c for c in invoices.cobros_de(f) if isinstance(c, dict) and str(c.get("origen", "")) != "xero" and not c.get("xero")]
    if (pagado <= 0.005 and abs(falta - copex) < 0.01 and hist
            and all(_num(c.get("monto")) > 0 and _parse_date(c.get("fecha")) for c in hist)
            and abs(sum(_num(c.get("monto")) for c in hist) - copex) < 0.01):
        return [{"fecha": _parse_date(c.get("fecha")).isoformat(), "monto": round(_num(c.get("monto")), 2)}
                for c in hist]
    fechas = [_parse_date(c.get("fecha")) for c in hist if _parse_date(c.get("fecha"))]
    if _parse_date(f.get("CollectionDate")):
        fechas.append(_parse_date(f.get("CollectionDate")))
    fecha = max(fechas) if fechas else clock.today()
    return [{"fecha": fecha.isoformat(), "monto": falta}]


def _leer_facturas_xero(grupo: str, xids: list) -> tuple:
    """({InvoiceID: factura de Xero}, error) — de 40 en 40."""
    out, error = {}, ""
    ids = sorted({str(x) for x in xids if str(x or "").strip()})
    for i in range(0, len(ids), _POR_CONSULTA):
        status, js, _h = _api(grupo, "GET", "/Invoices", params={"IDs": ",".join(ids[i:i + _POR_CONSULTA])})
        if status != 200:
            error = "; ".join(mensajes_error(js)) or f"HTTP {status}"
            continue
        for inv in (js or {}).get("Invoices") or []:
            out[str(inv.get("InvoiceID", "") or "")] = inv
    return out, error


def mandar_cobros(grupo: str, fids: list) -> dict:
    """Manda a Xero lo cobrado en COPEX que Xero aún no tiene. {mandados: [(fid, número, total)], errores, avisos}.

    Lee cada factura en Xero ANTES (estado y `AmountPaid`): solo las APROBADAS aceptan un pago, y se manda solo la
    diferencia (`cobros_para_xero`). Nunca lanza."""
    from core import invoices
    res = {"mandados": [], "errores": [], "avisos": []}
    cb = cuenta_banco(grupo)
    if not cb:
        res["avisos"].append(t("Choose the Xero bank account for COPEX payments first (Accounting → Xero connection "
                               "→ Payments)."))
        return res
    with _cerrojo(grupo):
        try:
            todas = {str(f.get("ID", "")): f for f in invoices.list_facturas(grupo)}
        except Exception as e:
            res["errores"].append(("", "", [str(e)]))
            return res
        objetivo = []
        for fid in dict.fromkeys(str(x) for x in (fids or [])):
            f = todas.get(fid)
            xid = xid_de(f, grupo) if f else ""
            if not f or not xid or _norm(f.get("Status")) == "anulada":
                res["errores"].append((fid, str((f or {}).get("Number", "")), [t("It is not in Xero.")]))
                continue
            objetivo.append((fid, f, xid))
        if not objetivo:
            return res
        en_xero, err = _leer_facturas_xero(grupo, [x for _f, _ff, x in objetivo])
        if err:
            res["errores"] += [(fid, str(f.get("Number", "")), [t("Xero could not be read ({e}); no payment was "
                                                                  "sent.", e=err)]) for fid, f, _x in objetivo]
            return res
        pagos, de_quien = [], []
        for fid, f, xid in objetivo:
            numero = str(f.get("Number", ""))
            inv = en_xero.get(xid)
            if not inv:
                res["errores"].append((fid, numero, [t("Not found in Xero.")]))
                continue
            est = str(inv.get("Status", "")).upper()
            if est != "AUTHORISED":
                res["errores"].append((fid, numero, [t("It is {e} in Xero: a payment can only go to an approved "
                                                       "invoice.", e=est.lower() or "—")]))
                continue
            for p in cobros_para_xero(f, inv.get("AmountPaid"), inv.get("AmountCredited"), inv.get("AmountDue")):
                pagos.append({"Invoice": {"InvoiceID": xid}, "Account": {"AccountID": cb["id"]},
                              "Date": p["fecha"], "Amount": p["monto"], "Reference": f"COPEX {numero}"[:255]})
                de_quien.append((fid, numero))
        for i in range(0, len(pagos), _POR_LOTE):
            lote, quien = pagos[i:i + _POR_LOTE], de_quien[i:i + _POR_LOTE]
            cuerpo = {"Payments": lote}
            status, js, _h = _api(grupo, "PUT", "/Payments", params={"summarizeErrors": "false"}, cuerpo=cuerpo,
                                  cabeceras={"Idempotency-Key": _clave_idempotencia(grupo, cuerpo)})
            devueltos = (js or {}).get("Payments") if isinstance(js, dict) else None
            if status not in (200, 400) or not isinstance(devueltos, list) or len(devueltos) != len(lote):
                msgs = mensajes_error(js) or [f"HTTP {status}"]
                res["errores"] += [(fid, numero, msgs) for fid, numero in dict.fromkeys(quien)]
                continue
            hechos = {}
            for (fid, numero), p, dev in zip(quien, lote, devueltos):
                errs = [str(v.get("Message")) for v in (dev or {}).get("ValidationErrors") or [] if v.get("Message")]
                pid = str((dev or {}).get("PaymentID", "") or "")
                if errs or not pid or pid == "00000000-0000-0000-0000-000000000000":
                    res["errores"].append((fid, numero, errs or [t("Xero rejected the payment.")]))
                else:
                    hechos[(fid, numero)] = round(hechos.get((fid, numero), 0.0) + p["Amount"], 2)
            res["mandados"] += [(fid, numero, total) for (fid, numero), total in hechos.items()]
        if not pagos and not res["errores"]:
            res["avisos"].append(t("Xero already has every payment recorded in COPEX for these invoices."))
    return res


def aceptar_cifra_xero(grupo: str, fid: str) -> tuple:
    """(ok, mensaje): pone en COPEX lo cobrado que dice Xero aunque sea MENOS — solo cuando la persona lo confirma
    (v704 · D4: COPEX nunca baja un cobro sin preguntar)."""
    from core import invoices
    from core import theme as T
    f = invoices.get_factura(fid) or {}
    xid = xid_de(f, grupo)
    if not f or not xid or _norm(f.get("Group")) != _norm(grupo):
        return False, t("Invoice not found.")
    en_xero, err = _leer_facturas_xero(grupo, [xid])
    inv = en_xero.get(xid)
    if err or not inv:
        return False, t("Xero could not be read ({e}); nothing was changed.", e=err or t("not found"))
    est = str(inv.get("Status", "")).upper()
    if est not in _COBRABLES:
        return False, t("It is {e} in Xero, so its figure is not a payment: nothing was changed.", e=est.lower())
    pagado = round(_num(inv.get("AmountPaid")), 2)
    fecha = de_fecha(inv.get("FullyPaidOnDate")) or clock.today()
    ok, r = invoices.sincronizar_cobros({str(fid): {"cobrado": pagado, "fecha": fecha.isoformat()}},
                                        clock.today().isoformat(), bajar={str(fid)})
    if not ok:
        return False, str(r)
    return True, t("Invoice {n}: collected set to {m}, as in Xero.", n=f.get("Number", ""), m=T.dinero(pagado))


def reenviar(grupo: str, fid: str) -> dict:
    """Manda OTRA VEZ una factura que en Xero está anulada, borrada o no se encuentra (v773 · XER-03): se vuelve a mirar
    allí, se suelta su ID y se envía. El mismo resultado que `enviar_facturas`."""
    from core import invoices
    res = {"enviadas": [], "vinculadas": [], "errores": [], "avisos": [], "cobros": []}
    f = invoices.get_factura(fid) or {}
    num, xid = str(f.get("Number", "")), xid_de(f, grupo)
    if not f or _norm(f.get("Group")) != _norm(grupo):
        res["errores"].append((fid, num, [t("Invoice not found.")]))
        return res
    if xid:
        en_xero, err = _leer_facturas_xero(grupo, [xid])
        if err:
            res["errores"].append((fid, num, [t("Xero could not be read ({e}); nothing was changed.", e=err)]))
            return res
        est = str((en_xero.get(xid) or {}).get("Status", "")).upper()
        if est and est not in _MUERTAS:
            res["errores"].append((fid, num, [t("It is {e} in Xero, so it was not sent again.", e=est.lower())]))
            return res
        ok, msg = invoices.soltar_xero([fid])
        if not ok:
            res["errores"].append((fid, num, [msg]))
            return res
    return enviar_facturas(grupo, [fid])


def traer_cobros(grupo: str) -> dict:
    """Trae de Xero lo cobrado de las facturas ya enviadas. Dirección Xero → COPEX.

    {actualizadas, iguales, en_borrador, muertas, con_credito, no_encontradas, errores, avisos} y, desde v773,
    `a_mover` (un cobro que allí hay que mover a mano) y `anuladas_vivas` (anuladas aquí y vivas allí).

    Decisiones del usuario (fase 2.3-C): el cobro lo registra el contable EN XERO, se trae
    con un BOTÓN, las facturas siguen saliendo en borrador (y se avisa de las que por eso
    no pueden recibir pagos), y si el importe no cuadra **manda Xero** y se avisa.

    ⚠️ El cobrado se lee de `AmountPaid` de la propia factura, no de `GET /Payments`: la
    lista de invoices lo trae en el resumen (una llamada por lote de 40) y es la cifra que
    Xero mantiene al conciliar. `AmountCredited` —notas de crédito, anticipos— NO se suma:
    no es dinero recibido, así que se AVISA aparte; si se sumara, COPEX diría «cobrado»
    de algo que nadie pagó.
    ⚠️ Idempotente: pone el valor (no lo suma), así que pulsar dos veces no cobra dos veces.
    """
    from core import invoices

    res = {"actualizadas": [], "iguales": [], "en_borrador": [], "muertas": [],
           "con_credito": [], "no_encontradas": [], "errores": [], "avisos": [], "por_mandar": [],
           "a_mover": [], "anuladas_vivas": []}
    with _cerrojo(grupo):
        try:
            tenant = str(estado(grupo).get("tenant_id", "") or "")
            _todas = [f for f in invoices.list_facturas(grupo) if xid_de(f, grupo, tenant)]
            facturas = [f for f in _todas if _norm(f.get("Status")) != "anulada"]
            _anuladas = [f for f in _todas if _norm(f.get("Status")) == "anulada"]
        except Exception as e:
            res["errores"].append(str(e))
            return res
        if _anuladas:
            # ⚠️ v773 · XER-05: anulada aquí y viva allí sigue por cobrar en la contabilidad, y nadie lo decía
            en_xero, err = _leer_facturas_xero(grupo, [xid_de(f, grupo, tenant) for f in _anuladas])
            if err:
                res["errores"].append(err)
            res["anuladas_vivas"] = [(f.get("ID"), str(f.get("Number", ""))) for f in _anuladas if str((en_xero.get(
                xid_de(f, grupo, tenant)) or {}).get("Status", "")).upper() in _VIVAS]
        if not facturas:
            return res
        por_xid = {}
        for f in facturas:
            por_xid.setdefault(str(f.get("XeroInvoiceID")).strip(), f)
        ids = sorted(por_xid)
        vistos, cambios = {}, {}
        for i in range(0, len(ids), _POR_CONSULTA):
            trozo = ids[i:i + _POR_CONSULTA]
            status, js, _h = _api(grupo, "GET", "/Invoices", params={"IDs": ",".join(trozo)})
            if status != 200:
                res["errores"].append("; ".join(mensajes_error(js)) or f"HTTP {status}")
                continue
            for inv in (js or {}).get("Invoices") or []:
                xid = str(inv.get("InvoiceID", "") or "")
                f = por_xid.get(xid)
                if not f:
                    continue
                vistos[xid] = True
                numero = str(f.get("Number", ""))
                est = str(inv.get("Status", "")).upper()
                if est in _SIN_COBRO:
                    res["en_borrador"].append((f.get("ID"), numero))
                    continue
                if est in _MUERTAS or est not in _COBRABLES:
                    res["muertas"].append((f.get("ID"), numero, est))
                    continue
                pagado = round(_num(inv.get("AmountPaid")), 2)
                credito = round(_num(inv.get("AmountCredited")), 2)
                if credito > 0:
                    res["con_credito"].append((f.get("ID"), numero, credito))
                fecha = de_fecha(inv.get("FullyPaidOnDate")) or clock.today()
                # ⚠️ v704 · D4 del ciclo 7: Xero con MENOS que COPEX no baja nada: se ofrece mandar el cobro a Xero o
                # confirmar la cifra de Xero (`aceptar_cifra_xero`)
                _copex = round(_num(f.get("Collected")), 2)
                if pagado < _copex - 0.005:
                    # ⚠️ v773 · XER-04/05: lo que allí ya cubre un anticipo, o hay que mover a mano, no se ofrece mandar
                    _mov = movido_en_xero(f)
                    if _mov > 0 and pagado + credito < _copex - 0.005:
                        res["a_mover"].append((f.get("ID"), numero, _mov))
                    if pagado + credito < _copex - _mov - 0.005:
                        res["por_mandar"].append((f.get("ID"), numero, _copex, pagado))
                    continue
                cambios[str(f.get("ID"))] = {"cobrado": pagado, "fecha": fecha.isoformat()}
        for xid, f in por_xid.items():
            if xid not in vistos and not res["errores"]:
                res["no_encontradas"].append((f.get("ID"), str(f.get("Number", ""))))
        if cambios:
            ok, r = invoices.sincronizar_cobros(cambios, clock.today().isoformat())
            if not ok:
                res["errores"].append(str(r))
            else:
                num = {str(f.get("ID")): str(f.get("Number", "")) for f in facturas}
                res["actualizadas"] = [(fid, num.get(fid, fid), antes, ahora)
                                       for fid, antes, ahora in r["cambiadas"]]
                res["iguales"] = [(fid, num.get(fid, fid)) for fid in r["iguales"]]
                # la lectura FRESCA de la hoja manda: si allí había más que en la caché, tampoco se baja
                res["por_mandar"] += [(fid, num.get(fid, fid), antes, ahora)
                                      for fid, antes, ahora in r.get("no_bajadas", [])]
    return res
