"""
Gestión de proyectos (un proyecto = un elevador) con persistencia en Google Sheets.

Modelo (ver CLAUDE.md):
  - Proyecto = 1 elevador. Se inicia con el survey (params + matriz + interpretaciones)
    y su cronograma. El avance = Σ(peso_actividad × avance) / Σ(peso).
  - Actividades = filas del cronograma; el usuario de campo actualiza su Avance%.
  - Agrupaciones = varios proyectos con peso; avance = Σ(peso_proy × avance_proy)/Σ(peso).
  - Horas: se suman del fichaje (hoja del timeclock) por nombre de proyecto.

Reusa la conexión del fichaje (core.timeclock._get_worksheet) y la misma hoja de cálculo.
Escrituras RAW + lecturas con numericise_ignore=['all'] (conserva textos/JSON/ceros).
"""
import json
import logging
import re
from datetime import date

import streamlit as st

from core import timeclock
from core import clock
from core import columnas
from core import valores
from core import plan                      # v499: el encadenado de actividades
from core.num import col_letter as _col_letter, num as _num

from core.i18n import t
from core.fallos import LecturaFallida, tras_guardar
logger = logging.getLogger(__name__)

PROJECTS_SHEET   = "Projects"
ACTIVITIES_SHEET = "Activities"
GROUPINGS_SHEET  = "Groupings"

PROJECTS_HEADERS = [
    "ID", "Group", "Name", "Client", "Location", "Model", "NS",
    "Status", "ManualStatus", "StartDate", "EndDateEst", "HeadInstallers",
    "FieldAssigned", "Progress", "GroupingID", "WeightInGrouping",
    "ParamsJSON", "MatrixJSON", "InterpJSON", "CreatedBy", "Created",
    "Instructions", "InductionLinks", "Budget",
    # v137: datos leidos del PLANO (distintos de ParamsJSON, que es el survey e
    # incluye lo medido en obra). Se extraen UNA vez al cargar el plano y los
    # consumen las 5 herramientas sin volver a abrir el PDF.
    "DrawingJSON",
    # v193: coordenadas para el pin en el mapa (se fijan con el selector de ubicación).
    "Lat", "Lng",
    # v219: certificados/tickets que EXIGE el proyecto (tipos del catálogo, `;`), para
    # avisar y marcar a los asignados que no cumplen.
    "RequiredCerts",
    # v255: enlace robusto al cliente (CLI-#### de la hoja Clientes). El campo `Cliente`
    # (texto) se conserva; el match usa ID-primero, nombre-de-respaldo (como el fichaje, v145).
    "ClientID",
    # ⚠️ COLUMNA MUERTA. Era el margen (%) sobre la mano de obra del modelo viejo,
    # RETIRADO: la ganancia es hoy un IMPORTE por rubro (GananciaHoraJSON / GananciaFija).
    # Se conserva en la cabecera a propósito: quitarla desplazaría las 20 columnas
    # siguientes y, como la fila es POSICIONAL, cada dato caería en la de al lado.
    # Se escribe vacía y no la lee nadie.
    "LabourMargin",
    # v306: qué clase de trabajo es. NO es cosmético: solo la instalación tiene el
    # cronograma estándar de 11 actividades que escalan con el NS, y ese plan alimenta
    # avance, curva S, SPI y el indicador «En retraso». Los proyectos anteriores a v306
    # lo tienen VACÍO a propósito (no se tocó la hoja): se muestran como "sin tipo".
    "Type",
    # v360: {usuario: ganancia $/h} de ESTE proyecto. La ganancia es un IMPORTE por
    # rubro, no un %. VACÍO = la obra vale su COSTO (y la app avisa de quién trabajaría
    # sin ganancia); antes caía al modelo viejo del %, que se retiró.
    "HourlyProfitJSON",
    # v373: ganancia FIJA de la obra, en dinero. Cubre el hueco que v370 dejó abierto:
    # una obra cuyo valor NO está en las horas (un delivery, un suministro) y que NO
    # nació de una cotización valía exactamente lo que costó, porque los materiales
    # van a costo en los dos modelos. Medido: «Bespoke — Delivery Chullora» estimado
    # en $380 habiendo facturado $5.200. VACÍO = no aporta nada (retrocompatible).
    "FixedProfit",
    # v501: la LÍNEA BASE — el plan que se ACORDÓ, congelado con un botón. Guarda la
    # original, la vigente y el historial de replanificaciones. ⚠️ AL FINAL (v363: las
    # filas se escriben por POSICIÓN) y OPCIONAL: una obra sin línea base se comporta
    # exactamente como hasta v500, así que ninguna existente cambia de comportamiento.
    "BaselineJSON",
    # v512: con qué plan de etapas nació esta obra —versión del juego de pesos, qué
    # condicionales lleva y cómo reparte desmontaje/instalación—.
    # ⚠️ Se SELLA al crearla y no se recalcula. Los pesos del catálogo son
    # provisionales y van a recalibrarse; si la obra los leyera siempre del catálogo
    # vivo, recalibrar movería el avance de obras ya en curso, y el avance es lo que se
    # reclama en dinero (v507/v510). Misma razón por la que la línea base se congela
    # (v501) y por la que una reclamación guarda sus propios números.
    "StagePlanJSON",
    # v726 · los TRABAJOS que no son obra (Delivery, Cages, Scaffolding…, decisión del usuario 02/12/2026: «casi como
    # un proyecto»). Un trabajo es una fila de esta hoja con ID JOB-#### (`es_trabajo`); `ParentID` = la obra de la que
    # forma parte (vacío = trabajo AISLADO, con su cliente, su precio y su factura) y `JobJSON` = lo suyo: tipo, franja,
    # checklist, precio, constancia del campo e historia (`core/jobs.py`). ⚠️ AL FINAL (v363, la fila es posicional).
    "ParentID", "JobJSON",
]

# Tipos de proyecto (v306). Los que tienen etapas en el catálogo nacen con su
# cronograma; los demás, con UNA actividad genérica (ver `create_project`).
TIPO_INSTALACION = "Installation"
# v470 · sustituir un ascensor: primero se desmonta el viejo y luego se instala el
# nuevo. ⚠️ v512: es UNA obra con todas las actividades juntas —un solo 100%—, no dos
# barras en paralelo (decisión del usuario, 22/09/2026). El reparto entre desmontaje e
# instalación se guarda en `StagePlanJSON`.
TIPO_RIPOUT_INST = "Ripout + Installation"
# ⚠️ v512: estaba como LITERAL dentro de `TIPOS` y sin constante, que es exactamente lo
# que el docstring de `genera_cronograma` reprocha unas líneas más abajo. Al pasar a
# generar cronograma hacía falta nombrarlo en dos sitios más, así que se define aquí.
TIPO_RIPOUT = "Ripout"
# ⚠️ v726 · «Delivery» y «Other» ya NO son tipos de OBRA (T1 del usuario, 02/12/2026): una entrega, una reparación,
# unas jaulas o un andamio son TRABAJOS (`core/jobs.py`), con su propio ciclo. Una obra vieja con esos tipos se sigue
# leyendo (la edición conserva el valor actual, `ui.opciones_con_actual`); las de cliente1 se convirtieron.
TIPOS = [TIPO_INSTALACION, TIPO_RIPOUT_INST, TIPO_RIPOUT]


def genera_cronograma(tipo) -> bool:
    """¿Este tipo nace con el cronograma estándar de obra?

    ⚠️ ÚNICA definición, y no es ceremonia: hasta v470 la pregunta se hacía en TRES
    sitios —el alta a mano, la edición y `quotes.aceptar_y_crear_proyecto`— y uno de
    ellos comparaba contra el LITERAL `"Installation"` en vez de la constante. Añadir
    un tipo a dos de los tres lo deja comportándose como «Other» **sin dar ningún
    error**: es el fallo de v454, donde una obra creada desde cotización nació con
    CERO actividades y se quedó clavada en 0% para siempre, porque el avance es
    Σ(peso·avance)/Σpeso sobre las actividades.

    ⚠️ v512: **«Ripout» a secas también genera cronograma.** Antes no, y era correcto:
    no existían actividades de desmontaje, así que inventarle las 11 fases de
    instalación habría ensuciado avance, SPI y el radar. Ahora el catálogo le da sus 4
    etapas y ~20 actividades propias, así que dejarlo fuera lo condenaría a la única
    actividad «Execution» —el mismo 0% eterno que describe el párrafo de arriba, pero
    al revés: no por falta de actividades, sino por no dárselas teniéndolas.
    """
    return str(tipo) in (TIPO_INSTALACION, TIPO_RIPOUT_INST, TIPO_RIPOUT)


def con_ripout(tipo) -> bool:
    """¿Lleva por delante la actividad de desmontaje?"""
    return str(tipo) == TIPO_RIPOUT_INST


# ── v512: el plan de etapas con el que nace una obra ─────────────────────────
def plan_nuevo(tipo, condicionales=(), pct_ripout=None) -> str:
    """El JSON que se sella en `StagePlanJSON` al crear la obra.

    ⚠️ Guarda la VERSIÓN del juego de pesos, no los pesos. Si guardara los pesos, cada
    obra llevaría 173 números copiados y recalibrar el catálogo no serviría de nada ni
    siquiera para las obras nuevas. Con la versión basta: el catálogo conserva los
    juegos antiguos y cada obra sabe cuál es el suyo.
    """
    from core import stages as _S
    return json.dumps({
        "version": _S.VERSION,
        "tipo": str(tipo or ""),
        "condicionales": sorted(str(c) for c in (condicionales or ())),
        "pct_ripout": (_S.PCT_RIPOUT_DEFECTO if pct_ripout is None else _num(pct_ripout)),
    }, ensure_ascii=False)


def plan_etapas(prj) -> dict:
    """El plan sellado de esa obra, o `{}` si no tiene.

    ⚠️ `{}` significa **obra del modelo anterior**, no error: las obras creadas antes de
    v512 no tienen plan y tienen que seguir funcionando exactamente igual. Tratar la
    ausencia como un fallo habría roto toda la cartera existente el día del despliegue.
    """
    crudo = str((prj or {}).get("StagePlanJSON", "") or "").strip()
    if not crudo:
        return {}
    try:
        d = json.loads(crudo)
        return d if isinstance(d, dict) else {}
    except Exception as e:
        # Se dice, no se traga: un plan ilegible explica por qué el avance de esa obra
        # no cuadra, y sin log nadie lo encontraría nunca.
        logger.warning("projects.plan_etapas(%s): plan ilegible: %s",
                       (prj or {}).get("ID", "?"), e)
        return {}

# ── v422: LOCALIZACIONES INTERNAS (oficina, almacén, taller) ──────────────────
# No todo el mundo trabaja en obra: hay gente de oficina y de almacén que también
# ficha, hace su pre-start y genera gastos. Se modelan como un proyecto para reusar
# toda la fontanería que ya existe (fichaje, pre-start, gastos, documentos, alarmas,
# roster) SIN duplicar nada — pero con una diferencia que lo decide todo:
#
#   ⚠️ Una localización interna NO SE LE FACTURA A NADIE.
#
# Su costo es ESTRUCTURA, no obra. Medido antes de construir: sin cerrojo, la oficina
# aparecería como «$X sin facturar» (un pendiente que nadie puede cerrar), como una
# obra a margen 0% en Rentabilidad, con pérdida garantizada en el resultado por
# proyecto, y su 0% eterno arrastraría el avance promedio del grupo. Además movería
# sus horas a «cargado a obras», que es lo que en v313 el usuario definió como *lo
# que se le cobra al cliente*.
#
# El cerrojo es el DEFAULT de `list_projects` (`incluir_internos=False`): así los ~59
# call-sites quedan protegidos de golpe y solo quien las necesita las pide. Es el
# mismo patrón que `incluir_archivados` (v149) — y la misma trampa, al revés: por eso
# v423 les da su propia sección, porque *lo que se puede ocultar tiene que poder
# verse* (regla v340).
TIPO_OFICINA = "Office"
TIPOS_INTERNOS = [TIPO_OFICINA, "Warehouse", "Workshop"]

# Estados propios: una localización no está «Planificada al 0%» — está abierta o
# cerrada. No tiene actividades, así que su avance sería 0 para siempre y
# `derive_estado` la dejaría eternamente en «Planificado», que no significa nada.
INTERNO_ABIERTA = "Open"
INTERNO_CERRADA = "Closed"

TIPO_ICONO = {TIPO_INSTALACION: ":material/construction:",
              TIPO_RIPOUT_INST: ":material/autorenew:",
              "Delivery": ":material/local_shipping:",
              "Ripout": ":material/delete_sweep:", "Other": ":material/category:",
              TIPO_OFICINA: ":material/business:", "Warehouse": ":material/warehouse:",
              "Workshop": ":material/handyman:"}


# v726 · Un TRABAJO (no obra) es una fila de Projects con este prefijo. El ID es la identidad (regla de la casa): no
# hay que mirar el tipo, que es del catálogo de cada empresa y puede llamarse como sea.
PREFIJO_TRABAJO = "JOB-"


def es_trabajo(prj) -> bool:
    """¿Es un TRABAJO (JOB-####) y no una obra? Acepta el dict o el ID suelto (v726)."""
    pid = prj.get("ID", "") if isinstance(prj, dict) else prj
    return str(pid or "").strip().startswith(PREFIJO_TRABAJO)


def es_interno(prj) -> bool:
    """¿Es una localización interna (oficina/almacén/taller) y no una obra?

    UNA sola definición, a propósito: cinco copias divergentes de un helper es lo
    que causó los fallos de v323. Acepta el dict del proyecto o su tipo suelto.
    """
    tipo = prj.get("Type", "") if isinstance(prj, dict) else prj
    return str(tipo or "").strip() in TIPOS_INTERNOS


def solo_obras(proys) -> list:
    """Las que SÍ son obra (para cualquier cifra que se le cobre a un cliente)."""
    return [p for p in proys if not es_interno(p)]


def solo_internas(proys) -> list:
    """Las localizaciones internas (para el costo de estructura)."""
    return [p for p in proys if es_interno(p)]
ACTIVITIES_HEADERS = [
    "ProjectID", "Order", "Name", "DurationDays", "Weight", "Progress",
    "ActualStartDate", "ActualEndDate", "Note",
    # v499: detrás de qué va esta actividad («3;5-2»). ⚠️ AL FINAL: las filas se
    # escriben por POSICIÓN y colar una columna en medio guarda cada dato en la de al
    # lado (v363). Vacío = detrás de la anterior, que es lo que la app hacía hasta v498.
    "Predecessors",
    # v502: QUIÉN responde de esta actividad (el LOGIN, no el nombre: el nombre se
    # repite y el login es la identidad, v459). ⚠️ AL FINAL (v363) y opcional: una
    # actividad sin responsable se comporta como hasta v501.
    "Owner",
]
GROUPINGS_HEADERS = ["ID", "Group", "Name", "Description"]
DOCUMENTS_SHEET   = "Documents"
DOCUMENTS_HEADERS = ["ProjectID", "Name", "Type", "DriveID", "UploadedBy", "Date",
                     # v506: contra qué ítem del expediente de entrega vale este
                     # documento (`handover.CLAVES`). ⚠️ AL FINAL (v363) y opcional:
                     # un documento sin ítem se comporta exactamente como hasta v505.
                     # Va aquí y no en `Type` porque son dos preguntas distintas: qué
                     # ES el fichero (foto, plano) y QUÉ ACREDITA en la entrega.
                     "HandoverItem",
                     # v748 · D2 · las REVISIONES de un documento (decididas el 14/12: D2a–D2d). ⚠️ AL FINAL (v363) y
                     # opcionales: una fila sin `DocID` es un documento ella sola (su `DriveID` le hace de identidad) y
                     # su revisión es la A, así que las filas de antes siguen igual. Ver `documentos()`.
                     "DocID", "Rev"]

_PCOL = {h: i + 1 for i, h in enumerate(PROJECTS_HEADERS)}
_ACOL = {h: i + 1 for i, h in enumerate(ACTIVITIES_HEADERS)}

ESTADOS_MANUAL = ["", "On hold", "Cancelled", "Archived"]
# ⚠️ v667 · UNA definición de obra ACTIVA: Home decía «ACTIVE 11» en la tarjeta y «10 active» en la lista de
# al lado (ciclo 1): la tarjeta contaba también «On hold», la lista no. Una obra en pausa no está activa.
ESTADOS_ACTIVOS = ("Planned", "In progress")


def es_activa(p) -> bool:
    """¿Obra activa (planificada o en curso)? (v667)"""
    return str((p or {}).get("Status", "")) in ESTADOS_ACTIVOS


def ids_cerradas(grupo: str) -> set:
    """IDs de las obras CERRADAS del grupo: terminadas (100 % o «Completed»), canceladas o archivadas (v676, H4 del
    ciclo 3: una obra terminada seguía ocupando el tablero, el Radar y «Copy previous week»). Lectura en caché."""
    out = set()
    for p in list_projects(grupo=grupo, incluir_archivados=True):
        if es_completada(p) or es_cancelada(p) or str(p.get("Status", "")) == "Archived":
            out.add(str(p.get("ID", "")))
    return out


def es_completada(p) -> bool:
    """¿La obra está al 100 % o marcada «Completed»? (v665 en la ficha; aquí desde v673 para el asistente)"""
    return _num((p or {}).get("Progress")) >= 99.95 or str((p or {}).get("Status", "")) == "Completed"


def fin_de_obra(p) -> dict:
    """Cómo se dice el fin de una obra (v673, H3): terminada → `{"finished_on": DD/MM/YYYY}` (la fecha REAL del 100 %);
    si no, `{"estimated_finish": DD/MM/YYYY}`. Lo usan el asistente y la ficha."""
    from core.num import dmy as _dmy
    if es_completada(p):
        _f = fecha_terminada(str((p or {}).get("ID", "")))
        return {"finished_on": _dmy(_f.isoformat()) if _f else "complete (no end date recorded)"}
    return {"estimated_finish": _dmy((p or {}).get("EndDateEst", ""))}


def fecha_terminada(pid: str, acts: list = None):
    """El día en que la obra llegó al 100 % (v673, H3 del ciclo 2): la última fecha de fin REAL de sus actividades.
    `None` si alguna no está acabada o ninguna tiene fecha. Con una obra terminada, la ficha y el asistente decían
    la fecha de fin ESTIMADA («Projected finish 16/12/2026» de una obra acabada en noviembre)."""
    from core.num import parse_date as _pd
    acts = list_activities(pid) if acts is None else acts
    if not acts:
        return None
    fechas = []
    for a in acts:
        if _num(a.get("Progress")) < 99.95:
            return None
        _d = _pd(a.get("ActualEndDate"))
        if _d:
            fechas.append(_d)
    return max(fechas) if fechas else None


def es_cancelada(p) -> bool:
    """¿Obra CANCELADA? (v669) Ya no se factura nada más: vale lo facturado (`finance.project_revenue`).
    ⚠️ Archivar NO es cancelar: una archivada se sigue facturando (v369)."""
    return str((p or {}).get("Status", "")) == "Cancelled"
FMT_DATE = "%Y-%m-%d"



def _libro_de(_hoja) -> str:
    """El id del libro que le toca a esta hoja AHORA (v378).

    Va como primer argumento del lector cacheado para que la clave distinga
    inquilinos. No se usa dentro: `hojas.registros` resuelve el libro por su
    cuenta; aquí solo hace falta que el VALOR entre en la clave.
    """
    from core import timeclock
    return timeclock.libro_de(_hoja)          # v769 · una sola definición: sin poder saberlo, lanza

def is_configured() -> bool:
    return timeclock._secrets_present()


def etiqueta_proyectos(proys) -> dict:
    """`{ID: etiqueta única}` para cualquier desplegable/tabla de proyectos.

    El **ID es la identidad** (único, irrepetible, lo pone el sistema); el nombre es
    solo comodidad para el usuario y **puede repetirse** — `create_project` avisa de
    los duplicados pero no los impide, a propósito (dos elevadores en la misma torre
    se llaman igual).

    ⚠️ Por eso NUNCA se debe indexar un dict de proyectos por nombre: los homónimos
    colapsan y uno se vuelve inalcanzable EN SILENCIO. Ya pasó tres veces (v147 con
    documentos, v150 con el fichaje, y hasta v306 en Panel→Asignar, Facturas e
    Inventario). Aquí la clave es el ID y el nombre solo se muestra.

    La etiqueta lleva el ID detrás **solo si el nombre se repite**: sin colisión la
    pantalla queda limpia, y con colisión se pueden distinguir.
    """
    _vistos = {}
    for p in proys or []:
        _vistos[str(p.get("Name") or "")] = _vistos.get(str(p.get("Name") or ""), 0) + 1
    out = {}
    for p in proys or []:
        _pid = str(p.get("ID") or "")
        _nom = str(p.get("Name") or "") or t("(no name)")
        out[_pid] = f"{_nom} ({_pid})" if _vistos.get(str(p.get("Name") or ""), 0) > 1 else _nom
    # ⚠️ v765 · A9, BFL04: con el ID detrás la etiqueta podía CHOCAR con el nombre de otra obra: «Muelle» (PRJ-8001)
    # repetido pasa a «Muelle (PRJ-8001)», y si otra se llama justo así, las dos compartían etiqueta (y opción de
    # seguimiento en el exporte: 110 + 220 a una sola). Mientras dos etiquetas coincidan (sin mayúsculas ni espacios
    # de más, como las compara la contabilidad), la que no acaba en su PROPIO ID lo lleva detrás; el ID es único, así
    # que termina.
    def _clave(x):
        return " ".join(str(x).casefold().split())
    for _ in range(len(out) + 1):
        _cuenta = {}
        for _e in out.values():
            _cuenta[_clave(_e)] = _cuenta.get(_clave(_e), 0) + 1
        _cambia = [k for k, e in out.items() if _cuenta[_clave(e)] > 1 and not str(e).endswith(f"({k})")]
        if not _cambia:
            break
        for k in _cambia:
            out[k] = f"{out[k]} ({k})"
    return out


# ⚠️ v667 · Lo que ya no admite trabajo: no se ficha en ello ni se le manda un activo.
CERRADAS = ("Completed", "Cancelled", "Archived", INTERNO_CERRADA)


def etiqueta_con_id(proys) -> dict:
    """`{ID: «Nombre (PRJ-####)»}` con el ID SIEMPRE, y «location» si es una localización (v667).

    Para los selectores donde se elige DÓNDE se trabaja o dónde va algo (el fichaje, un activo): ahí
    la identidad tiene que verse aunque el nombre no se repita, y una localización no puede pasar por
    una obra (ciclo 1: el selector del fichaje listaba por nombre e incluía «Alexandria Warehouse»
    como si fuera otra obra). Las demás pantallas siguen con `etiqueta_proyectos` (limpia)."""
    out = {}
    for p in proys or []:
        _pid = str(p.get("ID") or "")
        _nom = str(p.get("Name") or "") or t("(no name)")
        out[_pid] = f"{_nom} ({_pid} · {t('location')})" if es_interno(p) else f"{_nom} ({_pid})"
    return out


# ── Worksheets (crea la pestaña si no existe) ────────────────────
def _get_ws(title, headers):
    if not timeclock._secrets_present():
        return None, t("Google Sheets is not configured.")
    try:
        return timeclock.get_sheet(title, tuple(headers)), None
    except Exception as e:
        logger.warning("projects: no se pudo abrir la hoja %s: %s", title, e)
        return None, f"{t('Could not open sheet')} {title}: {e}"


def _projects_ws():   return _get_ws(PROJECTS_SHEET,   PROJECTS_HEADERS)
def _activities_ws(): return _get_ws(ACTIVITIES_SHEET, ACTIVITIES_HEADERS)
def _groupings_ws():  return _get_ws(GROUPINGS_SHEET,  GROUPINGS_HEADERS)


# ── Lecturas CACHEADAS (evitan golpear la API en cada rerun) ─────
# Google Sheets limita ~60 lecturas/min. Sin caché, cada slider/rerun re-leía
# las hojas y disparaba APIError (429). Se cachea 20s y se invalida al escribir.
_HEADERS_BY_TITLE = {
    PROJECTS_SHEET:   PROJECTS_HEADERS,
    ACTIVITIES_SHEET: ACTIVITIES_HEADERS,
    GROUPINGS_SHEET:  GROUPINGS_HEADERS,
    DOCUMENTS_SHEET:  DOCUMENTS_HEADERS,
}


@st.cache_data(ttl=120, show_spinner=False)
def _records_cached(libro: str, title):
    """Registros de una hoja (cacheados). Solo lecturas de DISPLAY."""
    from core import hojas          # perezoso: evita el ciclo con timeclock
    # ⚠️ v590 · Sin cabecera conocida, `None` y no `[]`: con `[]`, `hojas.registros` CREABA
    # la pestaña si no existía — una LECTURA fabricaba pestañas vacías (así nacieron
    # «Gastos», «Calculos» y «Alarmas» en el libro de cliente1). Con `None`, «no hay».
    return hojas.registros(title, _HEADERS_BY_TITLE.get(title)) or []




def _records(title):
    """Envoltorio: resuelve el libro y delega en la versión cacheada (v378).

    ⚠️ El id del libro va en la CLAVE de caché. Sin él, `st.cache_data` —que se
    comparte por PROCESO— servía al segundo cliente lo que dejó memoizado el
    primero: una fuga de datos entre inquilinos, no un problema de rendimiento.
    """
    return _records_cached(_libro_de(title), title)
@st.cache_data(ttl=120, show_spinner=False)
def _fichaje_records_cached(libro: str):
    """Registros del fichaje (cacheados) para sumar horas."""
    from core import hojas          # perezoso: evita el ciclo con timeclock
    return hojas.registros("Sheet1", timeclock.HEADERS) or []




def _fichaje_records():
    """Envoltorio: resuelve el libro y delega en la versión cacheada (v378).

    ⚠️ El id del libro va en la CLAVE de caché. Sin él, `st.cache_data` —que se
    comparte por PROCESO— servía al segundo cliente lo que dejó memoizado el
    primero: una fuga de datos entre inquilinos, no un problema de rendimiento.
    """
    return _fichaje_records_cached(_libro_de("Sheet1"))
def _invalidate():
    # ⚠️ v339: además de la caché propia hay que tirar el LOTE compartido
    # (`hojas._lote`). Si no, tras escribir, el dato seguiría saliendo del lote
    # cacheado hasta 120 s y parecería que no se guardó.
    #
    # ⚠️ v344 — REGRESIÓN MÍA DE v339, viva 4 versiones: al reescribir esto quité el
    # bucle `for fn in (...)` y dejé `fn.clear()`, un nombre que ya no existía. El
    # `except Exception` de abajo se tragaba el NameError, así que **estas dos cachés
    # NO se limpiaban nunca** y tras guardar un proyecto la pantalla podía enseñar el
    # valor viejo hasta 120 s. No lo vio ningún test: solo salió al ejercitar la
    # escritura contra la hoja real y ver un «antes» rancio en la auditoría.
    from core import hojas
    hojas.invalidar("Projects")
    # Y las DERIVADAS (v344): `gaps_by_group`/`projections_by_group` cachean el
    # retraso y la fecha proyectada de cada obra; sin limpiarlas, tras tocar las
    # actividades el retraso y el «en riesgo» seguían con el valor viejo.
    # ⚠️ v378: van las CACHEADAS (`*_cached`), no los envoltorios. Limpiar el
    # envoltorio lanza AttributeError, el `except` lo apunta en el log y la caché
    # se queda sin limpiar — el mismo agujero de v344 por otro camino. El guardián
    # de v378 comprueba que cada `.clear()` apunte a algo de verdad cacheado.
    for fn in (_records_cached, _fichaje_records_cached,
               gaps_by_group, projections_by_group):
        try:
            fn.clear()
        except Exception as e:                 # deja rastro (v323): si falla, se sabe
            logger.warning("projects._invalidate: no se pudo limpiar %s: %s", fn, e)


# ── Helpers de dominio ───────────────────────────────────────────
def compute_avance(activities: list) -> float:
    """% del proyecto = Σ(peso × avance) / Σ(peso).  activities: list de dicts."""
    tot_peso = sum(_num(a.get("Weight")) for a in activities)
    if tot_peso <= 0:
        return 0.0
    acc = sum(_num(a.get("Weight")) * _num(a.get("Progress")) for a in activities)
    return round(acc / tot_peso, 1)


def derive_estado(avance: float, estado_manual: str = "", tipo: str = "") -> str:
    """Estado automático por avance, salvo override manual (En pausa / Cancelado).

    ⚠️ v422: una localización interna NO tiene actividades, así que su avance es 0
    para siempre y la máquina de estados de obra la dejaría eternamente en
    «Planificado» — una oficina «planificada» no significa nada. Se le da su propio
    par: **Abierta / Cerrada**. El override manual (archivar, pausar) sigue mandando,
    porque es lo que hace que `list_projects` la oculte y que se pueda restaurar.
    """
    if estado_manual in ("On hold", "Cancelled", "Archived"):
        return estado_manual
    if es_interno(tipo):
        return INTERNO_CERRADA if estado_manual == INTERNO_CERRADA else INTERNO_ABIERTA
    if avance <= 0:
        return "Planned"
    if avance >= 100:
        return "Completed"
    return "In progress"


def _next_project_id(pws, prefijo: str = "PRJ-") -> str:
    """PRJ-#### incremental, **saltando los que otra hoja aún referencia** (v427).

    ⚠️ `max + 1` sobre las filas VIVAS recicla el ID de un proyecto borrado, y con él
    los huérfanos que hubieran quedado apuntando ahí. Medido en v426: dos facturas de
    una prueba vieja apuntaban a `PRJ-0017` y, al recrear ese ID, la obra nueva
    **heredó $1.000 de facturación ajena**. El proyecto es la entidad con más
    referencias de toda la app (fichajes, gastos, actividades, documentos,
    pre-starts, alarmas, cálculos, órdenes, roster, inventario, cotizaciones y las
    líneas de factura), así que es donde más duele.
    """
    from core import hojas
    mx = 0
    # ⚠️ v768 · A16 (Codex AFL05/AJL05/AKL05/ALL05): sin la lectura FRESCA no hay ID (`hojas.SinIDs`): ni el «0001»
    # sin hoja o sin leer (salía un ID que YA existe), ni la caché de v581, que puede ir atrasada.
    for r in hojas.filas_para_id(pws, PROJECTS_SHEET):
        # ⚠️ v779 · PRB-09: también el `ParentID` de los TRABAJOS, que viven en esta misma hoja (la que `siguiente_id_libre` excluye):
        # borrada la obra, su ID se volvía a dar y la nueva nacía con el andamio de la otra y sus $1,000 de coste
        for pid in (str(r.get("ID", "")), str(r.get("ParentID", "") or "")):
            if pid.startswith(prefijo):
                try:
                    mx = max(mx, int(pid.split("-")[1]))
                except Exception:
                    pass
    # ⚠️ v768 · A16: sin un `except` que dé el ID de respaldo: `siguientes_ids_libres` ya tiene su propia red,
    # y un `max + 1` dado desde un `except` se saltaba la reserva de v654 (lo vigila verif_v768).
    from core import hojas
    return hojas.siguiente_id_libre(prefijo, mx, propia=PROJECTS_SHEET)


def _find_row(ws, header, value):
    """Nº de fila (1-based, incluye cabecera) del primer registro con header==value."""
    records = valores.canonizar(columnas.canonizar(ws.get_all_records(numericise_ignore=["all"])), PROJECTS_SHEET)
    for i, r in enumerate(records):
        if str(r.get(header, "")) == str(value):
            return i + 2  # +1 cabecera, +1 base-1
    return None


# ── Agrupaciones ─────────────────────────────────────────────────
def list_groupings(grupo: str = None) -> list:
    out = []
    for r in _records(GROUPINGS_SHEET):
        if grupo is not None and str(r.get("Group", "")) != str(grupo):
            continue
        out.append(r)
    return out


def create_grouping(grupo: str, nombre: str, descripcion: str = "") -> tuple:
    gws, err = _groupings_ws()
    if err:
        return False, err
    # ⚠️ v768 · A16: sin la lectura FRESCA no hay ID de agrupación (`hojas.SinIDs`)
    from core import hojas
    with hojas.cerrojo(gws):                # v768 · D3 (AAL05): la comprobación de «ya está» y el alta, juntas (`hojas.cerrojo`)
        try:
            existing = hojas.filas_para_id(gws, PROJECTS_SHEET)
        except hojas.SinIDs:
            return False, hojas.aviso_sin_ids()
        mx = 0
        for r in existing:
            gid = str(r.get("ID", ""))
            if gid.startswith("AGR-"):
                try:
                    mx = max(mx, int(gid.split("-")[1]))
                except Exception:
                    pass
            if str(r.get("Group", "")) == str(grupo) and str(r.get("Name", "")) == nombre:
                return False, t("A grouping with that name already exists in this group.")
        # ⚠️ v428: sin reciclar. `delete_grouping` borra la fila de verdad, así que su ID
        # queda libre — y los proyectos guardan `AgrupacionID`. Reutilizarlo metería en la
        # agrupación nueva los elevadores que colgaban de la borrada.
        # ⚠️ v768 · A16: sin un `except` que dé el ID de respaldo: `siguientes_ids_libres` ya tiene su propia red,
        # y un `max + 1` dado desde un `except` se saltaba la reserva de v654 (lo vigila verif_v768).
        from core import hojas
        gid = hojas.siguiente_id_libre("AGR-", mx, propia=GROUPINGS_SHEET)
        gws.append_row([gid, grupo, nombre, descripcion], value_input_option="RAW")
    _invalidate()
    return True, gid


def delete_grouping(gid: str, grupo: str = None) -> tuple:
    """Borra una agrupación y DESAGRUPA sus ascensores (no se borran).

    ⚠️ v563 · Antes solo borraba su fila: los ascensores se quedaban con el `GroupingID`
    de una agrupación que ya no existía (visto en la hoja tras borrar AGR-0001), aunque la
    pantalla prometía «they are only ungrouped». Primero se desagrupan; si alguno falla,
    la agrupación NO se borra (se puede reintentar sin dejar huérfanos).
    """
    gws, err = _groupings_ws()
    if err:
        return False, err
    row = _find_row(gws, "ID", gid)
    if row is None:
        return False, t("Grouping not found.")
    n = len(list_projects(grupo=grupo, agrupacion_id=gid, incluir_archivados=True))
    if n:
        ok, msg = set_grouping_members(gid, {}, grupo)
        if not ok:
            return False, msg
    # ⚠️ v768 · D3 (Codex AGL05: dos bajas a la vez borraron A y C): la fila se vuelve a buscar JUSTO antes de
    # borrarla, bajo el cerrojo de la hoja; la de arriba es de antes de desagrupar (y desagrupar escribe en OTRA
    # hoja, la de las obras, que no se toca con este cerrojo puesto).
    from core import hojas
    with hojas.cerrojo(gws):
        row = _find_row(gws, "ID", gid)
        if row is None:
            return False, t("Grouping not found.")
        gws.delete_rows(row)
    _invalidate()
    return True, t("Grouping deleted; {n} lift(s) ungrouped.").replace("{n}", str(n))


# ── Proyectos ────────────────────────────────────────────────────
def create_project(grupo, nombre, cliente="", ubicacion="", modelo="", ns=0,
                   ingeniero="", campo_asignados=None, fecha_inicio="", fecha_fin_est="",
                   params=None, matriz=None, interp=None, activities=None,
                   creado_por="", agrupacion_id="", peso_agrupacion=0,
                   instrucciones="", induccion_links="", presupuesto="",
                   lat="", lng="", certs_req="", cliente_id="",
                   tipo="", stage_plan="", parent_id="", job_json="",
                   prefijo_id: str = "PRJ-", estado: str = "") -> tuple:
    """Crea un proyecto (fila en Proyectos + filas en Actividades). Devuelve (ok, id|error).

    v726 · `prefijo_id="JOB-"` crea un TRABAJO (`core/jobs.crear`, que pone su `estado`, su `parent_id` y su
    `job_json`); una obra sigue naciendo exactamente igual."""
    pws, err = _projects_ws()
    if err:
        return False, err
    aws, err2 = _activities_ws()
    if err2:
        return False, err2

    from core import hojas
    try:
        pid = _next_project_id(pws, prefijo_id)
    except hojas.SinIDs:                    # v768 · A16: sin leer la hoja no hay ID, y nada se escribe
        return False, hojas.aviso_sin_ids()
    campo = ";".join(campo_asignados or [])
    avance = compute_avance(activities or [])
    estado = estado or derive_estado(avance, "", tipo)      # v422: «Abierta» si es interna; v726: el de un trabajo

    row = [
        pid, grupo, nombre, cliente, ubicacion, modelo, str(ns),
        estado, "", fecha_inicio, fecha_fin_est, ingeniero,
        campo, str(avance), agrupacion_id, str(peso_agrupacion),
        json.dumps(params or {}, ensure_ascii=False, default=str),
        json.dumps(matriz or [], ensure_ascii=False, default=str),
        json.dumps(interp or {}, ensure_ascii=False, default=str),
        creado_por, clock.now().strftime("%Y-%m-%d %H:%M:%S"),
        str(instrucciones or ""), str(induccion_links or ""), str(presupuesto or ""),
        "",                                 # PlanoJSON (se llena aparte con plan_data.guardar)
        str(lat or ""), str(lng or ""),     # v194: coordenadas fijadas al crear (pin en el mapa)
        str(certs_req or ""),               # v219: certificados requeridos por el proyecto
        str(cliente_id or ""),              # v255: enlace robusto a la ficha de cliente
        "",                                 # MargenMO: columna MUERTA (modelo viejo, retirado).
        #                                     ⚠️ Se deja en HEADERS a propósito: quitarla
        #                                     DESPLAZARÍA las 20 columnas siguientes y cada
        #                                     dato caería en la de al lado (la fila es
        #                                     POSICIONAL). Se escribe vacía y nadie la lee.
        str(tipo or ""),                    # v306: instalación / delivery / ripout / otro
        "",                                 # v360: GananciaHoraJSON — una obra NACE sin ganancias
        #                                     por hora, así que arranca valiendo su COSTO hasta que
        #                                     alguien decida cuánto ganar con cada persona (o ponga
        #                                     una ganancia fija). ⚠️ v363: esta línea FALTABA
        #                                     desde v360 (se añadió la columna a la cabecera y no
        #                                     su valor aquí), y el guardián de abajo dejaba
        #                                     «Nuevo proyecto» y «aceptar cotización» MUERTOS.
        "",                                 # v373: GananciaFija — una obra nace sin ganancia
        #                                     fija; se pone a mano cuando su valor no está
        #                                     en las horas. ⚠️ Añadir la columna arriba SIN
        #                                     esta línea es exactamente lo que mató a
        #                                     `create_project` durante 3 versiones (v363).
        "",                                 # v501: BaselineJSON — la obra nace SIN línea
        #                                     base; se fija con el botón cuando el plan
        #                                     está acordado (decisión del usuario).
        str(stage_plan or ""),              # v512: el plan de etapas con el que nace.
        #                                     ⚠️ Vacío = obra del modelo anterior; se lee
        #                                     con `plan_etapas()`, que devuelve {} y deja
        #                                     que todo siga funcionando como antes.
        str(parent_id or ""),               # v726: la obra de la que forma parte un trabajo
        str(job_json or ""),                # v726: lo propio de un trabajo (core/jobs.py)
    ]
    # ⚠️ La fila es POSICIONAL: si no cuadra con la cabecera, cada dato se guarda en la
    # columna de al lado (silencioso y difícil de ver). Se comprueba aquí, no en un test.
    if len(row) != len(PROJECTS_HEADERS):
        return False, (f"{t('Internal error: the row has')} {len(row)} "
                       f"{t('values and the header has')} "
                       f"{len(PROJECTS_HEADERS)} {t('columns.')}")
    # Actividades del cronograma (batch: 1 sola llamada a la API)
    act_rows = [[
        pid, str(i + 1), a.get("nombre", a.get("Name", f"Actividad {i+1}")),
        str(a.get("duracion", a.get("DurationDays", 0))),
        str(a.get("peso", a.get("Weight", 0))),
        "0", "", "", "", str(a.get("pred", a.get("Predecessors", ""))),
        str(a.get("owner", a.get("Owner", ""))),          # v502: responsable
    ] for i, a in enumerate(activities or [])]
    # ⚠️ v770 · PRA-04: las actividades PRIMERO y la obra al final. Al revés, si fallaba la segunda escritura quedaba una obra
    # sin cronograma (0 % para siempre), la excepción subía a la pantalla, la lista en caché no la enseñaba, y el segundo
    # intento creaba otra igual. Unas actividades sin obra no se ven, y su número no se vuelve a dar (`ids_referenciados`).
    try:
        if act_rows:
            aws.append_rows(act_rows, value_input_option="RAW")
        pws.append_row(row, value_input_option="RAW")
    except Exception as e:
        logger.warning("projects.create_project %s: %s", pid, e)
        _invalidate()
        try:                                # ¿llegó la fila y se perdió la respuesta?
            if any(str(r.get("ID", "")) == pid for r in hojas.filas_para_id(pws)):
                return True, pid
        except hojas.SinIDs:
            return False, t("It is not sure whether the project was saved (no reply from the sheet). Look for it in the "
                            "list before creating it again.")
        return False, t("The project could not be saved, nothing was created: {e}", e=e)
    _invalidate()
    return True, pid


def attach_survey(pid: str, params: dict = None, matriz=None,
                  interp: dict = None) -> tuple:
    """Adjunta el resultado de un survey a un proyecto YA EXISTENTE.

    Desde v135 el survey no crea el proyecto: es una herramienta que lo
    alimenta, como Plomadas o Corte de rieles. Esto escribe las columnas
    ParamsJSON/MatrizJSON/InterpJSON, de las que depende "Reconstruir proyecto
    en el Survey" (y el recalculo determinista de `survey_calc.recalcular`).

    ⚠️ NO toca las actividades: el cronograma se crea con el proyecto y el
    campo ya puede haber cargado avances. Sobrescribirlo aquí los borraría.
    """
    campos = {}
    if params is not None:
        campos["ParamsJSON"] = json.dumps(params or {}, ensure_ascii=False, default=str)
    if matriz is not None:
        campos["MatrixJSON"] = json.dumps(matriz or [], ensure_ascii=False, default=str)
    if interp is not None:
        campos["InterpJSON"] = json.dumps(interp or {}, ensure_ascii=False, default=str)
    if not campos:
        return False, t("Nothing to attach.")
    return update_project(pid, campos)


def tiene_survey(fila: dict) -> bool:
    """v625 · ¿Esta fila de obra lleva un survey guardado? Una obra sin él trae «{}» y «[]»."""
    return any(str((fila or {}).get(k, "") or "").strip() not in ("", "{}", "[]")
               for k in ("ParamsJSON", "MatrixJSON"))


def survey_libre(pid: str) -> bool:
    """v625 · True solo si es SEGURO que la obra no tiene survey: el campo adjunta el suyo
    únicamente entonces, porque `attach_survey` sobrescribe.

    ⚠️ Lee FRESCO (es ruta de escritura, regla de v108): con la caché, dos instaladores en la
    misma obra se pisarían. Y si no se puede leer responde False: no pisar es lo seguro."""
    pws, err = _projects_ws()
    if err:
        return False
    try:
        for r in valores.canonizar(columnas.canonizar(pws.get_all_records(numericise_ignore=["all"])),
                                   PROJECTS_SHEET):
            if str(r.get("ID", "")) == str(pid):
                return not tiene_survey(r)
    except Exception as e:
        logger.warning("projects.survey_libre(%s): %s", pid, e)
    return False


def parse_links(text) -> list:
    """Lista de links (uno por línea) desde el texto de InduccionLinks."""
    return [l.strip() for l in str(text or "").splitlines() if l.strip()]


def _gaps_for(proys) -> dict:
    """{pid: días de retraso} de los proyectos activos. > 0 = tarde, < 0 = adelanto.

    ⚠️ v500: sale de la CADENA (`dias_cadena`), no del ritmo. El SPI repartía el retraso
    entre todas las actividades por igual, así que una obra podía ir «en plazo» con la
    actividad que bloquea a las demás sin empezar; y con avance 0 no daba NINGÚN dato
    (división por cero), justo cuando más falta hace saber que la obra no arranca.
    """
    out = {}
    for p in proys:
        if str(p.get("Status", "")) in ("Completed", "Cancelled"):
            continue
        try:
            ps = project_schedule(p.get("ID"))
            pr = ps.get("proj") if ps else None
            if pr and pr.get("dias_cadena") is not None:
                out[str(p.get("ID", ""))] = pr.get("dias_cadena", 0)
        except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
            raise
        except Exception:
            pass
    return out


@st.cache_data(ttl=120, show_spinner=False)
def gaps_by_group(grupo) -> dict:
    """{pid: dias_gap} del grupo, CACHEADO 60 s. El cronograma de cada proyecto se
    reconstruía varias veces por render (KPIs + tarjetas + tabla + radar)."""
    return _gaps_for(list_projects(grupo=grupo))


@st.cache_data(ttl=120, show_spinner=False)
def projections_by_group(grupo) -> dict:
    """{pid: {"fecha","spi","gap"}} del grupo, CACHEADO 60 s.

    `project_schedule` reconstruye el cronograma de un proyecto y NO esta
    cacheado. Sin esto, pintar la fecha de entrega en una lista de N
    agrupaciones × M elevadores lo recalculaba todo en cada rerun — el mismo
    problema que resolvio `gaps_by_group` en v107.
    """
    out = {}
    for p in list_projects(grupo=grupo):
        pid = str(p.get("ID", ""))
        try:
            ps = project_schedule(pid)
            pr = ps.get("proj") if ps else None
            if pr:
                # v500: la fecha y el retraso salen de la CADENA; el SPI se conserva
                # porque responde otra pregunta (a qué RITMO se avanza), no cuándo acaba.
                out[pid] = {"fecha": pr.get("fecha_cadena"), "spi": pr.get("spi"),
                            "gap": pr.get("dias_cadena")}
        except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
            raise
        except Exception:
            pass
    return out


def delays_for(proys) -> dict:
    """{pid: días de RETRASO} (proyección SPI)."""
    return {k: v for k, v in _gaps_for(proys).items() if v > 0.5}


def aheads_for(proys) -> dict:
    """{pid: días de ADELANTO} (proyección SPI)."""
    return {k: abs(v) for k, v in _gaps_for(proys).items() if v < -0.5}


def delays_of_group(grupo) -> dict:
    return {k: v for k, v in gaps_by_group(grupo).items() if v > 0.5}


def aheads_of_group(grupo) -> dict:
    return {k: abs(v) for k, v in gaps_by_group(grupo).items() if v < -0.5}


ARCHIVADO = "Archived"


def list_projects(grupo: str = None, agrupacion_id: str = None,
                  incluir_archivados: bool = False,
                  incluir_internos: bool = False,
                  incluir_trabajos: bool = False) -> list:
    """Proyectos del grupo. **Oculta los archivados salvo que se pidan** (v149)
    y **las localizaciones internas salvo que se pidan** (v422).

    ⚠️ Archivar sustituye a borrar: `delete_project` solo quitaba el proyecto y
    sus actividades, dejando huerfanos sus documentos (con sus archivos en
    Drive), gastos, calculos, pre-starts, alarmas y fichajes. Datos de obra que
    pueden hacer falta despues.

    ⚠️ El defecto es OCULTAR, asi que las **busquedas por identidad** tienen que
    pedir `incluir_archivados=True` explicitamente: `plan_data.del_proyecto`,
    el mapa nombre->ID de `project_hours_bulk`, el proyecto del clock-in
    (`plan_ui`) y el chequeo de nombres duplicados. Si no, archivar romperia esas
    resoluciones en silencio.

    ⚠️ **`incluir_internos` sigue exactamente la misma regla, y por el mismo motivo.**
    El default OCULTA la oficina y el almacén, así que toda cifra de obra —cartera,
    KPIs, rentabilidad, «sin facturar», retrasos— queda protegida sin tocar sus 59
    call-sites. Tienen que pedirlas explícitamente:

      · las **resoluciones por identidad**, o el enlace se rompe en silencio:
        `project_hours_bulk` (las horas fichadas al almacén se PERDERÍAN),
        `roster.trabajos_idx` (una localización asignada en el tablero saldría sin
        nombre ni color), la agenda de HOME, el buscador y `plan_data.del_proyecto`;
      · **dónde se ficha y se trabaja**: `list_projects_for_field`, el fichaje, el
        pre-start, el roster y la ubicación de un activo del inventario — el almacén
        es justo donde están las cosas.

    Y NO deben pedirlas: nada que hable de dinero de cliente, de cronograma o de la
    cartera de obras. `verif_v422.py` lo comprueba en las DOS direcciones.

    ⚠️ v726 · **`incluir_trabajos`, la MISMA regla para los trabajos (JOB-####)**: el defecto los oculta, así que la
    cartera, el avance medio, «behind schedule», la curva S, el SPI y el dinero de obra siguen siendo de OBRAS (T5 del
    usuario). Los piden la resolución por identidad (horas, tablero, Home), dónde se ficha y trabaja (fichaje,
    Pre-Start, el campo) y `core/jobs.py`. `verif_v726` lo comprueba en las dos direcciones.
    """
    out = []
    for r in _registros_visibles(PROJECTS_SHEET, grupo):
        if grupo is not None and str(r.get("Group", "")) != str(grupo):
            continue
        if agrupacion_id is not None and str(r.get("GroupingID", "")) != str(agrupacion_id):
            continue
        if not incluir_archivados and str(r.get("Status", "")) == ARCHIVADO:
            continue
        if not incluir_internos and es_interno(r):
            continue
        if not incluir_trabajos and es_trabajo(r):
            continue
        out.append(r)
    return out


def list_locations(grupo: str = None, incluir_cerradas: bool = False) -> list:
    """Las localizaciones internas del grupo (oficina/almacén/taller).

    La cara B de `solo_obras`: quien quiera hablar de estructura pide esto, en vez
    de acordarse de pasar `incluir_internos=True` y filtrar a mano.
    """
    out = solo_internas(list_projects(grupo=grupo, incluir_archivados=True,
                                      incluir_internos=True))
    if not incluir_cerradas:
        out = [p for p in out if str(p.get("Status", "")) not in (INTERNO_CERRADA, ARCHIVADO)]
    return out


def _fichajes_visibles(grupo) -> list:
    """Las filas del FICHAJE que le tocan a quien pregunta (v379).

    Gemela de `_registros_visibles` para la hoja del fichaje, que es la que alimenta
    las horas de la cartera.
    """
    from core import tenant
    if grupo is not None:
        if tenant.puede_ver(grupo):
            with tenant.como_grupo(grupo):
                return _fichaje_records()
        return _fichaje_records()
    if not tenant.es_propietario() or tenant.grupo_activo():       # v769 · ACC-04: en el ámbito de una empresa, su libro
        return _fichaje_records()
    from core import auth as _auth
    try:
        libros = _auth.grupos_por_libro()
    except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
        raise
    except Exception as e:
        logger.warning("projects: no se pudieron listar los libros: %s", e)
        return _fichaje_records()
    out = []
    for g, _sid in libros:
        with tenant.como_grupo(g):
            out.extend(_fichaje_records())
    return out


def _registros_visibles(title, grupo) -> list:
    """Las filas que le tocan a quien pregunta (v379).

    ⚠️ El PROPIETARIO sin filtro de grupo tiene que ver TODOS los clientes, y desde
    v359 cada uno vive en su propio libro. Su sesión no tiene grupo, así que el
    lector normal cae al maestro — y tras la mudanza de v377 el maestro está vacío:
    el propietario veía **0 proyectos**. Aquí se recorren los libros.

    Para todos los demás (y para el propietario que SÍ filtra por un grupo) el
    camino es el de siempre, byte a byte: una sola lectura de su libro.
    """
    from core import tenant
    if grupo is not None:
        # Un grupo explícito selecciona el libro **solo si quien pregunta puede ver
        # ese grupo** (propietario, o es el suyo). Sin esto el propietario filtrando
        # por un cliente leía el maestro y le salían 0 proyectos.
        #
        # ⚠️ La comprobación NO es decorativa: sin ella el argumento se convierte en
        # una LLAVE — un admin de otra empresa que pasara `grupo="cliente1"` leería
        # el libro de cliente1. Lo cazó el test de dos inquilinos, y solo después de
        # reescribirlo: la versión anterior comparaba propietario contra admin y con
        # la fase 2 había dejado de distinguir una fuga de la funcionalidad nueva.
        if tenant.puede_ver(grupo):
            with tenant.como_grupo(grupo):
                return _records(title)
        return _records(title)          # sin permiso: su libro de siempre
    if not tenant.es_propietario() or tenant.grupo_activo():       # v769 · ACC-04: en el ámbito de una empresa, su libro
        return _records(title)
    from core import auth as _auth
    try:
        libros = _auth.grupos_por_libro()
    except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
        raise
    except Exception as e:
        logger.warning("projects: no se pudieron listar los libros: %s", e)
        return _records(title)
    out = []
    for g, _sid in libros:
        # Dentro del `with`, TODA lectura sale del libro de ese grupo (v379).
        with tenant.como_grupo(g):
            out.extend(_records(title))
    return out


def ids_vivos_frescos() -> set:
    """Los IDs de TODAS las obras de TODOS los libros, leídos AHORA (v769, ACC-09). Si uno solo no se puede leer, LANZA.

    ⚠️ Decide qué carpetas de Drive se borran para siempre: con la caché, o con una lista a medias, las carpetas de obras
    vivas salían como «de proyectos que ya no existen»."""
    from core import auth as _auth, hojas
    hojas.invalidar(_auth.GROUPS_SHEET)
    _auth._group_records.clear()
    _libros = {timeclock.sheet_id_para(PROJECTS_SHEET)}
    _libros |= {timeclock.sheet_id_para(PROJECTS_SHEET, g) for g, _sid in _auth.grupos_por_libro()}
    out = set()
    for _sid in _libros:
        # sin `get_sheet`, que CREA la pestaña que falta: un libro sin obras no tiene ninguna viva
        w = (timeclock._libro(_sid)[0] or {}).get(timeclock.titulo_real(PROJECTS_SHEET, _sid).strip().lower())
        if w is not None:
            out |= {str(r.get("ID", "")).strip() for r in hojas.filas_para_id(w, PROJECTS_SHEET)}
    return out - {""}


def set_archivado(pid: str, archivar: bool = True) -> tuple:
    """Archiva o restaura un proyecto. No borra nada."""
    prj = get_project(pid)
    if not prj:
        return False, t("Project not found.")
    if archivar:
        ok, msg = update_project(pid, {"ManualStatus": ARCHIVADO, "Status": ARCHIVADO})
        _resumen_al_dia()
        return ok, (t("Project archived.") if ok else msg)     # v694 · decía «Project updated.»
    # ⚠️ v422: con el tipo. Sin él, restaurar una localización interna la devolvía a
    # «Planificado» en vez de «Abierta» — se puede archivar y no se puede volver bien,
    # que es media aplicación de la regla v340.
    ok, msg = update_project(pid, {"ManualStatus": "",
                                   "Status": derive_estado(_num(prj.get("Progress")), "",
                                                           prj.get("Type", ""))})
    _resumen_al_dia()
    return ok, (t("Project restored.") if ok else msg)


def _resumen_al_dia() -> None:
    """v694 · H27 del ciclo 6: la campana sale del resumen del día (guardado 120 s): al archivar o restaurar, otra
    vez desde la hoja. Perezoso: `admin_digest` importa este módulo."""
    try:
        from core import admin_digest
        admin_digest.invalidar()
    except Exception as e:
        logger.warning("projects: no se pudo refrescar el resumen: %s", e)


def datos_asociados(pid: str) -> dict:
    """Cuanto cuelga de este proyecto. Se enseña ANTES de borrar de verdad.

    ⚠️ v380: todo esto vive en el libro del cliente. Para el PROPIETARIO —cuya sesión
    no tiene grupo— salía a CERO, y este recuento es justo lo que se le enseña antes
    de un borrado irreversible: «no cuelga nada» cuando cuelgan documentos, gastos y
    fichajes es el peor sitio posible para un cero falso.
    """
    _prj = get_project(pid) or {}
    _g = str(_prj.get("Group", "")) or None
    out = {}
    from core import tenant
    # ⚠️ v590 · Las pestañas por su NOMBRE DE HOY, el de cada módulo. Hasta v589 se pedían
    # «Gastos», «Calculos» y «Alarmas» (nombres de antes del renombrado a inglés): no existen,
    # así que el recuento salía SIEMPRE 0 —«no cuelga nada» justo antes de un borrado
    # irreversible— y, al no encontrarlas, la lectura las CREABA vacías (las tres que había
    # en el libro de cliente1). Medido en PRJ-0026: «0 cálculos» con CAL-0001 en ToolRuns.
    from core import expenses as _EX, toolruns as _TR, prestart as _PS, alerts as _AL
    from core import falsecar as _FC
    from core import claims as _CL, daily_log as _DL, orders as _OR, tareas as _TA
    with tenant.como_grupo(_g or tenant.grupo_sesion()):
        try:
            out["Documents"] = len(list_documents(pid))
        except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
            raise
        except Exception:
            out["Documents"] = 0
        for etiqueta, hoja, col in (("Expenses", _EX.SHEET, "ProjectID"),
                                    ("Calculations", _TR.SHEET, "ProjectID"),
                                    ("Pre-Starts", _PS.SHEET, "ProjectID"),
                                    ("False car checks", _FC.SHEET, "ProjectID"),
                                    ("Alerts", _AL.ALERTS_SHEET, "ProjectID"),
                                    # v779 · PRB-08: lo que faltaba. Una orden de $5,000 se quedaba apuntando a nada
                                    ("Daily logs", _DL.SHEET, "ProjectID"), ("To-do tasks", _TA.SHEET, "ProjectID"),
                                    ("Purchase orders", _OR.SHEET, "ProjectID"),
                                    ("Progress claims", _CL.RECLAMACIONES, "ProjectID"), ("Variations", _CL.VARIACIONES, "ProjectID"),
                                    ("Jobs", PROJECTS_SHEET, "ParentID")):
            try:
                out[etiqueta] = sum(1 for r in _records(hoja)
                                    if str(r.get(col, "")) == str(pid))
            except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
                raise
            except Exception:
                out[etiqueta] = 0
        try:
            out["Activities"] = len(list_activities(pid))
            nom = nombre_de_respaldo(pid, _prj.get("Name", ""), _g)        # v767 · AIL04
            out["Time entries"] = sum(1 for r in _fichaje_records()
                                      if timeclock.es_del_proyecto(r, pid, nom))
            from core import invoices as _IN, quotes as _QU, roster as _RO
            out["Invoices"] = sum(1 for f in _records(_IN.FACTURAS_SHEET) if str(pid) in str(f.get("LinesJSON", "")))
            out["Quotes"] = sum(1 for q in _records(_QU.SHEET) if str(q.get("ProjectID", "")) == str(pid))
            out["Days on the board"] = sum(_RO.dias_desde(_g, pid, date.min).values())
        except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
            raise
        except Exception:
            pass
    return out


def list_projects_for_field(usuario: str, grupo: str = None,
                            incluir_internos: bool = False,
                            incluir_trabajos: bool = False) -> list:
    """Proyectos donde el usuario de campo está asignado (CampoAsignados).

    ⚠️ v422: `CampoAsignados` es también lo que define un «perfil de oficina» — estar
    asignado de forma PERMANENTE a la oficina o al almacén. No se inventó ni un rol ni
    una columna para eso: el mecanismo que ya decide qué proyectos ve cada quien sirve
    igual, y un almacenero no puede ser rol `administrador` (vería las finanzas).
    Quien las necesita (fichaje, pre-start) pasa `incluir_internos=True`.
    """
    out = []
    for r in list_projects(grupo=grupo, incluir_internos=incluir_internos, incluir_trabajos=incluir_trabajos):
        asignados = [x.strip() for x in str(r.get("FieldAssigned", "")).split(";") if x.strip()]
        if usuario in asignados:
            out.append(r)
    return out


def add_field_user(pid: str, usuario: str) -> tuple:
    """Añade un usuario de campo a CampoAsignados del proyecto (para que tenga acceso
    desde su cuenta). Idempotente: si ya está, no reescribe. NO quita a nadie.
    Devuelve (ok, nuevo) donde `nuevo`=True solo si se acaba de agregar."""
    usuario = str(usuario or "").strip()
    if not usuario:
        return False, False
    prj = get_project(pid)
    if not prj:
        return False, False
    actuales = [x.strip() for x in str(prj.get("FieldAssigned", "")).split(";") if x.strip()]
    if usuario in actuales:
        return True, False
    ok, _ = update_project(pid, {}, sobre={"FieldAssigned": altas_bajas([usuario], [])})       # v771 · sobre la cuadrilla de ahora
    return ok, ok


def get_project(pid: str, grupo: str = None) -> dict:
    # v379: para el propietario busca en TODOS los libros — si no, abrir un proyecto
    # de un cliente desde su panel devolvía {} y la ficha salía vacía.
    # ⚠️ v769 · ACC-04: el ID es único en cada LIBRO, no entre libros. Quien sabe la empresa la dice (`grupo`), o entra en
    # su ámbito: sin eso el propietario elegía «PRJ-0001 de B» y se le abría (y editaba) la PRJ-0001 de A.
    for r in _registros_visibles(PROJECTS_SHEET, grupo):
        if str(r.get("ID", "")) == str(pid):
            return r
    return {}


def get_project_full(pid: str) -> dict:
    """Proyecto + JSONs deserializados (params, matriz, interp) + actividades."""
    r = get_project(pid)
    if not r:
        return {}
    def _load(key):
        try:
            return json.loads(r.get(key) or ("[]" if "Matriz" in key else "{}"))
        except Exception as e:
            logger.warning("projects: JSON inválido en %s de %s: %s", key, pid, e)
            return {} if "Matriz" not in key else []
    r["params"]     = _load("ParamsJSON")
    r["matriz"]     = _load("MatrixJSON")
    r["interp"]     = _load("InterpJSON")
    r["activities"] = list_activities(pid)
    return r


def altas_bajas(mas, menos):
    """v771 · Para `update_project(…, sobre=)`: esas altas y bajas en una columna de varios separados por «;» (la cuadrilla, los
    certificados), sobre lo que haya en la hoja al escribir."""
    def _en(hay):
        h = [x.strip() for x in str(hay or "").split(";") if x.strip()]
        return ";".join([x for x in h if x not in menos] + [x for x in mas if x not in h])
    return _en


def update_project(pid: str, fields: dict, sobre: dict = None) -> tuple:
    """Actualiza columnas sueltas del proyecto (fields = {Header: valor}).

    ⚠️ v771 · PRA-05: `sobre` = {columna: f(lo que hay AHORA en la celda) → lo nuevo}, leído y escrito bajo el mismo cerrojo.
    Escribir la lista entera que tenía la pantalla sacaba de la obra a quien otra persona acababa de asignar (`altas_bajas`)."""
    pws, err = _projects_ws()
    if err:
        return False, err
    from core import hojas
    with hojas.cerrojo(pws):                # v768 · D3: la lectura que encuentra la fila y la escritura, juntas (`hojas.cerrojo`)
        row = _find_row(pws, "ID", pid)
        if row is None:
            return False, t("Project not found.")
        # v342: el ANTES se captura aquí, antes de escribir. Sale de la caché (0 llamadas).
        _antes = dict(get_project(pid) or {})
        if sobre:
            try:
                _fila = pws.row_values(row)                  # v771 · lo de AHORA (1 lectura, solo si hace falta)
            except Exception as e:                           # sin saber qué hay no se escribe
                return False, f"{t('Error updating')}: {e}"
            fields = dict(fields)
            for _col, _f in sobre.items():
                _c = _PCOL[_col]
                _antes[_col] = _fila[_c - 1] if len(_fila) >= _c else ""
                fields[_col] = _f(_antes[_col])
        # ⚠️ v344: lo que de verdad se va a escribir. Una clave que no está en `_PCOL`
        # se DESCARTA (un typo, o un nombre de columna que ya no existe), y hasta ahora
        # eso pasaba en silencio devolviendo «Proyecto actualizado.». Se separa para (a)
        # auditar solo lo escrito y (b) poder avisar de lo ignorado.
        _escritos = {k: v for k, v in fields.items() if k in _PCOL}
        _ignorados = [k for k in fields if k not in _PCOL]
        if _ignorados:
            logger.warning("update_project(%s): columnas desconocidas, NO se escriben: %s",
                           pid, ", ".join(_ignorados))
        if fields and not _escritos:
            return False, (t("No recognised field") + ": " + ", ".join(_ignorados)
                           + ". " + t("Nothing was saved."))
        # Una sola llamada a la API (batch) en vez de N update_cell → evita rate limit.
        batch = [{"range": f"{_col_letter(_PCOL[k])}{row}", "values": [[str(v)]]}
                 for k, v in _escritos.items()]
        if batch:
            try:
                pws.batch_update(batch, value_input_option="RAW")
            except Exception as e:
                return False, f"{t('Error updating')}: {e}"
    _invalidate()
    # ⚠️ v342: FUERA del try del guardado y DESPUÉS de invalidar. Si la anotación
    # falla, el cambio del usuario ya está hecho y no se va a deshacer por eso.
    try:
        from core import auditoria
        # ⚠️ v344: se audita `_escritos`, NO `fields`. Con `fields` se anotaba un
        # cambio que la hoja nunca recibió, y en cada guardado otra vez (el «antes»
        # no cambiaba nunca porque no se escribía nada).
        auditoria.registrar("proyecto", pid, auditoria.diff(_antes, _escritos),
                            grupo=str(_antes.get("Group", "")))
    except Exception as e:
        # ⚠️ Deja RASTRO (regla v323): `registrar` ya logea sus propios fallos, pero
        # si lo que revienta es `diff` o el import, el apunte se perdía en silencio
        # y el histórico se quedaba con un hueco que nadie podía explicar.
        logger.warning("projects: no se pudo auditar %s: %s", pid, e)
    return True, t("Project updated.")


def renombrar_cliente(grupo, cid, viejo, nuevo) -> tuple:
    """El nombre nuevo de un cliente (y su ID, donde solo casaba por el nombre) en TODAS sus obras y trabajos, en una lectura
    y una escritura: `(obras, trabajos)`. LANZA si no se puede: quien llama no da nada por hecho.

    ⚠️ v773 · XER-07: era un `update_project` por obra (con 25, el techo de 60 lecturas/min), los fallos se callaban y los
    trabajos (JOB-####) no se miraban: la obra que fallaba y casaba por el nombre dejaba de ser de ese cliente."""
    from core import clientes as _C, hojas
    pws, err = _projects_ws()
    if err:
        raise RuntimeError(err)
    with hojas.cerrojo(pws):
        recs = valores.canonizar(columnas.canonizar(pws.get_all_records(numericise_ignore=["all"])), PROJECTS_SHEET)
        _toca = [(i + 2, r) for i, r in enumerate(recs) if str(r.get("Group", "")) == str(grupo)
                 and _C.es_del_cliente(r, cid, _C._norm(viejo))
                 and (str(r.get("Client", "")) != str(nuevo) or str(r.get("ClientID", "")) != str(cid))]
        if _toca:
            pws.batch_update([{"range": f"{_col_letter(_PCOL[k])}{n}", "values": [[str(v)]]}
                              for n, _r in _toca for k, v in (("Client", nuevo), ("ClientID", cid))],
                             value_input_option="RAW")
    _invalidate()
    _jobs = sum(1 for _n, r in _toca if es_trabajo(r))
    return len(_toca) - _jobs, _jobs


def _de_la_obra() -> list:
    """`[(qué es, cómo se borra lo de una obra)]`: lo que se va CON ella, cada cosa en su hoja (v514, v516, v615, v636)."""
    from core import daily_log as _DL, falsecar as _FC, hojas, stage_progress as _SP, tareas as _TA

    def _actividades(pid):
        aws, err = _activities_ws()
        if err:
            raise LecturaFallida(ACTIVITIES_SHEET)
        return hojas.borrar_de(aws, "ProjectID", pid)

    def _creditos(pid):
        w = _SP._ws()
        n = hojas.borrar_de(w, "ProjectID", pid) if w is not None else 0
        _SP._invalidate()
        return n
    return [("Activities", _actividades), ("Progress", _creditos), ("Daily logs", _DL.borrar_de_obra), ("To-do tasks", _TA.borrar_de_obra),
            ("False car checks", _FC.borrar_de_obra)]


# Lo que se BORRA con la obra; lo demás de `datos_asociados` se queda, sin obra (v779 · PRB-08)
SE_BORRAN = ("Activities", "Progress", "Daily logs", "To-do tasks", "False car checks", "Days on the board")


def delete_project(pid: str) -> tuple:
    """Borra la obra y lo suyo (`SE_BORRAN`). La fila de la OBRA, la última.

    ⚠️ v779 · PRB-08/DAT-09: iba la PRIMERA, y detrás decenas de borrados de una fila: si Google cortaba, la pantalla reventaba,
    quedaban restos y el reintento decía «Project not found.». Ahora cada hoja es una llamada y, si una falla, la obra sigue ahí y se
    puede repetir. Y queda apuntado quién la borró y cuándo: no hay otra cosa en la app que no tenga vuelta."""
    pws, err = _projects_ws()
    if err:
        return False, err
    from core import hojas
    if _find_row(pws, "ID", pid) is None:
        return False, t("Project not found.")
    prj = get_project(pid) or {}
    cuenta = {}
    for que, borra in _de_la_obra():
        try:
            cuenta[que] = borra(pid)
        except Exception as e:
            logger.warning("projects.delete_project(%s): %s: %s", pid, que, e)
            _invalidate()
            return False, t("The project was NOT deleted: something of it could not be removed ({x}). Press Delete again in a minute: it "
                            "goes on from there.", x=t(que))
    try:
        from core import roster as _R
        if _R.is_configured() and _R.limpiar_proyecto(prj.get("Group"), pid) is None:
            raise _R.SinTablero()
    except Exception as e:
        logger.warning("projects.delete_project(%s): el tablero: %r", pid, e)
        return False, t("The project was NOT deleted: something of it could not be removed ({x}). Press Delete again in a minute: it "
                        "goes on from there.", x=t("Days on the board"))
    try:
        if hojas.borrar_de(pws, "ID", pid) == 0:
            return False, t("Project not found.")
    except Exception as e:
        logger.warning("projects.delete_project(%s): su fila: %s", pid, e)
        return False, t("The project was NOT deleted: something of it could not be removed ({x}). Press Delete again in a minute: it "
                        "goes on from there.", x=t("the project itself"))
    _invalidate()
    try:
        from core import auditoria
        auditoria.registrar("proyecto", pid, {"Name": [str(prj.get("Name", "")), ""], "Client": [str(prj.get("Client", "")), ""],
                                              "Deleted with it": ["", " · ".join(f"{k}: {v}" for k, v in cuenta.items() if v)]},
                            grupo=str(prj.get("Group", "")), accion="borrar")
    except Exception as e:
        logger.warning("projects.delete_project(%s): no se pudo apuntar en la auditoría: %s", pid, e)
    return True, t("Project deleted.")


# ── Actividades ──────────────────────────────────────────────────
def list_activities(pid: str) -> list:
    out = [r for r in _records(ACTIVITIES_SHEET)
           if str(r.get("ProjectID", "")) == str(pid)]
    out.sort(key=lambda r: _num(r.get("Order")))
    return out


def update_activity_progress(pid: str, orden, avance, fecha_inicio="", fecha_fin="",
                             nota=None) -> tuple:
    """El usuario de campo actualiza el Avance% (0-100) de una actividad.
    Recalcula el avance y el estado del proyecto."""
    aws, err = _activities_ws()
    if err:
        return False, err
    avance = max(0.0, min(100.0, _num(avance)))
    from core import hojas
    with hojas.cerrojo(aws):                # v768 · D3: la lectura que encuentra la fila y la escritura, juntas (`hojas.cerrojo`)
        recs = valores.canonizar(columnas.canonizar(aws.get_all_records(numericise_ignore=["all"])), PROJECTS_SHEET)
        target = None
        for i, r in enumerate(recs):
            if str(r.get("ProjectID", "")) == str(pid) and str(r.get("Order", "")) == str(orden):
                target = i + 2
                break
        if target is None:
            return False, t("Activity not found.")
        aws.update_cell(target, _ACOL["Progress"], str(avance))
        if fecha_inicio:
            aws.update_cell(target, _ACOL["ActualStartDate"], fecha_inicio)
        if fecha_fin:
            aws.update_cell(target, _ACOL["ActualEndDate"], fecha_fin)
        if nota is not None:
            aws.update_cell(target, _ACOL["Note"], nota)

    # Recalcular el avance del proyecto EN MEMORIA (recs ya leídas, sin re-leer)
    proj_acts = []
    for r in recs:
        if str(r.get("ProjectID", "")) != str(pid):
            continue
        rr = dict(r)
        if str(rr.get("Order", "")) == str(orden):
            rr["Progress"] = avance
        proj_acts.append(rr)
    nuevo  = compute_avance(proj_acts)
    prj    = get_project(pid)                       # cacheado
    manual = str(prj.get("ManualStatus", "")) if prj else ""
    _tipo  = str(prj.get("Type", "")) if prj else ""
    _okp, _mp = update_project(pid, {"Progress": nuevo, "Status": derive_estado(nuevo, manual, _tipo)})
    # update_project ya invalida el caché de lecturas
    if not _okp:   # ⚠️ v742 · la actividad SÍ quedó; el % de la obra no: se dice (salía «Project: 40%»)
        return False, t("The activity was saved, but the project progress could not be updated: {e}", e=_mp)
    return True, f"{t('Progress updated. Project')}: {nuevo}%"


def _recompute_project_avance(pid):
    """Recalcula el avance y el estado del proyecto según sus actividades actuales.

    ⚠️ v769 · Se llama con las actividades YA guardadas: si ahora no se pueden leer, la obra se queda con su avance (con la
    lista vacía de antes se guardaba un 0 %) y se recalcula en la próxima escritura."""
    return tras_guardar(_recalcular_avance, pid)


def _recalcular_avance(pid):
    acts   = list_activities(pid)
    nuevo  = compute_avance(acts)
    prj    = get_project(pid)
    manual = str(prj.get("ManualStatus", "")) if prj else ""
    _tipo  = str(prj.get("Type", "")) if prj else ""
    _okp, _mp = update_project(pid, {"Progress": nuevo, "Status": derive_estado(nuevo, manual, _tipo)})
    if not _okp:   # v742 · las actividades ya están guardadas; el % se recalcula en la próxima escritura
        logger.warning("projects._recompute_project_avance(%s): %s", pid, _mp)
    return nuevo


def add_activity(pid, nombre, duracion=1, peso=0) -> tuple:
    """Agrega una actividad al final del cronograma (avance 0) y recalcula el % del proyecto."""
    aws, err = _activities_ws()
    if err:
        return False, err
    from core import hojas
    from core import stage_progress as _SP
    _etapas = len(_SP.plan_de_obra(get_project(pid) or {}))
    # ⚠️ v768 · D3: el Orden es la LLAVE de la actividad (`save_activities` y el avance la buscan por él). Salía de la
    # caché de 30 s y se escribía aparte: dos altas a la vez daban dos actividades con el mismo Orden. Ahora, leído
    # FRESCO y escrito bajo el cerrojo de la hoja.
    with hojas.cerrojo(aws):
        try:
            _fr = valores.canonizar(columnas.canonizar(aws.get_all_records(numericise_ignore=["all"])),
                                    ACTIVITIES_SHEET)
        except Exception as e:
            return False, t("Error reading: {e}", e=e)
        # ⚠️ v772 · PRA-01: tras el mayor Y tras las etapas del plan: borrada la 14, la nueva volvía a ser la 14
        orden = int(max([_num(a.get("Order")) for a in _fr if str(a.get("ProjectID", "")) == str(pid)] + [_etapas], default=0) + 1)
        aws.append_row([pid, str(orden), str(nombre), str(int(_num(duracion) or 1)),
                        str(_num(peso)), "0", "", "", "", "", ""],
                       value_input_option="RAW")
    _invalidate()
    _recompute_project_avance(pid)
    return True, t("Activity added.")


def _heredar(suyas: list, j: int) -> dict:
    """v772 · DAT-13: `{posición: predecesoras nuevas}` al quitar la actividad `j` de `suyas` (en su orden). Quien iba detrás de ella
    pasa a ir detrás de las que iban delante: sin esto empezaba el primer día y la entrega se adelantaba semanas."""
    d, crudo = int(_num(suyas[j].get("Order"))), str(suyas[j].get("Predecessors", "") or "").strip()
    if crudo == plan.SIN_PREDECESORA:
        suyo = []
    elif crudo:
        suyo = plan.parse(crudo)
    else:
        suyo = [(int(_num(suyas[j - 1].get("Order"))), 0)] if j else []
    out = {}
    for i, r in enumerate(suyas):
        c = str(r.get("Predecessors", "") or "").strip()
        if i == j:
            continue
        if not c:
            if i == j + 1 and crudo:              # iba detrás de ella sin decirlo, y ella no iba tras la anterior
                out[i] = crudo
        elif any(o == d for o, _l in plan.parse(c)):
            pares = []
            for o, lag in plan.parse(c):
                pares += [(o2, lag + l2) for o2, l2 in suyo] if o == d else [(o, lag)]
            _mx = {}
            for o, lag in pares:                  # la misma dos veces: manda el desfase mayor
                _mx[o] = max(lag, _mx.get(o, lag))
            out[i] = plan.formatear(list(_mx.items())) or plan.SIN_PREDECESORA
    return out


def delete_activity(pid, orden, nombre=None) -> tuple:
    """Elimina una actividad y recalcula el % del proyecto. v772 · con el `nombre`, la fila es la de ese Orden Y ese nombre."""
    aws, err = _activities_ws()
    if err:
        return False, err
    from core import hojas
    with hojas.cerrojo(aws):                # v768 · D3: la lectura que encuentra la fila y la escritura, juntas (`hojas.cerrojo`)
        recs = valores.canonizar(columnas.canonizar(aws.get_all_records(numericise_ignore=["all"])), PROJECTS_SHEET)
        filas = sorted((i for i, r in enumerate(recs) if str(r.get("ProjectID", "")) == str(pid)),
                       key=lambda i: (_num(recs[i].get("Order")), i))
        j = next((k for k, i in enumerate(filas) if str(recs[i].get("Order", "")) == str(orden)
                  and (nombre is None or str(recs[i].get("Name", "")).strip() == str(nombre).strip())), None)
        if j is None:
            return False, t("Activity not found.")
        _pred = _heredar([recs[i] for i in filas], j)
        if _pred:
            aws.batch_update([{"range": f"{_col_letter(_ACOL['Predecessors'])}{filas[k] + 2}", "values": [[v]]} for k, v in _pred.items()],
                             value_input_option="RAW")
        aws.delete_rows(filas[j] + 2)
    _invalidate()
    _recompute_project_avance(pid)
    return True, t("Activity deleted.") + _pedidos_a_su_sitio(pid, {int(_num(orden)): None})


_ISO_DIA = re.compile(r"^\d{4}-\d{2}-\d{2}$")


def _dia_iso(v) -> str:
    """`YYYY-MM-DD` si lo es; si no, vacío (y entonces manda «hoy»)."""
    s = str(v or "").strip()[:10]
    return s if _ISO_DIA.match(s) else ""


def _lote_avance(recs, pid, cambios, hoy) -> tuple:
    """Lo que hay que escribir en `Activities` para esos cambios, SIN escribirlo (v528).

    `recs` = la hoja `Activities` leída FRESCA (el registro `i` es la fila `i + 2`).
    Devuelve `(lote, actividades_de_la_obra_despues)`: el lote para un `batch_update` y
    las actividades con su avance nuevo, para recalcular la obra sin volver a leer.

    ⚠️ Es la ÚNICA definición de las reglas de fechas reales: la usan la rejilla vieja
    (`save_field_progress`) y el guardado por etapas (`stage_progress.acreditar`), que
    desde v528 lee y escribe sus tres hojas en una llamada y ya no pasa por aquella. Dos
    copias de estas reglas acabarían fechando distinto la misma etapa según la pantalla.
    """
    rowmap = {str(r.get("Order", "")): (i + 2, r)
              for i, r in enumerate(recs or []) if str(r.get("ProjectID", "")) == str(pid)}
    batch, nuevos = [], {}
    for c in (cambios or []):
        # v772 · PRA-01: con `fila` (la posición en `recs`) se escribe en ESA actividad; el Orden puede repetirse o haber cambiado
        hit = (c["fila"] + 2, recs[c["fila"]]) if c.get("fila") is not None else rowmap.get(str(c.get("orden")))
        if hit is None:
            continue
        row, r = hit
        av = max(0.0, min(100.0, _num(c.get("avance"))))
        nuevos[row] = av
        fi = str(r.get("ActualStartDate", "")).strip()
        ff = str(r.get("ActualEndDate", "")).strip()
        fi_n, ff_n = _dia_iso(c.get("inicio")), _dia_iso(c.get("fin"))   # v525
        batch.append({"range": f"{_col_letter(_ACOL['Progress'])}{row}", "values": [[str(av)]]})
        if av > 0 and not fi:                        # arranca → inicio real = hoy
            batch.append({"range": f"{_col_letter(_ACOL['ActualStartDate'])}{row}",
                          "values": [[fi_n or hoy]]})
        elif av > 0 and fi_n and _dia_iso(fi) and fi_n < fi:   # su trabajo empezó ANTES
            batch.append({"range": f"{_col_letter(_ACOL['ActualStartDate'])}{row}",
                          "values": [[fi_n]]})
        elif av <= 0 and fi:                         # vuelve a 0 → no hay inicio real
            # ⚠️ v533 · La gemela de «reabierta → borrar fin real»: una actividad al 0% no
            # ha empezado. Hasta v532 se quedaba con su inicio (PRJ-0015 enseñaba «inicio
            # real 26/09» en dos etapas al 0%, anotado en v527). No mueve la curva S real
            # —al 0% no hay avance que repartir—; al volver a marcar, el inicio sale otra
            # vez del primer día de trabajo.
            batch.append({"range": f"{_col_letter(_ACOL['ActualStartDate'])}{row}",
                          "values": [[""]]})
        if av >= 100 and not ff:                     # completa → fin real = hoy
            batch.append({"range": f"{_col_letter(_ACOL['ActualEndDate'])}{row}",
                          "values": [[ff_n or hoy]]})
        elif av < 100 and ff:                        # reabierta → borrar fin real
            batch.append({"range": f"{_col_letter(_ACOL['ActualEndDate'])}{row}",
                          "values": [[""]]})
        if "nota" in c:
            batch.append({"range": f"{_col_letter(_ACOL['Note'])}{row}",
                          "values": [[str(c.get("nota", ""))]]})
    # ⚠️ TODAS las filas de la obra, como `list_activities` —la que leía el recálculo—, y
    # el avance nuevo solo en la fila que de verdad se escribe.
    acts = [dict(r, Progress=nuevos.get(i + 2, r.get("Progress", "")))
            for i, r in enumerate(recs or []) if str(r.get("ProjectID", "")) == str(pid)]
    return batch, acts


def _lote_obra(prj_recs, pid, acts) -> tuple:
    """El avance y el estado de la obra a partir de sus actividades, SIN escribirlos (v528).

    Devuelve `(lote, antes, escritos)`, o `(None, {}, {})` si la obra no está en la hoja.
    Es `_recompute_project_avance` + `update_project` sin sus dos lecturas: la fila, el
    estado manual y el tipo salen de la lectura FRESCA que ya se hizo para guardar.
    """
    for i, r in enumerate(prj_recs or []):
        if str(r.get("ID", "")) == str(pid):
            nuevo = compute_avance(acts)
            escritos = {"Progress": nuevo,
                        "Status": derive_estado(nuevo, str(r.get("ManualStatus", "")),
                                                str(r.get("Type", "")))}
            return ([{"range": f"{_col_letter(_PCOL[k])}{i + 2}", "values": [[str(v)]]}
                     for k, v in escritos.items()], dict(r), escritos)
    return None, {}, {}


def save_field_progress(pid, cambios) -> tuple:
    """El campo actualiza el avance de VARIAS actividades en UNA escritura (batch).

    `cambios` = [{'orden', 'avance', 'nota'(opc), 'inicio'(opc), 'fin'(opc)}]. Fechas
    reales AUTOMATICAS (decision del usuario, v162): el campo no teclea fechas.
      - FechaInicioReal: el primer dia que el avance pasa de 0 (si estaba vacia).
      - FechaFinReal: el dia que llega a 100 (si estaba vacia).
      - Si una actividad al 100% se REABRE (baja de 100), se borra la fin real
        (dejaria "terminada" una fecha que ya no es cierta).
    ⚠️ v525 · `inicio`/`fin` los trae `stage_progress.acreditar`: el día en que se HIZO el
    trabajo (la fecha del parte), no el de guardar. Sin ellos, «hoy», como siempre — así
    escribe la rejilla a mano. Y un inicio que llega ANTERIOR al guardado lo adelanta: un
    parte del lunes confirmado cuando la etapa ya tenía inicio el miércoles.
    ⚠️ Reemplaza el `update_activity_progress` por-actividad (hasta 5 update_cell
    cada uno) — el escenario de 429 que v80/v150 ya arreglaron en otros sitios.
    """
    aws, err = _activities_ws()
    if err:
        return False, err
    hoy = clock.today().isoformat()
    from core import hojas
    with hojas.cerrojo(aws):                # v768 · D3: la lectura que encuentra la fila y la escritura, juntas (`hojas.cerrojo`)
        recs = valores.canonizar(columnas.canonizar(aws.get_all_records(numericise_ignore=["all"])), PROJECTS_SHEET)
        if _otra_lista(recs, pid, [(c.get("orden"), c["nombre"]) for c in cambios if "nombre" in c]):
            return False, texto_cambio()                     # v771
        batch, _acts = _lote_avance(recs, pid, cambios, hoy)
        if not batch:
            return True, t("No changes to save.")
        try:
            aws.batch_update(batch, value_input_option="RAW")
        except Exception as ex:
            return False, f"{t('Error saving')}: {ex}"
    # ⚠️ El ORDEN importa: `_recompute_project_avance` lee `list_activities`, que
    #    está CACHEADA (120 s). Hasta v372 esto corría ANTES de `_invalidate()`, así
    #    que el % del proyecto se recalculaba con las actividades VIEJAS — y la
    #    caché está caliente SIEMPRE, porque la pantalla acaba de pintar esa misma
    #    tabla para editarla. Medido contra la hoja real: actividades al 26,0% y el
    #    proyecto escrito en 0,0%. Los otros 3 sitios (add/delete_activity,
    #    save_activities) ya lo hacían en este orden.
    _invalidate()
    _recompute_project_avance(pid)
    return True, t("Progress saved.")


def texto_cambio() -> str:
    """v771 · Lo que se dice cuando la lista de actividades ya no es la que la persona estaba editando."""
    return t("Someone reordered or renamed the activities while you were editing them. Nothing was saved: the table now shows "
             "what is saved. Make your change again.")


def _otra_lista(recs, pid, filas) -> bool:
    """¿Alguna de las `filas` ([(orden, nombre)] que VIO la persona) ya no es esa actividad? El orden es su llave, y otra
    persona pudo cambiarlo."""
    hay = {(str(r.get("Order", "")), str(r.get("Name", "")).strip()) for r in recs if str(r.get("ProjectID", "")) == str(pid)}
    return any((str(o), str(n).strip()) not in hay for o, n in filas)


def save_activities(pid, edits) -> tuple:
    """Guarda ediciones de la tabla (nombre/días/peso/orden) en UNA sola escritura (batch).
    `edits`: lista de dicts con 'orden0' (orden original, para localizar la fila) +
    los campos nuevos (Nombre/DuracionDias/Peso/Orden). Preserva el Avance (lo pone el campo).
    v771 · con `Name0` (el nombre que tenía esa fila en la tabla), si ya no es esa actividad no se escribe nada."""
    aws, err = _activities_ws()
    if err:
        return False, err
    from core import hojas
    with hojas.cerrojo(aws):                # v768 · D3: la lectura que encuentra la fila y la escritura, juntas (`hojas.cerrojo`)
        recs = valores.canonizar(columnas.canonizar(aws.get_all_records(numericise_ignore=["all"])), PROJECTS_SHEET)
        if _otra_lista(recs, pid, [(e.get("orden0"), e["Name0"]) for e in edits if "Name0" in e]):
            return False, texto_cambio()
        suyas = {i: r for i, r in enumerate(recs) if str(r.get("ProjectID", "")) == str(pid)}

        def _la_de(e):
            """La fila de ese cambio: por el Orden Y el nombre (dos con el mismo Orden no se confunden), o solo por el Orden."""
            hay = [i for i, r in suyas.items() if str(r.get("Order", "")) == str(e.get("orden0"))]
            return next((i for i in hay if str(suyas[i].get("Name", "")).strip() == str(e.get("Name0", "")).strip()),
                        hay[0] if hay else None)
        cambia = {}
        for e in edits:
            i = _la_de(e)
            if i is not None:
                cambia[i] = e
        antes = {i: int(_num(r.get("Order"))) for i, r in suyas.items()}
        orden, recolocadas = _ordenes(antes, {i: int(_num(e["Order"])) for i, e in cambia.items()
                                              if "Order" in e and int(_num(e["Order"])) != antes[i]})
        # ⚠️ v499: si cambian los números de orden, «detrás de la 3» pasaría a apuntar a OTRA actividad sin que nada avise. Se
        # remapea con el mapa viejo→nuevo de TODAS las actividades de la obra: con el de los `edits`, un guardado parcial (v162)
        # tiraría de la lista a las que no se tocaron. v772 · y se reescriben también las filas que no viajan.
        mapa = {antes[i]: orden[i] for i in suyas}
        batch = []

        def _pon(i, campo, valor):
            batch.append({"range": f"{_col_letter(_ACOL[campo])}{i + 2}", "values": [[str(valor)]]})
        for i, r in suyas.items():
            e = cambia.get(i, {})
            if "Predecessors" in _ACOL:
                _crudo = str(r.get("Predecessors", "") or "")
                _p = plan.remapear(_crudo if e.get("Predecessors") is None else e["Predecessors"], mapa)
                if _p != _crudo:
                    _pon(i, "Predecessors", _p)
            if str(orden[i]) != str(r.get("Order", "")):
                _pon(i, "Order", orden[i])
            # v502: «Owner» entra en el bucle simple — solo se escribe si el edit lo trae,
            # así que un guardado PARCIAL no borra el responsable de las filas que no viajan.
            for campo in ("Name", "DurationDays", "Weight", "Owner"):
                if campo in e and campo in _ACOL:
                    _pon(i, campo, e[campo])
        if batch:
            try:
                aws.batch_update(batch, value_input_option="RAW")
            except Exception as ex:
                return False, f"{t('Error saving activities')}: {ex}"
    _invalidate()
    _recompute_project_avance(pid)
    _msg = (t("Activities updated. Two of them had the same number: they were put in that place and the rest renumbered, 1 to {n}.",
              n=len(suyas)) if recolocadas else t("Activities updated."))
    return True, _msg + _pedidos_a_su_sitio(pid, {k: v for k, v in mapa.items() if k != v})


def _ordenes(antes: dict, pide: dict) -> tuple:
    """v772 · PRA-02: `({fila: nº final}, ¿se renumeró?)`. El Orden es la LLAVE de la actividad: no puede repetirse. Escribir «2»
    en la primera es pedir ESE SITIO: si el número ya lo tiene otra, se pone ahí y las demás se corren. Antes se guardaba, quedaban
    dos con el 2 y ya no se podía arreglar desde la app (y borrar «2 · Prepping» borraba «Set Up»)."""
    final = {**antes, **pide}
    if len(set(final.values())) == len(final) and min(final.values(), default=1) >= 1:
        return final, False
    fila = [i for i in sorted(antes, key=lambda i: (antes[i], i)) if i not in pide]
    for i, n in sorted(pide.items(), key=lambda x: (x[1], x[0])):
        fila.insert(max(0, min(len(fila), n - 1)), i)
    return {i: k for k, i in enumerate(fila, start=1)}, True


def _pedidos_a_su_sitio(pid, mapa) -> str:
    """v772 · PRA-12: los pedidos que esperan a una actividad, con su número nuevo (None = la actividad ya no está). Fuera del
    cerrojo de Activities. Devuelve lo que hay que añadir al mensaje si no se pudo."""
    if not mapa:
        return ""
    try:
        from core import orders
        orders.remapear_actividades(pid, mapa)
        return ""
    except Exception as e:
        logger.warning("projects: los pedidos de %s no se pudieron remapear: %s", pid, e)
        return " " + t("The purchase orders waiting for them could not be updated: check which activity each one is for.")


# ── Horas trabajadas (desde el fichaje) ──────────────────────────
def nombre_de_respaldo(pid, nombre, grupo: str = None) -> str:
    """v767 · Codex AIL04 · El nombre con que un fichaje SIN ID (de antes de v145) se reconoce como de `pid`, o "" si
    otra obra, sede o trabajo de la empresa se llama igual (sin mayúsculas ni espacios): sin el ID no se sabe de cuál
    es, y contaba en las dos (una obra y un taller con el mismo nombre). Lo usan todos los que cruzan por nombre."""
    _n = str(nombre or "").strip().casefold()
    if not _n or not str(pid or "").strip():
        return str(nombre or "")
    try:
        _todos = list_projects(grupo=grupo, incluir_archivados=True, incluir_internos=True, incluir_trabajos=True)
    except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
        raise
    except Exception as e:                     # sin la lista, el respaldo de siempre (no se pierden horas)
        logger.warning("projects.nombre_de_respaldo(%s): %s", pid, e)
        return str(nombre or "")
    for p in _todos:
        if str(p.get("ID", "")) != str(pid) and str(p.get("Name", "")).strip().casefold() == _n:
            return ""
    return str(nombre or "")


def project_hours(proyecto_nombre: str, grupo: str = None, pid: str = "") -> float:
    """Horas del fichaje de un proyecto. Con `pid` cruza por ID (v145); si no, por nombre."""
    total = 0.0
    proyecto_nombre = nombre_de_respaldo(pid, proyecto_nombre, grupo)      # v767 · AIL04
    # ⚠️ v380: también por aquí. Arreglé `project_hours_bulk` dando por hecho que era
    # la que usaban las tarjetas, y la cartera del PROPIETARIO llama a ESTA una vez por
    # obra — así que en pantalla seguían saliendo `0h` en las 12. Medir qué función
    # llama la pantalla, no suponerlo.
    for r in _fichajes_visibles(grupo):
        if not timeclock.es_del_proyecto(r, pid, proyecto_nombre):
            continue
        if grupo is not None and str(r.get("Group", "")) != str(grupo):
            continue
        total += timeclock.horas_fila(r, abiertas=False)     # v766 · exactas, como la nómina (Codex AYL05)
    return round(total, 2)


def project_hours_bulk(grupo: str = None) -> dict:
    """**{ProyectoID: horas}** (v145; antes iba por nombre). 1 lectura del fichaje.

    ⚠️ Cambio de clave: el nombre no es identidad estable y renombrar un proyecto
    partia sus horas en dos. Las filas anteriores a v145 no traen ProyectoID, asi
    que su nombre se resuelve contra los proyectos del grupo y tambien acaban
    sumando bajo el ID correcto.
    """
    idx, _rep = {}, set()                      # nombre normalizado -> ID; v767 · los repetidos (AIL04)
    # Mapa de resolucion, no lista: incluye archivados para que sus fichajes
    # historicos sigan sumando bajo su ID.
    # ⚠️ v422: e incluye las localizaciones internas por el MISMO motivo — es un mapa
    # de identidad, no una lista de obras. Sin ellas, las horas fichadas al almacén no
    # resolverían su ID y se perderían de la cuenta, en silencio.
    for p in list_projects(grupo=grupo, incluir_archivados=True, incluir_internos=True,
                           incluir_trabajos=True):      # v726 · las horas de un trabajo son suyas
        n = str(p.get("Name", "")).strip().casefold()
        if n:
            if n in idx and idx[n] != str(p.get("ID", "")):
                _rep.add(n)                    # v767 · AIL04: dos con ese nombre → sin ID no es de ninguno
            idx[n] = str(p.get("ID", ""))
    for n in _rep:
        idx.pop(n, None)
    out = {}
    # ⚠️ v379: el fichaje vive en el libro del cliente. La sesión del PROPIETARIO no
    # tiene grupo, así que sin el ámbito leía el maestro y su cartera mostraba **0 h
    # en todas las obras** — visible en pantalla en cuanto la fase 2 le devolvió los
    # proyectos. Mismo criterio que `_registros_visibles`: el grupo explícito manda
    # solo si quien pregunta puede verlo, para no convertir el argumento en llave.
    for r in _fichajes_visibles(grupo):
        if grupo is not None and str(r.get("Group", "")) != str(grupo):
            continue
        pid = timeclock.pid_of(r) or idx.get(
            str(r.get("Project", "")).strip().casefold(), "")
        if not pid:
            continue                           # fichaje de algo que ya no existe
        out[pid] = out.get(pid, 0.0) + timeclock.horas_fila(r, abiertas=False)   # v766 · exactas (AYL05)
    return {k: round(v, 2) for k, v in out.items()}


# ── Avance de una agrupación ─────────────────────────────────────
# v767 · D1 del usuario (Codex AG11/AGL02/AW12/AW13/AWL02): el peso de un ascensor en su agrupación, como mínimo esto.
# Un 0 se guardaba como 1 sin decirlo (el avance del edificio se movía 15 puntos); ahora no se admite y se dice.
PESO_MIN = 0.1


def problema_peso(peso) -> bool:
    """v767 · D1 · ¿Ese peso NO vale (no es un número, o es menor que `PESO_MIN`)?"""
    return _num(peso, -1.0) < PESO_MIN - 1e-9


def set_grouping_members(gid: str, miembros: dict, grupo: str = None, antes: dict = None) -> tuple:
    """Define QUÉ proyectos componen una agrupación. `miembros` = {pid: peso}.

    Desde v141 la agrupación se arma desde la agrupación (elegir sus proyectos),
    no proyecto a proyecto: antes había que crear la agrupación vacía y luego
    editar cada elevador por separado para asignarlo.

    Los proyectos que estaban y ya no figuran se DESAGRUPAN (no se borran).
    Devuelve (ok, mensaje). ⚠️ Es 1 escritura por proyecto que cambia.

    ⚠️ v767 · Codex AGL04: con `antes` (lo que enseñaba el editor) solo se escriben las filas que la persona CAMBIÓ.
    Guardaba la tabla entera que vio y deshacía lo que otra sesión movió mientras tanto (un ascensor llevado a otra
    agrupación volvía aquí). Y lo de ahora se lee FRESCO: una baja solo quita a quien sigue en ESTA agrupación.
    D1: un peso menor que `PESO_MIN` no se guarda (antes `v or 1` volvía el 0 un 1 sin decirlo).
    """
    _invalidate()                                      # v767 · lo de AHORA, no lo de hace 30 s
    actuales = {str(p.get("ID")): _num(p.get("WeightInGrouping"))
                for p in list_projects(grupo=grupo, agrupacion_id=gid, incluir_archivados=True)}
    nuevos = {str(k): _num(v, -1.0) for k, v in (miembros or {}).items()}
    cambiados = None
    if antes is not None:
        _an = {str(k): _num(v, -1.0) for k, v in antes.items()}
        cambiados = {p for p in set(nuevos) | set(_an)
                     if (p in nuevos) != (p in _an) or (p in nuevos and abs(nuevos[p] - _an[p]) > 1e-9)}
    _malos = [p for p, w in nuevos.items() if problema_peso(w) and (cambiados is None or p in cambiados)]
    if _malos:
        return False, t("The weight of a lift in its group has to be at least {m} (with 0 it would not count in the "
                        "building's progress): {l}.", m=PESO_MIN, l=", ".join(_malos))

    cambios, errores = 0, []
    for pid, peso in nuevos.items():                   # altas y cambios de peso
        if cambiados is not None and pid not in cambiados:
            continue
        if pid not in actuales or abs(actuales[pid] - peso) > 1e-9:
            ok, msg = update_project(pid, {"GroupingID": gid,
                                           "WeightInGrouping": peso})
            cambios += 1 if ok else 0
            if not ok:
                errores.append(f"{pid}: {msg}")
    for pid in actuales:                               # bajas
        if pid not in nuevos and (cambiados is None or pid in cambiados):
            ok, msg = update_project(pid, {"GroupingID": "", "WeightInGrouping": 0})
            cambios += 1 if ok else 0
            if not ok:
                errores.append(f"{pid}: {msg}")

    if errores:
        # ⚠️ v767 · Codex AGL03: con una fallida, lo que SÍ se guardó también (se decía solo el error, o «3 added»)
        return False, t("{n} project(s) updated, but these could not be saved: {e}",
                        n=cambios, e="  ·  ".join(errores[:3]))
    return True, (f"{cambios} " + t("project(s) updated.") if cambios
                  else t("No changes to save."))


def grouping_projection(gid: str, grupo: str = None) -> dict:
    """Cuándo se entrega el CONJUNTO y quién lo determina.

    El avance consolidado (un promedio ponderado) no responde la pregunta que
    importa en un edificio: la entrega la marca **el último** elevador, no el
    promedio. Aquí se toma el máximo de las fechas proyectadas por SPI.
    """
    out = {"fecha": None, "critico": "", "critico_id": "", "spi_min": None,
           "sin_datos": [], "detalle": [], "canceladas": [], "gap": 0.0}
    cache = projections_by_group(grupo) if grupo else {}
    for p in list_projects(grupo=grupo, agrupacion_id=gid, incluir_archivados=True):
        pid, nom = str(p.get("ID", "")), str(p.get("Name", ""))
        if es_cancelada(p):                       # v772 · PRB-07: su plan no se para nunca y marcaba la entrega de los demás
            out["canceladas"].append(nom)
            continue
        pr = cache.get(pid)                       # cacheado por grupo (60 s)
        if pr is None:
            ps = project_schedule(pid)
            pr = ps.get("proj") if ps else None
        if not pr:
            out["sin_datos"].append(nom)
            continue
        fecha, spi = pr.get("fecha"), pr.get("spi")
        if fecha is None and "fecha_cadena" in pr:
            fecha = pr.get("fecha_cadena")
        fecha = fecha_terminada(pid) or fecha      # v772 · DAT-12: una terminada, el día en que se terminó
        out["detalle"].append({"id": pid, "nombre": nom, "fecha": fecha,
                               "spi": spi,
                               "gap": pr.get("gap", pr.get("dias_cadena"))})
        if fecha and (out["fecha"] is None or fecha > out["fecha"]):
            out["fecha"], out["critico"], out["critico_id"] = fecha, nom, pid
            out["gap"] = pr.get("gap", pr.get("dias_cadena")) or 0.0
        if spi is not None and (out["spi_min"] is None or spi < out["spi_min"]):
            out["spi_min"] = spi
    return out


def grouping_curve(gid: str, grupo: str = None) -> dict:
    """Curva S CONSOLIDADA de la agrupación (plan vs real), en fechas reales.

    Cada elevador tiene su propio cronograma y su propia fecha de inicio, así
    que no se pueden sumar por "día N": se llevan todos a un eje de FECHAS y se
    combinan ponderando por el peso de cada uno en la agrupación.
    """
    from datetime import timedelta
    series = []
    for p in list_projects(grupo=grupo, agrupacion_id=gid, incluir_archivados=True):
        if es_cancelada(p):                       # v772 · PRB-07
            continue
        ps = project_schedule(str(p.get("ID", "")))
        if not ps:
            continue
        peso = _num(p.get("WeightInGrouping"), 1.0)          # v779 · PRB-17: un peso 0 es 0, como en el avance de la tarjeta
        series.append({"peso": peso, "inicio": ps["sched"]["start_date"],
                       "plan": ps["sched"]["scurve"], "real": ps["real"],
                       "hoy": ps["today_day"], "cal": ps["sched"].get("cal")})       # v698 · su calendario
    if not series:
        return {}

    ini = min(s["inicio"] for s in series)
    # v698 · cada obra con SU calendario (de lunes a viernes, sus pausas): el día N de una no es el de otra
    fin = max((s["cal"].fin(s["plan"][-1][0]) if s.get("cal") else s["inicio"] + timedelta(days=int(s["plan"][-1][0])))
              for s in series if s["plan"])
    tot_peso = sum(s["peso"] for s in series) or 1.0

    def _pct(curva, dia):
        """% de una curva [(dia,%)] en `dia`; 0 antes de empezar, último valor después."""
        if not curva:
            return 0.0
        if dia <= curva[0][0]:
            return 0.0
        if dia >= curva[-1][0]:
            return curva[-1][1]
        for i in range(1, len(curva)):
            if curva[i][0] >= dia:                       # interpolación lineal
                (x0, y0), (x1, y1) = curva[i - 1], curva[i]
                _f = (dia - x0) / (x1 - x0) if x1 != x0 else 0
                return y0 + (y1 - y0) * _f
        return curva[-1][1]

    fechas, plan, real = [], [], []
    d, hoy = ini, clock.today()
    while d <= fin:
        pl = rl = 0.0
        for s in series:
            off = s["cal"].dia(d) if s.get("cal") else (d - s["inicio"]).days
            pl += s["peso"] * _pct(s["plan"], off)
            if d <= hoy:                                  # la real se corta en HOY
                rl += s["peso"] * _pct(s["real"], off)
        fechas.append(d)
        # tope 100: cada scurve individual redondea y la suma daba 100.2 %
        plan.append(min(100.0, round(pl / tot_peso, 1)))
        real.append(min(100.0, round(rl / tot_peso, 1)) if d <= hoy else None)
        d += timedelta(days=max(1, (fin - ini).days // 60 or 1))
    return {"fechas": fechas, "plan": plan, "real": real, "hoy": hoy}


def grouping_progress(gid: str) -> dict:
    """Avance ponderado de una agrupación: Σ(peso_proy × avance_proy)/Σ(peso)."""
    _todos = list_projects(agrupacion_id=gid, incluir_archivados=True)
    proys = [p for p in _todos if not es_cancelada(p)]             # v772 · PRB-07: con una cancelada, nunca llegaba al 100 %
    tot_peso = sum(_num(p.get("WeightInGrouping")) for p in proys)
    if tot_peso <= 0:
        avance = 0.0
    else:
        avance = round(sum(_num(p.get("WeightInGrouping")) * _num(p.get("Progress"))
                           for p in proys) / tot_peso, 1)
    return {"avance": avance, "n_proyectos": len(proys), "peso_total": tot_peso, "canceladas": len(_todos) - len(proys)}


# ── Cronograma planificado + curva S real ────────────────────────
def _fin_excluido(s, cal):
    """El día del plan SIGUIENTE a esa fecha (el fin de un tramo, excluido)."""
    from datetime import timedelta
    try:
        y, m, dd = str(s).split("-")
        return cal.dia(date(int(y), int(m), int(dd)) + timedelta(days=1))
    except Exception:
        return None


def project_schedule(pid: str):
    """Reconstruye el cronograma PLANIFICADO (de las actividades guardadas) y calcula
    la curva S REAL (del avance de cada actividad). Devuelve {sched, real, today_day} o None."""
    from core.schedule import build_schedule, real_scurve, schedule_projection
    prj  = get_project(pid)
    acts = list_activities(pid)
    if not prj or not acts:
        return None
    try:
        y, m, d = str(prj.get("StartDate", "")).split("-")
        start = date(int(y), int(m), int(d))
    except Exception:
        start = clock.today()
    custom = [{"nombre":   a.get("Name", ""),
               "duracion": _num(a.get("DurationDays")) or 1.0,
               "peso":     _num(a.get("Weight")),
               "orden":    _num(a.get("Order")) or (i + 1),
               "pred":     str(a.get("Predecessors", "") or "")}
              for i, a in enumerate(acts)]
    # ⚠️ v698 · D1 del ciclo 6 (decisión del usuario): el plan cuenta de LUNES A VIERNES y se para mientras la obra
    # está en pausa (las pausas, del rastro de cambios). Sábado y domingo suman avance, no tiempo. `today_day` y
    # las ventanas reales son días de ESE calendario, no naturales.
    from core.calendario import Calendario, pausas_de
    _hoy = clock.today()
    try:
        from core import auditoria
        # ⚠️ v772 · DAT-10: TODOS los cambios. Con el tope de 200 de la lista, en una obra larga las pausas del principio se caían y
        # el retraso saltaba de 35 a 80 días de un día para otro sin que nadie tocara nada.
        _hist = (auditoria.historial(entidad="proyecto", entidad_id=str(pid), limite=None)
                 if auditoria.is_configured() else [])
    except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
        raise
    except Exception as e:
        logger.warning("project_schedule %s: sin rastro para las pausas: %s", pid, e)
        _hist = []
    cal = Calendario(start, pausas_de(_hist, prj.get("Status", ""), _hoy), _hoy)
    sched     = build_schedule(1, start, {}, custom_rows=custom, cal=cal)
    avances   = [_num(a.get("Progress")) for a in acts]
    today_day = cal.dia(_hoy)

    def _day_off(s):
        try:
            y, m, dd = str(s).split("-")
            return cal.dia(date(int(y), int(m), int(dd)))
        except Exception:
            return None
    windows = [(_day_off(a.get("ActualStartDate")), _day_off(a.get("ActualEndDate")))
               for a in acts]

    real = real_scurve(sched, avances, upto_day=today_day, windows=windows)  # se corta en HOY
    # ⚠️ v772 · DAT-12: en el plan el fin es EXCLUIDO (5 días acaban en el 5) y la ventana real trae el ÚLTIMO día: una obra terminada
    # el viernes salía entregada el jueves, y una clavada en su fecha, un día adelantada
    _fin_ex = [(i, None if f is None else _fin_excluido(a.get("ActualEndDate"), cal)) for (i, f), a in zip(windows, acts)]
    proj = schedule_projection(sched, avances, today_day, _fin_ex)
    # v502: los responsables viajan como lista PARALELA, igual que `avances` y
    # `windows`. El motor de plan (`schedule.py`/`plan.py`) es puro y no tiene por qué
    # saber de personas: quien responde de una actividad no cambia ni una fecha.
    owners = [str(a.get("Owner", "") or "").strip() for a in acts]
    return {"sched": sched, "real": real, "today_day": today_day,
            "avances": avances, "proj": proj, "owners": owners}


# ── Documentos del proyecto (metadatos; los archivos viven en Drive) ──
def _documents_ws():
    return _get_ws(DOCUMENTS_SHEET, DOCUMENTS_HEADERS)


def list_documents(pid: str) -> list:
    return [r for r in _records(DOCUMENTS_SHEET)
            if str(r.get("ProjectID", "")) == str(pid)]


def nombre_libre(pid, nombre) -> str:
    """v694 · H9 del ciclo 6: `nombre`, o «nombre (2).pdf», «(3)»… si la obra ya tiene un documento así. Dos
    charlas el mismo día con la misma gente salían con el MISMO nombre en Files."""
    _ya = {str(r.get("Name", "")).strip().lower() for r in list_documents(pid)}
    if str(nombre).strip().lower() not in _ya:
        return nombre
    _base, _ext = (nombre.rsplit(".", 1) + [""])[:2] if "." in nombre else (nombre, "")
    n = 2
    while True:
        _c = "%s (%d)%s" % (_base, n, ("." + _ext) if _ext else "")
        if _c.strip().lower() not in _ya:
            return _c
        n += 1


def add_document(pid, nombre, tipo, drive_id, subido_por="", handover_item="") -> tuple:
    """`(ok, mensaje)`. ⚠️ v742 · NO lanza, y quien llama MIRA el `ok` (lo vigila verif_v742): el archivo ya está en
    Drive cuando se llega aquí, y la pantalla decía «Document uploaded.» con la fila sin escribir (OL02 de Codex: el
    archivo quedaba en Drive y no salía en Files). Cuando lanzaba, la pantalla decía «could not be uploaded» y otro clic
    lo subía DOS veces."""
    dws, err = _documents_ws()
    if err:
        logger.warning("projects.add_document(%s, %s): sin hoja: %s", pid, drive_id, err)
        return False, err
    try:
        dws.append_row([pid, nombre, tipo, drive_id, subido_por,
                        clock.now().strftime("%Y-%m-%d %H:%M:%S"),
                        str(handover_item or ""),     # v506: qué acredita en la entrega
                        "", ""],     # v748 · DocID y Rev vacías: un documento él solo, su revisión A
                       value_input_option="RAW")
    except Exception as e:
        logger.warning("projects.add_document(%s, %s): %s", pid, drive_id, e)
        return False, t("The file is in Drive, but it could not be registered in Files: {e}", e=e)
    _invalidate()
    return True, t("Document recorded.")


def registrar_documento(pid, nombre, tipo, drive_id, subido_por="") -> str:
    """v742 · `add_document` que LANZA si la fila no se escribe: para los `try` que ya cuentan ese fallo como «no se
    archivó» (Survey, cálculos, el plano). Devuelve el `drive_id`."""
    ok, msg = add_document(pid, nombre, tipo, drive_id, subido_por)
    if not ok:
        raise RuntimeError(msg)
    return drive_id


def _documentos_frescos(dws):
    """Las filas de Documents leídas AHORA (no la lectura en caché): para escribir con lo que hay.
    ⚠️ v748 · con los valores de DOCUMENTS (ninguno que traducir), como la lectura en caché: el borrado de antes
    canonizaba con los de PROJECTS, que cambian el tipo «otro» por «other» (es el `Type` de un trabajo). Ahí no hacía
    daño (compara obra y DriveID); para revisar el tipo y COPIARLO a una revisión, sí."""
    return valores.canonizar(columnas.canonizar(dws.get_all_records(numericise_ignore=["all"])), DOCUMENTS_SHEET)


def cambiar_tipo_documentos(pid, drive_ids, tipo) -> int:
    """v780 · D7 · El tipo de esos documentos de la obra (y con él, quién los ve). Devuelve cuántos cambió; lanza si no se puede."""
    dws, err = _documents_ws()
    if err:
        raise RuntimeError(err)
    from core import hojas
    ids = {str(i) for i in drive_ids if str(i or "").strip()}
    col = _col_letter(DOCUMENTS_HEADERS.index("Type") + 1)
    with hojas.cerrojo(dws):
        filas = [i + 2 for i, r in enumerate(_documentos_frescos(dws))
                 if str(r.get("ProjectID", "")) == str(pid) and str(r.get("DriveID", "")) in ids]
        if filas:
            dws.batch_update([{"range": f"{col}{n}", "values": [[str(tipo)]]} for n in filas], value_input_option="RAW")
            _invalidate()
    return len(filas)


def delete_document_record(pid, drive_id, rev=None) -> tuple:
    """Borra la fila de `drive_id` en la obra. ⚠️ v748 · con `rev` (la letra TAL CUAL está en la hoja, vacía en una fila
    de antes), solo la de esa revisión: «Make current» copia una revisión con el MISMO `DriveID`, y sin la letra se
    borraba la primera que casara, que era la vieja."""
    dws, err = _documents_ws()
    if err:
        return False, err
    from core import hojas
    with hojas.cerrojo(dws):                # v768 · D3: la lectura que encuentra la fila y la escritura, juntas (`hojas.cerrojo`)
        recs = _documentos_frescos(dws)
        for i, r in enumerate(recs):
            if str(r.get("ProjectID", "")) == str(pid) and str(r.get("DriveID", "")) == str(drive_id) \
                    and (rev is None or str(r.get("Rev", "") or "").strip() == str(rev or "").strip()):
                dws.delete_rows(i + 2)
                _invalidate()
                return True, t("Document deleted.")
    return False, t("Record not found.")


# ── v748 · D2 · Las revisiones de un documento ──
# Una fila de Documents es UNA revisión; un documento, las filas con el mismo `DocID`. Una fila sin él es un documento
# ella sola, con su `DriveID` de identidad (todas las de antes de v748), y es la revisión A. La VIGENTE es la de letra más
# alta y las anteriores se guardan (D2a: las ve solo la oficina); «Make current» vuelve a poner una anterior como
# revisión NUEVA, sin borrar nada (D2b); borrar quita solo la vigente y vuelve la anterior (D2c); letras A, B, C… (D2d),
# y tras la Z, AA, como las columnas. Solo los tipos que se suben a mano (`REVISABLES`): fotos, Pre-Start, false car,
# cálculos y el plano no tienen revisiones.
REVISABLES = ("informe_cliente", "informe_admin", "matriz_survey", "certificado", "otro")


def rev_num(letra) -> int:
    """«A» → 1 … «Z» → 26, «AA» → 27. Vacía o rara → 1: una fila de antes de v748 es la A."""
    s = str(letra or "").strip().upper()
    if not s or not s.isascii() or not s.isalpha():
        return 1
    n = 0
    for ch in s:
        n = n * 26 + (ord(ch) - 64)
    return n


def rev_de(r) -> str:
    """La letra de una revisión (`Rev`), o «A» si la fila no la tiene."""
    return _col_letter(rev_num((r or {}).get("Rev", "")))


def rev_siguiente(letra) -> str:
    """La letra que va detrás: «A» → «B», «Z» → «AA»."""
    return _col_letter(rev_num(letra) + 1)


def documentos(pid, filas=None) -> list:
    """Las filas de la obra agrupadas por documento, en el orden de la hoja: `[{"id", "actual", "anteriores", "revs"}]`.
    `revs` de la A en adelante; `actual` la vigente (la última); `anteriores` el resto, de la más nueva a la más vieja.
    `id` es el `DocID` que lleva (o llevará) cada revisión: el de la fila, o el `DriveID` de una fila de antes."""
    filas = list(list_documents(pid) if filas is None else filas)
    _explicitos = {str(r.get("DocID", "") or "").strip() for r in filas} - {""}
    grupos, orden = {}, []
    for i, r in enumerate(filas):
        _id = str(r.get("DocID", "") or "").strip()
        if not _id:
            _did = str(r.get("DriveID", "") or "").strip()
            # una fila de antes solo se junta con otras si alguna revisión la nombra por su DriveID
            _id = _did if _did and _did in _explicitos else "#%d" % i
        if _id not in grupos:
            grupos[_id] = []
            orden.append(_id)
        grupos[_id].append(r)
    out = []
    for _id in orden:
        revs = sorted(grupos[_id], key=lambda r: (rev_num(r.get("Rev", "")), str(r.get("Date", ""))))
        out.append({"id": str(revs[-1].get("DriveID", "") or "").strip() if _id.startswith("#") else _id,
                    "actual": revs[-1], "anteriores": revs[-2::-1], "revs": revs})
    return out


def documentos_vigentes(pid) -> list:
    """v748 · La revisión VIGENTE de cada documento de la obra (las mismas filas que `list_documents`, sin las anteriores):
    lo que se lista, se busca, se manda al expediente o se le enseña al asistente."""
    return [d["actual"] for d in documentos(pid)]


def _siguiente(pid, doc_id, filas):
    _d = next((d for d in documentos(pid, filas) if d["id"] and d["id"] == str(doc_id or "").strip()), None)
    if _d is None:
        return None, None
    return _d, rev_siguiente(rev_de(_d["actual"]))


def add_revision(pid, doc_id, nombre, tipo, drive_id, subido_por="") -> tuple:
    """v748 · D2a · `(ok, letra o mensaje)`. El archivo (ya en Drive) pasa a ser la revisión VIGENTE del documento
    `doc_id`; las anteriores se quedan. Lee la hoja AHORA para dar la letra. No lanza, como `add_document`: quien llama
    mira el `ok` (el archivo ya está en Drive)."""
    if str(tipo) not in REVISABLES:
        return False, t("That type of file has no revisions.")
    dws, err = _documents_ws()
    if err:
        return False, err
    from core import hojas
    try:
        # ⚠️ v768 · D3: la letra (leída FRESCA) y la fila, juntas bajo el cerrojo de la hoja: dos revisiones del mismo
        # documento a la vez salían con la misma letra.
        with hojas.cerrojo(dws):
            _filas = [r for r in _documentos_frescos(dws) if str(r.get("ProjectID", "")) == str(pid)]
            _d, letra = _siguiente(pid, doc_id, _filas)
            if _d is None:
                return False, t("That document is no longer in Files.")
            if str(_d["actual"].get("Type", "")) not in REVISABLES:
                return False, t("That type of file has no revisions.")
            dws.append_row([pid, nombre, tipo, drive_id, subido_por, clock.now().strftime("%Y-%m-%d %H:%M:%S"),
                            str(_d["actual"].get("HandoverItem", "") or ""),     # lo que acredita es del DOCUMENTO
                            _d["id"], letra], value_input_option="RAW")
    except Exception as e:
        logger.warning("projects.add_revision(%s, %s): %s", pid, doc_id, e)
        return False, t("The file is in Drive, but it could not be registered in Files: {e}", e=e)
    _invalidate()
    return True, letra


def make_current(pid, doc_id, rev, usuario="") -> tuple:
    """v748 · D2b · `(ok, letra nueva o mensaje)`. La revisión `rev` (una ANTERIOR) vuelve a ser la vigente como una
    revisión NUEVA: el mismo archivo y su tipo, con la letra siguiente. No se borra ni se reordena nada."""
    dws, err = _documents_ws()
    if err:
        return False, err
    try:
        from core import hojas
        with hojas.cerrojo(dws):                # v768 · D3 (AAL05): la comprobación de «ya está» y el alta, juntas (`hojas.cerrojo`)
            _filas = [r for r in _documentos_frescos(dws) if str(r.get("ProjectID", "")) == str(pid)]
            _d, letra = _siguiente(pid, doc_id, _filas)
            if _d is None:
                return False, t("That document is no longer in Files.")
            _r = next((r for r in _d["anteriores"] if rev_de(r) == str(rev or "").strip().upper()), None)
            if _r is None:
                return False, t("That revision is no longer there, or it is already the current one.")
            dws.append_row([pid, str(_r.get("Name", "")), str(_r.get("Type", "")), str(_r.get("DriveID", "")),
                            str(usuario or ""), clock.now().strftime("%Y-%m-%d %H:%M:%S"),
                            str(_d["actual"].get("HandoverItem", "") or ""), _d["id"], letra],
                           value_input_option="RAW")
    except Exception as e:
        logger.warning("projects.make_current(%s, %s, %s): %s", pid, doc_id, rev, e)
        return False, t("It could not be saved: {e}", e=e)
    _invalidate()
    return True, letra


# ── Ganancia por trabajador y hora (v360) ────────────────────────
def ganancia_hora(pid: str, prj: dict = None) -> dict:
    """{usuario: ganancia $/h} de este proyecto. {} si aún usa el modelo viejo."""
    if prj is None:
        prj = get_project(pid) or {}
    try:
        d = json.loads(str(prj.get("HourlyProfitJSON", "") or "{}"))
        return {str(k): _num(v) for k, v in d.items() if _num(v) != 0}
    except Exception as e:
        logger.warning("projects: GananciaHoraJSON inválido en %s: %s", pid, e)
        return {}


def cambiar_ganancia_hora(pid: str, cambios: dict) -> tuple:
    """v771 · PRB-02: solo las personas que se TOCARON ({usuario: ganancia/h}; 0 o vacío la quita), sobre lo guardado AHORA. La
    tabla entera pisaba lo de otra persona, y al cambiar de orden (va por coste) el $10/h de Ana se guardaba en Ben."""
    def _con(hay):
        return _ganancia_json({**ganancia_hora(pid, {"HourlyProfitJSON": hay}), **{str(k): v for k, v in cambios.items()}})
    return update_project(pid, {}, sobre={"HourlyProfitJSON": _con})


def _ganancia_json(mapa) -> str:
    return json.dumps({str(k): round(_num(v), 2) for k, v in (mapa or {}).items() if _num(v) > 0}, ensure_ascii=False)


def set_ganancia_hora(pid: str, mapa: dict) -> tuple:
    """Fija cuánto se quiere ganar por hora con cada persona en ESTE proyecto.

    ⚠️ Un mapa vacío devuelve el proyecto al modelo viejo (`MargenMO`), que es una
    vuelta atrás legítima: si te equivocaste al migrarlo, puedes deshacerlo.
    """
    return update_project(pid, {"HourlyProfitJSON": _ganancia_json(mapa)})


def ganancia_fija(pid: str, prj: dict = None) -> float:
    """Ganancia FIJA de la obra, en dinero (v373). 0.0 si no tiene.

    ⚠️ Es un importe a nivel de PROYECTO, no por persona ni por hora: existe para las
    obras cuyo valor no está en las horas (un delivery, un suministro), donde la
    ganancia por hora no tiene sobre qué aplicarse y la obra saldría valiendo su costo.
    """
    if prj is None:
        prj = get_project(pid) or {}
    return max(0.0, _num(prj.get("FixedProfit")))


def set_ganancia_fija(pid: str, valor) -> tuple:
    """Fija (o quita, con 0) la ganancia fija de la obra.

    ⚠️ Poner 0 la QUITA — la vuelta atrás tiene que existir (regla v340/v346): si te
    equivocaste de obra, se deshace sin dejar un número inventado en la estimación.
    """
    v = max(0.0, _num(valor))
    return update_project(pid, {"FixedProfit": str(round(v, 2)) if v > 0 else ""})


# ══════════════════════════════════════════════════════════
#  Línea base del cronograma (v501)
# ══════════════════════════════════════════════════════════
def get_baseline(pid: str, prj: dict = None) -> dict:
    """La línea base guardada, o {} si la obra no tiene ninguna."""
    import json
    if prj is None:
        prj = get_project(pid) or {}
    crudo = str(prj.get("BaselineJSON", "") or "").strip()
    if not crudo:
        return {}
    try:
        bl = json.loads(crudo)
        return bl if isinstance(bl, dict) else {}
    except Exception as e:
        logger.warning("projects.get_baseline %s: %s", pid, e)
        return {}


def fijar_baseline(pid: str, usuario: str = "") -> tuple:
    """Congela el plan VIGENTE como línea base (o lo re-fija, conservando la original).

    ⚠️ Lee el BaselineJSON **FRESCO**, no de la caché: aquí se decide qué se escribe, y
    fusionar sobre algo de hace 120 s perdería la replanificación que otra sesión acaba
    de registrar (v323/v492). Y si no se puede leer, NO se escribe: tratar un fallo de
    lectura como «no había línea base» BORRARÍA la original, que es justo lo que esta
    versión existe para proteger.
    """
    import json
    from core import baseline as BL
    ps = project_schedule(pid)
    sched = (ps or {}).get("sched")
    if not sched or not sched.get("activities"):
        return False, t("This project has no schedule to freeze yet.")
    nueva = []

    def _con(hay):
        # ⚠️ v772 · DAT-14: con la celda que `update_project` lee bajo el cerrojo de la hoja. Se buscaba la fila y se leía en dos
        # llamadas sueltas: si en medio se borraba otra obra, la línea base «original» era la de la fila de al lado.
        actual = json.loads(str(hay or "").strip() or "{}")          # ilegible → lanza: no se escribe a ciegas
        nueva[:] = [BL.fijar(actual if isinstance(actual, dict) else {}, sched, usuario, clock.now().strftime("%Y-%m-%d %H:%M"))]
        return json.dumps(nueva[0], ensure_ascii=False)
    try:
        ok, msg = update_project(pid, {}, sobre={"BaselineJSON": _con})
    except Exception as e:
        logger.warning("projects.fijar_baseline %s: %s", pid, e)
        return False, f"{t('Could not read the current baseline, so nothing was changed')}: {e}"
    if not ok:
        return False, msg
    return True, (t("Baseline set.") if not (nueva and nueva[0].get("historial"))
                  else t("Baseline updated. The original plan is still kept."))

# ══════════════════════════════════════════════════════════
#  Head installer/s (v459) — antes «Engineer in charge»
# ══════════════════════════════════════════════════════════
# ⚠️ Se guardan los LOGIN, no los nombres, separados por «;» (igual que
# `CampoAsignados`). El login ES la identidad: dos personas pueden llamarse igual —
# ya pasó con «Mei Chen» (v413)— y un nombre además puede cambiar, mientras que el
# login no. El nombre se resuelve solo al MOSTRAR.
#
# ⚠️ La columna sigue llamándose `Ingeniero`: renombrarla obligaría a tocar los ~10
# sitios que la leen sin ganar nada, y el nombre de una columna es un identificador
# interno, no una etiqueta de pantalla (la regla de v232/v442: se cambia lo que se
# MUESTRA, nunca la clave).
def head_installers(prj: dict) -> list:
    """Los LOGIN de los head installers de una obra. [] si no hay."""
    return [x.strip() for x in str((prj or {}).get("HeadInstallers", "")).split(";") if x.strip()]


def head_installers_label(prj: dict, grupo: str = "") -> str:
    """«Javier López, Mei Chen» — para pantalla, informes y correos.

    ⚠️ Desempata homónimos con `auth.etiqueta_usuarios` (v413): si dos personas se
    llaman igual, se añade el login para poder distinguirlas.
    ⚠️ Y degrada al valor CRUDO si no se puede leer la lista de usuarios: un fallo de
    lectura no puede dejar el informe sin responsable.
    """
    _ids = head_installers(prj)
    if not _ids:
        return ""
    try:
        from core import auth
        _us = auth.list_users(grupo or str((prj or {}).get("Group", "")))
        _etq = auth.etiqueta_usuarios(_us)
        _por_login = {str(u.get("User")): u for u in _us}
        return ", ".join(_etq.get(i) or str(_por_login.get(i, {}).get("Name") or i)
                         for i in _ids)
    except Exception as e:
        logger.warning("head_installers_label: no se pudo resolver el nombre: %s", e)
        return ", ".join(_ids)

