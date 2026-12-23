"""Facturas a clientes (cuentas por cobrar) — Fase 2 del módulo financiero.

Hoja `Facturas`, multi-tenant. Una factura le cobra a un cliente por una o varias
líneas (mano de obra a tarifa de venta, materiales, ítems libres), con impuesto
(GST/IVA) editable. Se registra cuánto se ha **cobrado** → estado
pendiente/parcial/cobrada/vencida. Para **no cobrar dos veces**, se lleva lo
**facturado por proyecto** (suma de las líneas con `proyecto_id`), y lo pendiente
de facturar = ingreso estimado (finance) − ya facturado.

Patrón calcado de projects.py/clientes.py (hoja cacheada + invalidación + batch).
"""
import json
import logging

import streamlit as st

from core import clock, timeclock
from core import columnas, pasada
from core.num import col_letter as _col_letter, num as _num, parse_date as _parse_date

from core.i18n import t
from core.fallos import LecturaFallida
logger = logging.getLogger(__name__)

FACTURAS_SHEET = "Invoices"
FACTURAS_HEADERS = [
    "ID", "Group", "ClientID", "ClientName", "Number", "Date", "ExpiryDate",
    "LinesJSON", "Subtotal", "TaxPct", "Tax", "Total",
    "Collected", "CollectionDate", "Status", "Note", "CreatedBy", "Created",
    # v259: historial de cobros [{fecha, monto}] (Cobrado es el running total).
    "CollectionsJSON",
    # v488: la factura en Xero. ⚠️ AL FINAL: las filas se escriben por POSICIÓN y
    # `_FCOL` también, así que una columna en medio desplazaría las siguientes (v363).
    "XeroInvoiceID", "XeroSentAt",
    "XeroTenantID",            # v773 · XER-03: a QUÉ organización de Xero fue
]
_FCOL = {h: i + 1 for i, h in enumerate(FACTURAS_HEADERS)}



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


# ── Worksheet + lecturas cacheadas ───────────────────────────────
def _ws():
    if not timeclock._secrets_present():
        return None, t("Google Sheets is not configured.")
    try:
        return timeclock.get_sheet(FACTURAS_SHEET, tuple(FACTURAS_HEADERS)), None
    except Exception as e:
        logger.warning("invoices: no se pudo abrir la hoja: %s", e)
        return None, f"{t('Could not open sheet')} {FACTURAS_SHEET}: {e}"


@st.cache_data(ttl=120, show_spinner=False)
def _records_cached(libro: str):
    """Registros de FACTURAS_SHEET (por lote, v339)."""
    from core import hojas          # perezoso: evita el ciclo con timeclock
    return hojas.registros(FACTURAS_SHEET, FACTURAS_HEADERS) or []




def _records():
    """Envoltorio: resuelve el libro y delega en la versión cacheada (v378).

    ⚠️ El id del libro va en la CLAVE de caché. Sin él, `st.cache_data` —que se
    comparte por PROCESO— servía al segundo cliente lo que dejó memoizado el
    primero: una fuga de datos entre inquilinos, no un problema de rendimiento.
    """
    return _records_cached(_libro_de(FACTURAS_SHEET))
def _invalidate():
    # ⚠️ v339: además de la caché propia hay que tirar el LOTE compartido
    # (`hojas._lote`). Si no, tras escribir, el dato seguiría saliendo del lote
    # cacheado hasta 120 s y parecería que no se guardó.
    from core import hojas
    hojas.invalidar(FACTURAS_SHEET)
    try:
        _records_cached.clear()
    except Exception:
        pass


# ── Lecturas de dominio ──────────────────────────────────────────
def list_facturas(grupo: str = None, cliente_id: str = None) -> list:
    out = []
    for r in _records():
        if grupo is not None and str(r.get("Group", "")) != str(grupo):
            continue
        if cliente_id is not None and str(r.get("ClientID", "")) != str(cliente_id):
            continue
        out.append(r)
    return out


def get_factura(fid: str) -> dict:
    for r in _records():
        if str(r.get("ID", "")) == str(fid):
            return r
    return {}


def lineas_de(f: dict) -> list:
    try:
        return json.loads(f.get("LinesJSON", "") or "[]")
    except Exception:
        return []


def cobros_de(f: dict) -> list:
    """Historial de cobros [{fecha, monto}] de la factura."""
    try:
        return json.loads(f.get("CollectionsJSON", "") or "[]")
    except Exception:
        return []


def estado_cobro(f: dict) -> str:
    """pendiente / parcial / cobrada / vencida / anulada (derivado de montos+fecha)."""
    if str(f.get("Status", "")).lower() == "anulada":
        return "anulada"
    total, cob = _num(f.get("Total")), _num(f.get("Collected"))
    if total > 0 and cob >= total - 0.005:
        return "cobrada"
    # ⚠️ v345: VENCIDA gana a PARCIAL. Antes `parcial` se comprobaba primero, así que
    # **un abono de $1 sacaba a la factura de «vencida» para siempre**: el indicador
    # rojo del resumen y el `vencido` del P&L solo cuentan las `vencida`, y ese saldo
    # —que es el caso más común, el cliente que paga un anticipo y desaparece— no lo
    # veía nadie. Los tres sitios que suman lo vencido ya restan `Total − Cobrado`,
    # así que cuentan el saldo pendiente, no el total.
    venc = _parse_date(f.get("ExpiryDate"))
    if venc and venc < clock.today():
        return "vencida"
    if cob > 0:
        return "parcial"
    # ⚠️ v469 migro ESTA rama y no las otras cuatro, y eso rompia el chip: la clave de
    # `invoices_ui._EST_FMT` es el valor que devuelve esta funcion, asi que `pending` no
    # se encontraba y la factura salia sin icono ni color, con el texto crudo. Traduccion
    # a medias dentro de la misma funcion, el peor caso (v443/v450). Se revierte en vez de
    # migrar las otras cuatro: las facturas se quedan en espanol de punta a punta — la
    # columna `Invoices.Status`, las 5 comparaciones `== "vencida"` y el mapa de chips —
    # y `(Invoices, Status)` NO esta en la lista blanca de `valores.COLUMNAS`, asi que el
    # dato llega sin canonizar. La pantalla ya lo traduce con `_est_fmt()` y `etiqueta()`.
    return "pendiente"


def facturado_por_proyecto(grupo: str) -> dict:
    """{ProyectoID: importe facturado} sumando las líneas (no cuenta anuladas). v774 · COB-17: una vez por pasada de grupo
    (`core.pasada`): se recorrían y descodificaban TODAS las facturas dos veces por obra."""
    return pasada.memo(("facturado", str(grupo)), lambda: _facturado_por_proyecto(grupo))


def _facturado_por_proyecto(grupo: str) -> dict:
    out = {}
    for f in list_facturas(grupo):
        if str(f.get("Status", "")).lower() == "anulada":
            continue
        for ln in lineas_de(f):
            pid = str(ln.get("proyecto_id", "")).strip()
            if pid:
                out[pid] = out.get(pid, 0.0) + _num(ln.get("importe"))
    return {k: round(v, 2) for k, v in out.items()}


def pendiente_de_facturar(pid: str, grupo: str, prj: dict = None) -> float:
    """Ingreso estimado del proyecto − lo ya facturado (para precargar una factura)."""
    from core import finance as F
    ingreso = F.project_revenue(pid, grupo, prj)["ingreso"]
    ya = facturado_por_proyecto(grupo).get(str(pid), 0.0)
    return round(max(0.0, ingreso - ya), 2)


def ganado_de(rev: dict, p: dict, avance: float) -> float:
    """Lo que vale el trabajo HECHO de una obra: su ingreso (`finance.project_revenue`) con su avance (%).

    v758 · sale de `por_certificar` tal cual para que la barra de dinero (`barra_dinero`) use la MISMA regla: una sola
    definición de lo ganado.
    """
    ingreso = _num(rev["ingreso"])
    modelo = str(rev.get("modelo", ""))
    if modelo == "cotizado":
        # precio CERRADO: se gana con el avance (lo que se factura antes es un adelanto)
        ganado = round(ingreso * avance / 100.0, 2)
    elif modelo == "trabajo":
        # v727 · un trabajo AISLADO se gana entero cuando su cuadrilla lo marca hecho (Done, y luego Closed); antes,
        # facturarlo es un adelanto. No tiene avance por actividades.
        from core import jobs as _J
        ganado = ingreso if _J.estado(p) in (_J.HECHO, _J.CERRADO, _J.ARCHIVADO) else 0.0
    else:
        # ⚠️ v669 · obra POR HORAS (sin cotización): su ingreso ES lo ya trabajado (costo + la ganancia de esas
        # horas), así que está ganado al gastarse; solo la ganancia FIJA va por avance. Ciclo 2: PRJ-0040 con
        # 0.01 h decía «no progress yet… $0.45 in advance», y con avance habría recortado lo trabajado a ingreso × %.
        _fija = _num(rev.get("ganancia_fija"))
        ganado = round(ingreso - _fija * (1 - avance / 100.0), 2)
    return ganado


def precio_cerrado(rev: dict) -> bool:
    """v758 · M3: solo una obra de PRECIO CERRADO (con cotización, o un trabajo con su precio puesto) tiene un total en
    la barra de dinero: el contrato, sin impuesto. Las demás van a costo (por horas, por rubro, con ganancia fija): su
    precio crece con el trabajo, así que se dice lo hecho y lo facturado, sin total («Cost plus · no fixed price»)."""
    m = str(rev.get("modelo", ""))
    return m == "cotizado" or (m == "trabajo" and not rev.get("sin_precio"))


def barra_dinero(pid: str, grupo: str, prj: dict = None) -> dict:
    """La barra de dinero de la cabecera de una obra (v758, #58 del tracker; maqueta D11 en C:\\CopeX\\diseno\\tracker_d11).

    TODO SIN impuesto (M2): el precio es el de `finance.project_revenue` (el Subtotal de la cotización + las variaciones
    aprobadas, o lo trabajado) y lo facturado suma los importes de LÍNEA, también sin impuesto: la misma base que
    `pendiente_de_facturar`, así que la barra y «Not invoiced» no se contradicen nunca.
    `{modelo, cerrado, total, ingreso, facturado, pendiente, ganado, certificable, adelantado, avance, caso,
    pct_facturado, pct_listo, pct_hecho, presupuesto}`:
    - `total`: el precio pactado; `None` a costo (M3). Los anchos van sobre el precio de hoy (`ingreso`): a costo, lo
      trabajado hasta hoy, que es su precio hasta hoy.
    - `caso`: «adelantado» (facturado por delante de lo hecho), «listo» (hecho y sin facturar), «entera» (todo
      facturado), «nada» (nada que facturar aún).
    `{}` sin dinero propio: un trabajo DE una obra (se factura con ella) o una obra cancelada (lo dice la cabecera).
    """
    from core import finance as F
    from core import projects as _P
    p = prj or _P.get_project(pid) or {}
    rev = F.project_revenue(pid, grupo, p)
    modelo = str(rev.get("modelo", ""))
    if modelo in ("trabajo_obra", "cancelada"):
        return {}
    avance = max(0.0, min(100.0, _num(p.get("Progress"))))
    ingreso = round(max(0.0, _num(rev["ingreso"])), 2)
    facturado = round(_num(facturado_por_proyecto(grupo).get(str(pid), 0.0)), 2)
    ganado = round(min(ingreso, max(0.0, ganado_de(rev, p, avance))), 2)
    pendiente = round(max(0.0, ingreso - facturado), 2)
    retenido = min(pendiente, retenido_de(pid, modelo))
    certificable = round(min(pendiente - retenido, max(0.0, ganado - facturado - retenido)), 2)
    adelantado = round(max(0.0, facturado - ganado), 2)
    cerrado = precio_cerrado(rev)

    def _pc(v):
        return round(100.0 * min(max(v, 0.0), ingreso) / ingreso, 1) if ingreso > 0 else 0.0
    # ⚠️ v759 · medido en PRJ-0040 (a costo): $250 facturados y $63.15 trabajados decía «Fully invoiced». A costo el
    # «total» es lo trabajado hasta hoy, así que pasarse es ir POR DELANTE; con precio cerrado, el contrato entero
    # facturado sigue siendo «entera» aunque la obra vaya por detrás (la marca negra lo enseña). Un trabajo SIN precio
    # no tiene valor con que compararse: sigue como antes.
    if not cerrado and not rev.get("sin_precio") and adelantado > 0.5:
        caso = "adelantado"
    elif pendiente <= 0.005 and facturado > 0.005:
        caso = "entera"
    elif certificable > 0.005:
        caso = "listo"
    elif adelantado > 0.5:
        caso = "adelantado"
    elif retenido > 0.005 and pendiente - retenido <= 0.005:
        caso = "retenido"                # v773 · COB-04: solo queda lo que guarda el cliente
    else:
        caso = "nada"
    return {"modelo": modelo, "cerrado": cerrado, "total": ingreso if cerrado else None, "ingreso": ingreso,
            "facturado": facturado, "pendiente": pendiente, "ganado": ganado, "certificable": certificable,
            "adelantado": adelantado, "avance": avance, "caso": caso, "retenido": round(retenido, 2),
            "pct_facturado": _pc(facturado), "pct_listo": _pc(certificable), "pct_hecho": _pc(ganado),
            "presupuesto": round(_num(p.get("Budget")), 2)}


def retenido_de(pid: str, modelo: str = "cotizado") -> float:
    """La RETENCIÓN de la obra que sigue en manos del cliente (v773 · COB-04): es trabajo hecho y sin facturar, pero no se
    factura con una factura normal, sino liberándola al terminar. Contarla como «lista para facturar» ofrecía $5,000 de
    una obra certificada entera; emitida así y liberada después, se cobraba dos veces ($105,000 de $100,000).
    Solo una obra cotizada certifica."""
    if str(modelo) != "cotizado":
        return 0.0
    from core import claims as _CL
    return round(_num(_CL.retenido(pid)["pendiente"]), 2)


def facturas_de_proyecto(grupo: str, pid: str) -> list:
    """Las facturas con alguna línea de esta obra (v758: «Invoiced» de la barra lleva a ellas), anuladas incluidas
    (la tabla dice su estado)."""
    return [f for f in list_facturas(grupo)
            if any(str(ln.get("proyecto_id", "")).strip() == str(pid) for ln in lineas_de(f))]


def por_certificar(pid: str, grupo: str, prj: dict = None) -> dict:
    """Lo que vale el trabajo HECHO frente a lo facturado (v664).

    `{pendiente, avance, ganado, certificable}`: `ganado` = ingreso × avance; `certificable` = lo
    ganado que aún no se facturó. Ciclo 1: la factura nueva proponía el 100 % del contrato con la
    obra al 0 % sin decir que eso es cobrar por adelantado.
    ⚠️ `pendiente` ES `pendiente_de_facturar`: una sola definición de lo que falta por facturar. Y
    el ingreso y lo facturado solo se leen si hay avance que repartir.
    """
    from core import finance as F
    from core import projects as _P
    p = prj or _P.get_project(pid) or {}
    pendiente = round(_num(pendiente_de_facturar(pid, grupo, p)), 2)
    try:
        avance = max(0.0, min(100.0, float(str(p.get("Progress", "") or 0).replace(",", "."))))
    except (TypeError, ValueError):
        avance = 0.0
    ganado = certificable = retenido = 0.0
    modelo = ""
    if pendiente > 0:
        rev = F.project_revenue(pid, grupo, p)
        modelo = str(rev.get("modelo", ""))
        ya = _num(facturado_por_proyecto(grupo).get(str(pid), 0.0))
        ganado = ganado_de(rev, p, avance)            # v758 · la regla, en UN sitio (la usa también la barra de dinero)
        retenido = round(min(pendiente, retenido_de(pid, modelo)), 2)            # v773 · COB-04
        certificable = round(min(pendiente - retenido, max(0.0, ganado - ya - retenido)), 2)
    return {"pendiente": pendiente, "avance": avance, "ganado": ganado, "certificable": certificable,
            "retenido": retenido, "modelo": modelo,
            "adelanto": round(max(0.0, pendiente - certificable - retenido), 2)}


@pasada.en_una
def dinero_por_proyecto(grupo: str, incluir_archivados: bool = True) -> dict:
    """{ProyectoID: por_certificar(...)} de las obras con algo por facturar (v669).

    El Resumen separa lo GANADO y sin facturar (`certificable`) de lo que el contrato aún tiene por delante y no
    se ha ganado (`adelanto`). Ciclo 2: «Work done and not invoiced yet» listaba Darling Park por $79,036 con la
    obra al 0 % — el contrato entero, no el trabajo hecho; la factura nueva ya lo llamaba «in advance».
    ⚠️ Las mismas obras que `pendiente_por_proyecto` (archivadas incluidas: archivar no es no-cobrar, v369).
    """
    from core import projects as _P
    out = {}
    # v727 · y los trabajos AISLADOS (su precio); el de una obra se factura con ella (D3)
    for p in _P.list_projects(grupo=grupo, incluir_archivados=incluir_archivados, incluir_trabajos=True):
        if _P.es_trabajo(p) and str(p.get("ParentID", "")).strip():
            continue
        pid = str(p.get("ID", ""))
        try:
            d = por_certificar(pid, grupo, p)
        except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
            raise
        except Exception as e:
            logger.warning("dinero_por_proyecto %s: %s", pid, e)
            continue
        if d["pendiente"] > 0:
            out[pid] = d
    return out


def es_cotizada(pid: str) -> bool:
    """¿La obra tiene precio cerrado (cotización aceptada)? Solo ahí una VARIACIÓN cambia el precio (v670: en una obra
    por horas el aviso de facturar de más sugería una variación, que no cuenta; allí va la ganancia fija)."""
    try:
        from core import quotes as _Q
        return bool(_Q.cotizacion_de_proyecto(pid))
    except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
        raise
    except Exception as e:
        logger.warning("invoices.es_cotizada %s: %s", pid, e)
        return False


def facturado_de_mas(pid: str, grupo: str, prj: dict = None) -> float:
    """Lo facturado POR ENCIMA del precio de la obra (v669, H29). `pendiente_de_facturar` lo esconde con su
    `max(0, …)`: una línea de más dejaba la obra en «Everything invoiced» sin decir que se pasó."""
    from core import finance as F
    ingreso = _num(F.project_revenue(pid, grupo, prj)["ingreso"])
    ya = _num(facturado_por_proyecto(grupo).get(str(pid), 0.0))
    return round(max(0.0, ya - ingreso), 2)


@pasada.en_una
def pendiente_por_proyecto(grupo: str, incluir_archivados: bool = True, incluir_trabajos: bool = False) -> dict:
    """{ProyectoID: pendiente de facturar} de TODO el grupo, en una pasada (v397).

    Existe para poder mostrar el pendiente en la CARTERA sin llamar a
    `pendiente_de_facturar` una vez por fila — el patrón de `project_hours_bulk`
    (v145) y `gaps_by_group` (v107). Medido antes de ponerlo en la lista (regla
    v142): 16 obras cuestan ~32 ms y **0 llamadas nuevas a Sheets** en un rerun
    normal, porque todo sale de cachés ya vivas; en frío son 2 llamadas.

    ⚠️ Indexado por **ID**, no por nombre: dos obras pueden llamarse igual y un
    mapa por nombre colapsaría una de las dos en silencio (v306).
    ⚠️ Incluye ARCHIVADAS por defecto: archivar no es no-cobrar, y hoy 4 de las 9
    obras con pendiente lo están (v369).
    """
    # ⚠️ Import PEREZOSO: este módulo NO importa `projects` a nivel de módulo (lo
    # haría `projects` → `timeclock` → … y además nadie lo necesitaba hasta ahora).
    # Escribirlo como `P.list_projects` sin más habría sido un NameError (v342).
    from core import projects as _P
    out = {}
    # v727 · `incluir_trabajos`: y los trabajos AISLADOS (su precio − lo facturado); el de una obra no se factura solo
    for p in _P.list_projects(grupo=grupo, incluir_archivados=incluir_archivados, incluir_trabajos=incluir_trabajos):
        pid = str(p.get("ID", ""))
        if _P.es_trabajo(p) and str(p.get("ParentID", "")).strip():
            continue
        try:
            v = pendiente_de_facturar(pid, grupo, p)
        except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
            raise
        except Exception as e:
            logger.warning("pendiente_por_proyecto %s: %s", pid, e)
            v = 0.0
        if v > 0:
            out[pid] = v
    return out


def resumen_cliente(grupo: str, cliente_id: str) -> dict:
    """{facturado, cobrado, pendiente, vencido, n} de un cliente."""
    fac = cob = venc = 0.0
    n = 0
    for f in list_facturas(grupo, cliente_id):
        if str(f.get("Status", "")).lower() == "anulada":
            continue
        n += 1
        fac += _num(f.get("Total"))
        cob += _num(f.get("Collected"))
        if estado_cobro(f) == "vencida":
            venc += _num(f.get("Total")) - _num(f.get("Collected"))
    return {"facturado": round(fac, 2), "cobrado": round(cob, 2),
            "pendiente": round(fac - cob, 2), "vencido": round(venc, 2), "n": n}


# ── Escrituras ───────────────────────────────────────────────────
def _ids_frescos(col: str = "ID") -> list:
    """Los IDs LEÍDOS DE LA HOJA, saltándose la caché.

    ⚠️ v323: `_next_id` leía de `_records()`, que está cacheado **120 s** (TTL
    subido en v290). Si la caché no se invalidó —o se pobló entre la creación y
    la siguiente— el "siguiente" ID sale **repetido**, y en esta app *el ID es la
    identidad*: dos facturas con el mismo ID se pisan. Es ruta de ESCRITURA, así
    que lee fresco, igual que `toolruns._next_id` y `projects._find_row`.
    """
    from core import hojas
    w, err = _ws()
    # ⚠️ v768 · A16 (Codex AFL05/AJL05/AKL05/ALL05): sin la lectura FRESCA no hay ID (`hojas.SinIDs`): ni el «0001»
    # sin hoja o sin leer (salía un ID que YA existe), ni la caché de v581, que puede ir atrasada.
    vals = hojas.valores_para_id(None if err else w)
    if not vals:
        return []
    try:
        i = vals[0].index(col)
    except ValueError:
        # v768 · A16: una hoja SIN la columna del ID no dice qué IDs hay (no es «ninguno»): nada se da de alta
        raise hojas.SinIDs(col) from None
    return [f[i] for f in vals[1:] if len(f) > i]


def _next_id() -> str:
    mx = 0
    for fid in _ids_frescos():
        fid = str(fid)
        if fid.startswith("FAC-"):
            try:
                mx = max(mx, int(fid.split("-")[1]))
            except Exception:
                pass
    # ⚠️ v581 · saltando los IDs que otra hoja aún referencia (la auditoría incluida),
    # igual que los otros generadores desde v427: borrar la fila del ID más alto lo
    # liberaba y el alta siguiente heredaba el historial ajeno.
    # ⚠️ v768 · A16: sin un `except` que dé el ID de respaldo: `siguientes_ids_libres` ya tiene su propia red,
    # y un `max + 1` dado desde un `except` se saltaba la reserva de v654 (lo vigila verif_v768).
    from core import hojas
    return hojas.siguiente_id_libre("FAC-", mx, propia=FACTURAS_SHEET)


def _next_numero(grupo: str) -> int:
    """El número de factura siguiente del grupo, leído FRESCO (v581).

    ⚠️ Salía de `_records()` (la caché de 120 s), así que con la caché atrasada dos
    facturas podían salir con el MISMO número — el que va impreso y el que se manda a
    Xero, que rechaza los repetidos. ⚠️ v768 · A16: si la lectura fresca falla, NINGÚN número (`hojas.SinIDs`),
    tampoco el de la caché, que puede ir atrasada (hasta v767 se caía a ella).
    """
    from core import hojas
    w, _err = _ws()
    # ⚠️ v768 · A16 (Codex AFL05/AJL05/AKL05/ALL05): sin la lectura FRESCA no hay ID (`hojas.SinIDs`): ni el «0001»
    # sin hoja o sin leer (salía un ID que YA existe), ni la caché de v581, que puede ir atrasada.
    recs = hojas.filas_para_id(None if _err else w)
    mx = 0
    for r in recs:
        if str(r.get("Group", "")) == str(grupo):
            try:
                mx = max(mx, int(_num(r.get("Number"))))
            except Exception:
                pass
    return mx + 1


def _con_marca(recs, marca) -> str:
    """El ID de la factura que ya lleva esa `marca` en sus líneas, o "" (v770)."""
    if not marca:
        return ""
    return next((str(r.get("ID", "")) for r in recs or []
                 if any(isinstance(ln, dict) and str(ln.get("marca", "")) == marca for ln in lineas_de(r))), "")


def create_factura(grupo, cliente_id, cliente_nombre, lineas, impuesto_pct=0.0,
                   fecha="", vencimiento="", numero="", nota="", creado_por="", marca="") -> tuple:
    """Crea (emite) una factura. `lineas` = [{concepto, importe, proyecto_id}]. (ok, id|error).

    ⚠️ v770 · COB-02/COB-03: `marca` = la del formulario abierto, o el ID de la certificación que la emite. Va en la 1ª línea
    (como `reclamacion`: sin columna nueva). Si ya hay una factura con esa marca, se devuelve ESA: un reintento tras una
    respuesta perdida (la fila llegó y Google contestó un error) emitía otra, con otro número."""
    w, err = _ws()
    if err:
        return False, err
    lineas = [ln for ln in (lineas or []) if _num(ln.get("importe")) != 0 or str(ln.get("concepto", "")).strip()]
    if not lineas:
        return False, t("The invoice has no lines.")
    # v773 · COB-14: cada línea en CÉNTIMOS al emitirla: 3 × 33.333 salían como 33.33 × 3 con «Subtotal $100.00»
    lineas = [dict(ln, importe=round(_num(ln.get("importe")), 2)) for ln in lineas]
    subtotal = round(sum(ln["importe"] for ln in lineas), 2)
    impuesto = round(subtotal * _num(impuesto_pct) / 100.0, 2)
    total = round(subtotal + impuesto, 2)
    _marca = str(marca or "").strip()
    if _marca:
        lineas = [dict(lineas[0], marca=_marca)] + list(lineas[1:])
    from core import hojas
    # ⚠️ v768 · D3: el NÚMERO de la factura (el impreso, el que va a Xero, que rechaza los repetidos) no tiene reserva
    # como el ID (v654): leído FRESCO y escrito bajo el cerrojo de la hoja, dos facturas a la vez no salen con el mismo.
    with hojas.cerrojo(w):
        try:
            _ya = _con_marca(hojas.filas_para_id(w), _marca) if _marca else ""
            if _ya:
                _invalidate()
                return True, _ya
            fid = _next_id()
            num = str(numero).strip() or f"{_next_numero(grupo):04d}"
        except hojas.SinIDs:                    # v768 · A16: sin leer la hoja no hay ID, y nada se escribe
            return False, hojas.aviso_sin_ids()
        row = [fid, grupo, str(cliente_id or ""), str(cliente_nombre or ""), num,
               str(fecha or clock.today().isoformat()), str(vencimiento or ""),
               json.dumps(lineas, ensure_ascii=False, default=str),
               str(subtotal), str(_num(impuesto_pct)), str(impuesto), str(total),
               "0", "", "emitida", str(nota or ""), str(creado_por or ""),
               clock.now().strftime("%Y-%m-%d %H:%M:%S"), json.dumps([]), "", "", ""]
        try:
            w.append_row(row, value_input_option="RAW")
        except Exception as e:                  # v770 · enseñaba una traza; y a veces la fila SÍ llegó
            logger.warning("invoices.create_factura %s: %s", fid, e)
            _invalidate()
            try:
                if any(str(r.get("ID", "")) == fid for r in hojas.filas_para_id(w)):
                    return True, fid
            except hojas.SinIDs:
                return False, t("It is not sure whether the invoice was saved (no reply from the sheet). Check the list "
                                "before issuing it again: {e}", e=e)
            return False, f"{t('Error saving')}: {e}"
    _invalidate()
    return True, fid


def _find_row(w, fid):
    for i, r in enumerate(columnas.canonizar(w.get_all_records(numericise_ignore=["all"]))):
        if str(r.get("ID", "")) == str(fid):
            return i + 2
    return None


def _fila_fresca(w, fid):
    """(nº de fila, registro) de la factura en una lectura FRESCA de la hoja; (None, {}) si no está.

    v765 · ABL04: lo cobrado de antes salía de la caché de 120 s, así que dos cobros seguidos (dos pestañas, o la
    bandeja y la ficha) partían del mismo saldo y el segundo pisaba al primero. Lanza si la lectura falla: quien
    escribe no sigue con datos viejos."""
    vals = w.get_all_values() or []
    if not vals:
        return None, {}
    cab = [columnas.canon(h) for h in vals[0]]
    if "ID" not in cab:
        return None, {}
    ci = cab.index("ID")
    for n, fila in enumerate(vals[1:], start=2):
        if (fila[ci] if ci < len(fila) else "") == str(fid):
            return n, {h: (fila[k] if k < len(fila) else "") for k, h in enumerate(cab)}
    return None, {}


def registrar_cobro(fid: str, monto, fecha="", marca="") -> tuple:
    """Suma un cobro a la factura (running total, tope = Total).

    v765 · A9: un cobro de 0 o menos no se apunta (AB09: decía «Payment recorded»), una factura ANULADA no se cobra
    (ABL05), una ya cobrada entera tampoco, y el saldo de antes sale de la lectura FRESCA de su fila (ABL04).

    ⚠️ v768 · D3 (Codex ABL03): `marca` = la del formulario (una por cobro que se está apuntando; la pantalla la cambia
    solo cuando sale bien). Si la escritura llegó a la hoja y la respuesta se perdió, la persona ve un error y pulsa
    otra vez: con la misma marca ya escrita, no se suma dos veces. Y la lectura y la escritura van bajo el cerrojo de la
    hoja (`hojas.cerrojo`): dos cobros a la vez en la app no parten del mismo saldo."""
    _m = round(_num(monto), 2)
    if _m <= 0:
        return False, t("A payment has to be more than 0: nothing was recorded.")
    w, err = _ws()
    if err:
        return False, err
    from core import hojas
    _marca = str(marca or "").strip()
    with hojas.cerrojo(w):
        try:
            row, f = _fila_fresca(w, fid)
        except Exception as e:
            return False, str(e)
        if row is None or not f:
            return False, t("Invoice not found.")
        cobros = cobros_de(f)
        if _marca and any(isinstance(c, dict) and str(c.get("marca", "")) == _marca for c in cobros):
            _invalidate()          # v770 · COB-05: sin esto la pantalla seguía con el saldo viejo, y se volvía a meter
            return True, t("That payment was already recorded: it was not added again.")
        if estado_cobro(f) == "anulada":
            return False, t("This invoice is voided: it cannot take payments.")
        prev = _num(f.get("Collected"))
        nuevo = min(_num(f.get("Total")), round(prev + _m, 2))
        real = round(nuevo - prev, 2)                 # lo efectivamente sumado (respeta el tope)
        if real <= 0:
            return False, t("This invoice is already fully collected: nothing was recorded.")
        _fch = str(fecha or clock.today().isoformat())
        cobros.append({"fecha": _fch, "monto": real, **({"marca": _marca} if _marca else {})})
        try:
            w.batch_update([
                {"range": f"{_col_letter(_FCOL['Collected'])}{row}", "values": [[str(nuevo)]]},
                {"range": f"{_col_letter(_FCOL['CollectionDate'])}{row}", "values": [[_fch]]},
                {"range": f"{_col_letter(_FCOL['CollectionsJSON'])}{row}",
                 "values": [[json.dumps(cobros, ensure_ascii=False)]]},
            ], value_input_option="RAW")
        except Exception as e:
            _invalidate()          # v770 · tras un error no se sabe qué quedó: que la pantalla lo lea
            return False, str(e)
    _invalidate()
    if real < _m - 0.005:
        # ⚠️ v773 · COB-13: la pantalla de otra pestaña creía que quedaba más: se guardaban $400 de los $1,000 y decía
        # «Payment recorded.», sin nada que contara los otros $600 que pagó el cliente
        return True, t("Only {r} was left to collect, so {r} was recorded of the {m}: the other {x} is not recorded "
                       "anywhere. If the client paid it, record it on another invoice of theirs or refund it.",
                       r=_dinero(real, True), m=_dinero(_m, True), x=_dinero(_m - real, True))
    return True, t("Payment recorded.")


def marca_cobro() -> str:
    """Una marca nueva para un formulario de cobro (v768 · D3): única, y nada que diga quién ni cuánto."""
    import uuid
    return uuid.uuid4().hex


def sincronizar_cobros(cobrado_xero: dict, cuando: str, bajar=None) -> tuple:
    """Pone el cobrado que dice Xero: 1 lectura FRESCA + 1 escritura. (ok, resultado).

    `cobrado_xero` = {ID de COPEX: {"cobrado": float, "fecha": "YYYY-MM-DD"}}.
    Devuelve `{"cambiadas": [(fid, antes, ahora)], "iguales": [fid], "no_bajadas": [(fid, antes, ahora)]}` — así la
    pantalla puede decir qué se movió, y una segunda pasada no vuelve a apuntar nada.

    ⚠️ v704 · D4 del ciclo 7: NUNCA baja un cobro de COPEX sin confirmar (la 0007 fue a Xero sin sus $10,050 y «Bring
    payments» la habría dejado a $0). Solo baja las facturas de `bajar` (las que la persona confirmó); las demás
    vuelven en `no_bajadas`, para mandar su cobro a Xero o confirmarlo.

    ⚠️ Xero es el que ve el banco, así que MANDA (decisión del usuario): si aquí había
    otra cifra, se sustituye y la pantalla lo avisa. Por eso el llamador solo debe pasar
    facturas que en Xero estén APROBADAS o PAGADAS: una en borrador tiene AmountPaid = 0
    y pondría a cero un cobro real apuntado aquí.

    ⚠️ Lo de antes se lee de la lectura FRESCA de la hoja, no de la caché (v323): decide
    lo que se escribe y el historial al que se añade.
    ⚠️ Una sola escritura para todo el lote: `_find_row` por factura serían N lecturas
    contra el techo de 60/min (v339).
    """
    if not cobrado_xero:
        return True, {"cambiadas": [], "iguales": [], "no_bajadas": []}
    w, err = _ws()
    if err:
        return False, err
    from core import hojas
    with hojas.cerrojo(w):                # v768 · D3: la lectura que encuentra la fila y la escritura, juntas (`hojas.cerrojo`)
        try:
            vals = w.get_all_values() or []
        except Exception as e:
            return False, str(e)
        if not vals:
            return False, t("Invoice not found.")
        cab = [columnas.canon(h) for h in vals[0]]
        for col in ("ID", "Collected", "CollectionDate", "CollectionsJSON"):
            if col not in cab:
                return False, t("The invoices sheet has no Xero columns yet.")
        ci, cc = cab.index("ID"), cab.index("Collected")
        cf, cj = cab.index("CollectionDate"), cab.index("CollectionsJSON")
        res = {"cambiadas": [], "iguales": [], "no_bajadas": []}
        _bajar = {str(x) for x in (bajar or ())}
        rangos = []
        for n, fila in enumerate(vals[1:], start=2):
            fid = fila[ci] if ci < len(fila) else ""
            dato = cobrado_xero.get(fid)
            if not dato:
                continue
            antes = _num(fila[cc] if cc < len(fila) else 0)
            ahora = round(_num(dato.get("cobrado")), 2)
            if abs(ahora - antes) < 0.005:
                res["iguales"].append(fid)
                continue
            if ahora < antes and fid not in _bajar:          # v704 · D4: bajar, solo confirmado
                res["no_bajadas"].append((fid, antes, ahora))
                continue
            fch = str(dato.get("fecha") or cuando)[:10]
            try:
                hist = json.loads(fila[cj] if cj < len(fila) and fila[cj] else "[]")
                if not isinstance(hist, list):
                    raise ValueError
            except Exception:
                hist = []
            # el historial guarda el MOVIMIENTO (puede ser negativo si en Xero se deshizo un
            # pago), con su origen: así se distingue lo que vino de Xero de lo apuntado a mano.
            hist.append({"fecha": fch, "monto": round(ahora - antes, 2), "origen": "xero"})
            rangos += [
                {"range": f"{_col_letter(cc + 1)}{n}", "values": [[str(ahora)]]},
                {"range": f"{_col_letter(cf + 1)}{n}", "values": [[fch]]},
                {"range": f"{_col_letter(cj + 1)}{n}", "values": [[json.dumps(hist, ensure_ascii=False)]]},
            ]
            res["cambiadas"].append((fid, antes, ahora))
        if not rangos:
            return True, res
        try:
            w.batch_update(rangos, value_input_option="RAW")
        except Exception as e:
            return False, str(e)
    _invalidate()
    return True, res


def soltar_xero(fids, quien: str = "") -> tuple:
    """Suelta la factura de Xero de esas facturas, para poder mandarlas otra vez (v773 · XER-03): anulada, borrada o de
    otra organización, se quedaban en «It is already in Xero» sin salida. Quien llama ya comprobó en Xero que no está."""
    antes = {str(f.get("ID", "")): str(f.get("XeroInvoiceID", "") or "") for f in _records()}
    ok, msg = marcar_xero({str(x): "" for x in fids}, "", "")
    if ok:
        for x in fids:
            _rastro(str(x), get_factura(str(x)) or {}, {"XeroInvoiceID": [antes.get(str(x), ""), ""]}, "soltar_xero")
    return ok, msg


def marcar_xero(marcas: dict, cuando: str, tenant: str = "") -> tuple:
    """Apunta el InvoiceID de Xero de varias facturas: 1 lectura FRESCA + 1 escritura.

    `tenant` = la organización a la que fueron (v773 · XER-03: columna `XeroTenantID`): al conectar otra (la real tras la
    de prueba), las que se mandaron a la primera no están en la segunda y se pueden mandar.
    `marcas` = {ID de COPEX: InvoiceID de Xero}. ⚠️ No usa `_find_row` una vez por
    factura: un lote de 50 serían 50 lecturas contra el techo de 60/min (v339).
    ⚠️ La columna se busca por su NOMBRE en la cabecera real de la hoja, no por la
    posición canónica: la migración de cabecera la añade al final, y si una hoja
    vieja no la tuviera todavía se devuelve error en vez de escribir al lado.
    """
    if not marcas:
        return True, ""
    w, err = _ws()
    if err:
        return False, err
    from core import hojas
    with hojas.cerrojo(w):                # v768 · D3: la lectura que encuentra la fila y la escritura, juntas (`hojas.cerrojo`)
        try:
            vals = w.get_all_values() or []
        except Exception as e:
            return False, str(e)
        if not vals:
            return False, t("Invoice not found.")
        cab = [columnas.canon(h) for h in vals[0]]
        if "XeroInvoiceID" not in cab or "XeroSentAt" not in cab or "ID" not in cab:
            return False, t("The invoices sheet has no Xero columns yet.")
        ci, cx, cs = cab.index("ID"), cab.index("XeroInvoiceID"), cab.index("XeroSentAt")
        ct = cab.index("XeroTenantID") if "XeroTenantID" in cab else None
        rangos = []
        for n, fila in enumerate(vals[1:], start=2):
            fid = fila[ci] if ci < len(fila) else ""
            if fid in marcas:
                rangos.append({"range": f"{_col_letter(cx + 1)}{n}", "values": [[str(marcas[fid])]]})
                rangos.append({"range": f"{_col_letter(cs + 1)}{n}", "values": [[str(cuando)]]})
                if ct is not None:
                    rangos.append({"range": f"{_col_letter(ct + 1)}{n}", "values": [[str(tenant)]]})
        if not rangos:
            return False, t("Invoice not found.")
        try:
            w.batch_update(rangos, value_input_option="RAW")
        except Exception as e:
            return False, str(e)
    _invalidate()
    return True, ""


# ── Cobros: quitar uno y qué pasa con lo cobrado al anular (v669) ─────────────────────────
# ⚠️ El historial de cobros NO se borra: se le añade el movimiento contrario con su origen y quién. Así el
# detalle cuenta lo que pasó (cobrado, quitado, devuelto, pasado a otra factura) y `Collected` sigue siendo la
# suma de los movimientos.
QUITADO, DEVUELTO, TRASPASO_SALE, TRASPASO_ENTRA = "removed", "refunded", "moved_out", "moved_in"
DEVOLVER = "devolver"            # destino de lo cobrado al anular: devolvérselo al cliente


def fecha_ultimo_cobro(cobros) -> str:
    """La fecha del último cobro que sigue en pie de ese historial, o "" (v770)."""
    quitados = {c.get("quita") for c in cobros if c.get("origen") == QUITADO}
    vivos = [c for i, c in enumerate(cobros) if c.get("origen") != QUITADO and i not in quitados and _num(c.get("monto")) > 0]
    return str(vivos[-1].get("fecha", "") or "") if vivos else ""


def ultimo_cobro_quitable(f: dict):
    """(índice, cobro) del último cobro apuntado A MANO que aún se puede quitar, o (None, None).

    Solo el ÚLTIMO (un cobro del medio cambiaría la historia que vino detrás) y nunca uno que vino de Xero: lo
    manda el banco (v488) y la próxima sincronización lo volvería a poner."""
    cobros = cobros_de(f)
    quitados = {c.get("quita") for c in cobros if c.get("origen") == QUITADO}
    for i in range(len(cobros) - 1, -1, -1):
        c = cobros[i]
        if c.get("origen") == QUITADO or i in quitados:
            continue                   # ya quitado (y su contrapartida): se mira el anterior
        if _num(c.get("monto")) > 0 and not c.get("origen"):
            return i, c
        return None, None              # lo último es de Xero, una devolución o un traspaso: no se toca
    return None, None


def _dinero(v, escapado: bool = False) -> str:
    """«$3,000.00» con separador de miles (v670: los avisos decían «$3000.00»). Un solo importe por mensaje: dos «$»
    en el mismo markdown abren una fórmula (v309); con varios, `escapado=True` (v773)."""
    return ("\\$" if escapado else "$") + "{:,.2f}".format(round(_num(v), 2))


def _hoy_iso() -> str:
    return clock.today().isoformat()


def quitar_ultimo_cobro(fid: str, quien: str = "", indice=None) -> tuple:
    """Quita el último cobro apuntado a mano (H10, ciclo 2: uno metido por error no tenía arreglo salvo anular la
    factura entera). Queda en el historial como movimiento contrario, y en el rastro de cambios.

    ⚠️ v768 · D3: lo cobrado y el historial salen de la lectura FRESCA de la fila, bajo el cerrojo de la hoja (salían de
    la caché de 120 s: con un cobro apuntado hace un momento en otra pestaña, «Collected» se reescribía sin él). Y
    `indice` = el cobro que la persona vio y confirmó: si ya está quitado (un reintento tras una respuesta perdida), no
    se quita OTRO; si el último ya no es ese, no se toca nada."""
    w, err = _ws()
    if err:
        return False, err
    from core import hojas
    with hojas.cerrojo(w):
        try:
            row, f = _fila_fresca(w, fid)
        except Exception as e:
            return False, str(e)
        if row is None or not f:
            return False, t("Invoice not found.")
        if estado_cobro(f) == "anulada":
            return False, t("A voided invoice has no payments to remove.")
        if indice is not None and any(isinstance(c, dict) and c.get("origen") == QUITADO and c.get("quita") == indice
                                      for c in cobros_de(f)):
            _invalidate()          # v770 · COB-05
            return True, t("That payment was already removed: nothing else was removed.")
        i, c = ultimo_cobro_quitable(f)
        if i is None:
            return False, t("There is no payment recorded by hand to remove.")
        if indice is not None and i != indice:
            return False, t("The payments of this invoice changed since you looked: nothing was removed. Check them "
                            "and try again.")
        monto = round(_num(c.get("monto")), 2)
        prev = _num(f.get("Collected"))
        nuevo = round(max(0.0, prev - monto), 2)
        cobros = cobros_de(f) + [{"fecha": _hoy_iso(), "monto": -monto, "origen": QUITADO, "quita": i,
                                   "por": str(quien or "")}]
        try:
            w.batch_update([
                {"range": f"{_col_letter(_FCOL['Collected'])}{row}", "values": [[str(nuevo)]]},
                # v770 · la fecha del último cobro que QUEDA («» si ninguno): se quedaba la del que se quitó
                {"range": f"{_col_letter(_FCOL['CollectionDate'])}{row}", "values": [[fecha_ultimo_cobro(cobros)]]},
                {"range": f"{_col_letter(_FCOL['CollectionsJSON'])}{row}",
                 "values": [[json.dumps(cobros, ensure_ascii=False)]]},
            ], value_input_option="RAW")
        except Exception as e:
            return False, str(e)
    _invalidate()
    _rastro(fid, f, {"Collected": [prev, nuevo]}, "quitar_cobro")
    return True, t("Payment of {m} removed.", m=_dinero(monto))


def _rastro(fid, f, cambios, accion):
    try:
        from core import auditoria
        auditoria.registrar("factura", fid, cambios, grupo=str(f.get("Group", "")), accion=accion)
    except Exception as e:
        logger.warning("invoices: rastro de %s %s: %s", accion, fid, e)


def destinos_de_cobro(f: dict) -> list:
    """Facturas a las que se puede PASAR lo cobrado de `f` al anularla: mismo grupo y cliente, no anuladas, con
    saldo suficiente para recibirlo entero (lo cobrado no se reparte)."""
    cob = round(_num(f.get("Collected")), 2)
    out = []
    for g in list_facturas(str(f.get("Group", "")), str(f.get("ClientID", ""))):
        if str(g.get("ID", "")) == str(f.get("ID", "")) or estado_cobro(g) == "anulada":
            continue
        if round(_num(g.get("Total")) - _num(g.get("Collected")), 2) + 0.005 >= cob:
            out.append(g)
    return out


def sacar_cobros(fid: str, destino: str, quien: str = "", anular_tambien: bool = False) -> tuple:
    """Lo cobrado de una factura se DEVUELVE al cliente (`destino` = DEVOLVER) o se PASA a otra factura suya
    (`destino` = su ID), en UNA escritura; con `anular_tambien`, además la anula (H20).

    Ciclo 2: anular la 0003 con $3,000 cobrados la sacó de las cuentas y el cobro desapareció con ella — ni
    devuelto ni abonado a nada. Ahora una factura con cobros no se anula sin decir adónde van, y una ya anulada
    con cobros dentro (como la 0003) se puede resolver igual."""
    w, err = _ws()
    if err:
        return False, err
    from core import hojas
    with hojas.cerrojo(w):                # v768 · D3: la lectura que encuentra la fila y la escritura, juntas (`hojas.cerrojo`)
        try:
            vals = w.get_all_values() or []
        except Exception as e:
            return False, str(e)
        if not vals:
            return False, t("Invoice not found.")
        cab = [columnas.canon(h) for h in vals[0]]
        for col in ("ID", "Collected", "CollectionsJSON", "Status", "Total"):
            if col not in cab:
                return False, t("Invoice not found.")
        ci, cc, cj, cs = cab.index("ID"), cab.index("Collected"), cab.index("CollectionsJSON"), cab.index("Status")
        # ⚠️ Lo que se escribe sale de la lectura FRESCA, no de la caché (v323): decide importes y filas.
        frescas = {}
        for n, fila in enumerate(vals[1:], start=2):
            frescas[fila[ci] if ci < len(fila) else ""] = (n, {h: (fila[k] if k < len(fila) else "")
                                                               for k, h in enumerate(cab)})
        filas = {k: v[0] for k, v in frescas.items()}
        f = frescas.get(str(fid), (None, None))[1]
        if not f:
            return False, t("Invoice not found.")
        if not anular_tambien and estado_cobro(f) != "anulada":
            # en una factura VIVA, lo cobrado se corrige quitando el cobro (`quitar_ultimo_cobro`)
            return False, t("Only a voided invoice can have its payments moved or refunded.")
        cob = round(_num(f.get("Collected")), 2)
        if cob <= 0:
            if not anular_tambien:
                return False, t("This invoice has no payments to move.")
            destino = ""
        rangos, cobros = [], cobros_de(f)
        hoy = _hoy_iso()
        msg_dest = ""
        if cob > 0:
            if destino == DEVOLVER:
                cobros.append({"fecha": hoy, "monto": -cob, "origen": DEVUELTO, "por": str(quien or "")})
                msg_dest = t("{m} recorded as refunded to the client.", m=_dinero(cob))
            else:
                g = frescas.get(str(destino), (None, None))[1]
                _ok_g = bool(g) and str(destino) != str(fid) and estado_cobro(g) != "anulada" \
                    and str(g.get("Group", "")) == str(f.get("Group", "")) \
                    and str(g.get("ClientID", "")) == str(f.get("ClientID", "")) \
                    and round(_num(g.get("Total")) - _num(g.get("Collected")), 2) + 0.005 >= cob
                if not _ok_g:
                    return False, t("Choose what happens with the {m} collected: refund it, or move it to another "
                                    "open invoice of this client.", m=_dinero(cob))
                n_g = filas[str(destino)]
                prev_g = round(_num(g.get("Collected")), 2)
                # ⚠️ v773 · XER-05: si la que se anula está en Xero, este dinero ya se apuntó (o se apuntará) allí con
                # ella: en Xero se mueve a mano, y COPEX no lo vuelve a mandar (salía dos veces en el banco)
                _en_x = {"xero": True} if str(f.get("XeroInvoiceID", "") or "").strip() else {}
                hist_g = cobros_de(g) + [{"fecha": hoy, "monto": cob, "origen": TRASPASO_ENTRA,
                                          "de": str(f.get("Number", "")), "por": str(quien or ""), **_en_x}]
                rangos += [{"range": f"{_col_letter(cc + 1)}{n_g}", "values": [[str(round(prev_g + cob, 2))]]},
                           {"range": f"{_col_letter(cj + 1)}{n_g}", "values": [[json.dumps(hist_g, ensure_ascii=False)]]}]
                cobros.append({"fecha": hoy, "monto": -cob, "origen": TRASPASO_SALE, "a": str(g.get("Number", "")),
                               "por": str(quien or "")})
                msg_dest = t("{m} moved to invoice No. {n}.", m=_dinero(cob), n=str(g.get("Number", "")))
            n_f = filas[fid]
            rangos += [{"range": f"{_col_letter(cc + 1)}{n_f}", "values": [["0"]]},
                       {"range": f"{_col_letter(cj + 1)}{n_f}", "values": [[json.dumps(cobros, ensure_ascii=False)]]}]
        if anular_tambien:
            rangos.append({"range": f"{_col_letter(cs + 1)}{filas[fid]}", "values": [["anulada"]]})
        try:
            w.batch_update(rangos, value_input_option="RAW")
        except Exception as e:
            return False, str(e)
    _invalidate()
    if cob > 0:
        _rastro(fid, f, {"Collected": [cob, 0]}, "devolver_cobro" if destino == DEVOLVER else "pasar_cobro")
    partes = ([t("Invoice voided.")] if anular_tambien else []) + ([msg_dest] if msg_dest else [])
    return True, " ".join(partes)


def aviso_xero(f: dict, con_cobros: bool = False) -> str:
    """Lo que hay que hacer en Xero al anular aquí una factura que está allí («» si no está). ⚠️ v773 · XER-05: no se
    decía en ningún sitio, y en Xero seguía por cobrar (se le reclama al cliente y su impuesto se declara)."""
    if not str((f or {}).get("XeroInvoiceID", "") or "").strip():
        return ""
    return t("⚠️ It is also in Xero: void it there too, COPEX does not.") + (
        (" " + t("And move its payments there by hand: COPEX does not send them again.")) if con_cobros else "")


def anular(fid: str, destino_cobros: str = None, quien: str = "", _desde_reclamacion: bool = False) -> tuple:
    """Anula la factura. ⚠️ v669 · Con dinero COBRADO hay que decir adónde va (`destino_cobros`: DEVOLVER o el ID
    de otra factura del cliente): si no, se niega — antes el cobro se quedaba en el limbo (H20).

    ⚠️ v702 · D3 del ciclo 7: la factura de una CERTIFICACIÓN se anula con ella (la certificación deja de contar), y
    solo si es la última de su obra (las siguientes se calcularon encima)."""
    f = get_factura(fid)
    _cids = [] if _desde_reclamacion else sorted({str(ln.get("reclamacion", "")) for ln in lineas_de(f or {})
                                                  if ln.get("reclamacion")})
    if _cids:
        from core import claims as _CL
        for _c in _cids:
            _ok_u, _r = _CL.es_ultima(_c)
            if _r and not _ok_u and str(_r.get("Status", "")) != _CL.ANULADA:
                return False, t("This invoice belongs to claim #{n}, and only the latest claim of a project can be "
                                "cancelled: the ones after it were issued on top of it.", n=_r.get("Number", "?"))
    res = _anular_factura(f, fid, destino_cobros, quien)
    if res[0]:
        _ax = aviso_xero(f, bool(destino_cobros) and round(_num((f or {}).get("Collected")), 2) > 0)
        res = (True, (res[1] + " " + _ax).strip()) if _ax else res
    if res[0] and _cids:
        from core import claims as _CL
        # ⚠️ v742 · se dice lo que PASÓ: «Its claim was cancelled too» salía aunque la certificación siguiera contando
        _no = []
        for _c in _cids:
            _okc, _mc = _CL.anular(_c, _con_factura=False)
            if not _okc:
                _no.append(f"{_c} ({_mc})")
        if _no:
            return True, res[1] + " " + t("⚠️ Its claim was NOT cancelled and still counts: {l}. Cancel it from the "
                                          "project's claims.", l="; ".join(_no))
        return True, res[1] + " " + t("Its claim was cancelled too.")
    return res


def _anular_factura(f, fid: str, destino_cobros: str = None, quien: str = "") -> tuple:
    if f and round(_num(f.get("Collected")), 2) > 0:
        if not destino_cobros:
            return False, t("This invoice has {m} collected: say what happens with that money first (refund it, "
                            "or move it to another invoice of this client).",
                            m=_dinero(_num(f.get("Collected"))))
        return sacar_cobros(fid, destino_cobros, quien, anular_tambien=True)
    w, err = _ws()
    if err:
        return False, err
    from core import hojas
    with hojas.cerrojo(w):
        # ⚠️ v768 · D3: la fila y lo cobrado, de la lectura FRESCA y bajo el cerrojo de la hoja. La `f` de quien llama
        # puede ser de la caché de 120 s: con un cobro apuntado hace un momento, la factura se anulaba con el dinero
        # dentro sin decir adónde iba (lo que v669 impide).
        try:
            row, _ff = _fila_fresca(w, fid)
        except Exception as e:
            return False, str(e)
        if row is None or not _ff:
            return False, t("Invoice not found.")
        if round(_num(_ff.get("Collected")), 2) > 0:
            return False, t("This invoice has {m} collected: say what happens with that money first (refund it, "
                            "or move it to another invoice of this client).",
                            m=_dinero(_num(_ff.get("Collected"))))
        try:
            w.update_cell(row, _FCOL["Status"], "anulada")
        except Exception as e:
            return False, str(e)
    _invalidate()
    return True, t("Invoice voided.")
