"""Lector por LOTES del libro de Sheets (v339) — el techo de cuota.

## El problema, medido

La API de Sheets limita a **60 lecturas por minuto y por usuario**, y "usuario" aquí
es la **cuenta de servicio**: una sola para TODOS los grupos. O sea que el techo no
crece al añadir clientes, se reparte entre ellos.

Medido en producción antes de este módulo:
- arranque en frío: **12 llamadas** · 859 ms de media cada una
- estado sostenido: **~6 lecturas/min por usuario activo** (TTL 120 s)
- → **~10 usuarios activos en paralelo**, o **5 arranques por minuto**, antes del 429

De esas llamadas, **15 de 19 eran `values/{hoja}`: una por hoja**. La app lee 21 hojas
distintas con 30 lectores cacheados, y cada uno pedía la suya por separado.

## La palanca

`spreadsheets.values.batchGet` trae **muchos rangos en UNA sola petición**, y la cuota
cuenta peticiones. Pedir 10 hojas de golpe cuesta 1 lectura, no 10.

Este módulo hace exactamente eso: la primera hoja que alguien pida dispara **una**
llamada que se trae TODAS, y el resto salen de ahí.

## Lo que NO hace

⚠️ **Las rutas de ESCRITURA siguen leyendo frescas.** `_find_row`, `_next_id` y
`_ids_frescos` van directos al worksheet a propósito: usar una caché para decidir
dónde escribir o qué ID toca es como se corrompen los datos (v323). Este módulo es
solo para LECTURA de display.
"""
import contextlib
import logging
import threading
import time

import streamlit as st

from core import columnas
from core import valores
from core import timeclock
from core import fallos
from core.fallos import HojaOcupada, LecturaFallida, texto_lectura      # v769 · también se usan como `hojas.X`

logger = logging.getLogger(__name__)


class SinIDs(Exception):
    """⚠️ v768 · Codex A16 (AFL05, AJL05, AKL05, ALL05): no se pudo LEER la hoja para dar el ID siguiente.

    Sin esa lectura no se da de alta. Con la lista vacía salía el «0001» (CLM, LIB, CLI y el tipo de trabajo, con
    un ID que YA existía) y con la caché (v581), que puede ir atrasada, uno ya dado. Lo lanza el generador; el alta
    lo captura y contesta `aviso_sin_ids()` sin escribir nada (lo vigila verif_v768)."""


def aviso_sin_ids() -> str:
    from core.i18n import t
    return t("Could not check the existing IDs, so nothing was saved. Try again in a minute.")


def filas_para_id(w, hoja: str = "") -> list:
    """Las filas de `w` LEÍDAS AHORA (canonizadas; con `hoja`, también sus valores) para dar un ID.
    Sin hoja o sin lectura → `SinIDs`: nunca la lista vacía ni la caché."""
    if w is None:
        raise SinIDs("no sheet")
    try:
        recs = columnas.canonizar(w.get_all_records(numericise_ignore=["all"]))
    except Exception as e:
        raise SinIDs(str(e)) from e
    return valores.canonizar(recs, hoja) if hoja else recs


def valores_para_id(w) -> list:
    """`w.get_all_values()` LEÍDO AHORA para dar un ID, o `SinIDs`."""
    if w is None:
        raise SinIDs("no sheet")
    try:
        return w.get_all_values()
    except Exception as e:
        raise SinIDs(str(e)) from e


# ── v768 · D3 (Codex A17) · La lectura que encuentra una fila y la escritura, JUNTAS ─────────────────────────────
# En una hoja donde la app BORRA filas, las de debajo suben: quien leyó «la fila 7» y escribe un instante después
# escribe en la que AHORA está en la 7 (ACL05: retirar un parte mientras se revisaba otro marcó el equivocado;
# AGL05: dos bajas de agrupación a la vez borraron A y C). La app en el Cloud es UN proceso (lo mismo que da por
# hecho la reserva de IDs de v654), así que basta un cerrojo por hoja: la lectura FRESCA que encuentra la fila por
# su ID y la escritura van dentro de `with hojas.cerrojo(w):`, y ninguna otra escritura de la app puede mover filas
# en medio. Lo vigila verif_v768 (en las hojas con borrados, todo `delete_rows`, `update_cell` y `batch_update`
# va dentro, con su lectura). ⚠️ Dentro, solo ESA hoja: llamar a algo que coja el cerrojo de OTRA podría cruzarse
# con quien las coge al revés; por eso un cerrojo que no llega en `CERROJO_S` no escribe a ciegas (`HojaOcupada`).
CERROJO_S = 30
_CERROJOS_LOCK = threading.Lock()
_CERROJOS = {}                    # (libro, hoja) → RLock (reentrante: la misma pasada puede volver a entrar)


def _clave_cerrojo(w) -> tuple:
    try:
        libro = str(getattr(getattr(w, "spreadsheet", None), "id", "") or "")
        hoja = str(getattr(w, "title", "") or "")
    except Exception:
        libro = hoja = ""
    return (libro, hoja) if (libro or hoja) else ("objeto", id(w))


def _tomar(clave):
    with _CERROJOS_LOCK:
        lk = _CERROJOS.setdefault(clave, threading.RLock())
    if not lk.acquire(timeout=CERROJO_S):
        logger.warning("hojas: %s lleva más de %d s ocupada: no se escribe (HojaOcupada)", clave, CERROJO_S)
        raise HojaOcupada(_texto_ocupada())
    return lk


def _texto_ocupada() -> str:
    from core.i18n import t
    return t("Another change to the same sheet is still being saved. Try again in a minute.")


@contextlib.contextmanager
def cerrojo(w):
    """El cerrojo de la hoja `w` en este proceso (v768 · D3). Dentro van la lectura fresca y la escritura."""
    lk = _tomar(_clave_cerrojo(w))
    try:
        yield w
    finally:
        lk.release()


@contextlib.contextmanager
def cerrojos(*hojas_):
    """Los cerrojos de VARIAS hojas a la vez (lo que lee y escribe en tres, como `stage_progress.acreditar`), siempre
    en el MISMO orden: dos pasadas que pidan las mismas no pueden quedarse esperando la una a la otra."""
    _claves = sorted({_clave_cerrojo(w) for w in hojas_ if w is not None}, key=lambda c: tuple(str(x) for x in c))
    tomados = []
    try:
        for c in _claves:
            tomados.append(_tomar(c))
        yield
    finally:
        for lk in reversed(tomados):
            lk.release()


# ⚠️ v768 · D3 (Codex AAL05): una alta LARGA —sube su PDF a Drive antes de escribir su fila: el Pre-Start, el false car—
# no va bajo el cerrojo de su hoja (las demás altas esperarían a Drive). Lo que la protege de un doble envío es APARTAR
# su clave (la obra y el día) mientras está en curso: el segundo envío con la misma clave se para al momento. Del
# PROCESO, como el cerrojo (la app en el Cloud es uno).
_EN_CURSO_LOCK = threading.Lock()
_EN_CURSO = set()


@contextlib.contextmanager
def en_curso(w, clave):
    """Aparta `clave` en la hoja `w` mientras dura el bloque: da True si queda apartada (se suelta al salir) y False
    si otra alta con la misma clave está en curso (entonces no se aparta nada y quien llama no escribe)."""
    k = (_clave_cerrojo(w), clave)
    with _EN_CURSO_LOCK:
        libre = k not in _EN_CURSO
        if libre:
            _EN_CURSO.add(k)
    try:
        yield libre
    finally:
        if libre:
            with _EN_CURSO_LOCK:
                _EN_CURSO.discard(k)


@contextlib.contextmanager
def turno(w, clave):
    """`en_curso`, ESPERANDO el turno (hasta `CERROJO_S`; después, `HojaOcupada`). v770 · CAM-10: para lo que sube algo a
    Drive entre leer y escribir (firmar tarde): bajo el cerrojo de la hoja, siete personas firmando a la vez en obras
    distintas se esperaban unas a otras, y las últimas no podían firmar ni, por tanto, fichar la salida."""
    t0 = time.monotonic()
    while True:
        with en_curso(w, clave) as libre:
            if libre:
                yield
                return
        if time.monotonic() - t0 > CERROJO_S:
            raise HojaOcupada(_texto_ocupada())
        time.sleep(0.1)


# Las hojas que la app lee para MOSTRAR. El orden no importa; la lista sí: pedir de
# más cuesta ancho de banda, no cuota (es 1 petición igual), pero pedir de menos
# obliga a una segunda llamada.
HOJAS_LECTURA = (
    # ⚠️ "Sheet1" es la del FICHAJE y es la más leída de todas (horas, costo de mano
    # de obra, conciliación, plan-vs-real). Se llama así porque es la hoja original
    # del libro; el nombre no se toca (renombrarla rompería `_cached_ws`).
    "Sheet1",
    "Projects", "Activities", "Groupings", "Documents", "Alerts",
    "Login", "Groups", "Credentials", "Expenses", "Clients", "Invoices",
    "Payroll", "Assets", "AssetCategories", "AssetMovements", "Absences",
    "Roster", "Jobs", "ToolRuns", "Rails",
    # v769 · HOR-09: el Pre-Start. `requisitos_salida`, el Home y sus avisos decían «sale del lote, 0 llamadas» y no iba:
    # una llamada suelta por libro cada 2 minutos, y bastaba con que fallara ESA para bloquear la salida a todos.
    "PreStarts",
    "AuditTrail", "PurchaseOrders",
    "Catalogue", "Quotes",   # v352/v353 — cotizaciones     # v342 — si no entra aquí, sería una llamada suelta
    # ⚠️ v461: si NO entra aquí, `registros(SHEET)` sin cabeceras devuelve None y
    # `correcciones` leería VACÍO PARA SIEMPRE, sin un solo error (regla v353).
    "TimeCorrections",
    # ⚠️ v472: misma regla — `library` lee con `hojas.registros(SHEET, HEADERS)`,
    # asi que fuera del lote costaria una llamada suelta por sesion (v339).
    "Library", "LibraryModels",
    # ⚠️ v507: MISMA regla que la nota de v461, y volvió a morder. `claims` lee con
    # `registros(SHEET)` sin cabeceras: fuera del lote devuelve None y el cobro de obra
    # leería VACÍO PARA SIEMPRE sin un solo error — la fila estaba escrita en la hoja y
    # la app no la veía. Lo cazó el ejercicio contra la hoja real, no la suite.
    "Variations", "Claims",
    # ⚠️ v514: y otra vez la misma regla. `stage_progress` lee con `registros(SHEET)`
    # sin cabeceras, así que fuera del lote devolvería None y el avance por actividad
    # se acreditaría en la hoja sin que la app volviera a verlo NUNCA — exactamente el
    # fallo de v507. Van tres veces (v461, v507, y esta sería la tercera si faltara):
    # por eso existe `check_hojas_en_lote`.
    "StageProgress",
    # ⚠️ v516: `daily_log` lee con `registros(SHEET)` sin cabeceras, igual que las tres
    # anteriores. Fuera del lote, un parte diario se escribiría en la hoja y la app no
    # volvería a verlo NUNCA — y aquí duele el doble, porque el valor de esto es
    # justamente que el texto se acumule.
    "DailyLogs",
    # ⚠️ v610: la memoria del agente del parte (`agente_memoria`) lee con `registros(SHEET)` sin
    # cabeceras. Fuera de aquí, las lecciones se escribirían en el maestro y el agente no las
    # volvería a leer NUNCA — la regla de v461/v507/v514 por cuarta vez. La cazó romper_v430
    # (su guardián, rojo de base) antes de desplegar; verif_v610 la vigila desde ahora.
    "AgentMemory",
    # v615: la lista de pendientes de la obra (`tareas`), lector SIN cabeceras: la misma regla.
    "Tasks",
    # v635: sus comentarios (`tareas.SHEET_COM`), lector SIN cabeceras: la misma regla.
    "TaskComments",
    # v636: el checklist diario del false car (`falsecar`), lector SIN cabeceras: la misma regla.
    "FalseCarChecks",
    # v641: la memoria del Field assistant (`chat_memoria`), lector SIN cabeceras: la misma regla.
    "ChatMemory",
    # v648: quién recibe el resumen cada mañana (`resumen_envio`), lector SIN cabeceras: la misma regla.
    "DailySummary",
    # v649: el resumen de cada día (`resumen_dia._de_la_hoja`), lector SIN cabeceras: la misma regla.
    "DailyBriefs",
    # v719: la señal de vida de la captura de WhatsApp (`whatsapp.estado`), lector SIN cabeceras: la misma regla.
    # ⚠️ La hoja de los MENSAJES (`WhatsApp`) no va aún: la app no la lee hasta la etapa 2, y crece sin parar.
    "WhatsAppStatus",
    # v722: los chats, las personas, los ajustes del agente y sus propuestas (`whatsapp._registros`), lectores SIN
    # cabeceras: la misma regla. Pequeñas (las propuestas, ~1 por cada 10 mensajes de obra).
    "WhatsAppChats", "WhatsAppPeople", "WhatsAppAgent", "WhatsAppItems",
    # v726: los TIPOS de trabajo (Delivery, Cages, Scaffolding…; `jobs.list_tipos`), lector SIN cabeceras: la misma regla.
    "JobTypes",
    # v785: los festivos y los cierres de la empresa (`dias_empresa`), lector SIN cabeceras: la misma regla.
    "CompanyDays",
)


def _libro(sheet_id: str = ""):
    """El Spreadsheet del libro que toque (v359: uno por cliente)."""
    return timeclock._abrir(sheet_id or timeclock.sheet_id_para("Sheet1"))


def _reales_del_lote(sheet_id: str) -> dict:
    """{título real: nombre canónico} de las hojas del lote que EXISTEN en ese libro. ⚠️ v769 · LANZA si no se puede leer
    el índice: con el conjunto vacío de `_existentes` el lote salía `{}` y se guardaba como «este libro no tiene hojas»."""
    hay = set(timeclock._libro(sheet_id)[0] or {})
    # v465: se pide el titulo que EXISTE (el nuevo o, mientras el libro no se haya renombrado, el viejo) y se devuelve
    # bajo el nombre CANONICO, para que `registros("Projects")` funcione con el libro en cualquiera de los dos estados.
    # Sin esto el lote se saltaria esas hojas y cada una costaria una llamada suelta — lo que v339 vino a quitar.
    out = {}
    for h in HOJAS_LECTURA:
        r = timeclock.titulo_real(h, sheet_id)
        if r.strip().lower() in hay:
            out[r] = h
    return out


def _existentes(sheet_id: str = "") -> set:
    """Títulos de las hojas que EXISTEN, en minúsculas.

    ⚠️ Sale del índice que `timeclock._libro()` ya construye y cachea (v290), así
    que **no cuesta ninguna llamada**. Hace falta porque `values_batch_get`
    rechaza la petición ENTERA si un solo rango no existe: pedir una hoja que
    todavía no se ha creado (p. ej. `MovimientosActivo` mientras no haya activos)
    tumbaba el lote completo y devolvía a leer hoja por hoja.
    """
    try:
        hojas, _cab = timeclock._libro(sheet_id or timeclock.sheet_id_para("Sheet1"))
        return set(hojas or {})
    except Exception as e:
        logger.warning("hojas: no se pudo leer el índice del libro: %s", e)
        return set()


# ⚠️ v611 · El índice de pestañas (`timeclock._libro`) vive en `@st.cache_resource` y NO
# caduca, y el lote solo pide las hojas que están en él. Una hoja que crea OTRO proceso (un
# script de siembra o de migración) no entraba nunca: los lectores sin cabeceras leían VACÍO
# hasta reiniciar la app. Visto el 27/10/2026 con `AgentMemory`, sembrada desde fuera: «Nothing
# learned yet» con 8 filas en la hoja. Se rehace el índice de ESE libro (2 llamadas) como mucho
# una vez cada `_REFRESCO_S`: una hoja que de verdad no existe (las de grupo en el maestro) no
# cuesta más que eso, y «para siempre» pasa a ser «10 minutos como mucho».
_REFRESCO_S = 600
_refrescado = {}            # {sheet_id: time.monotonic() del último refresco}


def _indice_al_dia(sheet_id: str) -> bool:
    """Rehace el índice de pestañas de `sheet_id` si no se rehízo en `_REFRESCO_S`.
    True si lo rehízo (y entonces el índice ya trae lo que haya creado otro proceso)."""
    if not sheet_id:
        return False
    ahora = time.monotonic()
    _ult = _refrescado.get(sheet_id)
    if _ult is not None and ahora - _ult < _REFRESCO_S:
        return False
    _refrescado[sheet_id] = ahora
    try:
        timeclock._libro.clear(sheet_id)
        return True
    except Exception as e:
        logger.warning("hojas: no se pudo refrescar el índice de %s: %s", sheet_id, e)
        return False


def _aparecio(sheet_id: str, titulo: str) -> bool:
    """Una hoja del lote que NO vino en él: ¿existe, rehecho el índice? Si sí, se tira el lote
    de ese libro para que la próxima petición la traiga (1 llamada).
    (Si otro camino —`ids_referenciados`— ya rehízo el índice dentro del tope, aquí no se rehace,
    pero el lote la recoge solo al caducar: 120 s como mucho.)"""
    if titulo not in HOJAS_LECTURA or not _indice_al_dia(sheet_id):
        return False
    if timeclock.titulo_real(titulo, sheet_id).strip().lower() not in _existentes(sheet_id):
        return False
    logger.info("hojas: %s apareció al rehacer el índice; se vuelve a pedir el lote", titulo)
    try:
        _lote.clear(sheet_id)
    except Exception:
        # como `invalidar`: si no se puede tirar el de ese libro, todos; y si tampoco, nada
        # (una LECTURA no puede reventar por esto — lo cazó verif_v590 en la suite de v611).
        try:
            _lote.clear()
        except Exception:
            pass
    return True


@st.cache_data(ttl=120, show_spinner=False)
def _lote_leido(sheet_id: str) -> dict:
    """UNA llamada `values:batchGet` con todas las hojas → {titulo: [[celdas]]}.

    ⚠️ Devuelve valores CRUDOS (como `get_all_values`), no registros: así este
    módulo no impone un formato y cada lector arma lo suyo con `registros()`.
    ⚠️ v769 · Si Google falla, LANZA: Streamlit no guarda una excepción. Hasta v768 devolvía `{}` y ese «vacío» valía
    120 s para todos (auditoría, DAT-03). Lo recoge `_lote`.
    ⚠️ v359: se cachea POR LIBRO, y desde v769 el libro es obligatorio: con «» entraban todos en la misma entrada.
    """
    lib = _libro(sheet_id)
    if lib is None:
        return {}
    _reales = _reales_del_lote(sheet_id)
    if not _reales:
        return {}
    # `values_batch_get` acepta A1 por hoja. Sin límite de columna: trae lo que haya.
    rangos = [f"'{r}'" for r in _reales]
    r = lib.values_batch_get(rangos)
    out = {}
    for tramo in (r.get("valueRanges") or []):
        # el rango vuelve como "'Hoja'!A1:Z99" → recuperamos el título
        rng = str(tramo.get("range", ""))
        titulo = rng.split("!")[0].strip("'")
        out[_reales.get(titulo, titulo)] = tramo.get("values") or []
    return out


# ⚠️ v769 · Tras un fallo, unos segundos sin insistir: una pantalla pide 10-20 hojas, y con Google caído cada una esperaría
# sus dos reintentos (2,1 s): 40 s de página parada. {libro: cuándo falló}, del lote y de las lecturas sueltas.
LOTE_SIN_INSISTIR_S = 15
SUELTA_SIN_INSISTIR_S = 5
_FALLO_LOTE, _FALLO_SUELTA = {}, {}


def _hace_poco(cuando: dict, sheet_id: str, seg: float) -> bool:
    _t0 = cuando.get(sheet_id)
    return _t0 is not None and time.monotonic() - _t0 < seg


def _lote(sheet_id: str = "") -> dict:
    """El lote del libro, o `{}` si AHORA no se puede leer (y entonces `registros` prueba con la hoja suelta)."""
    sheet_id = sheet_id or timeclock.sheet_id_para("Sheet1")
    if _hace_poco(_FALLO_LOTE, sheet_id, LOTE_SIN_INSISTIR_S):
        return {}
    try:
        out = _lote_leido(sheet_id)
        _FALLO_LOTE.pop(sheet_id, None)
        return out
    except Exception as e:
        _FALLO_LOTE[sheet_id] = time.monotonic()
        # Si el lote falla (una hoja que aún no existe, un hipo de la API), NO se
        # rompe nada: `registros()` cae al lector de siempre, hoja por hoja.
        logger.warning("hojas: el lote falló, se lee hoja por hoja: %s", e)
        # ⚠️ v466: y se TIRA el índice de pestañas. Vive en `@st.cache_resource`, que
        # NO caduca, así que si una hoja se renombra el proceso se queda pidiendo el
        # nombre viejo **para toda su vida**: el lote falla en cada pasada y las
        # pantallas salen a CERO con los datos intactos en el libro. Pasó al renombrar
        # las pestañas al inglés (v465) y solo se arreglaba reiniciando a mano.
        # Tirarlo aquí es barato —se reconstruye en 2 llamadas (v290)— y solo ocurre
        # cuando el lote ya ha fallado.
        try:
            timeclock._libro.clear()
        except Exception:
            pass
        return {}


def _olvidar_lote(*sheet_id) -> None:
    """Quien invalida quiere leer YA: se olvida también el fallo de hace un momento. Con un libro, solo el suyo."""
    _lote_leido.clear(*sheet_id)
    for d in (_FALLO_LOTE, _FALLO_SUELTA):
        d.pop(sheet_id[0], None) if sheet_id else d.clear()


_lote.clear = _olvidar_lote              # lo usan `invalidar` y `_aparecio`


def invalidar(titulo: str = "", grupo: str = None):
    """Tira el lote. Con `titulo`, SOLO el del libro donde vive esa hoja.

    ## Por qué recibe el título

    ⚠️ Antes hacía `_lote.clear()` sin argumento, que borra la entrada de **todos los
    libros**: una escritura de un cliente obligaba a releer a todos los demás, así que
    los inquilinos se acoplaban entre sí contra el techo de 60 lecturas/min de la
    ÚNICA cuenta de servicio.

    ⚠️ Y el argumento es el TÍTULO, no el `sheet_id`, porque las hojas GLOBALES
    (`Login`, `Groups`, `Rails`, `Manuals`, `Library`, `LibraryModels`) viven en el
    MAESTRO y no en el libro del grupo: resolver «el libro de la sesión» tras escribir
    en una de ellas limpiaría **otro** libro y dejaría el valor viejo hasta 120 s —
    el «lo guardé y no sale» que v339 vino a evitar.

    ⚠️ **Sin título se tira ENTERO**, que es el comportamiento de siempre y el seguro:
    limpiar de más cuesta una lectura; limpiar el libro equivocado enseña datos viejos.
    Un llamador que se olvide degrada al comportamiento anterior, no rompe nada.
    """
    sid = ""
    if titulo:
        try:
            sid = timeclock.sheet_id_para(titulo, grupo)
        except Exception as e:
            # No se pudo resolver el libro: se limpia TODO, que es lo conservador.
            logger.warning("hojas: no se pudo resolver el libro de %s: %s", titulo, e)
    try:
        if sid:
            _lote.clear(sid)
        else:
            _lote.clear()
    except Exception:
        # `clear(arg)` existe desde Streamlit 1.36; si algún día no estuviera, se cae
        # al borrado completo antes que dejar la caché sucia.
        try:
            _lote.clear()
        except Exception:
            pass


def registros(titulo: str, cabeceras=None, grupo: str = None):
    """Filas de una hoja como dicts, **idéntico a `get_all_records(numericise_ignore=['all'])`**.

    Es decir: la fila 1 es la cabecera, todo llega como TEXTO (nunca numerizado —
    conservar los ceros a la izquierda importa, regla de v42) y las filas cortas se
    rellenan con "" hasta la cabecera.

    Si la hoja no vino en el lote, cae al camino de siempre (una llamada suya).

    ⚠️ v769 · Tres respuestas distintas, y antes eran la misma: las filas; `[]` (o `None` sin cabeceras) si la hoja está
    vacía o no existe; y `LecturaFallida` si NO SE PUDO LEER.
    """
    sid = timeclock.sheet_id_para(titulo, grupo)
    datos = _lote(sid).get(titulo)
    # ⚠️ v611 · puede existir sin estar en el índice (la creó otro proceso): ver `_aparecio`.
    # Solo sin cabeceras: con ellas cae a `get_sheet`, que ya rehace el índice antes de crear.
    if datos is None and cabeceras is None and _aparecio(sid, titulo):
        datos = _lote(sid).get(titulo)
    if datos is None:
        return _suelta(sid, titulo, cabeceras, grupo)
    # ⚠️ v468: se canoniza la CABECERA (una vez), no fila a fila: asi el codigo ve siempre el nombre nuevo, tenga el libro
    # el viejo o el nuevo. ⚠️ v469: y despues los VALORES, solo en las columnas de negocio (`valores.canonizar` espera
    # las claves ya canonizadas).
    return _a_registros(datos, titulo)


def _suelta(sid: str, titulo: str, cabeceras, grupo):
    """v769 · La hoja que no vino en el lote, leída por su cuenta. `None` (sin cabeceras) = no existe todavía."""
    if _hace_poco(_FALLO_SUELTA, sid, SUELTA_SIN_INSISTIR_S):
        fallos.anotar(titulo)
        raise LecturaFallida(texto_lectura())
    try:
        if cabeceras is None:
            # ⚠️ Sin cabeceras NO se crea la pestaña (v145, v590): solo se lee si ya existe. Hasta v768 se contestaba
            # `None` sin mirar, así que bastaba con que fallara el LOTE para que Absences, StageProgress o Claims
            # salieran vacías con el resto de la app bien.
            w = (timeclock._libro(sid)[0] or {}).get(timeclock.titulo_real(titulo, sid).strip().lower())
            if w is None:
                return None
            return _a_registros(w.get_all_values(), titulo)
        w = timeclock.get_sheet(titulo, tuple(cabeceras), grupo=grupo)
        return valores.canonizar(
            columnas.canonizar(w.get_all_records(numericise_ignore=["all"])), titulo)
    except Exception as e:
        _FALLO_SUELTA[sid] = time.monotonic()
        fallos.anotar(titulo)
        logger.warning("hojas: lectura suelta de %s falló: %s", titulo, e)
        raise LecturaFallida(texto_lectura()) from e


# ── Leer y escribir VARIAS hojas en una llamada, para GUARDAR (v528) ──────────
# ⚠️ Para escribir hay que leer FRESCO (decidir dónde escribir con una caché es como se
# corrompen los datos, v323), y eso costaba una lectura POR HOJA. Guardar una etapa
# leía y escribía tres hojas por separado: ~9 llamadas, 7-8 s en producción, donde cada
# llamada tarda ~1 s. Las tres viven en el MISMO libro, así que se piden juntas.
def _mismo_libro(hojas_ws):
    """El Spreadsheet común a todas, o `None` si no lo comparten (o no se sabe)."""
    ss = None
    for w in hojas_ws:
        s = getattr(w, "spreadsheet", None)
        if s is None or not hasattr(s, "values_batch_get") or not getattr(s, "id", ""):
            return None
        if ss is not None and s.id != ss.id:
            return None
        ss = s
    return ss


def _a_registros(datos, titulo):
    """Filas crudas → registros, **idéntico a `get_all_records(numericise_ignore=['all'])`**
    canonizado: el registro `i` es la fila `i + 2` de la hoja (las filas vacías de en
    medio vienen como `[]` y cuentan, igual que ahí)."""
    if not datos:
        return []
    cab = [columnas.canon(str(c)) for c in datos[0]]
    n = len(cab)
    out = [dict(zip(cab, [str(v) for v in f[:n]] + [""] * max(0, n - len(f))))
           for f in datos[1:]]
    return valores.canonizar(out, titulo)


def frescas(hojas_ws: dict) -> dict:
    """`{titulo: worksheet}` → `{titulo: [registros]}` leídos AHORA, en UNA llamada.

    `titulo` es el nombre CANÓNICO de la hoja (el que decide qué valores se canonizan);
    el que se pide a Google es el de la worksheet, que ya es el que existe en el libro.

    ⚠️ Si alguna no comparte libro con las demás, se lee cada una por su lado: más
    lento, igual de correcto. Y si Google falla, **lanza**: quien guarda no puede
    decidir filas sobre una lectura que no llegó.
    """
    # ⚠️ La variable es `tit`, nunca `t`: `t` es la función de traducción (v439/v498).
    ws = [w for w in hojas_ws.values() if w is not None]
    ss = _mismo_libro(ws)
    if ss is None:
        return {tit: valores.canonizar(columnas.canonizar(
                    w.get_all_records(numericise_ignore=["all"])), tit)
                for tit, w in hojas_ws.items() if w is not None}
    from gspread.utils import absolute_range_name
    claves = [tit for tit, w in hojas_ws.items() if w is not None]
    r = ss.values_batch_get([absolute_range_name(hojas_ws[tit].title) for tit in claves])
    tramos = r.get("valueRanges") or []
    if len(tramos) != len(claves):
        # ⚠️ En inglés: puede llegar a la pantalla dentro de «Error saving: …» (v448).
        raise RuntimeError("Google returned %d of the %d sheets requested"
                           % (len(tramos), len(claves)))
    # ⚠️ Google devuelve los rangos en el MISMO orden en que se pidieron.
    return {tit: _a_registros(tr.get("values") or [], tit) for tit, tr in zip(claves, tramos)}


def escribir(partes) -> None:
    """`[(worksheet, [{"range": "G5", "values": [[...]]}, ...]), ...]` en UNA llamada.

    ⚠️ RAW, como todas las escrituras de la app (conserva ceros a la izquierda, v42).
    Si las hojas no comparten libro, una llamada por hoja, en el orden dado. Lanza si
    Google falla: quien llama decide qué decirle al usuario.
    """
    partes = [(w, lote) for w, lote in (partes or []) if w is not None and lote]
    if not partes:
        return
    ss = _mismo_libro([w for w, _l in partes])
    if ss is None or not hasattr(ss, "values_batch_update"):
        for w, lote in partes:
            w.batch_update([dict(x) for x in lote], value_input_option="RAW")
        return
    from gspread.utils import absolute_range_name
    ss.values_batch_update({
        "valueInputOption": "RAW",
        "data": [{"range": absolute_range_name(w.title, x["range"]), "values": x["values"]}
                 for w, lote in partes for x in lote]})


def borrar_filas(w, filas) -> int:
    """Borra esas filas (número de la hoja, desde 1) en UNA llamada, las que sean. Lanza si Google falla: no se borra ninguna.

    ⚠️ v779 · DAT-09: `delete_rows` fila a fila: borrar una instalación terminada eran 159 escrituras seguidas contra un techo de 60
    por minuto. Se quedaba a medias, decía «Project deleted.» y tenía la hoja cogida mientras tanto."""
    fs = sorted({int(f) for f in filas or ()})
    if not fs:
        return 0
    tramos = []
    for f in fs:
        if tramos and f == tramos[-1][1] + 1:
            tramos[-1][1] = f
        else:
            tramos.append([f, f])
    from core import sin_cortes
    sin_cortes.marcar()
    w.spreadsheet.batch_update({"requests": [{"deleteDimension": {"range": {               # de abajo arriba: borrar mueve lo de debajo
        "sheetId": w.id, "dimension": "ROWS", "startIndex": a - 1, "endIndex": b}}} for a, b in reversed(tramos)]})
    return len(fs)


def borrar_de(w, columna, valor) -> int:
    """Borra las filas cuya `columna` vale `valor`, con la hoja leída fresca y bajo su cerrojo. Lanza si no se pudo."""
    from core import columnas
    with cerrojo(w):
        recs = columnas.canonizar(w.get_all_records(numericise_ignore=["all"]))
        return borrar_filas(w, [i + 2 for i, r in enumerate(recs) if str(r.get(columna, "")).strip() == str(valor).strip()])


# ── IDs que NO se reciclan (v427) ────────────────────────────────────────────
_RE_ID = None


def _titulos(sheet_id: str = "") -> list:
    """Títulos REALES (con su caja) de todas las hojas del libro (v581).

    Sale del índice que `timeclock._libro()` ya construye y cachea (v290): **0
    llamadas**. Hace falta el título tal cual, no en minúsculas como `_existentes`,
    porque es lo que se pide en `values_batch_get`.
    """
    try:
        hojas, _cab = timeclock._libro(sheet_id or timeclock.sheet_id_para("Sheet1"))
        return [str(w.title) for w in (hojas or {}).values()]
    except Exception as e:
        logger.warning("hojas: no se pudo leer el índice del libro: %s", e)
        return []


def ids_referenciados(prefijo: str, propia: str = "", sheet_id: str = "") -> set:
    """IDs con ese `prefijo` que aparecen en CUALQUIER hoja menos la suya.

    ## Por qué existe

    Los generadores de la app hacen `max(los que existen) + 1`, así que **borrar
    la fila con el ID más alto libera ese número** y el siguiente alta lo reutiliza.
    Todo lo que hubiera quedado apuntando al ID viejo —una factura, un gasto, un
    fichaje— **se pega a la entidad nueva**.

    ⚠️ No es teórico: pasó en el ejercicio del ciclo de negocio de v426. Dos facturas
    de una prueba vieja apuntaban a `PRJ-0017`; al recrear ese ID, la obra nueva
    **heredó $1.000 de facturación ajena** y su pendiente de facturar bajó de $4.000
    a $3.000. Fue lo que destapó, tirando del hilo, que el P&L contaba las facturas
    anuladas.

    ## Qué se considera «referenciado»

    Que el ID aparezca **en cualquier celda de cualquier otra hoja**, incluidos los
    JSON incrustados (líneas de factura, `DatosJSON` del roster). Se busca por texto a
    propósito: saber en qué columna vive cada referencia obligaría a mantener un mapa
    de 12 hojas que envejecería al añadir la siguiente.

    ⚠️ **La hoja `Auditoria` cuenta también.** Ahí quedan registrados cambios de
    objetos que ya no existen, y eso es justo la señal que interesa: ese ID *se usó*.
    Reutilizarlo mezclaría dos historiales en el mismo identificador.

    ⚠️ v581 · **TODAS las hojas del libro, no una lista.** Hasta aquí se miraban las del
    lote (`HOJAS_LECTURA`) más la auditoría, y la lista envejeció exactamente como avisa
    el párrafo de arriba: `PreStarts` no estaba en el lote (hasta v769) y apunta
    a obras (PS-0002 → PRJ-0015 en cliente1). Borrada la obra, el ID se habría
    reutilizado y la obra nueva habría heredado el Pre-Start de otra. Los títulos salen
    del índice del libro (0 llamadas), así que la hoja que se añada mañana entra sola.

    ⚠️ **La hoja propia se EXCLUYE**: ahí el ID vive legítimamente, y contarla haría
    que ningún ID vivo pudiera existir.

    ## Coste

    Una llamada `values:batchGet` — la misma mecánica del lote de v339, pero **FRESCA**:
    esto es una ruta de ESCRITURA (decide qué ID se emite) y usar una caché para eso
    es como se corrompen los datos (regla v323). Crear algo es una acción humana y
    rara; una lectura de más ahí es barata.

    Si algo falla devuelve **vacío**, o sea el comportamiento de siempre: un fallo de
    lectura no puede impedir dar de alta.
    """
    import re
    pref = str(prefijo or "").strip()
    if not pref:
        return set()
    rx = re.compile(re.escape(pref) + r"\d+")
    propia_l = str(propia or "").strip().lower()
    try:
        sheet_id = sheet_id or timeclock.sheet_id_para("Sheet1")
        lib = _libro(sheet_id)
        if lib is None:
            return set()
        # ⚠️ La propia se excluye por su título REAL: en un libro que aún conserve el
        # nombre viejo (`Cotizaciones`), comparar con el nuevo no la excluiría.
        if propia_l:
            propia_l = timeclock.titulo_real(str(propia).strip(), sheet_id).strip().lower()
        # v581 · Todas las hojas que EXISTEN (la auditoría incluida, que es donde queda
        # constancia de lo borrado), no las de una lista que hay que acordarse de ampliar.
        # ⚠️ v611 · con el índice al día (como mucho 10 min de retraso): sale de una caché que
        # no caduca, y una pestaña que creó OTRO proceso se quedaba fuera de esta comprobación
        # para siempre — en una ruta de ESCRITURA, que es justo donde no puede fallar.
        _indice_al_dia(sheet_id)
        titulos = [h for h in _titulos(sheet_id) if h.strip().lower() != propia_l]
        if not titulos:
            return set()
        # ⚠️ v581 · `absolute_range_name` (como `frescas`): ahora entran títulos que pone
        # cualquiera, y con un apóstrofo («Rick's») el `'{h}'` a mano tumbaba el lote ENTERO
        # → vacío → la comprobación apagada sin avisar.
        from gspread.utils import absolute_range_name
        r = lib.values_batch_get([absolute_range_name(h) for h in titulos])
        out = set()
        for tramo in (r.get("valueRanges") or []):
            for fila in (tramo.get("values") or []):
                for celda in fila:
                    if pref in celda:
                        out.update(rx.findall(celda))
        return out
    except Exception as e:
        logger.warning("hojas.ids_referenciados(%s): %s", prefijo, e)
        return set()


def siguiente_id_libre(prefijo: str, maximo: int, propia: str = "",
                       ancho: int = 4, tope: int = 200) -> str:
    """El siguiente ID que NO esté ya referenciado en otra hoja (v427).

    `maximo` es el mayor número en uso HOY (lo que cada `_next_id` ya calcula leyendo
    fresco su propia hoja). Desde ahí se avanza saltando los que alguien referencia.

    ⚠️ `tope` acota el barrido: si algo va mal y todo pareciera ocupado, se devuelve
    el siguiente sin más en vez de colgarse. Fallar hacia el comportamiento de
    siempre es mejor que no poder crear nada.
    """
    return siguientes_ids_libres(prefijo, maximo, 1, propia=propia, ancho=ancho,
                                 tope=tope)[0]


# ── v654 · Los IDs recién dados quedan RESERVADOS unos minutos ───────────────
# Cada generador lee el mayor ID de su hoja y pide el siguiente; entre eso y escribir la fila
# pasan segundos, y dos personas creando a la vez (dos facturas) salían con el MISMO número.
# Lo que se da aquí queda apartado RESERVA_S s para ese libro y prefijo: el segundo salta al
# siguiente. Pasado ese tiempo, un ID que no llegó a escribirse se puede volver a dar. Es del
# PROCESO (la app en el Cloud es uno): un script de fuera no lo ve.
RESERVA_S = 300
_RESERVA_LOCK = threading.Lock()
_RESERVADOS = {}          # (libro, prefijo) → {id: epoch en que se dio}


def _libro_de(propia: str) -> str:
    try:
        return str(timeclock.sheet_id_para(propia or "Sheet1") or "")
    except Exception:
        return ""


def siguientes_ids_libres(prefijo: str, maximo: int, cuantos: int = 1, propia: str = "",
                          ancho: int = 4, tope: int = 200) -> list:
    """Los `cuantos` IDs siguientes que nadie referencia, con UNA sola lectura (v581).

    Para los altas EN LOTE (las nóminas de un periodo, las semanas nuevas del roster):
    pedir `siguiente_id_libre` fila a fila costaría una lectura del libro entero por
    fila contra el techo de 60/min, y numerar `max + 1, + 2…` a mano se saltaba la
    comprobación entera — así se colaban esos dos.
    """
    # ⚠️ Con su propia red, no solo con la de `ids_referenciados`: esta es la función
    # PÚBLICA, y un fallo de lectura NO puede impedir dar de alta. Hoy los tres
    # generadores además la envuelven en su try, pero depender de que el llamador se
    # acuerde es como se cuelan los fallos silenciosos.
    try:
        usados = ids_referenciados(prefijo, propia)
    except Exception as e:
        logger.warning("hojas.siguiente_id_libre(%s): %s — se emite sin comprobar",
                       prefijo, e)
        usados = set()
    n = int(maximo) + 1
    saltados, out = [], []
    _clave = (_libro_de(propia), prefijo)
    with _RESERVA_LOCK:
        ahora = time.time()
        _res = {k: v for k, v in (_RESERVADOS.get(_clave) or {}).items() if ahora - v < RESERVA_S}
        for _k in range(max(1, int(cuantos or 1))):
            for _ in range(tope):
                _id = f"{prefijo}{n:0{ancho}d}"
                if _id not in usados and _id not in _res:
                    break
                saltados.append(n)
                n += 1
            out.append(f"{prefijo}{n:0{ancho}d}")
            _res[out[-1]] = ahora
            n += 1
        _RESERVADOS[_clave] = _res
    if saltados:
        logger.info("hojas: %s salta %s (referenciados en otras hojas)",
                    prefijo, saltados)
    return out
