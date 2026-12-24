"""
Autenticación y control de acceso por rol.

Usuarios en Google Sheets (hoja 'Login', mismo spreadsheet que el fichaje):
    Usuario | Password | Rol | Nombre | Activo

Roles: propietario, administrador, campo.
Contraseñas encriptadas con PBKDF2-SHA256 (nunca en texto plano).
"""
import logging
import hashlib
import hmac
import os
import re
import threading
import time
import uuid

import streamlit as st

from core.i18n import t
from core import timeclock
from core import columnas
from core import valores
from core.fallos import LecturaFallida

logger = logging.getLogger(__name__)

LOGIN_SHEET   = "Login"
# Columnas nuevas al final para no romper filas existentes (migración segura).
LOGIN_HEADERS = ["User", "Password", "Role", "Name", "Active", "Group",
                 "SessionToken", "SessionTime", "Email", "TelegramChatID", "HourlyRate",
                 # v433: fecha de alta en la empresa. La usa el saldo de vacaciones,
                 # que en AU va por ANIVERSARIO de cada persona y no por año natural
                 # (decisión del usuario). Va AL FINAL → migra sola; una fila que no
                 # la traiga cae al año natural y la app lo DICE, en vez de dar un
                 # saldo que parece bueno y no lo es.
                 "StartedOn",
                 # v484: código de empleado del proveedor de nómina (Xero Payroll,
                 # MYOB, Employment Hero…). ⚠️ El login es NUESTRA identidad y el
                 # proveedor no lo conoce; casa por nombre, y el nombre se repite.
                 # OPCIONAL: sin él el parte cae al nombre y AVISA de los homónimos.
                 # Al final → migra sola, como las 11 columnas anteriores.
                 "PayrollID",
                 # v671 · el fondo de super de la persona (nombre y nº de socio): una colilla australiana lo lleva
                 # (H25 del ciclo 2: salía «Superannuation $0.98» sin decir a qué fondo). OPCIONAL, al final → migra sola.
                 "SuperFund",
                 # v757 · D7 del tracker: el OFICIO de la persona = el ID de un servicio del Catálogo con precio de VENTA
                 # por hora («Installer», «Electrician»…): lo que se le cobra al cliente por cada hora suya. `HourlyRate`
                 # sigue siendo lo que CUESTA. OPCIONAL, al final → migra sola.
                 "Trade",
                 # v774 · GAS-05 (D3 de la auditoría): los tramos de la tarifa con su fecha (`core/tarifas.py`). Vacía, solo hay
                 # una (`HourlyRate`) y vale para todas las horas. Al final → migra sola.
                 "RateHistory",
                 # v785 · D3 y D4 de Absences (`core/condiciones.py`): casual con su fecha (no cobra el festivo que no trabaja), sus
                 # días de vacaciones y de baja al año si no son los de la empresa, y su último día (lo pone `set_active`).
                 "CasualHistory", "AnnualLeaveDays", "SickLeaveDays", "LeftOn"]
GROUPS_SHEET   = "Groups"
GROUPS_HEADERS = ["Group", "Description", "Active", "TimeZone", "DefaultMargin", "DefaultTax",
                  "DefaultSuper", "DefaultWithholding",
                  # v359: libro de Google propio de este cliente. Vacío = el
                  # maestro (así `cliente1` sigue donde estaba, sin migrar).
                  "SheetID",
                  # v483: identidad fiscal del cliente. `ABN` y `LegalName` los exige
                  # un documento titulado «TAX INVOICE» en Australia y los pide la
                  # contabilidad para casar el contacto; `PaymentTermsDays` es el plazo
                  # de pago (la UI ponía vencimiento = HOY, o sea vencida al nacer);
                  # `AccountingJSON` es el mapa a cuentas/impuestos del contable.
                  # Van AL FINAL → migran solas, como las 30 columnas anteriores.
                  "ABN", "LegalName", "PaymentTermsDays", "AccountingJSON",
                  # v672 · cómo se le paga y cómo se le contacta (H24 del ciclo 2: la factura no decía dónde
                  # pagar, y el emisor salía sin dirección, email ni teléfono). OPCIONALES, al final → migran solas.
                  "Address", "ContactEmail", "ContactPhone", "BankAccountName", "BankBSB", "BankAccountNumber"]
ROLES         = ["owner", "administrator", "field"]
_ACTIVE_OK    = ("", "SI", "SÍ", "YES", "Y", "TRUE", "1", "X")

# ── v557 · Contraseña mínima y correos que de verdad lo son ──────────
# ⚠️ Hasta v556 una contraseña de UN carácter valía (solo se exigía que no estuviera
# vacía), al crear y al cambiar. Las que ya existen NO se tocan: el mínimo vale para
# las nuevas y los cambios, que es donde se decide.
MIN_PW = 8
# Proveedores frecuentes, para sospechar de una errata («hotmai.com», «gmial.com»).
# ⚠️ Umbral medido sobre los datos reales: las erratas daban 0,80-0,95 y dominios de
# empresa como «schindler.com» o «cairn.com.au», ≤ 0,70 — por eso 0,78.
PROVEEDORES_EMAIL = ("gmail.com", "hotmail.com", "outlook.com", "live.com", "yahoo.com",
                     "icloud.com", "me.com", "bigpond.com", "optusnet.com.au",
                     "outlook.com.au", "hotmail.com.au", "live.com.au", "yahoo.com.au",
                     "protonmail.com")
_EMAIL_RE = re.compile(r"^[A-Za-z0-9._%+'\-]+@[A-Za-z0-9\-]+(\.[A-Za-z0-9\-]+)*\.[A-Za-z]{2,}$")
# v756 · #21 del tracker: la TERMINACIÓN también («a@b.commom» pasaba sin aviso). Las conocidas pasan; una que se
# parece a una de las frecuentes (`_TLD_FRECUENTES`) es una errata probable y se pregunta, como la del proveedor.
# Las de dos letras son de país y pasan, salvo las que son erratas famosas de «.com» (`_TLD_ERRATA`: Camerún y Omán).
_TLD_FRECUENTES = ("com", "net", "org", "edu", "gov")
_TLD_CONOCIDAS = frozenset(_TLD_FRECUENTES + (
    "info", "biz", "io", "app", "dev", "xyz", "online", "tech", "site", "email", "group", "store", "cloud", "ai",
    "pro", "name", "tv", "int", "mil", "asia", "eu", "net", "website", "solutions", "services", "company",
    "construction", "engineering", "global", "digital", "systems", "build", "works", "plus", "live", "life",
    "world", "today", "space", "studio", "design", "media", "network", "agency", "center", "consulting"))
_TLD_ERRATA = {"cm": "com", "om": "com"}
# Segundo nivel de los países que lo usan (Australia, Nueva Zelanda, Reino Unido): «b.comm.au» → «b.com.au»
_SEGUNDO_NIVEL = {"au": ("com", "net", "org", "edu", "gov", "asn", "id"),
                  "nz": ("co", "org", "net", "govt", "ac", "school"),
                  "uk": ("co", "org", "ac", "gov", "ltd", "plc", "me", "net", "nhs")}


def _errata_terminacion(dom: str) -> str:
    """El dominio con su terminación corregida si parece una errata, o "" (v756)."""
    import difflib
    partes = dom.lower().split(".")
    tld = partes[-1]
    if tld in _TLD_ERRATA:
        return ".".join(partes[:-1] + [_TLD_ERRATA[tld]])
    for pais, seg in _SEGUNDO_NIVEL.items():          # «comau» → «com.au»
        if tld.endswith(pais) and tld[:-len(pais)] in seg and len(partes) >= 2:
            return ".".join(partes[:-1] + [tld[:-len(pais)], pais])
    if tld in _SEGUNDO_NIVEL and len(partes) >= 3 and partes[-2] not in _SEGUNDO_NIVEL[tld]:
        m = difflib.get_close_matches(partes[-2], _SEGUNDO_NIVEL[tld], n=1, cutoff=0.6)
        if m:
            return ".".join(partes[:-2] + [m[0], tld])
        return ""
    if len(tld) == 2 or tld in _TLD_CONOCIDAS:
        return ""
    m = difflib.get_close_matches(tld, _TLD_FRECUENTES, n=1, cutoff=0.6)
    return ".".join(partes[:-1] + [m[0]]) if m else ""


def revisar_email(email) -> dict:
    """`{ok, motivo, sugerencia}` de un correo (v557).

    `ok` False = NO es un correo («driver 1»): no se guarda. `sugerencia` = parece una
    errata de un proveedor frecuente («x@hotmai.com» → «x@hotmail.com»): se guarda solo
    si quien lo escribe confirma que está bien así. Vacío es `ok` (no tener correo lo
    decide otra regla, la de los usuarios de campo).
    """
    e = str(email or "").strip()
    if not e:
        return {"ok": True, "motivo": "", "sugerencia": ""}
    if not _EMAIL_RE.match(e):
        return {"ok": False, "motivo": t("«{x}» is not an email address.", x=e),
                "sugerencia": ""}
    local, dom = e.rsplit("@", 1)
    if dom.lower() in PROVEEDORES_EMAIL:
        return {"ok": True, "motivo": "", "sugerencia": ""}
    import difflib
    m = difflib.get_close_matches(dom.lower(), PROVEEDORES_EMAIL, n=1, cutoff=0.78)
    if m:
        return {"ok": True, "motivo": "", "sugerencia": f"{local}@{m[0]}"}
    _d = _errata_terminacion(dom)             # v756 · #21: la terminación («.commom», «.cmo», «.comm.au»)
    return {"ok": True, "motivo": "", "sugerencia": f"{local}@{_d}" if _d else ""}

# Columnas (1-based) en la hoja Login
# ⚠️ DERIVADO de LOGIN_HEADERS, nunca escrito a mano. Estaba a mano —un literal en
# paralelo a la lista de cabeceras— y al añadir `FechaIngreso` en v433 la columna se
# migró en la hoja pero `_COL` no la conocía: `set_fecha_ingreso` moría con
# «Error: 'FechaIngreso'». Solo se vio EJECUTÁNDOLA contra la hoja real; ni el
# guardián ni los imports lo detectan. Es la familia de `MargenPct` (v344) y de la
# fila posicional de v363: dos sitios que describen lo mismo y se desincronizan.
_COL = {h: i + 1 for i, h in enumerate(LOGIN_HEADERS)}

# Sesión ÚNICA por cuenta ("primero gana"): un segundo login se bloquea mientras la
# sesión activa siga viva. El heartbeat marca vida; si se abandona > SESSION_TIMEOUT s,
# la cuenta se libera sola.
SESSION_TIMEOUT = 180

# ── v653 · La sesión guardada y el freno de la entrada ───────────────────────
# La cookie de «Keep me signed in» dura SESION_DIAS en el navegador, pero el token de la hoja
# valía hasta el siguiente login o logout: una cookie copiada servía para siempre. Ahora
# `validate_session` la rechaza si la cuenta lleva más de SESION_DIAS sin usarse (el heartbeat
# apunta `SessionTime` cada 50 s mientras está abierta). El mismo número que `session_cookie._DIAS`.
SESION_DIAS = 7
# Entrada: tras LOGIN_MAX_FALLOS fallos seguidos de una cuenta (en LOGIN_VENTANA s), hay que
# esperar LOGIN_ESPERA s desde el último; y con LOGIN_MAX_PROCESO fallos en un minuto en TODA la
# app, espera todo el mundo (cada intento cuesta ~0,2 s de PBKDF2). Restaurar: más de
# RESTAURAR_MAX_FALLOS cookies que no valen en un minuto y se deja de preguntar a la hoja (cada
# una es una lectura de `Login`, y la cuota de 60/min es de TODA la app): se pide la contraseña.
LOGIN_MAX_FALLOS = 5
LOGIN_VENTANA = 600
LOGIN_ESPERA = 60
LOGIN_MAX_PROCESO = 60
RESTAURAR_MAX_FALLOS = 20
# ⚠️ El MISMO mensaje para «no existe» y «contraseña mal»: distintos decían qué cuentas existen.
ERROR_LOGIN = "Wrong username or password."
_FRENO = threading.Lock()
_FALLOS = {}              # usuario en minúsculas → [epoch de cada fallo reciente]
_FALLOS_PROCESO = []      # epoch de cada fallo de entrada, de todas las cuentas
_FALLOS_RESTAURAR = []    # epoch de cada cookie que no valió


def _clave_freno(usuario) -> str:
    return str(usuario or "").strip().lower()


def espera_login(usuario: str) -> int:
    """Segundos que faltan para poder volver a intentar entrar con `usuario` (0 = ya)."""
    ahora = time.time()
    with _FRENO:
        _FALLOS_PROCESO[:] = [x for x in _FALLOS_PROCESO if ahora - x < 60]
        if len(_FALLOS_PROCESO) >= LOGIN_MAX_PROCESO:
            return max(1, int(60 - (ahora - _FALLOS_PROCESO[0])) + 1)
        f = [x for x in _FALLOS.get(_clave_freno(usuario), []) if ahora - x < LOGIN_VENTANA]
        if len(f) >= LOGIN_MAX_FALLOS and ahora - f[-1] < LOGIN_ESPERA:
            return max(1, int(LOGIN_ESPERA - (ahora - f[-1])) + 1)
    return 0


def _anotar_fallo_login(usuario: str) -> None:
    ahora = time.time()
    k = _clave_freno(usuario)
    with _FRENO:
        _FALLOS[k] = [x for x in _FALLOS.get(k, []) if ahora - x < LOGIN_VENTANA] + [ahora]
        _FALLOS_PROCESO.append(ahora)
        if len(_FALLOS) > 2000:            # que no crezca sin fin: fuera lo que ya no cuenta
            for kk in [kk for kk, v in _FALLOS.items() if not v or ahora - v[-1] >= LOGIN_VENTANA]:
                _FALLOS.pop(kk, None)


def _olvidar_fallos_login(usuario: str) -> None:
    with _FRENO:
        _FALLOS.pop(_clave_freno(usuario), None)


def _restaurar_frenado() -> bool:
    ahora = time.time()
    with _FRENO:
        _FALLOS_RESTAURAR[:] = [x for x in _FALLOS_RESTAURAR if ahora - x < 60]
        return len(_FALLOS_RESTAURAR) >= RESTAURAR_MAX_FALLOS


def _anotar_restaurar_fallido() -> None:
    with _FRENO:
        _FALLOS_RESTAURAR.append(time.time())


def _token_igual(guardado, dado) -> bool:
    """Comparación en tiempo constante (un `!=` corta en el primer carácter distinto)."""
    a, b = str(guardado or "").strip(), str(dado or "").strip()
    return bool(a) and hmac.compare_digest(a.encode("utf-8"), b.encode("utf-8"))


def _sesion_caducada(rec) -> bool:
    try:
        ts = int(float(rec.get("SessionTime", 0) or 0))
    except Exception:
        ts = 0
    return ts <= 0 or (time.time() - ts) > SESION_DIAS * 24 * 3600


# ── Hash de contraseñas ──────────────────────────────────────
def hash_password(pw: str, iterations: int = 200_000) -> str:
    salt = os.urandom(16)
    dk = hashlib.pbkdf2_hmac("sha256", pw.encode("utf-8"), salt, iterations)
    return f"pbkdf2$sha256${iterations}${salt.hex()}${dk.hex()}"


def verify_password(pw: str, stored: str) -> bool:
    try:
        _algo, _h, iters, salt_hex, hash_hex = stored.split("$")
        dk = hashlib.pbkdf2_hmac("sha256", pw.encode("utf-8"),
                                 bytes.fromhex(salt_hex), int(iters))
        return hmac.compare_digest(dk.hex(), hash_hex)
    except Exception:
        return False


# ── Conexión a la hoja Login ─────────────────────────────────
def is_configured() -> bool:
    return timeclock._secrets_present()


def _get_login_ws():
    # El handle (y la migración de columnas) se cachea una vez por proceso en
    # timeclock.get_sheet → no re-lee la cabecera en cada llamada.
    if not timeclock._secrets_present():
        return None, t("Access is not configured (credentials missing from Secrets).")
    try:
        return timeclock.get_sheet(LOGIN_SHEET, tuple(LOGIN_HEADERS)), None
    except Exception as e:
        return None, f"{t('Could not open the Login sheet')}: {e}"


def _get_groups_ws():
    if not timeclock._secrets_present():
        return None, t("Access is not configured (credentials missing from Secrets).")
    try:
        return timeclock.get_sheet(GROUPS_SHEET, tuple(GROUPS_HEADERS)), None
    except Exception as e:
        return None, f"{t('Could not open the Groups sheet')}: {e}"


# ── Lectura CACHEADA del sheet Login (para rutas de display, no de sesión) ──
# list_users / get_user se llaman en CADA rerun de los paneles (p. ej. el
# dropdown de asignar campo, la gestión de contacto). Sin caché, cada slider
# disparaba una lectura del sheet. Se cachea 30 s y se invalida al escribir.
# OJO: las rutas críticas de sesión ("primero gana": start_session, heartbeat,
# end_session, verify_login) NO usan este caché — leen fresco para no permitir
# una 2ª sesión con datos vencidos.
@st.cache_data(ttl=120, show_spinner=False)
def _login_records_cached():
    """Registros de "Login" (por lote, v339)."""
    from core import hojas          # perezoso: evita el ciclo con timeclock
    return hojas.registros("Login", LOGIN_HEADERS) or []


def _invalidate_login():
    # ⚠️ v339: además de la caché propia hay que tirar el LOTE compartido
    # (`hojas._lote`). Si no, tras escribir el dato seguiría saliendo del lote
    # cacheado hasta 120 s y parecería que no se guardó.
    from core import hojas
    hojas.invalidar("Login")
    try:
        _login_records_cached.clear()
    except Exception:
        pass


# ── Gestión de grupos ────────────────────────────────────────
@st.cache_data(ttl=120, show_spinner=False)
def _group_records_leidos() -> list:
    """Registros de "Grupos" (por lote, v339). Si no se pueden leer, lanza (v769)."""
    from core import hojas          # perezoso: evita el ciclo con timeclock
    return hojas.registros("Groups", GROUPS_HEADERS) or []


# ⚠️ v769 · ACC-02: de «Groups» salen el LIBRO y la hora de cada empresa, y casi nunca cambia. Si ahora no se puede leer,
# vale lo último que se leyó bien en este proceso (se dice en el registro); si nunca se ha leído, el fallo sube.
_GRUPOS_BUENOS = []


def _group_records() -> list:
    try:
        recs = _group_records_leidos()
    except LecturaFallida:
        if not _GRUPOS_BUENOS:
            raise
        logger.warning("auth: «Groups» no se puede leer ahora: se usa lo último que se leyó bien")
        return [dict(r) for r in _GRUPOS_BUENOS]
    _GRUPOS_BUENOS[:] = [dict(r) for r in recs]
    return recs


_group_records.clear = _group_records_leidos.clear


def _invalidate_groups():
    # ⚠️ v339: además de la caché propia hay que tirar el LOTE compartido
    # (`hojas._lote`). Si no, tras escribir, el dato seguiría saliendo del lote
    # cacheado hasta 120 s y parecería que no se guardó.
    from core import hojas
    hojas.invalidar("Login")
    _GRUPOS_BUENOS.clear()              # v769 · acaba de cambiar: lo «último bueno» ya no lo es
    try:
        _group_records_leidos.clear()
    except Exception:
        pass


GRUPO_A_LA_VISTA = ["Group", "Description", "Active", "TimeZone"]


def list_groups(only_active: bool = False) -> list:
    """Grupos (lectura CACHEADA: se llamaba en cada render de los paneles del propietario)."""
    out = []
    for r in _group_records():
        activo = str(r.get("Active", "SI")).strip().upper() in _ACTIVE_OK
        if only_active and not activo:
            continue
        # ⚠️ v771 · ACC-06: TODAS las columnas, como `list_users` desde v433. Con las cuatro escritas a mano, la pantalla del
        # propietario enseñaba vacío lo que la empresa tenía guardado (ABN, banco, impuesto, super) y «Save payroll settings»
        # le ponía la retención a 0. Quien pinta una lista elige qué enseña (`GRUPO_A_LA_VISTA`).
        out.append({**{h: str(r.get(h, "") or "").strip() for h in GROUPS_HEADERS},
                    "Group": str(r.get("Group", "")), "Description": str(r.get("Description", "")),
                    "Active": "SI" if activo else "NO"})
    return out


def group_timezone(grupo: str) -> str:
    """Zona horaria del grupo (`Grupos.Zona`), o '' si no está configurada.

    La usa `core.clock` para grabar y comparar 'hoy' en la hora local del grupo
    (cada empresa puede estar en otro país). Lectura cacheada (`_group_records`)."""
    g = (grupo or "").strip().lower()
    if not g:
        return ""
    for r in _group_records():
        if str(r.get("Group", "")).strip().lower() == g:
            return str(r.get("TimeZone", "")).strip()
    return ""


def set_group_timezone(grupo: str, zona: str) -> tuple:
    """El propietario fija la zona horaria de un grupo (p.ej. 'Australia/Sydney')."""
    gws, err = _get_groups_ws()
    if err:
        return False, err
    from core import hojas
    with hojas.cerrojo(gws):                # v768 · D3: la lectura que encuentra la fila y la escritura, juntas (`hojas.cerrojo`)
        try:
            col = gws.row_values(1).index("TimeZone") + 1
        except ValueError:
            return False, t("The Zona column does not exist yet in the Groups sheet.")
        for i, r in enumerate(valores.canonizar(columnas.canonizar(gws.get_all_records(numericise_ignore=["all"])), LOGIN_SHEET)):
            if str(r.get("Group", "")).strip().lower() == (grupo or "").strip().lower():
                try:
                    gws.update_cell(i + 2, col, str(zona or "").strip())
                    _invalidate_groups()
                    return True, t("Time zone updated.")
                except Exception as e:
                    return False, f"Error: {e}"
    return False, t("Company not found.")


def group_margin_default(grupo: str) -> float:
    """Margen (%) con el que ARRANCA una línea nueva de cotización (`Grupos.MargenDefault`).

    ⚠️ Este valor YA NO tiene nada que ver con la ganancia de un proyecto: el modelo de
    «% sobre la mano de obra» se eliminó, y hoy la ganancia de una obra es un IMPORTE por
    rubro (por hora de cada persona, o fija por obra).

    Lo único que hace ahora es dar un punto de partida al añadir un artículo del catálogo
    a una cotización (`quotes_ui`), donde lo que se teclea es la GANANCIA en dinero y el %
    se deriva (v355). Es el precio AL CLIENTE, no lo que se estima ganar en la obra.
    """
    g = (grupo or "").strip().lower()
    if not g:
        return 0.0
    for r in _group_records():
        if str(r.get("Group", "")).strip().lower() == g:
            try:
                return float(str(r.get("DefaultMargin", "") or 0).replace(",", "."))
            except Exception:
                return 0.0
    return 0.0


def set_group_margin_default(grupo: str, pct) -> tuple:
    """El propietario fija el margen % por defecto de un grupo."""
    gws, err = _get_groups_ws()
    if err:
        return False, err
    from core import hojas
    with hojas.cerrojo(gws):                # v768 · D3: la lectura que encuentra la fila y la escritura, juntas (`hojas.cerrojo`)
        try:
            col = gws.row_values(1).index("DefaultMargin") + 1
        except ValueError:
            return False, t("The MargenDefault column does not exist yet in the Groups sheet.")
        for i, r in enumerate(valores.canonizar(columnas.canonizar(gws.get_all_records(numericise_ignore=["all"])), LOGIN_SHEET)):
            if str(r.get("Group", "")).strip().lower() == (grupo or "").strip().lower():
                try:
                    gws.update_cell(i + 2, col, str(pct))
                    _invalidate_groups()
                    return True, t("Default margin updated.")
                except Exception as e:
                    return False, f"Error: {e}"
    return False, t("Company not found.")


def group_num_setting(grupo: str, field: str, default: float = 0.0) -> float:
    """Lee un ajuste numérico del grupo (columna `field` de Grupos). Cacheado.

    Usado por los defaults de nómina (SuperDefault, RetencionDefault). `default`
    si el grupo/columna no está."""
    g = (grupo or "").strip().lower()
    if not g:
        return default
    for r in _group_records():
        if str(r.get("Group", "")).strip().lower() == g:
            raw = str(r.get(field, "")).strip()
            if raw == "":
                return default
            try:
                return float(raw.replace(",", "."))
            except Exception:
                return default
    return default


def set_group_setting(grupo: str, field: str, val) -> tuple:
    """Fija un ajuste del grupo (columna `field`). Escribe TEXTO.

    ⚠️ v483 — se llamaba `set_group_num_setting`, pero nunca fue numérica: siempre
    escribió `str(val)`. El nombre mentía y habría empujado a clonarla para los
    ajustes de texto (ABN, razón social, mapa contable), que es como se acaba con
    dos funciones que hacen lo mismo y se desincronizan. Se renombra en vez de
    dejar un alias: un concepto, una definición (v323)."""
    gws, err = _get_groups_ws()
    if err:
        return False, err
    from core import hojas
    with hojas.cerrojo(gws):                # v768 · D3: la lectura que encuentra la fila y la escritura, juntas (`hojas.cerrojo`)
        try:
            col = gws.row_values(1).index(field) + 1
        except ValueError:
            return False, f"{t('The column')} {field} {t('does not exist yet in the Groups sheet.')}"
        fila, _r = _grupo_fresco(gws, grupo)
        if fila is None:
            return False, t("Company not found.")
        try:
            gws.update_cell(fila, col, str(val))
            _invalidate_groups()
            return True, f"{field} actualizado."
        except Exception as e:
            return False, f"Error: {e}"


def _grupo_fresco(gws, grupo: str):
    """(fila de la hoja, registro) del grupo leídos FRESCOS, o (None, None).

    Una sola búsqueda para quien escribe (`set_group_setting`) y quien lee para
    escribir después (`group_text_setting_fresco`): si divergieran, uno podría leer
    una fila y el otro escribir en otra.
    """
    g = (grupo or "").strip().lower()
    for i, r in enumerate(valores.canonizar(columnas.canonizar(gws.get_all_records(numericise_ignore=["all"])), LOGIN_SHEET)):
        if str(r.get("Group", "")).strip().lower() == g:
            return i + 2, r
    return None, None


def group_text_setting_fresco(grupo: str, field: str, default: str = "") -> str:
    """Como `group_text_setting`, pero SIN caché. Para leer-fusionar-escribir (v492).

    ⚠️ LANZA si no puede leer, en vez de devolver `default`: quien fusiona sobre lo
    leído escribiría el resultado, y tratar un fallo de lectura como «no había nada»
    borraría lo que sí había guardado.
    """
    gws, err = _get_groups_ws()
    if err:
        raise RuntimeError(err)
    _f, r = _grupo_fresco(gws, grupo)
    if r is None:
        raise LookupError(t("Company not found."))
    v = r.get(field, "")
    return str(v) if v not in (None, "") else default


def group_text_setting(grupo: str, field: str, default: str = "") -> str:
    """Lee un ajuste de TEXTO del grupo (columna `field` de Groups). Cacheado.

    Hermano de `group_num_setting`: mismo recorrido, sin convertir a número. Lo usan
    la identidad fiscal (ABN, razón social) y el mapa contable, que son cadenas.
    `default` si el grupo no está, la columna no existe todavía o viene vacía — o sea
    que una hoja sin migrar no rompe nada, se comporta como antes.
    """
    g = (grupo or "").strip().lower()
    if not g:
        return default
    for r in _group_records():
        if str(r.get("Group", "")).strip().lower() == g:
            return str(r.get(field, "") or "").strip() or default
    return default


def group_tax_default(grupo: str) -> float:
    """Impuesto (%) por defecto del grupo para facturas (GST/IVA). `Grupos.ImpuestoDefault`.

    Editable por factura. Australia = 10 (GST). Lectura cacheada. 0.0 si no está."""
    g = (grupo or "").strip().lower()
    if not g:
        return 0.0
    for r in _group_records():
        if str(r.get("Group", "")).strip().lower() == g:
            try:
                return float(str(r.get("DefaultTax", "") or 0).replace(",", "."))
            except Exception:
                return 0.0
    return 0.0


def set_group_tax_default(grupo: str, pct) -> tuple:
    """El propietario fija el impuesto % por defecto (GST/IVA) de un grupo."""
    gws, err = _get_groups_ws()
    if err:
        return False, err
    from core import hojas
    with hojas.cerrojo(gws):                # v768 · D3: la lectura que encuentra la fila y la escritura, juntas (`hojas.cerrojo`)
        try:
            col = gws.row_values(1).index("DefaultTax") + 1
        except ValueError:
            return False, t("The ImpuestoDefault column does not exist yet in the Groups sheet.")
        for i, r in enumerate(valores.canonizar(columnas.canonizar(gws.get_all_records(numericise_ignore=["all"])), LOGIN_SHEET)):
            if str(r.get("Group", "")).strip().lower() == (grupo or "").strip().lower():
                try:
                    gws.update_cell(i + 2, col, str(pct))
                    _invalidate_groups()
                    return True, t("Default tax updated.")
                except Exception as e:
                    return False, f"Error: {e}"
    return False, t("Company not found.")


def add_group(nombre: str, descripcion: str = "", zona: str = "") -> tuple:
    gws, err = _get_groups_ws()
    if err:
        return False, err
    nombre = (nombre or "").strip()
    if not nombre:
        return False, t("The group name is required.")
    from core import hojas
    with hojas.cerrojo(gws):                # v768 · D3 (AAL05): la comprobación de «ya está» y el alta, juntas (`hojas.cerrojo`)
        for r in valores.canonizar(columnas.canonizar(gws.get_all_records(numericise_ignore=["all"])), LOGIN_SHEET):
            if str(r.get("Group", "")).strip().lower() == nombre.lower():
                return False, f"{t('Group')} '{nombre}' {t('already exists.')}"
        try:
            gws.append_row([nombre, descripcion, "SI", zona], value_input_option="RAW")
        except Exception as e:
            return False, t("Error creating the group: {e}", e=e)
    _invalidate_groups()
    return True, f"Grupo '{nombre}' creado."


def delete_group(nombre: str) -> tuple:
    gws, err = _get_groups_ws()
    if err:
        return False, err
    from core import hojas
    # ⚠️ v778 · ACC-12: con su fila se va su `SheetID`, el único sitio que dice cuál es su libro. Con gente o con obras dentro no se
    # borra: seguían entrando, veían la app vacía y sus datos quedaban en un fichero que nadie sabía cuál era
    try:
        _n = de_la_empresa(nombre)
    except Exception as e:
        logger.warning("auth: no se pudo mirar qué tiene %s: %s", nombre, e)
        return False, t("What this company has could not be checked just now, so it was not deleted. Try again in a few seconds.")
    if _n["activos"] or _n["obras"]:
        return False, t("«{g}» can't be deleted: it has {u} active account(s) and {p} project(s) or job(s). Deactivate its accounts and "
                        "delete its projects first.", g=nombre, u=_n["activos"], p=_n["obras"])
    with hojas.cerrojo(gws):                # v768 · D3: la lectura que encuentra la fila y la escritura, juntas (`hojas.cerrojo`)
        for i, r in enumerate(valores.canonizar(columnas.canonizar(gws.get_all_records(numericise_ignore=["all"])), LOGIN_SHEET)):
            if str(r.get("Group", "")).strip().lower() == (nombre or "").strip().lower():
                try:
                    gws.delete_rows(i + 2)
                    _invalidate_groups()
                    return True, f"{t('Group')} '{nombre}' {t('deleted.')}"
                except Exception as e:
                    return False, f"Error: {e}"
    return False, t("Company not found.")


def de_la_empresa(nombre) -> dict:
    """{usuarios, activos, obras} de una empresa: lo que hay que mirar antes de borrarla. Un fallo de lectura SUBE (no es un 0)."""
    from core import projects as P, tenant
    lws, err = _get_login_ws()
    if err:
        raise LecturaFallida("Login")
    us = [u for u in _records(lws) if str(u.get("Group", "")).strip().casefold() == str(nombre or "").strip().casefold()]
    with tenant.como_grupo(nombre):
        obras = [p for p in P.list_projects(nombre, incluir_archivados=True, incluir_internos=True, incluir_trabajos=True)]
    return {"usuarios": len(us), "activos": sum(1 for u in us if activo(u)), "obras": len(obras)}


def _records(lws):
    return valores.canonizar(columnas.canonizar(lws.get_all_records(numericise_ignore=["all"])), LOGIN_SHEET)


def _find_row(lws, usuario):
    """Devuelve (row_index_1based, record) o (None, None).

    ⚠️ Un fallo de la API se PROPAGA a propósito (no se traga aquí). `(None, None)`
    significa "el usuario no está en la hoja", y las rutas de sesión lo interpretan
    como EXPULSAR. Si esta función se tragara un 429/503 y devolviera `(None, None)`,
    un hipo de Google echaría a todo el mundo. Cada llamador decide qué hacer ante
    un error de lectura — ver `heartbeat`/`validate_session`/`start_session`.
    """
    usuario = (usuario or "").strip().lower()
    for i, r in enumerate(_records(lws)):
        if str(r.get("User", "")).strip().lower() == usuario:
            return i + 2, r
    return None, None


# ── Autenticación ────────────────────────────────────────────
_HAY_USUARIOS = False      # v653 · una vez visto, ya no se vuelve a preguntar (Login no se vacía)


def has_any_user() -> bool:
    """¿Hay alguna cuenta? (si no, la pantalla de entrada ofrece crear el propietario).

    ⚠️ v653 · Se pinta en CADA carga de la pantalla de entrada, sin sesión: leía `Login` entera
    cada vez, y cualquiera que recargara esa página gastaba la cuota de 60 lecturas/min de toda
    la app. Ahora: la lectura en lote, y una vez que hay cuentas, ni eso (`Login` no se vacía
    nunca: reabriría el bootstrap)."""
    global _HAY_USUARIOS
    if _HAY_USUARIOS:
        return True
    try:
        if _login_records_cached():
            _HAY_USUARIOS = True
            return True
    except Exception:
        pass
    lws, err = _get_login_ws()
    if err:
        return True   # si no se puede leer, no ofrecer setup inicial
    try:
        _hay = len(_records(lws)) > 0
    except Exception:
        return True
    if _hay:
        _HAY_USUARIOS = True
    return _hay


_HASH_DE_NADIE = hash_password("copex-nadie-tiene-esta")        # el de una cuenta que no existe (`verify_login`)


def verify_login(usuario: str, pw: str) -> dict:
    """Usuario y contraseña → {ok, usuario, rol, nombre, grupo} o {ok: False, error}.

    v653 · Con freno (`espera_login`) y el MISMO mensaje si la cuenta no existe o la contraseña
    no vale; «Inactive user» solo con la contraseña buena (antes delataba cuentas). Lee de la
    lectura en lote de `Login` (la de `get_user`; las escrituras de cuentas la invalidan): cada
    intento leía la hoja entera. Si el lote no responde, la lectura directa de siempre."""
    usuario = (usuario or "").strip()
    _esp = espera_login(usuario)
    if _esp:
        return {"ok": False, "error": t("Too many failed attempts. Try again in {s} s.", s=_esp)}
    recs = _login_records_cached()
    if not recs:
        lws, err = _get_login_ws()
        if err:
            return {"ok": False, "error": err}
        recs = _records(lws)
    for r in recs:
        if str(r.get("User", "")).strip().lower() == usuario.lower():
            if verify_password(pw, str(r.get("Password", ""))):
                if str(r.get("Active", "SI")).strip().upper() not in _ACTIVE_OK:
                    return {"ok": False, "error": t("Inactive user.")}
                _olvidar_fallos_login(usuario)
                return {"ok": True,
                        "usuario": str(r.get("User", "")),
                        "rol":     str(r.get("Role", "field")).strip().lower(),
                        "nombre":  str(r.get("Name", "")) or usuario,
                        "grupo":   str(r.get("Group", "")).strip()}
            break
    else:
        # ⚠️ v778 · ACC-15: el MISMO trabajo aunque la cuenta no exista. Con una que existe tardaba 112 ms y con una que no, 0,1: el
        # mensaje era el mismo (v653), pero el reloj decía cuáles hay
        verify_password(pw, _HASH_DE_NADIE)
    _anotar_fallo_login(usuario)
    return {"ok": False, "error": t(ERROR_LOGIN)}


# ── Sesión única por cuenta ("primero gana") ─────────────────
# Motivo EXACTO del bloqueo por conflicto de sesión. Es una constante (y no un
# literal suelto) porque la UI la compara para decidir si ofrece el botón
# "cerrar la otra sesión e iniciar aquí": ese botón solo tiene sentido cuando
# hay otra sesión de verdad, no cuando la hoja no respondió.
#
# ⚠️ NO lleva `t()`: esto se evalúa AL IMPORTAR el módulo, cuando todavía no hay
# sesión, así que la traducción quedaría CONGELADA en el idioma de ese momento — y
# con el diccionario español lleno, el usuario vería inglés aquí y solo aquí. Peor
# aún: si alguien lo "arreglara" traduciendo un lado de la comparación y no el otro,
# `tok == SESION_OCUPADA` dejaría de casar y **el botón de «cerrar la otra sesión»
# desaparecería** sin dar ningún error. La constante es el CENTINELA (dato interno,
# se compara) y la traducción va donde se PINTA (`auth_ui`), que es la misma
# separación etiqueta/dato de todo el módulo i18n.
SESION_OCUPADA = "This account already has an active session on another device."


def _session_active(rec) -> bool:
    """¿La cuenta tiene una sesión viva? (token no vacío y heartbeat reciente)."""
    if not str(rec.get("SessionToken", "")).strip():
        return False
    # ⚠️ NO `t`: ese nombre es la función de traducción a nivel de módulo, y usarlo
    # aquí la taparía en TODO el ámbito de la función — el fallo de v437/v439/v440.
    # Renombrado ANTES de traducir, que es el orden que evita el daño (pre_i18n).
    try:
        _ts = int(float(rec.get("SessionTime", 0)))
    except Exception:
        _ts = 0
    return (int(time.time()) - _ts) < SESSION_TIMEOUT


def start_session(usuario: str) -> tuple:
    """Intenta abrir sesión única. (True, token) si la cuenta está libre;
    (False, motivo) si ya hay una sesión activa en otro dispositivo."""
    lws, err = _get_login_ws()
    if err:
        return False, err
    from core import hojas
    with hojas.cerrojo(lws):                # v768 · D3: la lectura que encuentra la fila y la escritura, juntas (`hojas.cerrojo`)
        try:
            row, rec = _find_row(lws, usuario)
        except Exception:
            # Sin leer la hoja no se puede saber si la cuenta ya tiene sesión activa.
            # Se BLOQUEA (no se abre a ciegas) pero con un mensaje accionable.
            return False, t("Could not verify the session (the sheet did not respond). Try again in a few seconds.")
        if row is None:
            return False, t("User not found.")
        if _session_active(rec):
            return False, SESION_OCUPADA
        token = uuid.uuid4().hex
        try:
            lws.update_cell(row, _COL["SessionToken"], token)
            lws.update_cell(row, _COL["SessionTime"], str(int(time.time())))
        except Exception as e:
            return False, f"{t('Could not sign in')}: {e}"
    return True, token


def heartbeat(usuario: str, token: str) -> bool:
    """Marca vida si el token sigue vigente. False si fue desplazado (o expiró y lo tomó otro)."""
    lws, err = _get_login_ws()
    return _heartbeat_con(lws, err, usuario, token)


def _heartbeat_con(lws, err, usuario: str, token: str) -> bool:
    """El cuerpo de `heartbeat` con la hoja ya abierta (v528): lo que corre en el hilo."""
    if err:
        return True   # error transitorio de la API → no expulsar
    from core import hojas
    with hojas.cerrojo(lws):                # v768 · D3: la lectura que encuentra la fila y la escritura, juntas (`hojas.cerrojo`)
        try:
            row, rec = _find_row(lws, usuario)
        except Exception:
            # Misma razón que el `if err` de arriba: la lectura también puede fallar
            # por un 429/503 de Google. Sin esta guarda el traceback subía hasta app.py
            # y tumbaba la app entera — y el heartbeat es la PRIMERA llamada a Sheets
            # de cada carga de página, así que era siempre la que se comía el fallo.
            return True
        if row is None:
            return False
        if not _token_igual(rec.get("SessionToken", ""), token):
            return False
        if not activo(rec):             # v778 · ACC-03: desactivada (también si se hizo a mano en la hoja): fuera
            return False
        try:
            lws.update_cell(row, _COL["SessionTime"], str(int(time.time())))
        except Exception as e:
            # El silencio es DELIBERADO (v289: un hipo de la API no puede tumbar la
            # app, y el heartbeat es la primera llamada de cada carga). Pero mudo del
            # todo tampoco: sin rastro, una racha de 429 parece "la sesión se cae sola".
            logger.warning("auth: heartbeat de %s no pudo escribir: %s", usuario, e)
    return True


# ── El heartbeat en SEGUNDO PLANO (v528) ─────────────────────────────────────
# ⚠️ Cada 50 s el heartbeat lee `Login` ENTERO y escribe una celda: medido en producción,
# ~1,9 s de clic parado cada vez que tocaba, sin que el usuario hubiera pedido nada. Ahora
# corre en un hilo y la página NO lo espera. Lo que cambia es CUÁNDO se expulsa: con el
# resultado de ese hilo, en la primera pasada después de que termine (segundos más tarde),
# no en la misma. La regla no cambia: solo expulsa un token DESPLAZADO; un fallo de
# Google nunca (el propio `heartbeat` devuelve True ante un error).
# ⚠️ El hilo NO toca Streamlit: el handle de `Login` se resuelve ANTES, en la pasada, y
# ahí dentro solo hay gspread. Así no hace falta contexto de script ni se llena el log de
# «missing ScriptRunContext».
_HB_LOCK = threading.Lock()
_HB = {}            # (usuario, token) → {"hilo": Thread|None, "ok": bool|None, "t": epoch}
_HB_VIDA = 15 * 60  # un resultado que nadie mira en 15 min es de una sesión que ya no está


def _hb_hilo(clave, lws, usuario, token):
    try:
        ok = bool(_heartbeat_con(lws, None, usuario, token))
    except Exception as e:                       # un hilo que muere no puede expulsar a nadie
        logger.warning("auth: heartbeat en segundo plano de %s falló: %s", usuario, e)
        ok = True
    with _HB_LOCK:
        # ⚠️ v533 · Solo se apunta si la entrada sigue siendo de ESTE hilo: si entre tanto se
        # olvidó (`heartbeat_olvidar`), un veredicto calculado antes no puede volver a entrar.
        if (_HB.get(clave) or {}).get("hilo") is threading.current_thread():
            _HB[clave] = {"hilo": None, "ok": ok, "t": time.time()}


def heartbeat_en_fondo(usuario: str, token: str) -> None:
    """Lanza un heartbeat en un hilo (si no hay ya uno en marcha para esta sesión)."""
    lws, err = _get_login_ws()
    if err or lws is None:
        return                                    # sin hoja no se expulsa (como `heartbeat`)
    clave = (str(usuario), str(token))
    ahora = time.time()
    with _HB_LOCK:
        for k in [k for k, v in _HB.items() if v["hilo"] is None and ahora - v["t"] > _HB_VIDA]:
            _HB.pop(k, None)
        if (_HB.get(clave) or {}).get("hilo") is not None:
            return
        h = threading.Thread(target=_hb_hilo, args=(clave, lws, usuario, token),
                             name="heartbeat", daemon=True)
        _HB[clave] = {"hilo": h, "ok": (_HB.get(clave) or {}).get("ok"), "t": ahora}
    h.start()


def heartbeat_resultado(usuario: str, token: str):
    """Lo que dijo el ÚLTIMO heartbeat que terminó: True, False (desplazado) o None."""
    with _HB_LOCK:
        return (_HB.get((str(usuario), str(token))) or {}).get("ok")


def heartbeat_olvidar(usuario: str, token: str) -> None:
    """Tira el veredicto guardado de esa sesión (v533).

    ⚠️ El veredicto vive en el PROCESO, con la clave (usuario, token), y un `False` se quedaba
    ahí. Visto en producción el 30/09: se simuló que otro dispositivo tomaba la cuenta, la
    sesión salió expulsada —bien—, se repuso el token y, al recargar, la cookie restauró la
    sesión… y la app la volvió a expulsar AL INSTANTE con el veredicto viejo, sin volver a
    preguntar a la hoja (la expulsión corta la pasada antes de lanzar otro heartbeat). En la
    vida real un token desplazado no vuelve a valer, pero una lectura de `Login` que una vez
    no traiga la fila dejaría a alguien expulsado con su cookie buena hasta teclear la
    contraseña — y antes de v528 una recarga lo arreglaba sola.
    Se olvida en dos sitios: al EXPULSAR (el veredicto ya se usó) y al RESTAURAR una sesión
    desde la cookie (se acaba de validar contra la hoja: lo guardado es más viejo).
    """
    with _HB_LOCK:
        _HB.pop((str(usuario), str(token)), None)


HB_CADA_S = 50


def sesion_viva(entrada=False) -> bool:
    """¿La sesión de esta pestaña sigue valiendo? Lo último que dijo el heartbeat y, si han pasado más de 50 s, lanza otro en segundo
    plano. False → hay que expulsar (`app.py`, que es la `entrada`: solo ella lanza el primero).

    ⚠️ v778 · IAS-03: vivía escrita en `app.py`, que NO corre cuando lo que se repinta es un fragmento: con el panel del asistente
    abierto, quien había sido expulsado de su cuenta seguía preguntando por el dinero y confirmando tarjetas a su nombre."""
    a = st.session_state.get("auth") or {}
    u, tk = a.get("usuario", ""), a.get("token", "")
    if heartbeat_resultado(u, tk) is False:
        return False
    _ult = st.session_state.get("_hb_last")
    if (entrada or _ult) and time.time() - (_ult or 0) > HB_CADA_S:
        st.session_state["_hb_last"] = time.time()
        heartbeat_en_fondo(u, tk)
    return True


def validate_session(usuario: str, token: str) -> dict:
    """Para el login persistente (cookie): si el token coincide con la sesión viva
    del usuario, devuelve sus datos de login; si no, {}."""
    if not (str(usuario).strip() and str(token).strip()):
        return {}
    # v653 · con demasiadas cookies malas en el último minuto ya no se pregunta a la hoja
    # (cada una es una lectura de `Login`): quien sea, escribe la contraseña.
    if _restaurar_frenado():
        return {}
    lws, err = _get_login_ws()
    if err:
        return {}
    try:
        _, rec = _find_row(lws, usuario)
    except Exception:
        return {}   # no se pudo leer → no restaurar (se pide login, no se rompe)
    # v653 · tiempo constante, y la sesión CADUCA: más de SESION_DIAS sin usarse no se restaura
    if not rec or not _token_igual(rec.get("SessionToken", ""), token) or _sesion_caducada(rec):
        _anotar_restaurar_fallido()
        return {}
    if str(rec.get("Active", "SI")).strip().upper() not in _ACTIVE_OK:
        return {}
    return {"usuario": str(rec.get("User", "")),
            "rol":     str(rec.get("Role", "field")).strip().lower(),
            "nombre":  str(rec.get("Name", "")) or usuario,
            "grupo":   str(rec.get("Group", "")).strip(),
            "token":   token}


def get_user(usuario: str) -> dict:
    """Registro del usuario (dict) o {} si no existe/no se puede leer (cacheado).
    Uso para contacto/display; las rutas de sesión leen fresco vía _find_row."""
    usuario = (usuario or "").strip().lower()
    for r in _login_records_cached():
        if str(r.get("User", "")).strip().lower() == usuario:
            return r
    return {}


def set_contact(usuario: str, email: str = None, telegram: str = None) -> tuple:
    """Actualiza Email y/o TelegramChatID del usuario (para notificaciones)."""
    lws, err = _get_login_ws()
    if err:
        return False, err
    from core import hojas
    with hojas.cerrojo(lws):                # v768 · D3: la lectura que encuentra la fila y la escritura, juntas (`hojas.cerrojo`)
        row, _ = _find_row(lws, usuario)
        if row is None:
            return False, t("User not found.")
        # ⚠️ v557 · se validaba NADA: había guardados «driver 1» y «x@hotmai.commomo», y
        # con ellos los avisos no llegan a nadie sin que la pantalla lo diga. Vacío vale
        # (borrar el correo); lo que NO es un correo, no. La sospecha de errata no se
        # impone aquí: la decide quien lo escribe, en la pantalla.
        if email is not None and str(email).strip() and not revisar_email(email)["ok"]:
            return False, revisar_email(email)["motivo"]
        try:
            if email is not None:
                lws.update_cell(row, _COL["Email"], str(email).strip())
            if telegram is not None:
                lws.update_cell(row, _COL["TelegramChatID"], str(telegram).strip())
        except Exception as e:
            return False, f"{t('Error saving contact')}: {e}"
    _invalidate_login()
    return True, t("Contact updated.")


def end_session(usuario: str, token: str = None) -> bool:
    """Libera la cuenta al cerrar sesión (solo si el token coincide, o forzado si token=None).

    ⚠️ v778 · ACC-10: → si quedó CERRADA de verdad. Lo único que la cierra es vaciar el token en `Login`; si no se podía (un 429, la
    hoja ocupada) se tragaba el fallo, salía la pantalla de entrada y quien recargara volvía a entrar con esa cuenta."""
    lws, err = _get_login_ws()
    if err:
        return False
    from core import hojas
    with hojas.cerrojo(lws):                # v768 · D3: la lectura que encuentra la fila y la escritura, juntas (`hojas.cerrojo`)
        row, rec = _find_row(lws, usuario)
        if row is None:
            return True
        if token is None or _token_igual(rec.get("SessionToken", ""), token):
            try:
                lws.batch_update(_sin_sesion(row), value_input_option="RAW")
            except Exception as e:
                # ⚠️ Si esto falla, el token sigue vivo en la hoja y la sesión única
                # (v75) BLOQUEA el siguiente login durante 180 s: el usuario cierra
                # sesión, vuelve a entrar y le dice "ya hay una sesión activa".
                logger.warning("auth: no se pudo liberar la sesión de %s: %s "
                               "→ su próximo login puede salir bloqueado", usuario, e)
                return False
    return True


def cerrar_en_fondo(usuario: str, token: str, esperas=(3, 10, 30, 60)) -> None:
    """Sigue intentando cerrar esa sesión en un hilo (la hoja no contestaba al salir). El hilo no toca Streamlit (v528)."""
    from core import hojas
    lws, err = _get_login_ws()

    def _hilo():
        for s in esperas:
            time.sleep(s)
            try:
                with hojas.cerrojo(lws):
                    row, rec = _find_row(lws, usuario)
                    if row is not None and _token_igual(rec.get("SessionToken", ""), token):
                        lws.batch_update(_sin_sesion(row), value_input_option="RAW")
                return
            except Exception as e:
                logger.warning("auth: cerrar la sesión de %s, otra vez: %s", usuario, type(e).__name__)
    if not err and lws is not None and token:
        threading.Thread(target=_hilo, name="cerrar-sesion", daemon=True).start()


def _celda_login(row, col, valor) -> dict:
    from gspread.utils import rowcol_to_a1
    return {"range": rowcol_to_a1(row, col if isinstance(col, int) else _COL[col]), "values": [[valor]]}


def _sin_sesion(row) -> list:
    return [_celda_login(row, "SessionToken", ""), _celda_login(row, "SessionTime", "")]


def _celdas_de_acceso(row, usuario, col, valor, expulsa=True) -> list:
    """Lo que se escribe al cambiar un dato de acceso: el dato y, en la MISMA escritura, la sesión que esa cuenta tenga abierta, cerrada.

    ⚠️ v778 · ACC-03: desactivar a alguien, cambiarle la contraseña, el rol o la empresa no cortaba lo que ya tenía abierto: el rol y
    la empresa salen de su sesión. Un administrador desactivado seguía viendo y tocando las nóminas, y un móvil robado seguía
    entrando solo con su cookie después de cambiar la clave. Vaciado el token, el heartbeat lo saca en menos de un minuto y la
    cookie deja de valer. La propia sesión de quien lo hace, no."""
    _yo = str((st.session_state.get("auth") or {}).get("usuario", "")).strip().casefold()
    cs = [_celda_login(row, col, valor)]
    if expulsa and str(usuario or "").strip().casefold() != _yo:
        cs += _sin_sesion(row)
    return cs


def _ultimo_propietario(lws, rec) -> bool:
    """¿Es la única cuenta de propietario activa? (v778 · ACC-13: sin ninguna, nadie puede dar de alta empresas ni administradores,
    y el alta inicial no sale porque `Login` no está vacía). Con la hoja que se acaba de leer bajo el cerrojo."""
    if str(rec.get("Role", "")).strip().lower() != "owner" or not activo(rec):
        return False
    return sum(1 for r in _records(lws) if str(r.get("Role", "")).strip().lower() == "owner" and activo(r)) <= 1


def _es_el_ultimo() -> str:
    return t("This is the only active owner account: create or activate another owner first.")


# ── Gestión de usuarios ──────────────────────────────────────
# ⚠️ Lo que NUNCA sale de `list_users`: el hash de la contraseña y el token de sesión.
# La proyección existe por eso (v79: la tabla de usuarios no enseña el hash), no por
# capricho — así que no se puede sustituir por «devuelve la fila entera».
_CAMPOS_SECRETOS = ("Password", "SessionToken", "SessionTime")


def list_users(grupo: str = None) -> list:
    """Todos los usuarios, o solo los de un grupo si se indica (lectura cacheada).

    ⚠️ Devuelve **todas las columnas de `LOGIN_HEADERS` menos las secretas**, no una
    lista escrita a mano. Estaba a mano y, al añadir `FechaIngreso` (v433), el dato se
    guardaba bien y **`list_users` lo borraba al leerlo**: la hoja tenía la fecha y
    cualquier pantalla que preguntara por aquí veía "". No lanza, no avisa — la
    columna simplemente no existe para quien la lee. Misma familia que `auth._COL`
    escrito a mano: dos sitios que describen las mismas columnas.
    """
    _campos = [h for h in LOGIN_HEADERS if h not in _CAMPOS_SECRETOS]
    out = []
    for r in _login_records_cached():
        g = str(r.get("Group", "")).strip()
        if grupo is not None and g.lower() != grupo.strip().lower():
            continue
        fila = {h: str(r.get(h, "")) for h in _campos}
        fila["Group"] = g
        fila["Active"] = str(r.get("Active", "SI"))
        out.append(fila)
    return out


def fecha_ingreso(usuario: str):
    """Fecha de alta en la empresa como `date`, o None si no está puesta.

    ⚠️ Devuelve None —no una fecha inventada— cuando falta o no se entiende: quien
    llama tiene que poder DECIR que está estimando, en vez de enseñar un saldo que
    parece exacto (el patrón de v325 con «sin tarifa» vs «de baja»).
    """
    from core.num import parse_date as _pd
    try:
        return _pd((get_user(usuario) or {}).get("StartedOn"))
    except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
        raise
    except Exception:
        return None


def set_login_setting(usuario: str, campo: str, valor) -> tuple:
    """Fija una columna de `Login` de esa persona. Escribe TEXTO.

    Hermano de `set_group_setting` (v483). ⚠️ La columna se valida contra `_COL`
    —que se DERIVA de `LOGIN_HEADERS` desde v433— así que un nombre mal escrito da
    error en vez de escribir en ninguna parte; y **los campos secretos están
    prohibidos**, porque un setter genérico que pueda tocar `Password` o
    `SessionToken` es una puerta que no hace falta abrir.

    ⚠️ NO se refactorizan `set_rate` / `set_fecha_ingreso` / `set_contact` para que
    deleguen aquí: cada una tiene su propia validación y su propio mensaje, y están
    en el camino del login. Esto existe para los campos NUEVOS, que es donde la
    duplicación todavía no ha nacido.
    """
    if campo in _CAMPOS_SECRETOS:
        return False, f"{t('That field cannot be edited here')}: {campo}"
    if campo not in _COL:
        return False, f"{t('The column')} {campo} {t('does not exist in the Login sheet.')}"
    lws, err = _get_login_ws()
    if err:
        return False, err
    from core import hojas
    with hojas.cerrojo(lws):                # v768 · D3: la lectura que encuentra la fila y la escritura, juntas (`hojas.cerrojo`)
        row, rec = _find_row(lws, usuario)
        if row is None:
            return False, t("User not found.")
        _antes = dict(rec or {})
        _val = "" if valor is None else str(valor).strip()
        try:
            lws.update_cell(row, _COL[campo], _val)
        except Exception as e:
            return False, f"Error: {e}"
    _invalidate_login()
    # ⚠️ El apunte va DESPUÉS de escribir y fuera del try del guardado: el cambio ya
    # se hizo y no se puede deshacer porque falle el rastro (v343).
    try:
        from core import auditoria
        auditoria.registrar("usuario", usuario,
                            auditoria.diff(_antes, {campo: _val}),
                            grupo=str(_antes.get("Group", "")))
    except Exception as e:
        logger.warning("auth.set_login_setting: auditoría: %s", e)
    return True, t("Saved.")


def set_fecha_ingreso(usuario: str, fecha) -> tuple:
    """Fija la fecha de alta (ISO). Decide el año de vacaciones de esa persona."""
    lws, err = _get_login_ws()
    if err:
        return False, err
    from core import hojas
    with hojas.cerrojo(lws):                # v768 · D3: la lectura que encuentra la fila y la escritura, juntas (`hojas.cerrojo`)
        row, rec = _find_row(lws, usuario)
        if row is None:
            return False, t("User not found.")
        _antes = dict(rec or {})
        _val = "" if not fecha else str(fecha)[:10]
        try:
            lws.update_cell(row, _COL["StartedOn"], _val)
        except Exception as e:
            return False, f"Error: {e}"
    _invalidate_login()
    # v342: mueve el saldo de vacaciones de esa persona → deja rastro.
    try:
        from core import auditoria
        auditoria.registrar("usuario", usuario,
                            auditoria.diff(_antes, {"StartedOn": _val}),
                            grupo=str(_antes.get("Group", "")))
    except Exception as e:
        logger.warning("auth.set_fecha_ingreso: auditoría: %s", e)
    return True, t("Start date updated.")


def set_condiciones(usuario: str, casual, desde, vacaciones, enfermedad) -> tuple:
    """Las condiciones de una persona (v785 · D3 y D4): si es casual y DESDE CUÁNDO, y sus días de vacaciones y de baja al año
    (`None` = los de la empresa). Decide lo que se le paga en un festivo y el saldo que ve: deja rastro. (ok, mensaje)."""
    from core import condiciones as _CD
    for _n, _v in (("vacaciones", vacaciones), ("enfermedad", enfermedad)):
        if _v is not None and not 0 <= float(_v) <= 366:
            return False, t("The days per year go from 0 to 366.")
    lws, err = _get_login_ws()
    if err:
        return False, err
    from core import hojas
    with hojas.cerrojo(lws):
        row, rec = _find_row(lws, usuario)
        if row is None:
            return False, t("User not found.")
        _antes = dict(rec or {})
        _nuevo = {"CasualHistory": str(_antes.get("CasualHistory", "") or ""),
                  "AnnualLeaveDays": "" if vacaciones is None else f"{float(vacaciones):g}",
                  "SickLeaveDays": "" if enfermedad is None else f"{float(enfermedad):g}"}
        if _CD.es_casual(_antes, desde) != bool(casual):
            _nuevo["CasualHistory"] = _CD.poner_casual(_antes.get("CasualHistory"), casual, desde)
        _cambia = {c: v for c, v in _nuevo.items() if v != str(_antes.get(c, "") or "")}
        if not _cambia:
            return True, t("Nothing changed.")
        try:
            lws.batch_update([_celda_login(row, c, v) for c, v in _cambia.items()], value_input_option="RAW")
        except Exception as e:
            return False, f"Error: {e}"
    _invalidate_login()
    try:
        from core import auditoria
        auditoria.registrar("usuario", usuario, auditoria.diff(_antes, _cambia), grupo=str(_antes.get("Group", "")))
    except Exception as e:
        logger.warning("auth.set_condiciones: auditoría: %s", e)
    return True, t("Work conditions saved.")


def set_rate(usuario: str, tarifa, desde=None) -> tuple:
    """Tarifa por hora del usuario (para costear la mano de obra). `desde` (v774 · GAS-05, D3) = el día desde el que vale: las
    horas de antes conservan la suya; sin él, vale para todas (alguien que aún no tenía ninguna)."""
    from core import clock, tarifas as _TF
    lws, err = _get_login_ws()
    if err:
        return False, err
    from core import hojas
    with hojas.cerrojo(lws):                # v768 · D3: la lectura que encuentra la fila y la escritura, juntas (`hojas.cerrojo`)
        row, rec = _find_row(lws, usuario)
        if row is None:
            return False, t("User not found.")
        _antes = dict(rec or {})            # v342: el ANTES, de la fila que ya se leyó
        _hist = _TF.poner(_antes.get("RateHistory"), _antes.get("HourlyRate"), tarifa, desde)
        _hoy = _TF.en(_TF.leer(_hist), clock.today(str(_antes.get("Group", "")) or None))
        try:
            from core.num import col_letter as _cl
            lws.batch_update([{"range": f"{_cl(_COL['HourlyRate'])}{row}", "values": [[f"{_hoy:g}"]]},
                              {"range": f"{_cl(_COL['RateHistory'])}{row}", "values": [[_hist]]}], value_input_option="RAW")
        except Exception as e:
            return False, f"Error: {e}"
    _invalidate_login()
    # ⚠️ v342: la tarifa decide lo que se le paga a una persona y lo que se le cobra
    # al cliente. Es el cambio que más merece dejar rastro.
    try:
        from core import auditoria
        auditoria.registrar("usuario", usuario,
                            auditoria.diff(_antes, {"HourlyRate": tarifa}) if desde is None else
                            {"HourlyRate": [str(_antes.get("HourlyRate", "")), f"{_num_t(tarifa):g} (from {desde.isoformat()})"]},
                            grupo=str(_antes.get("Group", "")))
    except Exception as e:
        # Deja RASTRO (regla v323): `registrar` logea lo suyo, pero si revienta
        # `diff` o el import, el apunte se perdía en silencio.
        logger.warning("auth: no se pudo auditar la tarifa de %s: %s", usuario, e)
    return True, f"{t('Rate for')} '{usuario}' {t('updated.')}"


def activo(u) -> bool:
    """¿Esa cuenta puede entrar? (la misma regla que el login)."""
    return str((u or {}).get("Active", "SI")).strip().upper() in _ACTIVE_OK


def etiqueta_usuarios(users) -> dict:
    """`{usuario: etiqueta}` — el Nombre, con el LOGIN detrás **solo si se repite**.

    Misma regla que `projects.etiqueta_proyectos` (v306) aplicada a las personas: el
    login es la identidad y el nombre es comodidad, y el nombre PUEDE repetirse. En el
    grupo real hay dos logins llamados `lksdfkldsf` y dos `fijiofgjei`, así que una
    tabla que muestre solo el nombre deja filas que no se pueden distinguir — pasó en
    Nóminas (v319) y ya había pasado en el reporte de Horas (v151).

    `users` = iterable de dicts con `Usuario` y `Nombre`.
    """
    _n = {}
    for u in users or []:
        _n[str(u.get("Name") or "")] = _n.get(str(u.get("Name") or ""), 0) + 1
    out = {}
    for u in users or []:
        _u = str(u.get("User") or "")
        _nom = str(u.get("Name") or "") or _u
        out[_u] = f"{_nom} ({_u})" if _n.get(str(u.get("Name") or ""), 0) > 1 else _nom
    return out


def set_trade(usuario: str, servicio_id) -> tuple:
    """El oficio de la persona (v757, D7): el ID de un servicio del Catálogo con precio de venta, o "" para quitarlo.
    Decide lo que se le cobra al cliente por sus horas (el precio de un trabajo que se cierra sin precio)."""
    lws, err = _get_login_ws()
    if err:
        return False, err
    from core import hojas
    with hojas.cerrojo(lws):                # v768 · D3: la lectura que encuentra la fila y la escritura, juntas (`hojas.cerrojo`)
        row, rec = _find_row(lws, usuario)
        if row is None:
            return False, t("User not found.")
        _antes = dict(rec or {})
        _val = str(servicio_id or "").strip()
        # ⚠️ del Catálogo de SU empresa, y con precio de venta: un ID ajeno o sin precio no se guarda
        if _val:
            from core import catalogo as CAT
            it = CAT.get_item(_val)
            if not it or str(it.get("Group", "")) != str(_antes.get("Group", "")):
                return False, t("That trade is not in this company's catalogue.")
            if CAT.tarifa_venta(it) <= 0:
                return False, t("That service has no sell price per hour: set it in Finance → Catalogue first.")
        try:
            lws.update_cell(row, _COL["Trade"], _val)
        except Exception as e:
            return False, f"Error: {e}"
    _invalidate_login()
    # v342: decide lo que se le cobra al cliente → deja rastro, como la tarifa
    try:
        from core import auditoria
        auditoria.registrar("usuario", usuario, auditoria.diff(_antes, {"Trade": _val}),
                            grupo=str(_antes.get("Group", "")))
    except Exception as e:
        logger.warning("auth.set_trade: auditoría: %s", e)
    return True, (t("Trade saved.") if _val else t("Trade removed."))


def trade_map(grupo: str = None) -> dict:
    """{usuario: ID del servicio de su oficio} de la gente CON oficio (v757, D7). Por **usuario** (el ID de la
    persona, regla v306); el respaldo por nombre de `rate_map` no hace falta: las horas ya llegan por usuario
    (`timeclock.clave_de`)."""
    return {str(u.get("User", "")): str(u.get("Trade", "")).strip()
            for u in list_users(grupo) if u.get("User") and str(u.get("Trade", "")).strip()}


def _num_t(v) -> float:
    from core.num import num
    return num(v)


def tarifas(grupo: str = None):
    """Las tarifas del grupo CON SU FECHA (`core.tarifas.Tarifas`), por login y, de respaldo, por nombre (fichajes de antes de
    la columna Usuario). v774 · GAS-05: quien multiplica horas por dinero pregunta por el día de cada hora."""
    from core import tarifas as _TF
    m = {}
    for u in list_users(grupo):
        tr = _TF.leer(u.get("RateHistory"), u.get("HourlyRate"))
        if u.get("User"):
            m[u["User"]] = tr
        if u.get("Name"):
            m.setdefault(u["Name"], tr)
    return _TF.Tarifas(m)


def rate_map(grupo: str = None) -> dict:
    """Tarifas/hora de HOY, indexadas por **Usuario** y también por Nombre (respaldo para
    los fichajes antiguos, anteriores a la columna Usuario). Para dinero, `tarifas` (v774)."""
    from core import clock, tarifas as _TF
    _hoy = clock.today(grupo)
    return {k: _TF.en(tr, _hoy) for k, tr in tarifas(grupo)._t.items()}


def claves_conocidas(grupo: str = None) -> set:
    """Las claves (Usuario **y** Nombre) de la gente que SIGUE dada de alta (v325).

    Sirve para distinguir dos cosas que se veían iguales y no lo son: alguien con
    horas fichadas y tarifa 0 puede ser **una tarifa que falta poner** (se arregla
    en Usuarios) o **una cuenta que ya no existe** (p. ej. el rol conductor, que se
    eliminó en v163, dejando sus fichajes históricos huérfanos). Lo segundo NO se
    arregla poniendo una tarifa: no hay fila donde ponerla.

    ⚠️ Sin `grupo` mira TODA la hoja: alguien movido a otro grupo sigue existiendo,
    y decir que "ya no está" sería falso. Sale de `list_users` (cacheado) → 0
    llamadas nuevas a Sheets.
    """
    out = set()
    for u in list_users(grupo):
        for k in ("User", "Name"):
            v = str(u.get(k, "") or "").strip()
            if v:
                out.add(v)
    return out


def add_user(usuario: str, pw: str, rol: str, nombre: str = "",
             grupo: str = "", activo: bool = True) -> tuple:
    lws, err = _get_login_ws()
    if err:
        return False, err
    usuario = (usuario or "").strip()
    if not usuario or not pw:
        return False, t("Username and password are required.")
    # ⚠️ v778 · ACC-14: «;» separa a la gente de una obra y «|» parte la cookie: «ana;luis» se creaba bien y no veía ninguna obra. Las
    # cuentas que ya existen no se tocan
    if not re.fullmatch(r"[\w.@+-]+", usuario):
        return False, t("The username can only have letters, numbers and . _ - @ (no spaces).")
    if rol not in ROLES:
        return False, t("Invalid role.")
    if rol in ("administrator", "field") and not (grupo or "").strip():
        return False, t("Administrator and field users must belong to a group.")
    if len(str(pw)) < MIN_PW:                 # v557 · tras rol y grupo
        return False, t("The password must have at least {n} characters.", n=MIN_PW)
    from core import hojas
    with hojas.cerrojo(lws):                # v768 · D3 (AAL05): la comprobación de «ya está» y el alta, juntas (`hojas.cerrojo`)
        row, _ = _find_row(lws, usuario)
        if row is not None:
            return False, f"{t('User')} '{usuario}' {t('already exists.')}"
        try:
            lws.append_row([usuario, hash_password(pw), rol, nombre or usuario,
                            "SI" if activo else "NO", (grupo or "").strip()],
                           value_input_option="RAW")
        except Exception as e:
            return False, f"{t('Error creating user')}: {e}"
    _invalidate_login()
    return True, f"{t('User')} '{usuario}' {t('created')} ({rol})."


def set_group(usuario: str, grupo: str) -> tuple:
    lws, err = _get_login_ws()
    if err:
        return False, err
    from core import hojas
    with hojas.cerrojo(lws):                # v768 · D3: la lectura que encuentra la fila y la escritura, juntas (`hojas.cerrojo`)
        row, rec = _find_row(lws, usuario)
        if row is None:
            return False, t("User not found.")
        try:
            lws.batch_update(_celdas_de_acceso(row, usuario, "Group", (grupo or "").strip(),
                                               str(rec.get("Group", "")).strip() != (grupo or "").strip()), value_input_option="RAW")
        except Exception as e:
            return False, f"Error: {e}"
    _invalidate_login()
    return True, f"{t('Group for')} '{usuario}' → {grupo or t('(no group)')}."


def set_password(usuario: str, pw: str) -> tuple:
    lws, err = _get_login_ws()
    if err:
        return False, err
    if not pw:
        return False, t("The password cannot be empty.")
    if len(str(pw)) < MIN_PW:                 # v557
        return False, t("The password must have at least {n} characters.", n=MIN_PW)
    from core import hojas
    with hojas.cerrojo(lws):                # v768 · D3: la lectura que encuentra la fila y la escritura, juntas (`hojas.cerrojo`)
        row, _ = _find_row(lws, usuario)
        if row is None:
            return False, t("User not found.")
        try:
            lws.batch_update(_celdas_de_acceso(row, usuario, 2, hash_password(pw)), value_input_option="RAW")
        except Exception as e:
            return False, f"Error: {e}"
    _invalidate_login()
    return True, f"{t('Password for')} '{usuario}' {t('updated.')}"


def set_role(usuario: str, rol: str) -> tuple:
    if rol not in ROLES:
        return False, t("Invalid role.")
    lws, err = _get_login_ws()
    if err:
        return False, err
    from core import hojas
    with hojas.cerrojo(lws):                # v768 · D3: la lectura que encuentra la fila y la escritura, juntas (`hojas.cerrojo`)
        row, rec = _find_row(lws, usuario)
        if row is None:
            return False, t("User not found.")
        if rol != "owner" and _ultimo_propietario(lws, rec):
            return False, _es_el_ultimo()
        try:
            lws.batch_update(_celdas_de_acceso(row, usuario, 3, rol, str(rec.get("Role", "")).strip().lower() != rol),
                             value_input_option="RAW")
        except Exception as e:
            return False, f"Error: {e}"
    _invalidate_login()
    return True, f"{t('Role for')} '{usuario}' → {rol}."


def set_active(usuario: str, activar: bool) -> tuple:
    lws, err = _get_login_ws()
    if err:
        return False, err
    from core import hojas
    with hojas.cerrojo(lws):                # v768 · D3: la lectura que encuentra la fila y la escritura, juntas (`hojas.cerrojo`)
        row, rec = _find_row(lws, usuario)
        if row is None:
            return False, t("User not found.")
        if not activar and _ultimo_propietario(lws, rec):
            return False, _es_el_ultimo()
        # v785 · su último día: el festivo de su última quincena se le debe aunque ya no pueda entrar (`condiciones.en_plantilla`).
        # Al volver se vacía. Desactivar a quien ya estaba fuera no lo mueve.
        from core import clock
        _dia = "" if activar else (str((rec or {}).get("LeftOn", "") or "") if not activo(rec) else
                                   clock.today(str((rec or {}).get("Group", "")) or None).isoformat())
        try:
            lws.batch_update(_celdas_de_acceso(row, usuario, 5, "SI" if activar else "NO", expulsa=not activar)
                             + [_celda_login(row, "LeftOn", _dia)], value_input_option="RAW")
        except Exception as e:
            return False, f"Error: {e}"
    _invalidate_login()
    return True, t("{u} can sign in again.", u=usuario) if activar else t("{u} can no longer sign in, and what they had open is closed.", u=usuario)


def delete_user(usuario: str) -> tuple:
    lws, err = _get_login_ws()
    if err:
        return False, err
    from core import hojas
    with hojas.cerrojo(lws):                # v768 · D3: la lectura que encuentra la fila y la escritura, juntas (`hojas.cerrojo`)
        row, rec = _find_row(lws, usuario)
        if row is None:
            return False, t("User not found.")
        if _ultimo_propietario(lws, rec):
            return False, _es_el_ultimo()
        try:
            lws.delete_rows(row)
        except Exception as e:
            return False, f"Error: {e}"
    _invalidate_login()
    return True, f"{t('User')} '{usuario}' {t('deleted.')}"


# ── Helpers de rol ───────────────────────────────────────────
def can_reports(rol: str) -> bool:
    return rol in ("owner", "administrator")



# ── Libro propio por cliente (v359) ──────────────────────────────
def group_sheet_id(grupo: str) -> str:
    """ID del libro de Google de este grupo. Vacío = usa el maestro.

    ⚠️ Lee de `Grupos`, que es una hoja GLOBAL: `timeclock` la resuelve al maestro
    ANTES de preguntar aquí, o esto se llamaría a sí mismo sin fin.
    """
    if not grupo:
        return ""
    for g in _group_records():
        if str(g.get("Group", "")).strip().casefold() == str(grupo).strip().casefold():
            return str(g.get("SheetID", "") or "").strip()
    return ""


def libro_del_grupo(grupo: str) -> str:
    """v769 · El libro de esa empresa para LEER y ESCRIBIR; «» = usa el maestro (su fila lo dice: `SheetID` vacío).

    ⚠️ Si «Groups» no se puede leer, `_group_records` LANZA y nadie escribe (hasta v768, al maestro). Una empresa que no
    está en «Groups» (borrada, o mal escrita en la cuenta) sigue yendo al maestro, dicho en el registro."""
    g = str(grupo or "").strip().casefold()
    for r in _group_records():
        if str(r.get("Group", "")).strip().casefold() == g:
            return str(r.get("SheetID", "") or "").strip()
    if g:
        logger.warning("auth: la empresa %r no está en «Groups»: se usa el libro maestro", grupo)
    return ""


def set_group_sheet_id(grupo: str, sheet_id) -> tuple:
    """Enlaza el grupo con su libro. `sheet_id` vacío lo devuelve al maestro."""
    gws, err = _get_groups_ws()
    if err:
        return False, err
    sid = str(sheet_id or "").strip()
    # ⚠️ Se acepta la URL completa además del ID: es lo que se copia del navegador.
    if "/spreadsheets/d/" in sid:
        sid = sid.split("/spreadsheets/d/")[1].split("/")[0]
    if sid:
        otros = [str(g.get("Group")) for g in _group_records()
                 if str(g.get("SheetID", "")).strip() == sid
                 and str(g.get("Group", "")).strip().casefold() != str(grupo).strip().casefold()]
        if otros:
            # dos clientes en el mismo libro es justo lo que este cambio viene a evitar
            return False, f"{t('That workbook already belongs to')}: {', '.join(otros)}."
    from core import hojas
    with hojas.cerrojo(gws):                # v768 · D3: la lectura que encuentra la fila y la escritura, juntas (`hojas.cerrojo`)
        try:
            recs = valores.canonizar(columnas.canonizar(gws.get_all_records(numericise_ignore=["all"])), LOGIN_SHEET)
        except Exception as e:
            return False, t("Error reading: {e}", e=e)
        for i, g in enumerate(recs):
            if str(g.get("Group", "")).strip().casefold() == str(grupo).strip().casefold():
                try:
                    gws.update_cell(i + 2, GROUPS_HEADERS.index("SheetID") + 1, sid)
                except Exception as e:
                    return False, f"{t('Error saving')}: {e}"
                _invalidate_groups()
                try:
                    from core import timeclock
                    timeclock.invalidar_libros()
                except Exception:
                    pass
                return True, (t("Workbook linked.") if sid else t("Group returned to the master workbook."))
    return False, t("Company not found.")


def grupos_con_libro_propio() -> list:
    """Grupos que ya viven en su propio libro de Google (v359).

    Lo usan las vistas CONSOLIDADAS del propietario para avisar de que su resumen
    no los incluye todavía (ver el límite documentado en v359)."""
    return [str(g.get("Group", "")) for g in _group_records()
            if str(g.get("SheetID", "") or "").strip()]


def grupos_por_libro() -> list:
    """UN grupo representante por cada LIBRO distinto (v379).

    Es lo que necesitan las vistas del propietario para recorrer todos los clientes:
    se lee una vez POR LIBRO, no una vez por grupo.

    ⚠️ Si tres grupos comparten el maestro, leerlo tres veces **triplicaría las
    filas** — y cada fila ya lleva su columna `Grupo`, así que una sola lectura del
    libro trae lo de los tres. Agrupar por libro no es una optimización: es lo que
    evita duplicar datos en el consolidado.
    """
    vistos, out = set(), []
    for g in _group_records():
        nombre = str(g.get("Group", "")).strip()
        if not nombre:
            continue
        sid = str(g.get("SheetID", "") or "").strip()      # vacío = el maestro
        if sid in vistos:
            continue
        vistos.add(sid)
        out.append((nombre, sid))
    return out
