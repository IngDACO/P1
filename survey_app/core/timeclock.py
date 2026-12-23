"""
Fichaje (clock in / clock out) con persistencia en Google Sheets.

Requiere en los Secrets de Streamlit:
  TIMECLOCK_SHEET_ID = "<id de la hoja>"
  [gcp_service_account]  ...credenciales de la cuenta de servicio...

Esquema de la hoja (una fila por sesión de trabajo):
  Nombre | PIN | Proyecto | Ubicacion | Clock In | Clock Out | Horas | Estado
"""
import logging
from datetime import datetime, timedelta, time
from time import sleep as _dormir   # ⚠️ `time` de arriba es datetime.time, NO el módulo

import streamlit as st
from core.i18n import t
from core import clock
from core.num import num as _num

logger = logging.getLogger(__name__)

from core import columnas, pasada   # módulos HOJA: sin ciclos
from core import sin_cortes
from core.fallos import LecturaFallida

HEADERS = ["Name", "PIN", "Project", "Location",
           "Clock In", "Clock Out", "Hours", "Status", "Group", "Type", "User",
           "ProjectID"]
FMT = "%Y-%m-%d %H:%M:%S"
# Tipo de fichaje: 'general' (jornada del día) | 'proyecto' (segmento por proyecto).
# Filas antiguas sin Tipo se tratan como 'proyecto'.
TIPO_GENERAL  = "general"
TIPO_PROYECTO = "project"
SCOPES = ["https://www.googleapis.com/auth/spreadsheets"]



def _libro_de(_hoja) -> str:
    """El id del libro que le toca a esta hoja AHORA (v378).

    Va como primer argumento del lector cacheado para que la clave distinga
    inquilinos. No se usa dentro: `hojas.registros` resuelve el libro por su
    cuenta; aquí solo hace falta que el VALOR entre en la clave.
    """
    return libro_de(_hoja)


def libro_de(_hoja) -> str:
    """El libro que le toca a `_hoja` AHORA, para la clave de la caché de cada lector (v378). UNA definición: había 20.

    ⚠️ v769 · Si no se puede saber, `LecturaFallida`. Con el «» de antes, las cachés de TODAS las empresas compartían esa
    clave: la que la llenara primero enseñaba sus datos a la siguiente."""
    try:
        return sheet_id_para(_hoja)
    except LecturaFallida:
        raise
    except Exception:                       # sin secrets (un entorno de pruebas): no hay libros que confundir
        return ""


def _secrets_present() -> bool:
    """Chequeo barato (sin llamada a la API): ¿existen los secrets necesarios?"""
    try:
        return bool(st.secrets.get("gcp_service_account")) and \
               bool(st.secrets.get("TIMECLOCK_SHEET_ID"))
    except Exception:
        return False


def motivo_sin_hoja() -> str:
    """Por qué no hay hoja: faltan los secrets, o no se pudo abrir AHORA MISMO (v510).

    ⚠️ Son dos cosas distintas y el mensaje no puede decir lo mismo. Todos los módulos
    tienen un `_ws()` que devuelve `None` por los dos motivos, así que al chocar con un
    **429** —el techo de 60 lecturas/min de la cuenta de servicio— la app contestaba
    «Google Sheets is not configured». Eso es falso: manda a revisar una configuración
    que está perfecta, por un problema que se va solo en un minuto. En una reclamación
    es peor todavía, porque el usuario puede concluir que la obra no tiene contrato.

    ⚠️ Vive AQUÍ y no copiado en cada módulo (regla v361: UNA definición). `timeclock`
    es quien sabe si hay secrets, así que es quien puede decir por qué no hay hoja.

    Lo encontró la cadena del dinero de punta a punta, no un test: hace falta apretar
    de verdad contra la hoja real para que aparezca un 429.
    """
    if not _secrets_present():
        return t("Google Sheets is not configured.")
    return t("The sheet could not be opened right now — this is usually a temporary "
             "limit. Try again in a minute.")


# ── Reintento acotado ante 429 / 5xx (v290) ──────────────────
# gspread NO reintenta: un pico de cuota sube como APIError y rompía el render.
# El límite de Google es 60 lecturas/min por usuario y toda la app va con UNA
# cuenta de servicio, así que un rellenado de caché puede rozarlo.
#
# ⚠️ NO usar `gspread.http_client.BackOffHTTPClient`: la propia librería lo marca
#    "not production ready", y su contador `_NR_BACKOFF` SOLO se resetea cuando
#    acierta → ante un 429 sostenido encadena 2+4+8+…+128 s = más de 4 minutos de
#    sleep DENTRO del render. Aquí el techo son ~2.1 s, que es lo que aguanta una UI.
_ESPERAS = (0.6, 1.5)
TIEMPO_HTTP = (10, 60)
_HTTP_CLS = None


def _anotar_llamada(method, endpoint):
    """Apunta la llamada en el contador de cuota (v482). NUNCA puede propagar:
    un medidor que tumba una lectura es peor que no tener medidor."""
    try:
        from core import metrics
        metrics.anota(method, endpoint)
    except Exception:                       # noqa: BLE001
        pass


def _se_puede_repetir(metodo, endpoint) -> bool:
    """¿Repetir ESTA petición tras un 5xx deja lo mismo que hacerla una vez? (v769 · auditoría, DAT-05)

    ⚠️ Un 500/502/503 no dice si Google llegó a aplicar la orden. Leer, y escribir unos valores en su sitio, se puede
    repetir. Añadir una fila (`:append`) la duplicaba, y borrar una (`spreadsheets/{id}:batchUpdate`) borraba después la
    que había subido a su sitio. Esas se dan por falladas y lo dice quien llama."""
    m, e = str(metodo or "").upper(), str(endpoint or "")
    return m in ("GET", "HEAD") or m == "PUT" or "/values:batchUpdate" in e or "/values:batchGet" in e


def _http_client_cls():
    """Clase de cliente HTTP con reintento acotado (import perezoso de gspread,
    igual que el resto del módulo). Se construye una sola vez."""
    global _HTTP_CLS
    if _HTTP_CLS is None:
        from gspread.http_client import HTTPClient
        from gspread.exceptions import APIError

        class _ConReintento(HTTPClient):
            def request(self, *a, **kw):
                # ⚠️ v482 · Se apunta CADA INTENTO, no cada llamada lógica: un 429
                # reintentado son dos llamadas contra la cuota, y contar solo la
                # lógica subestimaría justo la ráfaga que se quiere medir.
                _m = a[0] if a else kw.get("method", "")
                _ep = a[1] if len(a) > 1 else kw.get("endpoint", "")
                if str(_m).upper() not in ("GET", "HEAD") and "/values:batchGet" not in str(_ep):
                    sin_cortes.marcar()          # v770 · desde la 1ª escritura, esta pasada llega a su final
                for espera in _ESPERAS:
                    try:
                        _anotar_llamada(_m, _ep)
                        return super().request(*a, **kw)
                    except APIError as e:
                        cod = (getattr(e, "code", None)
                               or getattr(getattr(e, "response", None), "status_code", 0)
                               or 0)
                        # Solo se reintenta lo transitorio. Un 403/404 (permisos,
                        # hoja borrada) es un error REAL: insistir solo lo tapa.
                        if cod != 429 and cod < 500:
                            raise
                        # (un 429 es que NO se ejecutó: se repite siempre)
                        if cod >= 500 and not _se_puede_repetir(_m, _ep):
                            raise
                        _dormir(espera)
                _anotar_llamada(_m, _ep)
                return super().request(*a, **kw)   # último intento: si falla, propaga

        _HTTP_CLS = _ConReintento
    return _HTTP_CLS


# ── Un libro por empresa cliente (v359) ─────────────────────────
# Hojas que viven SIEMPRE en el libro maestro: son el registro de la app, no datos de
# un cliente. `Login` además se lee ANTES de saber a qué grupo perteneces.
SHEETS_GLOBALES = {"login", "grupos", "rieles", "manuales",
                   "groups", "rails", "manuals",
                   # ⚠️ v472: la biblioteca tecnica es GLOBAL (decision del
                   # usuario, como los manuales). Sin estas dos, cada cliente
                   # acabaria con su propia biblioteca VACIA en su libro — lo
                   # contrario de «global», y sin dar ningun error.
                   "library", "librarymodels",
                   # ⚠️ v488: la conexion con Xero de CADA empresa vive en el
                   # MAESTRO (decision del usuario: tokens cifrados en el libro
                   # maestro). Sin esto se crearia en el libro del cliente, donde
                   # el propio cliente puede abrirla.
                   "xeroconnections",
                   # ⚠️ v610: la MEMORIA del agente del parte es GLOBAL (decision del
                   # usuario, 27/10/2026: «global»). Sin esto cada cliente aprenderia solo
                   # en su libro, que es justo lo que el usuario NO eligio.
                   "agentmemory"}

# ── Pestañas en inglés, con respaldo al nombre viejo (v465) ───────────────────
# ⚠️ Esta capa NO es cosmética y no es opcional: `get_sheet` **crea** la hoja si no
# la encuentra, así que un libro que todavía tenga `Proyectos` mientras el código
# pide `Projects` haría que la app se fabricara una pestaña VACÍA y escribiera ahí
# —sin un solo error, con los datos intactos al lado y la pantalla en blanco—. Es
# el peor modo de fallo posible porque es silencioso.
# Con el respaldo, renombrar el libro y desplegar el código dejan de tener que ser
# simultáneos: el código acepta los DOS nombres. Se retira cuando los dos libros
# estén renombrados y verificados.
LEGADO = {
    "projects": "Proyectos", "activities": "Actividades",
    "groupings": "Agrupaciones", "documents": "Documentos",
    "alerts": "Alarmas", "groups": "Grupos", "credentials": "Credenciales",
    "expenses": "Gastos", "clients": "Clientes", "invoices": "Facturas",
    "payroll": "Nominas", "assets": "Activos",
    "assetcategories": "InvCategorias", "assetmovements": "MovimientosActivo",
    "absences": "Ausencias", "jobs": "Trabajos", "toolruns": "Calculos",
    "rails": "Rieles", "audittrail": "Auditoria", "purchaseorders": "Ordenes",
    "catalogue": "Catalogo", "quotes": "Cotizaciones",
    "timecorrections": "CorreccionesFichaje", "manuals": "Manuales",
}


def titulo_real(title: str, sheet_id: str = "") -> str:
    """El título que EXISTE en ESTE libro: el nuevo si está, si no el viejo.

    ⚠️ Cuesta 0 llamadas: sale del índice que `_libro()` ya construye y cachea
    (v290). Y si el índice no se puede leer, devuelve el nombre NUEVO en vez de
    adivinar — un fallo de red no puede hacer que se escriba en otra pestaña.
    """
    _t = str(title).strip()
    _viejo = LEGADO.get(_t.lower())
    if not _viejo:
        return _t
    try:
        _hojas, _cab = _libro(sheet_id or sheet_id_para(_t))
        if _t.lower() in (_hojas or {}):
            return _t
        if _viejo.lower() in (_hojas or {}):
            return _viejo
    except Exception as e:
        logger.warning("titulo_real: no se pudo leer el indice (%s): se usa %r", e, _t)
    return _t


def _sheet_maestro() -> str:
    return str(st.secrets["TIMECLOCK_SHEET_ID"])


def sheet_id_para(title: str = "", grupo: str = None) -> str:
    """El libro que le toca a esta hoja. Vacío/desconocido → el maestro.

    ⚠️ La comprobación de GLOBAL va PRIMERO y devuelve sin consultar a `auth`: si no,
    `auth.group_sheet_id` leería `Grupos` —que es global— y se llamaría sin fin.
    """
    maestro = _sheet_maestro()
    if str(title).strip().lower() in SHEETS_GLOBALES:
        return maestro
    g = grupo
    if g is None:
        # v379: un ámbito declarado (`tenant.como_grupo`) manda sobre la sesión. Es lo
        # que permite que las vistas del PROPIETARIO recorran varios clientes: dentro
        # del `with`, toda lectura cae en el libro de ESE grupo aunque su sesión no
        # tenga ninguno. Sin esto, cada vuelta de `owner_digest` leía el maestro.
        try:
            from core import tenant
            g = tenant.grupo_activo() or None
        except Exception:
            g = None
    if g is None:
        try:                                  # como `clock.now()`: sale de la sesión (v173)
            g = str((st.session_state.get("auth") or {}).get("grupo", "") or "")
        except Exception:
            g = ""
    if not g:
        return maestro                        # propietario o sin sesión → el maestro
    # ⚠️ v769 · ACC-02: «no se pudo saber» NO es «usa el maestro». Con «Groups» sin leer, la empresa entera pasaba al
    # libro maestro dos minutos: veía 0 obras y lo que guardaba no lo volvía a ver nadie. Ahora lanza `LecturaFallida`.
    from core import auth                     # perezoso: `auth` importa este módulo
    return auth.libro_del_grupo(g) or maestro


def invalidar_libros():
    """Tras enlazar/desenlazar un libro hay que soltar los handles cacheados."""
    for fn in (_abrir, _cached_ws, _libro, _hoja_del_libro):
        try:
            fn.clear()
        except Exception as e:
            logger.warning("timeclock.invalidar_libros: %s: %s", fn, e)
    try:
        from core import hojas
        hojas.invalidar("Sheet1")
    except Exception:
        pass


def _update_cell_en_crudo(self, row, col, value):
    """`Worksheet.update_cell`, escribiendo el valor TAL CUAL (RAW) — v654.

    ⚠️ El de gspread manda SIEMPRE `USER_ENTERED`: Sheets interpreta lo escrito como si lo
    tecleara una persona, así que «00123» se guardaba como 123, un texto que empieza por «=» o
    «+» como una fórmula (o «#ERROR!») y una fecha como un número. Todo lo demás de la app ya
    escribía RAW (`append_row`, `update`, `batch_update` lo hacen por defecto); esta era la
    excepción, con 36 llamadas. Es el mismo cuerpo que el de gspread 6 con la otra opción."""
    from gspread.utils import ValueInputOption, absolute_range_name, rowcol_to_a1
    return self.client.values_update(
        self.spreadsheet_id,
        absolute_range_name(self.title, rowcol_to_a1(row, col)),
        params={"valueInputOption": ValueInputOption.raw},
        body={"values": [[value]]},
    )


def _instalar_escritura_cruda():
    """Pone `_update_cell_en_crudo` en `gspread.Worksheet` (una vez; repetirlo no hace nada).
    Lo llama `_abrir`, que es el ÚNICO sitio donde la app abre un libro: ninguna hoja existe
    antes de pasar por aquí."""
    from gspread.worksheet import Worksheet
    Worksheet.update_cell = _update_cell_en_crudo


@st.cache_resource(show_spinner=False)
def _abrir(sheet_id: str):
    """El Spreadsheet, cacheado POR LIBRO. Se autentica una vez por proceso."""
    import gspread
    _instalar_escritura_cruda()                  # v654 · `update_cell` en RAW
    from google.oauth2.service_account import Credentials
    creds = Credentials.from_service_account_info(
        dict(st.secrets["gcp_service_account"]), scopes=SCOPES)
    client = gspread.authorize(creds, http_client=_http_client_cls())
    # ⚠️ v769 · DAT-08: sin tope, una petición colgada esperaba para siempre, y desde v768 con el cerrojo de su hoja
    # cogido: nadie más podía escribir en ella hasta reiniciar. (conectar, leer), en segundos.
    client.http_client.set_timeout(TIEMPO_HTTP)
    return client.open_by_key(sheet_id)


@st.cache_resource(show_spinner=False)
def _cached_ws(sheet_id: str):
    """La worksheet del FICHAJE de ESE libro, cacheada POR LIBRO.

    ⚠️ v769 · ACC-01: el libro es obligatorio. Se llamaba sin él y se resolvía dentro, así que la clave era la misma para
    todos: la primera empresa que fichaba tras un arranque recibía los fichajes de las demás."""
    ws = _abrir(sheet_id).sheet1

    # Asegurar cabecera + migrar columnas faltantes (Grupo, Tipo, …)
    try:
        header = ws.row_values(1)
        if not header:
            ws.append_row(HEADERS)
        else:
            for i, h in enumerate(HEADERS, start=1):
                if h not in header:
                    if ws.col_count < i:
                        ws.add_cols(i - ws.col_count)
                    ws.update_cell(1, i, h)
    except Exception as e:
        # ⚠️ v323: mismo caso que en `get_sheet` — si la cabecera del fichaje no
        # migra, las escrituras por índice canónico se desalinean en silencio.
        logger.error("timeclock: no se pudo asegurar la cabecera del fichaje: %s "
                     "→ las escrituras pueden quedar desalineadas", e)
    return ws


def _get_worksheet():
    """Devuelve (worksheet, None) o (None, mensaje_error)."""
    if not _secrets_present():
        return None, t("The timeclock is not connected: credentials "
                       "(gcp_service_account) or TIMECLOCK_SHEET_ID are missing "
                       "from Secrets.")
    try:
        return _cached_ws(sheet_id_para("Sheet1")), None
    except Exception as e:
        # Error transitorio de la API (rate limit, red…). No es falta de config.
        return None, f"{t('Connection to Google Sheets temporarily unavailable')}: {e}"


@st.cache_resource(show_spinner=False)
def _libro(sheet_id: str):
    """Índice del libro entero en 2 llamadas, en vez de 2 por hoja (v290).

    Cada `get_sheet(title)` hacía `ss.worksheet(title)` (1 llamada de metadata)
    + `row_values(1)` (1 lectura). Con las ~11 hojas del libro eso son ~22
    llamadas en un arranque frío — casi media cuota de Google (60 lecturas/min),
    que es lo que producía el 429. Aquí se traen TODAS las hojas con
    `worksheets()` (1 llamada) y TODAS las cabeceras con `values_batch_get` (1).

    Devuelve ({titulo_en_minúsculas: Worksheet}, {titulo_en_minúsculas: cabecera}).

    ⚠️ Una hoja AUSENTE del dict de cabeceras significa "no pude leerla", NO
       "está vacía". `get_sheet` debe releerla. Confundir las dos cosas
       escribiría una fila de cabecera ENCIMA de una hoja con datos.
    """
    ss = _abrir(sheet_id)
    hojas = {w.title.strip().lower(): w for w in ss.worksheets()}
    cabeceras = {}
    if hojas:
        claves = list(hojas)
        try:
            # El API devuelve los valueRanges en el MISMO orden que los rangos.
            # Si vinieran menos, el zip los deja fuera → caen al respaldo. Seguro.
            resp = ss.values_batch_get([f"'{hojas[k].title}'!1:1" for k in claves])
            for k, vr in zip(claves, resp.get("valueRanges", [])):
                vals = vr.get("values") or []
                cabeceras[k] = vals[0] if vals else []
        except Exception:
            cabeceras = {}      # sin batch → cada hoja lee su cabecera, como antes
    return hojas, cabeceras


def get_sheet(title: str, headers: tuple, grupo: str = None):
    """El handle de una pestaña, del libro que le toca (global → el maestro; si no, el del grupo: v359).

    ⚠️⚠️ v769 · ACC-01 (la auditoría del 22/12, dos agentes por separado): esta función ERA la cacheada, y el libro se
    resolvía DENTRO, desde la sesión. `st.cache_resource` es del PROCESO: la clave era (título, cabeceras) y el primero que
    abría «Projects» tras un arranque fijaba el libro de «Projects» para TODAS las empresas. Lo que guardaba una caía en el
    libro de otra (con el mismo PRJ-0001 en los dos, pisaba su obra). v378 cerró la misma fuga en `cache_data` y no miró aquí.
    El libro se resuelve FUERA y va en la clave. Lo vigila verif_v769 (dos empresas en el mismo proceso, y una red AST)."""
    return _hoja_del_libro(sheet_id_para(title, grupo), title, tuple(headers))


@st.cache_resource(show_spinner=False)
def _hoja_del_libro(sheet_id: str, title: str, headers: tuple):
    """La pestaña `title` de ESE libro, cacheada como recurso.

    Crea la hoja y asegura/migra la cabecera UNA SOLA VEZ por proceso. Se apoya
    en `_libro()` para no pagar metadata+cabecera por hoja. Si la API falla,
    lanza excepción → NO se cachea → se reintenta en la próxima llamada."""
    _sid = sheet_id
    # v465: si el libro aun tiene el nombre viejo, se usa ESE. Sin esto, la rama
    # de abajo crearia una pestaña vacia y escribiria ahi, en silencio.
    title = titulo_real(title, _sid)
    hojas, cabeceras = _libro(_sid)
    clave = title.strip().lower()
    w = hojas.get(clave)

    if w is None:
        # ⚠️ Ahora solo se crea si la hoja NO está en el listado real del libro.
        # Antes bastaba con que `ss.worksheet(title)` lanzara —incluido por un
        # error de API—, así que un hipo podía crear una hoja duplicada.
        # ⚠️ v466: antes de CREAR, se refresca el indice UNA vez y se vuelve a mirar.
        # `_libro` vive en `@st.cache_resource`, que no caduca: si una hoja se renombro
        # despues de construirlo, el proceso creeria que no existe y se fabricaria una
        # pestaña VACIA donde ponerse a escribir, con los datos intactos al lado y sin
        # un solo error. Refrescar cuesta 2 llamadas y solo ocurre en este camino.
        try:
            _libro.clear()
            hojas, cabeceras = _libro(_sid)
            title = titulo_real(title, _sid)
            clave = title.strip().lower()
            w = hojas.get(clave)
        except Exception as e:
            # ⚠️ v769 · sin poder mirar otra vez NO se crea: era el camino a una pestaña vacía con los datos al lado
            logger.warning("get_sheet: no se pudo refrescar el indice: %s", e)
            raise
        if w is not None:
            return w
        ss = _abrir(_sid)
        w = ss.add_worksheet(title=title, rows=500, cols=len(headers))
        w.append_row(list(headers))
        hojas[clave] = w                     # el índice sigue vivo en el proceso
        cabeceras[clave] = list(headers)
        return w

    head = cabeceras.get(clave)
    if head is None:                         # no vino en el batch → leer como antes
        head = w.row_values(1)
    if not head:
        w.append_row(list(headers))
        cabeceras[clave] = list(headers)
    else:
        # Migración: agrega columnas faltantes en su posición canónica.
        # ⚠️ v468: se compara CANONIZANDO. Con `HEADERS` en inglés y la hoja todavía
        # en español, `h not in head` daría verdadero para TODAS y este bucle
        # reescribiría la fila 1 entera a ciegas — y si el orden de la hoja no
        # coincidiera al 100 % con el de HEADERS, dejaría datos bajo la cabecera
        # equivocada. Con la canonización, una columna vieja CUENTA como presente:
        # el renombrado de la fila 1 se hace aparte, verificado, no aquí.
        _head_canon = {columnas.canon(x) for x in head}
        for i, h in enumerate(headers, start=1):
            if columnas.canon(h) not in _head_canon:
                try:
                    if w.col_count < i:
                        w.add_cols(i - w.col_count)
                    w.update_cell(1, i, h)
                    head = head + [h] if i > len(head) else head
                except Exception as e:
                    # ⚠️ v323: esto era un `pass` mudo, y es el silencio más caro
                    # del repo. Los módulos calculan la columna donde escribir con
                    # el índice CANÓNICO de `HEADERS`; si la migración falla, la
                    # hoja se queda sin esa columna y las escrituras posteriores
                    # caen **desplazadas**, guardando cada dato en la columna de al
                    # lado. Sin rastro. Se registra como ERROR, no warning.
                    logger.error("timeclock: no se pudo migrar la columna %r (pos %d) "
                                 "de la hoja %r: %s  → las escrituras de esa hoja "
                                 "pueden quedar desalineadas", h, i, clave, e)
        cabeceras[clave] = head
    return w


get_sheet.clear = _hoja_del_libro.clear      # el nombre de siempre, para quien la vacía


def is_configured() -> bool:
    """Solo revisa si los secrets están presentes — sin llamar a la API
    (evita falsos negativos por límites de rate de Google)."""
    return _secrets_present()


def _now() -> str:
    return clock.now().strftime(FMT)


def registros_frescos(ws) -> list:
    """El fichaje leído AHORA para escribir en él, con los nombres de columna y los VALORES de hoy (v774 · HOR-13). Cinco
    sitios canonizaban solo las columnas: en un libro con filas de antes de v469 (`Type = proyecto`), «Fix it» recortaba la
    jornada y dejaba la obra con 72 h, y esas entradas no contaban en los solapes."""
    from core import valores
    return valores.canonizar(columnas.canonizar(ws.get_all_records(numericise_ignore=['all'])), "Sheet1")


def _tipo_of(r) -> str:
    """Tipo de una fila; vacío se trata como 'proyecto' (compat filas antiguas)."""
    return (str(r.get("Type", "")).strip().lower() or TIPO_PROYECTO)


def pid_of(r) -> str:
    """ProyectoID de una fila de fichaje ('' en las filas anteriores a v145)."""
    return str(r.get("ProjectID", "")).strip()


def es_del_proyecto(r, pid: str, nombre: str) -> bool:
    """¿Este fichaje es de este proyecto? **ID primero, nombre como respaldo.**

    Mismo criterio que `_matches` usa con Usuario desde v106: las filas antiguas
    (sin ProyectoID) caen al nombre, normalizado sin may/min ni espacios.

    ⚠️ El nombre NO es identidad estable: renombrar un proyecto desligaba todo su
    historico de horas, y con el el costo de mano de obra. Por eso el ID manda.
    """
    rp = pid_of(r)
    if rp and pid:
        return rp == str(pid).strip()
    # ⚠️ v480: sin nombre NO hay respaldo posible. Antes `"" == ""` daba True, así que
    # un proyecto con el `Name` en blanco —o una llamada que lo lea con la clave
    # equivocada— se quedaba con TODAS las jornadas generales (las que no llevan
    # proyecto) y con sus horas. Eso entra en `project_hours` y en el costo de mano de
    # obra, o sea que era un fallo de dinero silencioso. Lo destapó un rojo de la suite
    # que parecía falsa alarma.
    _nom = str(nombre or "").strip()
    if not _nom:
        return False
    return str(r.get("Project", "")).strip().casefold() == _nom.casefold()


def mapa_nombres(grupo: str = "") -> dict:
    """{nombre_normalizado: [usuarios]} de las cuentas del grupo.

    Se calcula UNA vez por consulta y se pasa a `clave_de` en el bucle: `list_users`
    está cacheado, así que no cuesta llamadas, pero sí reconstruir el dict por fila.
    """
    from core import auth                  # perezoso: `auth` importa este módulo
    out = {}
    try:
        for u in auth.list_users(grupo):
            n = str(u.get("Name", "")).strip().casefold()
            if n:
                out.setdefault(n, []).append(str(u.get("User", "")).strip())
    except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
        raise
    except Exception as e:                 # sin Login legible no se resuelve nada,
        logger.warning("timeclock.mapa_nombres: %s", e)   # pero tampoco se rompe
    return out


def clave_de(r, por_nombre: dict = None) -> str:
    """La IDENTIDAD de un fichaje: el login si la fila lo trae; si no, resuelto por nombre.

    ⚠️ v363 — ÚNICA definición. Los fichajes anteriores a v106 no tienen columna
    `Usuario`, así que caían bajo su NOMBRE y **la misma persona salía partida en dos**:
    en producción, `campo1` (login) y `lksdfkldsf` (su nombre) son la misma y la pantalla
    de Horas la mostraba como dos filas, con las horas y el costo repartidos.

    v362 arregló esto en `expenses.labor_breakdown` y **el mismo patrón estaba copiado
    en 5 funciones más** (`group_hours`, `jornada_y_proyecto`, `horas_por_usuario_rango`,
    `proyectos_por_usuario_dia`, `spend_curve`), todas sin arreglar. Es exactamente el
    fallo de los cinco `_num` divergentes de v323: la misma regla escrita seis veces
    diverge en cuanto se toca una. Por eso vive aquí y las seis la llaman.

    ⚠️ El nombre solo se resuelve si pertenece a UNA sola cuenta: con homónimos
    —los hubo, `fijiofgjei` tenía dos— adivinar MEZCLARÍA a dos personas distintas,
    que es peor que dejarlas separadas.
    """
    u = str(r.get("User", "")).strip()
    if u:
        return u
    nom = str(r.get("Name", "")).strip()
    cand = (por_nombre or {}).get(nom.casefold(), [])
    return cand[0] if len(cand) == 1 else nom


def _matches(r, usuario: str, nombre: str, grupo: str) -> bool:
    """¿La fila es de este usuario? Identifica por **Usuario** (login, v106); las filas
    antiguas sin Usuario caen al Nombre visible."""
    if str(r.get("Group", "")).strip() != (grupo or "").strip():
        return False
    ru = str(r.get("User", "")).strip()
    if ru:
        return ru.lower() == (usuario or "").strip().lower()
    return str(r.get("Name", "")).strip() == (nombre or "").strip()


def _choca(registros, usuario, nombre, grupo, tipo, ini, fin=None, excluir=None):
    """La primera entrada del MISMO tipo de esta persona que se solapa con [ini, fin)
    — `fin` None = sigue abierta, hasta ahora —, o None si no choca con ninguna.

    ⚠️ v546 · Visto en producción: «abrir la jornada a las 18:00» con una jornada ya
    cerrada de 18:24 a 18:26 se aceptaba, y esos minutos contaban DOS veces como tiempo
    pagado. Solo el mismo tipo: un tramo de obra DENTRO de la jornada es lo normal; dos
    jornadas (o dos obras) a la vez, no. `excluir` es el índice de la fila que se está
    corrigiendo, que no puede chocar consigo misma.
    """
    ahora = datetime.strptime(_now(), FMT)
    _fin = fin or ahora
    for i, r in enumerate(registros):
        if i == excluir or not _matches(r, usuario, nombre, grupo) or _tipo_of(r) != tipo:
            continue
        try:
            r0 = datetime.strptime(str(r.get("Clock In", "")).strip(), FMT)
            _co = str(r.get("Clock Out", "")).strip()
            r1 = datetime.strptime(_co, FMT) if _co else ahora
        except ValueError:
            continue                    # una hora ilegible no se puede comparar
        if ini < r1 and r0 < _fin:
            return r
    return None


def _msg_choque(r, tipo) -> str:
    etq = t("workday") if tipo == TIPO_GENERAL else t("project")
    _a = str(r.get("Clock In", ""))[11:16]
    _b = str(r.get("Clock Out", ""))[11:16] or t("open")
    # v556 · «the», no «your»: el mismo aviso lo lee el ADMIN al revisar la corrección
    # de otra persona en Time fixes, y ahí «your workday» era falso.
    return (t("That time overlaps the {what} entry from {a} to {b}: those minutes would "
              "count twice. Pick a time outside it.")
            .replace("{what}", etq).replace("{a}", _a).replace("{b}", _b))


def _de_otro_dia(clock_in_str) -> bool:
    """¿Esta entrada empezó antes de hoy? Una hora ilegible no bloquea a nadie."""
    try:
        return datetime.strptime(str(clock_in_str).strip(), FMT).date() \
            < datetime.strptime(_now(), FMT).date()
    except ValueError:
        return False


def olvidos(sess) -> dict:
    """Las sesiones de `open_sessions` que siguen abiertas desde un día anterior: {tipo: sesión}."""
    return {k: s for k, s in (sess or {}).items() if s and _de_otro_dia(s.get("clock_in"))}


def _msg_olvido() -> str:
    return t("You have an entry from a previous day still open. Close it stating what time you "
             "finished, in Timeclock.")


def _msg_sin_abierta(tipo) -> str:
    etq = t("workday") if tipo == TIPO_GENERAL else t("project")
    return f"{t('You have no open clock in for')} {etq}."


def hm(h) -> str:
    """Horas para LEER, como el reloj (v717, D1 del usuario: «igual que el reloj para que la gente lo entienda»):
    «7 h 40», «7 h», «25 min», «0 h». La nómina y Xero siguen con decimales; esto es solo cómo se DICE."""
    try:
        m = int(round(float(h or 0) * 60))
    except (TypeError, ValueError):
        return "—"
    if m <= 0:
        return "0 h"
    if m < 60:
        return f"{m} min"
    return f"{m // 60} h {m % 60:02d}" if m % 60 else f"{m // 60} h"


# ── v717 · Para SALIR de una obra: su Pre-Start y, si usa el false car, su checklist, FIRMADOS por cada uno ─────
# Regla del usuario (01/12/2026): «para poder hacer clock out es obligatorio el pre start y el false car en los
# proyectos que tengan false car». R1: firmado por CADA UNO (que la charla esté hecha no basta). R2: obligatorio, sin
# salida de emergencia. R3: lo olvidado de otro día NO se bloquea (se cierra con la hora real y la corrección que
# revisa la oficina dice qué faltaba). Va AQUÍ, en el motor, por la lección de v621: el menú lateral, la pantalla,
# cerrar la jornada y cambiar de obra pasan todos por `clock_out`.
# v718 · el checklist del false car es del ENCARGADO (el head installer de la obra; sin encargado, de todos): a un
# ayudante solo se le pide el Pre-Start (regla del usuario, `falsecar.le_toca`).
SAL_OK, SAL_HACER, SAL_FIRMAR = "ok", "do", "sign"
DOC_PRESTART, DOC_FALSECAR = "prestart", "falsecar"


def no_pide_documentos(prj) -> str:
    """Por qué ESE sitio no pide documentos de seguridad para salir, o "" si los pide (una sola regla, v780: la salida y el asistente)."""
    from core import projects as P
    if not prj:
        return "it is not a project"
    if P.es_interno(prj):
        return "it is an internal place"
    # v726 · un TRABAJO lo pide si su TIPO lo pide (Cages, Scaffolding sí; una entrega, no: se decide en Projects →
    # Jobs → Types). Un tipo que no se encuentra, sí (la regla del usuario ante la duda).
    if P.es_trabajo(prj):
        from core import jobs as _J
        if not _J.necesita_prestart(prj):
            return "this type of job does not need one"
    return ""


def requisitos_salida(pid, grupo: str = "", nombre: str = "", usuario: str = "", dia=None) -> list:
    """Los documentos de seguridad que la obra `pid` pide para salir de ella ese día (hoy, por defecto):
    `[{"doc": prestart|falsecar, "estado": ok|do|sign, "quien": quién registró el Pre-Start}]`, en ese orden.

    - El Pre-Start, en toda OBRA. Una localización interna (oficina, almacén, taller) no es una obra: no lo pide.
    - El checklist del false car, solo los días que la obra lo usa (`falsecar.activo`: de «Install sky climber» a su
      retirada), igual que sus avisos. Y solo a su encargado (v718, `falsecar.le_toca`): a un ayudante, no.
    - «Firmado por ti» con el criterio de los avisos: el login manda y el nombre solo cuenta entre quienes no lo
      tienen (`pendiente_de_firma`, v418).
    ⚠️ Si algo no se puede leer, no se bloquea (`[]`) y queda en el registro: un fallo de lectura no puede dejar a
    nadie fichado sin poder salir. Sale de registros cacheados del lote (0 lecturas nuevas).
    """
    pid = str(pid or "").strip()
    if not pid:
        return []
    try:
        from core import falsecar as FC
        from core import prestart as PS
        from core import projects as P
        prj = P.get_project(pid) or {}
        if no_pide_documentos(prj):
            return []
        dia = dia or clock.today(grupo)
        out = []
        if PS.is_configured():
            if not PS.hecho_hoy(pid, grupo, dia=dia):
                out.append({"doc": DOC_PRESTART, "estado": SAL_HACER, "quien": ""})
            else:
                _pf = PS.pendiente_de_firma(pid, grupo, nombre, usuario, dia=dia)
                out.append({"doc": DOC_PRESTART, "estado": SAL_FIRMAR if _pf else SAL_OK,
                            "quien": str((_pf or {}).get("facilitador", ""))})
        if FC.is_configured() and FC.activo(prj, dia) and FC.le_toca(prj, usuario):
            if not FC.del_dia(pid, dia):
                _e = SAL_HACER
            else:
                _e = SAL_FIRMAR if FC.pendiente_de_firma(pid, grupo, nombre, usuario, dia=dia) else SAL_OK
            out.append({"doc": DOC_FALSECAR, "estado": _e, "quien": ""})
        return out
    except Exception as e:
        logger.warning("requisitos_salida %s: %s", pid, e)
        return []


def falta_para_salir(pid, grupo: str = "", nombre: str = "", usuario: str = "", dia=None) -> list:
    """Lo de `requisitos_salida` que aún no está hecho y firmado por esta persona: `[]` = puede salir."""
    return [r for r in requisitos_salida(pid, grupo, nombre, usuario, dia) if r["estado"] != SAL_OK]


def msg_salida(falta) -> str:
    """Por qué no se puede salir todavía de la obra (v717)."""
    _d = {r.get("doc") for r in (falta or [])}
    if _d >= {DOC_PRESTART, DOC_FALSECAR}:
        return t("You can't leave this site yet: today's Pre-Start and false car check have to be done and "
                 "signed by you first.")
    if DOC_FALSECAR in _d:
        return t("You can't leave this site yet: today's false car check has to be done and signed by you first.")
    return t("You can't leave this site yet: today's Pre-Start has to be done and signed by you first.")


def clock_in(nombre: str, proyecto: str, ubicacion: str, grupo: str = "",
             tipo: str = TIPO_PROYECTO, usuario: str = "",
             proyecto_id: str = "", in_ts=None) -> tuple:
    """Registra un clock in (tipo 'general' o 'proyecto'). Devuelve (ok, mensaje).
    Un usuario puede tener a la vez UNA sesión general y UNA de proyecto abiertas.

    `in_ts` (datetime o str) permite fichar a una hora distinta de «ahora»: es el
    olvido de ENTRADA (v461) — llegué a las 7:00 y me acuerdo de fichar a las 9:00.
    ⚠️ Es el gemelo del `out_ts` que `clock_out` tiene desde v164; aquella versión
    resolvió la salida olvidada y dejó la entrada sin arreglo posible.
    """
    ws, err = _get_worksheet()
    if err:
        return False, err
    nombre = (nombre or "").strip()
    grupo  = (grupo or "").strip()
    tipo   = (tipo or TIPO_PROYECTO).strip().lower()
    if not nombre:
        return False, t("No user is signed in.")

    from core import hojas
    with hojas.cerrojo(ws):                # v768 · D3 (AAL05): la comprobación de «ya está» y el alta, juntas (`hojas.cerrojo`)
        try:
            records = registros_frescos(ws)
        except Exception as e:
            return False, f"{t('Error reading the sheet')}: {e}"

        # ⚠️ v621 · Con una entrada de un día anterior abierta no se ficha: una obra de hoy colgada de
        # la jornada de ayer se queda sin jornada al cerrar el olvido, y esas horas no se pagan.
        if any(_matches(r, usuario, nombre, grupo)
               and str(r.get("Status", "")).strip().upper() == "ABIERTO"
               and _de_otro_dia(r.get("Clock In")) for r in records):
            return False, _msg_olvido()

        # ¿Ya hay una sesión abierta del MISMO tipo para este usuario+grupo?
        for r in records:
            if (_matches(r, usuario, nombre, grupo)
                    and str(r.get("Status", "")).strip().upper() == "ABIERTO"
                    and _tipo_of(r) == tipo):
                etq = t("workday") if tipo == TIPO_GENERAL else t("project")
                return False, (f"{t('You already have a clock in for')} {etq} "
                               f"{t('open since')} {r.get('Clock In')}.")

        # ⚠️ La hora se normaliza ANTES de escribir: la fila es POSICIONAL y este
        # valor va a la columna «Clock In», que es la que todo lo demás parsea.
        if in_ts is None:
            in_ts = _now()
        else:
            in_ts = in_ts.strftime(FMT) if hasattr(in_ts, "strftime") else str(in_ts)
            # Solo una hora PASADA puede pisar otra entrada: «ahora» va siempre después.
            try:
                _r = _choca(records, usuario, nombre, grupo, tipo, datetime.strptime(in_ts, FMT))
            except ValueError:
                _r = None
            if _r:
                return False, _msg_choque(_r, tipo)
        try:
            ws.append_row([nombre, "", proyecto or "", ubicacion or "",
                           in_ts, "", "", "ABIERTO", grupo, tipo, usuario or "",
                           str(proyecto_id or "")],
                          value_input_option="RAW")
        except Exception as e:
            return False, f"{t('Error writing the timeclock entry')}: {e}"
    _invalidate_records()
    # v621 · Dice DÓNDE: «Clock IN Project at 16:18» no decía a qué obra.
    if tipo == TIPO_GENERAL:
        return True, "✅ " + t("Workday opened at {h}.", h=_ts_legible(in_ts))
    if str(proyecto_id or "").startswith("JOB-"):      # v726 · un TRABAJO pasa a «In progress» (best-effort)
        try:
            from core import jobs as _J
            _J.al_fichar(str(proyecto_id), usuario or nombre)
        except Exception as e:
            logger.warning("clock_in: el estado del trabajo %s: %s", proyecto_id, e)
    return True, "✅ " + t("Clocked in to {p} at {h}.", p=_nombre_md(proyecto), h=_ts_legible(in_ts))


def _nombre_md(proyecto) -> str:
    """El nombre de la obra para un aviso: es markdown, y un «*» lo pondría en cursiva."""
    from core.maps import literal_md
    return literal_md(proyecto) or t("the project")


def _ts_legible(ts) -> str:
    """La hora de un fichaje para un AVISO (v560): «16:36» si es de hoy y «10/10/2026
    16:36» si no. Salía tal cual se guarda: «Clock IN Project at 2026-10-11 16:36:14».
    La hoja sigue guardando `FMT`; esto es solo cómo se dice."""
    try:
        d = datetime.strptime(str(ts), FMT)
    except Exception:
        return str(ts)
    try:
        hoy = datetime.strptime(_now(), FMT).date()
    except Exception:
        hoy = None
    return d.strftime("%H:%M") if d.date() == hoy else d.strftime("%d/%m/%Y %H:%M")


def clock_out(nombre: str, grupo: str = "", tipo: str = TIPO_PROYECTO,
              usuario: str = "", out_ts=None) -> tuple:
    """Cierra la sesión abierta (del tipo indicado) de nombre+grupo. Devuelve (ok, mensaje).

    `out_ts` (datetime o str) permite cerrar a una hora distinta de «ahora»: lo usa
    el cierre de una sesión OLVIDADA de un día anterior (v164), para no registrar
    como trabajadas las horas de la noche que nadie hizo. Por defecto = ahora.
    """
    ws, err = _get_worksheet()
    if err:
        return False, err
    nombre = (nombre or "").strip()
    grupo  = (grupo or "").strip()
    tipo   = (tipo or TIPO_PROYECTO).strip().lower()
    if not nombre:
        return False, t("No user is signed in.")

    try:
        records = registros_frescos(ws)
    except Exception as e:
        return False, f"{t('Error reading the sheet')}: {e}"

    # Buscar la sesión abierta más reciente del tipo (de abajo hacia arriba)
    target_row = None
    target_in  = None
    target_prj = ""
    target_pid = ""
    for idx, r in enumerate(records):
        if (_matches(r, usuario, nombre, grupo)
                and str(r.get("Status", "")).strip().upper() == "ABIERTO"
                and _tipo_of(r) == tipo):
            target_row = idx + 2   # +2: fila 1 = cabecera, records 0-indexado
            target_in  = str(r.get("Clock In", ""))
            target_prj = str(r.get("Project", ""))
            target_pid = pid_of(r)

    if target_row is None:
        return False, _msg_sin_abierta(tipo)

    # ⚠️ v621 · Cerrar «ahora» una entrada de ayer registra la noche como trabajada. Medido en
    # producción: «Close workday and project» sobre una jornada de ayer a las 07:00 apuntó 33,39 h
    # sin avisar. La pantalla pedía la hora real (v164), pero el botón de al lado no. Aquí, y no
    # solo en la pantalla: el menú lateral, cambiar de obra y lo que venga pasan por esta función.
    if out_ts is None and _de_otro_dia(target_in):
        return False, _msg_olvido()
    # ⚠️ v717 · De una OBRA de HOY no se sale sin su Pre-Start (y su checklist del false car, si lo usa) firmados por
    # quien sale (regla del usuario, estricta). Mire la hora que se pida: `out_ts` no es una salida de emergencia. Lo de
    # un día anterior (R3) no se bloquea: lo cierra `_aviso_olvido` con la hora real y la corrección dice qué faltaba.
    if tipo == TIPO_PROYECTO and not _de_otro_dia(target_in):
        _falta = falta_para_salir(target_pid, grupo, nombre, usuario)
        if _falta:
            return False, msg_salida(_falta)
    if out_ts is None:
        out_ts = _now()
    elif hasattr(out_ts, "strftime"):
        out_ts = out_ts.strftime(FMT)
    else:
        out_ts = str(out_ts)
    horas  = ""
    try:
        t_in  = datetime.strptime(target_in, FMT)
        t_out = datetime.strptime(out_ts, FMT)
        horas = round(horas_entre(t_in, t_out, _zona(grupo)), 2)
    except Exception:
        horas = ""

    try:
        # UNA sola escritura. Antes eran 3 update_cell = hasta 5 llamadas por salida.
        # Con todo el equipo fichando a la misma hora es justo el escenario del 429
        # que v80 arreglo en los proyectos. Columnas: F=Clock Out, G=Horas, H=Estado.
        ws.batch_update([{"range": f"F{target_row}:H{target_row}",
                          "values": [[out_ts, str(horas), "CERRADO"]]}],
                        value_input_option="RAW")
    except Exception as e:
        return False, f"{t('Error updating the timeclock entry')}: {e}"

    _invalidate_records()
    # v621 · «Clock OUT at 16:18» salía igual al dejar una obra que al cerrar el día.
    # v717 · las horas como el reloj («7 h 40», D1); la hoja sigue guardando decimales
    if tipo == TIPO_GENERAL:
        return True, "✅ " + t("Workday closed at {h} · {n}.", h=_ts_legible(out_ts), n=hm(horas))
    return True, "✅ " + t("Left {p} at {h} · {n}.", p=_nombre_md(target_prj),
                          h=_ts_legible(out_ts), n=hm(horas))


def fuera_de_jornada(registros, usuario, nombre, grupo, fila_rec, ci, co, excluir=None) -> str:
    """Por qué la corrección dejaría una entrada de OBRA fuera de su JORNADA, o "" (v663).

    Ciclo 1: el campo movió la entrada de la obra a las 14:30 con la jornada empezada a las
    14:48 → 0,48 h cargadas a la obra con 0,17 h pagadas, y nada lo paró. Se mira contra
    la otra clase de entrada de la MISMA persona que se solapaba con la fila ANTES de
    corregir: si es una obra, su jornada tiene que seguir conteniéndola; si es la jornada,
    tiene que seguir conteniendo sus obras. Una salida vacía (abierta) cuenta hasta ahora.
    """
    tipo = _tipo_of(fila_rec)
    if tipo not in (TIPO_GENERAL, TIPO_PROYECTO):
        return ""
    ahora = clock.now()
    try:
        n0 = datetime.strptime(str(ci), FMT)
        n1 = datetime.strptime(str(co), FMT) if str(co or "").strip() else ahora
        o0 = datetime.strptime(str(fila_rec.get("Clock In", "")), FMT)
        _oc = str(fila_rec.get("Clock Out", "")).strip()
        o1 = datetime.strptime(_oc, FMT) if _oc else ahora
    except (TypeError, ValueError):
        return ""
    otro = TIPO_GENERAL if tipo == TIPO_PROYECTO else TIPO_PROYECTO
    for i, r in enumerate(registros):
        if i == excluir or _tipo_of(r) != otro or not _matches(r, usuario, nombre, grupo):
            continue
        try:
            a0 = datetime.strptime(str(r.get("Clock In", "")), FMT)
            _ac = str(r.get("Clock Out", "")).strip()
            a1 = datetime.strptime(_ac, FMT) if _ac else ahora
        except (TypeError, ValueError):
            continue
        if tipo == TIPO_PROYECTO:
            if not (a0 <= o0 <= a1):              # no es la jornada de esta obra
                continue
            if n0 < a0:
                return t("The project would start ({t1}) before your workday ({t2}). Move the "
                         "workday start too, or correct the workday first.",
                         t1=n0.strftime("%H:%M"), t2=a0.strftime("%H:%M"))
            if _ac and n1 > a1:
                return t("The project would end ({t1}) after your workday ({t2}). Move the "
                         "workday end too, or correct the workday first.",
                         t1=n1.strftime("%H:%M"), t2=a1.strftime("%H:%M"))
        else:
            if not (o0 <= a0 <= o1):              # no era una obra de esta jornada
                continue
            if a0 < n0 or (str(co or "").strip() and a1 > n1):
                return t("A project entry ({p}, from {t1}) would fall outside the workday. "
                         "Correct that entry first.",
                         p=str(r.get("Project", "") or "—"), t1=a0.strftime("%H:%M"))
    return ""


def corregir_fichaje(grupo, usuario, nombre, tipo, campo,
                     valor_actual, valor_nuevo) -> tuple:
    """Cambia la hora de entrada o de salida de UN fichaje. Devuelve (ok, msg).

    ⚠️ La fila se localiza por **usuario + hora actual + tipo**, no por su número:
    las filas se desplazan y una referencia posicional envejece mal. Esa terna es
    única — un usuario no puede tener dos fichajes del mismo tipo abiertos al mismo
    segundo (`clock_in` lo impide).

    ⚠️ **Las Horas se recalculan aquí.** Si se cambiara solo el timestamp, la
    columna `Horas` seguiría con el valor viejo y `_row_segmentos` la respeta para
    las filas cerradas de un solo día (v164) — o sea que la corrección no movería
    ni la nómina ni el costo de la obra, y nadie lo notaría.
    """
    ws, err = _get_worksheet()
    if err:
        return False, err
    campo = str(campo or "").strip()
    if campo not in ("Clock In", "Clock Out"):
        return False, t("Only the clock in or the clock out can be corrected.")
    if hasattr(valor_nuevo, "strftime"):
        valor_nuevo = valor_nuevo.strftime(FMT)
    valor_nuevo = str(valor_nuevo or "").strip()
    valor_actual = str(valor_actual or "").strip()
    from core import valores
    tipo = valores.canonizar([{"Type": tipo}], "Sheet1")[0]["Type"]        # v774 · HOR-13: una corrección de antes de v469 dice «proyecto»
    try:
        registros = registros_frescos(ws)
    except Exception as e:
        return False, f"{t('Error reading the sheet')}: {e}"

    fila = None
    for i, r in enumerate(registros):
        if (_matches(r, usuario, nombre, grupo)
                and _tipo_of(r) == str(tipo or "").strip().lower()
                and str(r.get(campo, "")).strip() == valor_actual):
            fila, actual = i + 2, r
    if fila is None:
        return False, t("That time entry no longer exists with the given time.")

    _ci = valor_nuevo if campo == "Clock In" else str(actual.get("Clock In", ""))
    _co = valor_nuevo if campo == "Clock Out" else str(actual.get("Clock Out", ""))
    # ⚠️ Una sesión ABIERTA no tiene salida: sus horas se calculan al vuelo contra
    # el reloj, así que la columna se deja vacía en vez de escribir un 0 que
    # parecería una jornada de cero horas (el cero silencioso de v346).
    horas = ""
    if _ci and _co:
        try:
            _t0, _t1 = datetime.strptime(_ci, FMT), datetime.strptime(_co, FMT)
            if _t1 <= _t0:
                return False, t("The clock out must be after the clock in.")
            horas = round(horas_entre(_t0, _t1, _zona(grupo)), 2)          # v774 · HOR-12
        except Exception:
            horas = ""
    # v663 · una entrada de OBRA no puede salirse de su JORNADA (ni la jornada dejar fuera sus obras)
    _fuera = fuera_de_jornada(registros, usuario, nombre, grupo, actual, _ci, _co, excluir=fila - 2)
    if _fuera:
        return False, _fuera
    # v546 · la hora corregida tampoco puede pisar otra entrada del mismo tipo
    try:
        _r = _choca(registros, usuario, nombre, grupo, _tipo_of(actual),
                    datetime.strptime(_ci, FMT),
                    datetime.strptime(_co, FMT) if _co else None, excluir=fila - 2)
    except ValueError:
        _r = None
    if _r:
        return False, _msg_choque(_r, _tipo_of(actual))

    col = "E" if campo == "Clock In" else "F"
    try:
        _w = [{"range": f"{col}{fila}", "values": [[valor_nuevo]]}]
        if horas != "":
            _w.append({"range": f"G{fila}", "values": [[str(horas)]]})
        ws.batch_update(_w, value_input_option="RAW")
    except Exception as e:
        return False, f"{t('Error updating the timeclock entry')}: {e}"
    _invalidate_records()
    return True, f"{campo} → {valor_nuevo}"


@st.cache_data(ttl=120, show_spinner=False)
def _cached_records_cached(libro: str) -> list:
    """Filas del fichaje CACHEADAS (solo para lecturas de display: estado del reloj,"""
    from core import hojas          # perezoso: evita el ciclo con timeclock
    return hojas.registros("Sheet1", HEADERS) or []




def _cached_records():
    """Envoltorio: resuelve el libro y delega en la versión cacheada (v378).

    ⚠️ El id del libro va en la CLAVE de caché. Sin él, `st.cache_data` —que se
    comparte por PROCESO— servía al segundo cliente lo que dejó memoizado el
    primero: una fuga de datos entre inquilinos, no un problema de rendimiento.
    """
    return _cached_records_cached(_libro_de("Sheet1"))
def _invalidate_records():
    # ⚠️ v339: además de la caché propia hay que tirar el LOTE compartido
    # (`hojas._lote`). Si no, tras escribir, el dato seguiría saliendo del lote
    # cacheado hasta 120 s y parecería que no se guardó.
    from core import hojas
    hojas.invalidar("Sheet1")
    try:
        _cached_records_cached.clear()
    except Exception:
        pass


def elapsed_seconds(clock_in_str) -> int:
    """Segundos transcurridos desde un Clock In (para el cronómetro)."""
    try:
        return max(0, int((clock.now() - datetime.strptime(str(clock_in_str), FMT)).total_seconds()))
    except Exception:
        return 0


_ZONAS = {}                 # {grupo: (cuándo, zona)} · la zona de una empresa se mira una vez por minuto, no por fila


def _zona(grupo):
    import time as _tm
    x = _ZONAS.get(grupo)
    if x is None or _tm.time() - x[0] > 60:
        x = _ZONAS[grupo] = (_tm.time(), clock._zone(grupo or None))
    return x[1]


def horas_entre(a, b, zona=None) -> float:
    """Horas trabajadas de `a` a `b` (hora local, sin zona). ⚠️ v774 · HOR-12: la noche del cambio de hora, el reloj de pared
    miente: de 22:00 a 06:00 son 9 h en abril y 7 en octubre, y se contaban 8."""
    h = (b - a).total_seconds() / 3600.0
    if zona is not None:
        try:
            h -= (zona.utcoffset(b) - zona.utcoffset(a)).total_seconds() / 3600.0
        except Exception:
            pass
    return h


def _segmentos_dia(ci_str, fin_dt, zona=None) -> list:
    """Parte el tramo [ci, fin] en segmentos por DÍA NATURAL: [(date, horas), …].

    Un fichaje que cruza medianoche (turno de noche o clock-out olvidado) NO es de
    un solo día: 21:00→05:00 son ~3 h del día 1 y ~5 h del día 2. Repartir así deja
    que «hoy» y el costo de M.O. caigan en el día correcto (v164). La suma de los
    segmentos = la duración total, así que los agregados por-usuario no cambian.
    """
    try:
        ci = datetime.strptime(str(ci_str), FMT)
    except Exception:
        return []
    if not isinstance(fin_dt, datetime) or fin_dt <= ci:
        return []
    segs, cur = [], ci
    while cur.date() < fin_dt.date():
        medianoche = datetime.combine(cur.date() + timedelta(days=1), time.min)
        segs.append((cur.date(), horas_entre(cur, medianoche, zona)))
        cur = medianoche
    segs.append((cur.date(), horas_entre(cur, fin_dt, zona)))
    return segs


def _row_segmentos(r) -> list:
    """Segmentos por día de UNA fila de fichaje. Abierta = hasta ahora; cerrada =
    hasta el Clock Out. Si la salida no parsea, cae a las Horas guardadas (1 día)."""
    ci = str(r.get("Clock In", ""))
    _z = _zona(str(r.get("Group", "")).strip())
    if str(r.get("Status", "")).strip().upper() == "ABIERTO":
        return _segmentos_dia(ci, clock.now(), _z)
    try:
        fin = datetime.strptime(str(r.get("Clock Out", "")), FMT)
    except Exception:
        try:
            d = datetime.strptime(ci, FMT).date()
        except Exception:
            return []
        h = _num(r.get("Hours"))
        return [(d, h)] if h > 0 else []
    # ⚠️ v766 · Codex AYL05: las horas EXACTAS de las marcas, también en una fila de UN solo día. Antes esa fila
    # daba sus `Hours` guardadas (redondeadas a 2 decimales al cerrar) y la que cruza medianoche, los segundos: un
    # turno de 22:42 a 06:13 (451 min a 48 $/h) eran 360.80 $ en Hours y 360.96 en la obra y la nómina (7.52 h). El
    # dinero sale de las horas exactas y se redondea UNA vez, al final (`horas_fila` para una fila suelta).
    return _segmentos_dia(ci, fin, _z)


def _segmentos_como_antes(r) -> list:
    """v767 · Los segmentos como los contaba la nómina ANTES de v766: una fila cerrada de UN día, sus `Hours`
    guardadas (redondeadas a 2 decimales al cerrar); la que cruza medianoche, las marcas. Solo sirve para reconocer
    lo que pagó una colilla de entonces (`payroll.horas_sin_pagar`): el dinero de hoy sale de las exactas."""
    segs = _row_segmentos(r)
    if (len(segs) == 1 and str(r.get("Status", "")).strip().upper() != "ABIERTO"
            and str(r.get("Hours", "") or "").strip()):
        return [(segs[0][0], _num(r.get("Hours")))]
    return segs


def horas_fila(r, abiertas: bool = True) -> float:
    """Las horas EXACTAS de UNA fila de fichaje (v766, Codex AYL05): las de sus marcas, sin redondear, como
    `_row_segmentos`; una abierta, lo transcurrido (o 0 con `abiertas=False`, como contaban las `Hours` vacías).
    Es la que usan el coste de la obra (`expenses`) y sus horas (`projects.project_hours`): la misma definición que
    la nómina y la pantalla de Horas."""
    if not abiertas and str(r.get("Status", "")).strip().upper() == "ABIERTO":
        return 0.0
    return sum(h for _d, h in _row_segmentos(r))


def open_sessions(nombre: str, grupo: str = "", usuario: str = "") -> dict:
    """{'general': {clock_in,proyecto}|None, 'proyecto': {...}|None} de sesiones ABIERTAS."""
    out = {TIPO_GENERAL: None, TIPO_PROYECTO: None}
    try:
        for r in _cached_records():          # lectura cacheada (display)
            if (_matches(r, usuario, nombre, grupo)
                    and str(r.get("Status", "")).strip().upper() == "ABIERTO"):
                out[_tipo_of(r)] = {"clock_in": str(r.get("Clock In", "")),
                                    "proyecto": str(r.get("Project", "")),
                                    "proyecto_id": pid_of(r)}
    except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
        raise
    except Exception:
        pass
    return out


def open_now(grupo: str) -> list:
    """Sesiones ABIERTAS ahora mismo en el grupo (para el 'estado en vivo', v281):
    [{usuario, nombre, tipo, proyecto, proyecto_id, clock_in, segundos}]."""
    out = []
    try:
        for r in _cached_records():
            if str(r.get("Group", "")).strip() != str(grupo).strip():
                continue
            if str(r.get("Status", "")).strip().upper() != "ABIERTO":
                continue
            _ci = str(r.get("Clock In", ""))
            out.append({"usuario": str(r.get("User", "")), "nombre": str(r.get("Name", "")),
                        "tipo": _tipo_of(r), "proyecto": str(r.get("Project", "")),
                        "proyecto_id": pid_of(r), "clock_in": _ci,
                        "segundos": elapsed_seconds(_ci)})
    except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
        raise
    except Exception:
        pass
    return out


def fichar_proyecto(nombre: str, proyecto: str, grupo: str = "", usuario: str = "",
                    proyecto_id: str = "") -> tuple:
    """Ficha a un proyecto y, si no hay jornada general abierta, la abre tambien.

    Decision del usuario (v150): los dos relojes son para TODOS, pero sin cobrar
    un toque extra cada mañana. La jornada general es el tiempo pagado y el
    segmento de proyecto es a que se imputa; `group_hours` deriva de ahi
    `sin_asignar` (traslados y espera). Si el proyecto pudiera ficharse sin
    jornada, ese numero dejaria de significar nada.

    Devuelve (ok, mensaje, jornada_abierta_automaticamente).
    """
    abiertas = open_sessions(nombre, grupo, usuario)
    auto = False
    if not abiertas.get(TIPO_GENERAL):
        ok_g, msg_g = clock_in(nombre, "", "", grupo, tipo=TIPO_GENERAL, usuario=usuario)
        auto = bool(ok_g)
        if not ok_g:
            # ⚠️ v770 · HOR-11: se tiraba el error y se fichaba la obra igual: ese día no se pagaba (la nómina paga la
            # JORNADA). Solo se sigue si de verdad ya hay una abierta (la caché iba atrasada).
            _invalidate_records()
            if not open_sessions(nombre, grupo, usuario).get(TIPO_GENERAL):
                return False, t("The workday could not be opened, so you are not clocked in to the job either: {e}", e=msg_g), False
    ok, msg = clock_in(nombre, proyecto, "", grupo, tipo=TIPO_PROYECTO,
                       usuario=usuario, proyecto_id=proyecto_id)
    return ok, msg, auto


def cerrar_jornada(nombre: str, grupo: str = "", usuario: str = "") -> tuple:
    """Cierra la jornada general y, de paso, el segmento de proyecto si sigue abierto."""
    abiertas = open_sessions(nombre, grupo, usuario)
    if abiertas.get(TIPO_PROYECTO):
        # ⚠️ v621 · Si no se pudo cerrar la obra, tampoco la jornada: seguiría sumando horas sola,
        # sin jornada, y el aviso diría que todo se cerró.
        ok, msg = clock_out(nombre, grupo, tipo=TIPO_PROYECTO, usuario=usuario)
        if not ok:
            return False, msg
    return clock_out(nombre, grupo, tipo=TIPO_GENERAL, usuario=usuario)


def resumen_hoy(nombre: str, grupo: str = "", usuario: str = "") -> dict:
    """Horas de HOY de esta persona: jornada, imputado a proyectos y sin asignar.

    El cronometro solo dice cuanto llevas desde que fichaste; esto dice cuanto
    llevas EN EL DIA, que es lo que se quiere saber. Dia natural, no ultimas 24 h.
    """
    hoy = clock.now().date()
    out = {"general": 0.0, "proyecto": 0.0, "sin_asignar": 0.0, "interno": 0.0, "por_proyecto": {}}
    _int = None                                      # v782 · B22: se mira solo si hay algo fichado en una obra o una sede
    for r in _cached_records():                      # lectura cacheada (display)
        if not _matches(r, usuario, nombre, grupo):
            continue
        # Solo el segmento de HOY: una sesión que empezó ayer y sigue —o cerró hoy
        # de madrugada— aporta sus horas de hoy, no 0 (antes se descartaba la fila
        # entera si el Clock In no era hoy, y el cronómetro decía otra cosa).
        h = sum(hh for d, hh in _row_segmentos(r) if d == hoy)
        if h <= 0:
            continue
        if _tipo_of(r) == TIPO_GENERAL:
            out["general"] += h
        else:
            out["proyecto"] += h
            if _int is None:
                _int = _ids_internos(grupo)
            if str(pid_of(r)).strip() in _int:       # v782 · B22 (AYL03 de Codex): el almacén no es «On sites»
                out["interno"] += h
            pn = _nombre_actual(pid_of(r), r.get("Project", "")) or t("(no project)")
            out["por_proyecto"][pn] = round(out["por_proyecto"].get(pn, 0.0) + h, 2)
    out["general"] = round(out["general"], 2)
    out["proyecto"] = round(out["proyecto"], 2)
    out["interno"] = round(out["interno"], 2)
    out["sin_asignar"] = round(max(0.0, out["general"] - out["proyecto"]), 2)
    return out


def resumen_semana(nombre: str, grupo: str = "", usuario: str = "") -> dict:
    """Horas de esta persona en la SEMANA EN CURSO (lunes → hoy): {general, proyecto, dias}.

    Es la pregunta que se hace quien ficha ("¿cuánto llevo esta semana?"), y no se podía
    responder: `resumen_hoy` solo cuenta el día. Misma fuente cacheada, así que **no añade
    ni una lectura de Sheets** ([[constraint-cuota-sheets]]).

    ⚠️ Semana NATURAL desde el lunes, no "últimas 168 horas": un lunes por la mañana
    tiene que decir ~0, no arrastrar el viernes anterior. `group_hours(days=7)` es una
    ventana móvil y por eso no vale aquí (además, con `days=0` se interpretaría como
    'todo el histórico').
    """
    hoy = clock.now(grupo).date()
    lunes = hoy - timedelta(days=hoy.weekday())
    out = {"general": 0.0, "proyecto": 0.0, "dias": 0}
    _dias = set()
    for r in _cached_records():                      # lectura cacheada (display)
        if not _matches(r, usuario, nombre, grupo):
            continue
        for d, hh in _row_segmentos(r):
            if hh <= 0 or not (lunes <= d <= hoy):
                continue
            if _tipo_of(r) == TIPO_GENERAL:
                out["general"] += hh
                _dias.add(d)
            else:
                out["proyecto"] += hh
    out["general"] = round(out["general"], 2)
    out["proyecto"] = round(out["proyecto"], 2)
    out["dias"] = len(_dias)                         # días con jornada abierta
    return out


def mis_fichajes(nombre: str, grupo: str = "", usuario: str = "", limite: int = 8) -> list:
    """Los ultimos fichajes de esta persona (los suyos, no los del grupo)."""
    filas = []
    for r in _cached_records():
        if not _matches(r, usuario, nombre, grupo):
            continue
        filas.append({
            "tipo": _tipo_of(r),
            "proyecto": _nombre_actual(pid_of(r), r.get("Project", "")),
            "entrada": str(r.get("Clock In", "")),
            "salida": str(r.get("Clock Out", "")),
            "horas": _num(r.get("Hours")),
            "abierto": str(r.get("Status", "")).strip().upper() == "ABIERTO",
        })
    filas.sort(key=lambda x: x["entrada"], reverse=True)
    return filas[:limite]


def switch_project(nombre: str, grupo: str, new_proyecto: str, ubicacion: str = "",
                   usuario: str = "", new_pid: str = "") -> tuple:
    """Cambia de proyecto en 1 toque: cierra el segmento activo (si hay) y abre el nuevo."""
    ok, msg = clock_out(nombre, grupo, tipo=TIPO_PROYECTO, usuario=usuario)
    # ⚠️ v717 · Ignoraba el resultado: con la salida bloqueada (falta el Pre-Start firmado) seguía hasta `clock_in`,
    # que se negaba por la obra aún abierta con otro motivo. Solo «no había obra abierta» deja seguir.
    if not ok and msg != _msg_sin_abierta(TIPO_PROYECTO):
        return False, msg
    return clock_in(nombre, new_proyecto, ubicacion, grupo, tipo=TIPO_PROYECTO,
                    usuario=usuario, proyecto_id=new_pid)


def _nombre_actual(pid: str, nombre_fila: str) -> str:
    """Nombre vigente del proyecto a partir de su ID; si no hay ID, el de la fila.

    Import perezoso a proposito: `projects` importa `timeclock`, asi que arriba
    seria una dependencia circular.
    """
    nom = str(nombre_fila or "").strip()
    if not str(pid or "").strip():
        return nom
    try:
        from core import projects as P
        prj = P.get_project(str(pid).strip())
        return str(prj.get("Name", "")).strip() or nom if prj else nom
    except Exception:
        return nom


def proyectos_por_usuario_dia(grupo: str, fecha) -> dict:
    """{clave_usuario: [{'pid','nombre'}]} de los proyectos que cada persona FICHÓ
    ese día (segmentos de tipo proyecto). Para el 'plan vs real' del roster (v161):
    comparar donde se le ASIGNÓ contra donde ficho de verdad."""
    from core.num import parse_date as _pdt          # v767 · A15: también DD/MM
    fecha_d = _pdt(fecha)
    if fecha_d is None:
        return {}
    out = {}
    _pn = mapa_nombres(grupo)               # v363: resolver identidad una sola vez
    for r in _cached_records():
        if str(r.get("Group", "")).strip() != str(grupo).strip():
            continue
        if _tipo_of(r) != TIPO_PROYECTO:
            continue
        # Cuenta el proyecto en CADA día que se trabajó (no solo el del Clock In):
        # un segmento nocturno que cruza medianoche se trabajó en los dos días.
        if fecha_d not in {d for d, hh in _row_segmentos(r) if hh > 0}:
            continue
        clave = clave_de(r, _pn)
        entry = {"pid": pid_of(r),
                 "nombre": _nombre_actual(pid_of(r), r.get("Project", ""))}
        if not entry["pid"] and not entry["nombre"]:
            continue                              # fichaje sin proyecto: nada que comparar
        out.setdefault(clave, [])
        if entry not in out[clave]:
            out[clave].append(entry)
    return out


def obras_por_dia(grupo: str, desde=None, hasta=None) -> dict:
    """{(fecha, pid): {'nombre', 'usuarios'}} de las obras con gente fichada en [desde, hasta]
    (v636), con los mismos criterios que `proyectos_por_usuario_dia`, y en una sola pasada: con
    ella, 30 días serían 30 vueltas al fichaje entero. Sin ID no hay obra a la que pedirle nada."""
    out = {}
    _pn = mapa_nombres(grupo)
    for r in _cached_records():
        if str(r.get("Group", "")).strip() != str(grupo).strip():
            continue
        if _tipo_of(r) != TIPO_PROYECTO or not pid_of(r):
            continue
        for d, hh in _row_segmentos(r):
            if hh <= 0 or (desde and d < desde) or (hasta and d > hasta):
                continue
            e = out.setdefault((d, pid_of(r)),
                               {"nombre": _nombre_actual(pid_of(r), r.get("Project", "")),
                                "usuarios": set()})
            e["usuarios"].add(clave_de(r, _pn))
    return out


def _jornadas_por_dia(grupo: str) -> dict:
    """`{date: [(nº de fila, clave, abierta, horas, fila)]}` de las JORNADAS del grupo. Dentro de una pasada (`core.pasada`), una vez.

    ⚠️ v774 · GAS-19: Payroll pregunta por cada periodo ya generado (`payroll.horas_sin_pagar`), y cada pregunta recorría el
    fichaje entero: con un año de 20 personas, abrir Payroll eran más de 100 pasadas por 10.400 filas, en cada toque."""
    grupo = (grupo or "").strip()

    def _reparte():
        _pn = mapa_nombres(grupo)               # v363: resolver identidad una sola vez
        out = {}
        for i, r in enumerate(_cached_records()):
            if str(r.get("Group", "")).strip() != grupo or _tipo_of(r) != TIPO_GENERAL:
                continue
            clave = clave_de(r, _pn)
            if not clave:
                continue
            _ab = str(r.get("Status", "")).strip().upper() == "ABIERTO"
            for d, hh in _row_segmentos(r):
                out.setdefault(d, []).append((i, clave, _ab, hh, r))
        return out
    return pasada.memo(("jornadas_por_dia", grupo), _reparte)


def _jornadas_entre(grupo, desde, hasta, solo_cerradas) -> list:
    """Los tramos de esos días, en el orden de las filas: `[(nº de fila, clave, abierta, horas, fila, día)]`."""
    return sorted(((i, c, a, h, r, d) for d, xs in _jornadas_por_dia(grupo).items() if desde <= d <= hasta
                   for i, c, a, h, r in xs if not (a and solo_cerradas)), key=lambda x: (x[0], x[5]))


def horas_por_usuario_rango(grupo: str, desde, hasta, solo_cerradas: bool = False) -> dict:
    """{clave: {nombre, horas}} — horas de JORNADA (general) por usuario en [desde, hasta].

    Para la nómina (pago por periodo). Usa los segmentos por día (v164), así una
    sesión que cruza medianoche cuenta el tramo real de cada día dentro del rango.
    `desde`/`hasta` son date; el rango es inclusivo.

    ⚠️ v663 · `solo_cerradas`: la nómina NO paga una jornada aún abierta. Contaba «hasta
    ahora» (ciclo 1: la colilla de Bobo salió con 0,2 h y su jornada acabó en 0,31 h), y al
    cerrarse esas horas ya no entraban en ninguna colilla. Ver `jornadas_abiertas`.
    """
    grupo = (grupo or "").strip()
    # `desde`/`hasta` pueden llegar como date (date_input) o como ISO string
    # (payroll.generar pasa `.isoformat()`). Los segmentos son `date`, así que hay
    # que comparar date con date (str <= date → TypeError).
    from core.num import parse_date as _to_date     # v767 · A15: también DD/MM (era solo ISO)
    desde, hasta = _to_date(desde), _to_date(hasta)
    if desde is None or hasta is None:
        return {}
    out, _filas = {}, {}
    for i, clave, _ab, hh, r, _d in _jornadas_entre(grupo, desde, hasta, solo_cerradas):
        _filas.setdefault(i, [clave, r, 0.0])[2] += hh
    for clave, r, h in _filas.values():
        if h <= 0:
            continue
        nombre = str(r.get("Name", "")).strip() or clave
        a = out.setdefault(clave, {"nombre": nombre, "horas": 0.0, "guardadas": 0.0})
        a["horas"] += h
        a["guardadas"] += sum(hh for d, hh in _segmentos_como_antes(r) if desde <= d <= hasta)   # v767
    # v766 · `exactas` (sin redondear) para el DINERO: la nómina multiplica esas, y `horas` es para leer
    # v767 · `guardadas`: las mismas filas como las contaba una colilla de antes de v766 (las `Hours` de cada fila)
    return {k: {"nombre": v["nombre"], "horas": round(v["horas"], 2), "exactas": v["horas"],
                "guardadas": v["guardadas"]} for k, v in out.items()}


# v671 · una JORNADA cerrada de más de esto (o que cruza dos medianoches) no es una jornada de trabajo: es un olvido
# que se cerró tarde. Ciclo 2 (H27): 71.95 h, 50.08 h y 23.96 h de campo000, noches y fin de semana contados como
# trabajados, en el coste de la obra, y nada lo señalaba (v621 solo impide las NUEVAS).
JORNADA_MAX_H = 16.0


def jornadas_largas(grupo: str, umbral: float = JORNADA_MAX_H, desde=None, hasta=None) -> list:
    """Las JORNADAS (general) CERRADAS de más de `umbral` horas o que cruzan dos medianoches (v671, H27), de la más
    reciente a la más antigua: `[{usuario, cuenta, nombre, entrada, salida, horas}]`. Con `desde`/`hasta` (date), solo
    las que tocan ese rango; `cuenta` es el login. Lee de la caché (es para enseñar y avisar; corregir lee fresco)."""
    grupo = (grupo or "").strip()
    _pn = mapa_nombres(grupo)
    out = []
    for r in _cached_records():
        if (str(r.get("Group", "")).strip() != grupo or _tipo_of(r) != TIPO_GENERAL
                or str(r.get("Status", "")).strip().upper() == "ABIERTO"):
            continue
        try:
            ci = datetime.strptime(str(r.get("Clock In", "")).strip(), FMT)
            co = datetime.strptime(str(r.get("Clock Out", "")).strip(), FMT)
        except (TypeError, ValueError):
            continue
        h = horas_entre(ci, co, _zona(grupo))
        if h <= umbral and (co.date() - ci.date()).days < 2:
            continue
        if desde is not None and co.date() < desde:
            continue
        if hasta is not None and ci.date() > hasta:
            continue
        clave = clave_de(r, _pn)
        if not clave:
            continue
        out.append({"usuario": clave, "cuenta": str(r.get("User", "") or "").strip(),
                    "nombre": str(r.get("Name", "")).strip() or clave,
                    "entrada": ci.strftime(FMT), "salida": co.strftime(FMT), "horas": round(h, 2)})
    return sorted(out, key=lambda x: x["entrada"], reverse=True)


def olvidadas_grupo(grupo: str) -> list:
    """Las entradas ABIERTAS de un día anterior de todo el grupo, la más vieja primero: `[{usuario, cuenta, nombre, tipo,
    entrada, proyecto, horas}]` (v774 · HOR-07). Leo se fue con la suya abierta: 20 días después su obra llevaba 481,9 h y
    $24,095 de mano de obra, y nadie más que él podía cerrarla."""
    grupo = (grupo or "").strip()
    _pn = mapa_nombres(grupo)
    out = []
    for r in _cached_records():
        if (str(r.get("Group", "")).strip() != grupo or str(r.get("Status", "")).strip().upper() != "ABIERTO"
                or not _de_otro_dia(r.get("Clock In"))):
            continue
        clave = clave_de(r, _pn)
        if clave:
            out.append({"usuario": clave, "cuenta": str(r.get("User", "") or "").strip(),
                        "nombre": str(r.get("Name", "")).strip() or clave, "tipo": _tipo_of(r),
                        "entrada": str(r.get("Clock In", "")).strip(), "proyecto": str(r.get("Project", "") or ""),
                        "horas": round(horas_fila(r), 2)})
    return sorted(out, key=lambda x: (x["entrada"], x["tipo"] != TIPO_GENERAL))


def cerrar_olvidada(grupo, usuario, nombre, salida) -> tuple:
    """La oficina cierra lo que otra persona dejó abierto otro día, a su hora real: la(s) entrada(s) de obra y la jornada (v774
    · HOR-07). `(ok, [(tipo, proyecto, salida)] | mensaje)`. Las reglas de siempre: después de cada entrada, nada que no haya
    pasado aún y no más de `JORNADA_MAX_H` horas."""
    suyas = [x for x in olvidadas_grupo(grupo) if x["cuenta"] == str(usuario or "").strip()
             and (x["cuenta"] or x["nombre"] == str(nombre or "").strip())]
    if not suyas:
        return False, t("That entry is no longer open.")
    if salida > datetime.strptime(_now(), FMT):
        return False, t("That end time hasn't come yet.")
    for x in suyas:
        _ci = datetime.strptime(x["entrada"], FMT)
        if salida <= _ci:
            return False, t("The end has to be after the start of every open entry ({a}).", a=_ci.strftime("%d/%m/%Y %H:%M"))
        if horas_entre(_ci, salida, _zona(grupo)) > JORNADA_MAX_H:
            return False, t("That is {h} h: a workday can't be longer than {m} h.",
                            h=f"{horas_entre(_ci, salida, _zona(grupo)):.2f}", m=f"{JORNADA_MAX_H:g}")
    hechas = []
    for x in sorted(suyas, key=lambda y: y["tipo"] == TIPO_GENERAL):          # la obra primero: su hora cabe en la jornada
        ok, msg = clock_out(nombre, grupo, tipo=x["tipo"], usuario=usuario, out_ts=salida)
        if not ok:
            return False, msg
        hechas.append((x["tipo"], x["proyecto"], salida.strftime(FMT)))
    return True, hechas


def recortar_jornada(grupo, usuario, nombre, entrada, salida_actual, salida_nueva) -> tuple:
    """Pone la salida REAL a una jornada cerrada y a sus entradas de obra que pasan de ella (v671, H27).

    `(ok, {"jornada": (vieja, nueva), "obras": [(proyecto, vieja, nueva)]} | mensaje)`. Primero las entradas de obra y
    después la jornada: `corregir_fichaje` no deja que una entrada de obra quede fuera de su jornada (v663), así que al
    revés se negaría. Una entrada de obra que EMPIEZA después de la hora nueva no se puede recortar: se dice."""
    if hasattr(salida_nueva, "strftime"):
        salida_nueva = salida_nueva.strftime(FMT)
    salida_nueva, salida_actual, entrada = str(salida_nueva).strip(), str(salida_actual).strip(), str(entrada).strip()
    try:
        _ci, _co, _cn = (datetime.strptime(entrada, FMT), datetime.strptime(salida_actual, FMT),
                         datetime.strptime(salida_nueva, FMT))
    except ValueError:
        return False, t("The times could not be read.")
    if not (_ci < _cn < _co):
        return False, t("The real end must be after the start ({a}) and before the end recorded now ({b}).",
                        a=_ci.strftime("%d/%m/%Y %H:%M"), b=_co.strftime("%d/%m/%Y %H:%M"))
    ws, err = _get_worksheet()
    if err:
        return False, err
    try:
        registros = registros_frescos(ws)
    except Exception as e:
        return False, f"{t('Error reading the sheet')}: {e}"
    obras = []
    for r in registros:
        if not _matches(r, usuario, nombre, grupo) or _tipo_of(r) != TIPO_PROYECTO:
            continue
        try:
            p0 = datetime.strptime(str(r.get("Clock In", "")).strip(), FMT)
            p1 = datetime.strptime(str(r.get("Clock Out", "")).strip(), FMT)
        except (TypeError, ValueError):
            continue
        if not (_ci <= p0 <= _co) or p1 <= _cn:
            continue
        if p0 >= _cn:
            return False, t("The entry on {p} starts at {h}, after the new end: correct that one first.",
                            p=str(r.get("Project", "") or "?"), h=p0.strftime("%d/%m %H:%M"))
        obras.append((str(r.get("Project", "") or ""), p1.strftime(FMT)))
    hechas = []
    for proy, vieja in obras:
        ok, msg = corregir_fichaje(grupo, usuario, nombre, TIPO_PROYECTO, "Clock Out", vieja, salida_nueva)
        if not ok:
            return False, msg
        hechas.append((proy, vieja, salida_nueva))
    ok, msg = corregir_fichaje(grupo, usuario, nombre, TIPO_GENERAL, "Clock Out", salida_actual, salida_nueva)
    if not ok:
        return False, msg
    return True, {"jornada": (salida_actual, salida_nueva), "obras": hechas}


def problema_jornada(registros, usuario, nombre, grupo, entrada, salida, con_obra=True) -> str:
    """Por qué no se puede AÑADIR una jornada cerrada de `entrada` a `salida` (datetime), o "" (v677, H9 del ciclo 3).

    UNA regla para la vista previa (con la caché) y para la escritura (con lo leído fresco): la salida después de la
    entrada, nada que no haya pasado aún, no más de `JORNADA_MAX_H` horas (más es un olvido, v671), y sin pisar otra
    jornada ni otra entrada de obra de esa persona (`_choca`, la regla de v546: esos minutos contarían dos veces)."""
    if salida <= entrada:
        return t("The end must be after the start.")
    if salida > datetime.strptime(_now(), FMT):
        return t("That end time hasn't come yet: a missed day is added once it is over.")
    _h = horas_entre(entrada, salida, _zona(grupo))
    if _h > JORNADA_MAX_H:
        return t("That is {h} h: a workday can't be longer than {m} h.", h=f"{_h:.2f}", m=f"{JORNADA_MAX_H:g}")
    for _tipo in ((TIPO_GENERAL, TIPO_PROYECTO) if con_obra else (TIPO_GENERAL,)):
        _r = _choca(registros, usuario, nombre, grupo, _tipo, entrada, salida)
        if _r:
            return _msg_choque(_r, _tipo)
    return ""


def anadir_jornada(grupo, usuario, nombre, entrada, salida, proyecto="", proyecto_id="") -> tuple:
    """Añade una jornada CERRADA y, con obra, su entrada de obra a las mismas horas: un día que no se fichó del todo
    (v677, H9 del ciclo 3). `(ok, horas | mensaje)`.

    Ciclo 3: «Did you forget…» es solo de hoy y la oficina solo recortaba jornadas largas (v671), así que un viernes
    sin fichar no existía para la nómina ni para el coste de la obra. Lee FRESCO, mira `problema_jornada` antes de
    escribir y las dos filas van en UNA escritura. El rastro (la corrección aprobada) lo deja
    `correcciones.anadir_dia_oficina`."""
    ws, err = _get_worksheet()
    if err:
        return False, err
    grupo, nombre = (grupo or "").strip(), (nombre or "").strip()
    if not nombre:
        return False, t("Pick the person.")
    from core import hojas
    # ⚠️ v768 · D3 (Codex AAL05, el mismo caso): la lectura que decide el solape y el alta, juntas bajo el cerrojo de la
    # hoja: dos «Add» a la vez (un doble toque) pasaban los dos `problema_jornada` y el día salía dos veces (y se pagaba
    # dos veces).
    with hojas.cerrojo(ws):
        try:
            registros = registros_frescos(ws)
        except Exception as e:
            return False, f"{t('Error reading the sheet')}: {e}"
        _con = bool(str(proyecto_id or "").strip() or str(proyecto or "").strip())
        _no = problema_jornada(registros, usuario, nombre, grupo, entrada, salida, con_obra=_con)
        if _no:
            return False, _no
        _e, _s = entrada.strftime(FMT), salida.strftime(FMT)
        _h = round(horas_entre(entrada, salida, _zona(grupo)), 2)
        filas = [[nombre, "", "", "", _e, _s, str(_h), "CERRADO", grupo, TIPO_GENERAL, usuario or "", ""]]
        if _con:
            filas.append([nombre, "", proyecto or "", "", _e, _s, str(_h), "CERRADO", grupo, TIPO_PROYECTO,
                          usuario or "", str(proyecto_id or "")])
        # ⚠️ La fila es POSICIONAL (v363): si no casa con HEADERS, cada dato cae en la columna de al lado
        if any(len(f) != len(HEADERS) for f in filas):
            return False, f"internal: the row does not match the {len(HEADERS)} columns"
        try:
            ws.append_rows(filas, value_input_option="RAW")
        except Exception as e:
            return False, f"{t('Error writing the timeclock entry')}: {e}"
    _invalidate_records()
    return True, _h


def jornadas_abiertas(grupo: str, desde, hasta) -> dict:
    """`{clave: nombre}` de quien tiene una JORNADA (general) aún abierta que empezó dentro de
    [desde, hasta] o antes (v663). La nómina las deja fuera y lo dice."""
    from core.num import parse_date as _pdt          # v767 · A15: también DD/MM (y un datetime → su día)
    h = _pdt(hasta)
    if h is None:
        return {}
    grupo = (grupo or "").strip()
    _pn = mapa_nombres(grupo)
    out = {}
    for r in _cached_records():
        if (str(r.get("Group", "")).strip() != grupo or _tipo_of(r) != TIPO_GENERAL
                or str(r.get("Status", "")).strip().upper() != "ABIERTO"):
            continue
        try:
            ini = datetime.strptime(str(r.get("Clock In", "")), FMT).date()
        except Exception:
            continue
        if ini <= h:
            clave = clave_de(r, _pn)
            if clave:
                out[clave] = str(r.get("Name", "")).strip() or clave
    return out


def horas_por_usuario_dia(grupo: str, desde, hasta, solo_cerradas: bool = False, exactas: bool = False) -> dict:
    """`{clave: {date: horas}}` — jornada fichada de cada persona, DÍA A DÍA.

    ⚠️ v774 · HOR-01/HOR-02: `solo_cerradas`, como `horas_por_usuario_rango` (v663). Lo que decide un PAGO no cuenta una
    jornada abierta «hasta ahora»: el parte mandaba 73 h a Xero por un olvido del viernes, y ese mismo olvido borraba las
    vacaciones pagadas de los días siguientes («fichó 24 h»). `exactas`: sin redondear, para multiplicar por la tarifa.

    Mismo recorrido y mismos segmentos que `horas_por_usuario_rango` (v164), solo que
    sin agregar: lo necesita `ausencias.horas_pagadas_grupo` para no pagar dos veces
    el mismo día. Un total por periodo no sirve ahí — hay que saber QUÉ días.
    """
    from core.num import parse_date as _to_date     # v767 · A15: también DD/MM (era solo ISO)
    desde, hasta = _to_date(desde), _to_date(hasta)
    if desde is None or hasta is None:
        return {}
    out = {}
    for _i, clave, _ab, hh, _r, d in _jornadas_entre(grupo, desde, hasta, solo_cerradas):
        if hh > 0:
            _u = out.setdefault(clave, {})
            _u[d] = _u.get(d, 0.0) + hh if exactas else round(_u.get(d, 0.0) + hh, 2)
    return out


def jornada_y_proyecto(grupo: str, desde=None, hasta=None, exactas: bool = False, tarifas=None) -> dict:
    """`{clave: {nombre, jornada, proyecto}}` — horas de JORNADA y horas IMPUTADAS a
    proyectos de cada persona en [desde, hasta] (fechas `date`; None = todo).

    Es el dato que hacía falta para conciliar (v313): el modelo del negocio es
    **se paga la jornada** (esté o no en un proyecto) y **se carga a la obra lo
    imputado**, así que la diferencia entre las dos columnas ES el hueco entre lo
    que sale de caja y lo que se le puede cobrar al cliente. `group_hours` no vale
    aquí porque su ventana es móvil (`days`) y el P&L trabaja con un rango.

    ⚠️ v422 — `proyecto` cuenta SOLO las horas imputadas a una OBRA. Las fichadas a una
    localización interna (oficina, almacén) van aparte, en `interno`. No es un matiz de
    presentación: `conciliacion_mo` llama `cargado` a `proyecto × tarifa` y lo rotula
    «cargado a obras», que es literalmente *lo que se le cobra al cliente*. Sin separar,
    el primer fichaje en la oficina habría inflado esa cifra con overhead que nadie
    factura, y el número habría cambiado de significado sin que nadie lo notara.
    ⚠️ La cadena de v313 sigue cerrando igual: lo interno pasa a contarse como jornada
    no imputada, que es exactamente lo que es.

    v774 · GAS-05: con `tarifas` (`auth.tarifas`), además `importes` = {jornada, proyecto, interno} en dinero, cada hora a la
    tarifa de su día.
    """
    grupo = (grupo or "").strip()
    out = {}
    _pn = mapa_nombres(grupo)               # v363: resolver identidad una sola vez
    _int = _ids_internos(grupo)             # v422: qué PRJ-#### son estructura
    for r in _cached_records():
        if str(r.get("Group", "")).strip() != grupo:
            continue
        clave = clave_de(r, _pn)
        if not clave:
            continue
        _segs = [(d, hh) for d, hh in _row_segmentos(r)
                 if (desde is None or d >= desde) and (hasta is None or d <= hasta)]
        h = sum(hh for _d, hh in _segs)
        if h <= 0:
            continue
        a = out.setdefault(clave, {"nombre": str(r.get("Name", "")).strip() or clave,
                                   "jornada": 0.0, "proyecto": 0.0, "interno": 0.0})
        _que = ("jornada" if _tipo_of(r) == TIPO_GENERAL
                else "interno" if str(r.get("ProjectID", "")).strip() in _int else "proyecto")
        a[_que] += h
        if tarifas is not None:
            _im = a.setdefault("importes", {"jornada": 0.0, "proyecto": 0.0, "interno": 0.0})
            _im[_que] += tarifas.importe(clave, _segs)
    # v766 · `exactas=True` (la conciliación): sin redondear, porque multiplica por la tarifa como la nómina
    if not exactas:
        for a in out.values():
            for k in ("jornada", "proyecto", "interno"):
                a[k] = round(a[k], 2)
    return out


@st.cache_data(ttl=120, show_spinner=False)
def _ids_internos(grupo: str) -> set:
    """{PRJ-####} de las localizaciones internas del grupo (v422).

    ⚠️ La clave de caché es el GRUPO, y con eso basta para no repetir la fuga entre
    inquilinos de v378: allí la clave era solo el título de la hoja mientras el libro
    salía de la sesión; aquí cada grupo tiene su libro, así que `grupo` es una clave
    MÁS específica que el libro, no menos. Y no empieza por guión bajo — que es lo que
    dejó inerte aquel arreglo, porque `st.cache_data` excluye de la clave los
    argumentos cuyo nombre empieza por `_`.

    Incluye las cerradas: una localización que se cierra no des-hace las horas que se
    le ficharon, y seguirlas contando como obra las convertiría en facturables.
    """
    try:
        from core import projects as P
        return {str(p.get("ID", "")) for p in P.list_locations(grupo, incluir_cerradas=True)}
    except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
        raise
    except Exception:
        return set()


def group_hours(grupo: str, days=None) -> list:
    """Resumen de horas por usuario del grupo (para el admin). days=None=todo, 7=semana.
    Devuelve [{usuario, general, proyecto, interno, sin_asignar, por_proyecto{nombre:horas}}].
    Las sesiones abiertas cuentan con el tiempo transcurrido hasta ahora.

    ⚠️ v422: `proyecto` y `costo` son SOLO obra; el trabajo en oficina/almacén va en
    `interno`/`costo_interno`. El KPI que come esto se llama «M.O. cargada a obras»
    (v320) y meterle estructura lo haría mentir. `por_proyecto` sí las lista —esa
    tabla responde *dónde puso su tiempo*, y el almacén es una respuesta legítima."""
    records = _cached_records()             # lectura cacheada (display)
    grupo = (grupo or "").strip()
    desde = (clock.now() - timedelta(days=days)).date() if days else None
    agg = {}
    _pn = mapa_nombres(grupo)               # v363: resolver identidad una sola vez
    _int = _ids_internos(grupo)             # v422: qué PRJ-#### son estructura
    for r in records:
        if str(r.get("Group", "")).strip() != grupo:
            continue
        # Clave por USUARIO (login); las filas antiguas sin Usuario se resuelven por
        # su Nombre contra las cuentas del grupo (v363, `clave_de`).
        clave  = clave_de(r, _pn)
        nombre = str(r.get("Name", "")).strip() or clave
        if not clave:
            continue
        # Horas por DÍA de la fila, filtradas a la ventana. Partir en medianoche hace
        # que «Hoy»/«Semana» cuenten el tramo REAL de cada día: una sesión que cruzó
        # medianoche ya no se excluye entera (por el día del Clock In) ni se cuenta
        # toda en un solo día. Con days=None (Todo) el total es IDÉNTICO al anterior,
        # porque Σsegmentos = duración de la fila.
        _segs = [(d, hh) for d, hh in _row_segmentos(r) if desde is None or d >= desde]
        h = sum(hh for _d, hh in _segs)
        if h <= 0:
            continue
        a = agg.setdefault(clave, {"general": 0.0, "proyecto": 0.0, "interno": 0.0,
                                   "por": {}, "nombre": nombre})
        # v766 · Codex AYL04: lo de cada DÍA, para ver un día con obra y sin jornada aunque el periodo cuadre
        _pd = a.setdefault("por_dia", {})
        _que = ("general" if _tipo_of(r) == TIPO_GENERAL else "interno" if str(pid_of(r)).strip() in _int else "proyecto")
        a.setdefault("segs", {}).setdefault(_que, []).extend(_segs)          # v774 · GAS-05: para la tarifa de cada día
        for _d, _hh in _segs:
            _x = _pd.setdefault(_d, [0.0, 0.0])
            _x[0 if _tipo_of(r) == TIPO_GENERAL else 1] += _hh
        if _tipo_of(r) == TIPO_GENERAL:
            a["general"] += h
        else:
            a["interno" if str(pid_of(r)).strip() in _int else "proyecto"] += h
            # Con ID se resuelve al nombre ACTUAL: si el proyecto se renombro,
            # sus horas viejas ya no salen bajo dos etiquetas distintas.
            pn = _nombre_actual(pid_of(r), r.get("Project", "")) or t("(no project)")
            a["por"][pn] = a["por"].get(pn, 0.0) + h
            # v577 · y por ID (el ID es la identidad): dos obras con el mismo nombre ya
            # no se suman en una, y la pantalla puede ABRIR la obra. Las filas viejas sin
            # ID se quedan por nombre («~nombre»), sin obra que abrir.
            _pid = str(pid_of(r) or "").strip()
            _k = _pid or ("~" + pn)
            a.setdefault("por_id", {})[_k] = a.setdefault("por_id", {}).get(_k, 0.0) + h
            a.setdefault("nom_id", {})[_k] = pn
    # Tarifa/hora por usuario, para el costo de mano de obra (misma fuente que
    # expenses.labor_cost). Import perezoso: auth no depende de timeclock.
    try:
        from core import auth
        rates = auth.rate_map(grupo)
        _tfs = auth.tarifas(grupo)
        # v325: sin grupo → alguien movido de grupo sigue existiendo y no se
        # puede decir que "ya no está".
        conocidas = auth.claves_conocidas()
    except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
        raise
    except Exception:
        rates, conocidas, _tfs = {}, set(), None

    out = []
    for clave, a in agg.items():
        gen, pro, itn = a["general"], a["proyecto"], a["interno"]
        # ⚠️ `sin_asignar` = jornada − proyectos SOLO tiene sentido si la jornada
        # cubre lo imputado. Si se imputo a proyectos MAS que la jornada abierta
        # (fichajes de proyecto sin abrir jornada, lo normal antes de v150), el
        # resultado es INDETERMINADO, no 0: marcarlo en vez de un cero que engaña.
        # Umbral de 3 min: por debajo es ruido de redondeo (dos tramos que cierran
        # con segundos de diferencia), no un dato realmente incompleto.
        indet = (pro + itn) > gen + 0.05
        # ⚠️ v766 · Codex AYL04: y DÍA A DÍA. Ayer 4 h de jornada sin obra y hoy 3 h de obra sin jornada: «Today» lo
        # marcaba, y «Last 7 days» lo tapaba (4 ≥ 3) y dejaba 1 h «sin asignar». Un día con más obra que jornada es
        # el mismo hueco (horas que se cobran y no se pagan) sea cual sea el periodo; se dice qué días y cuánto.
        _dias_indet = sorted(d for d, (g_d, p_d) in a.get("por_dia", {}).items() if p_d > g_d + 0.05)
        _exceso = round(sum(max(0.0, p_d - g_d) for g_d, p_d in a.get("por_dia", {}).values()
                            if p_d > g_d + 0.05), 2)
        indet = indet or bool(_dias_indet)
        tarifa = float(rates.get(clave, 0.0) or 0.0)
        out.append({
            "usuario": clave,
            "nombre": a.get("nombre", clave),
            "general": round(gen, 2),
            "proyecto": round(pro, 2),
            # v422: la jornada se reparte en obra + estructura + lo que aún no se sabe.
            # Restar `itn` hace que «sin asignar» signifique de verdad «sin explicar»,
            # en vez de mezclar el trabajo de oficina con el hueco. Con 0 localizaciones
            # `itn` vale 0 y NINGUNA cifra actual se mueve.
            "interno": round(itn, 2),
            "sin_asignar": round(max(0.0, gen - pro - itn), 2),
            "sin_asignar_indet": indet,
            "dias_indet": [d.isoformat() for d in _dias_indet],      # v766 · los días con obra y sin jornada
            "exceso_obra": _exceso if _dias_indet else round(max(0.0, pro + itn - gen), 2),
            "tarifa": tarifa,
            # v325: ¿sigue dada de alta? Si no, su tarifa 0 no es "falta ponerla"
            # sino "no hay fila donde ponerla". Sin `conocidas` (fallo al leer) se
            # asume que sí, para no acusar de baja a nadie por un error de lectura.
            "existe": (not conocidas) or clave in conocidas
                      or a.get("nombre", "") in conocidas,
            # costo = horas imputadas A OBRA × la tarifa de su día (v774 · GAS-05: era la de hoy)
            "costo": round(_tfs.importe(clave, a.get("segs", {}).get("proyecto", [])) if _tfs else 0.0, 2),
            # v422: estructura, no se factura
            "costo_interno": round(_tfs.importe(clave, a.get("segs", {}).get("interno", [])) if _tfs else 0.0, 2),
            "por_proyecto": {k: round(v, 2) for k, v in a["por"].items()},
            # v577 · el mismo reparto por ID de obra, con su nombre actual al lado
            "por_proyecto_id": {k: round(v, 2) for k, v in a.get("por_id", {}).items()},
            "nombres_proyecto": dict(a.get("nom_id", {})),
        })
    out.sort(key=lambda x: -(x["general"] or x["proyecto"]))
    return out
