"""Órdenes de compra: el dinero COMPROMETIDO, que hasta ahora era invisible (v343).

## Por qué

`expenses` responde «cuánto llevas gastado»: una compra existe cuando hay un recibo.
Pero el material se **encarga** semanas antes de que llegue la factura, así que entre
el pedido y el recibo el proyecto aparece dentro de presupuesto mientras el dinero ya
está comprometido. El administrador se entera del sobrecosto cuando ya no puede hacer
nada — que es exactamente el problema que `cost_projection` resolvió para la mano de
obra en v144.

## Una sola definición de GASTO

⚠️ Una orden **no es** un gasto. Al recibirla se crea la fila en `Gastos`, así que el
costo real sigue teniendo UNA fuente (regla v310: había llegado a haber tres respuestas
a la misma pregunta). Aquí solo vive lo pendiente de recibir.

## El orden de las dos escrituras importa

Recibir = marcar la orden + crear el gasto. Si se creara el gasto primero y fallara el
marcado, la orden seguiría pendiente y al reintentar habría **dos gastos** por la misma
compra: el costo saldría inflado sin que nadie lo vea. Por eso se marca PRIMERO y se
crea el gasto después: si falla lo segundo, el costo queda corto pero la orden queda
marcada `recibida` **sin GastoID**, y la lista de órdenes de la obra lo enseña con un
botón para completarlo (`completar_gasto`). Un hueco visible es mejor que un doble cargo invisible.
"""
import functools
import logging

import streamlit as st

from core import clock, timeclock
from core import columnas
from core import valores
from core.num import col_letter as _col_letter
from core.num import num as _num
from core.num import parse_date as _parse_date

from core.i18n import t
from core.fallos import LecturaFallida, tras_guardar
logger = logging.getLogger(__name__)

SHEET = "PurchaseOrders"
HEADERS = ["ID", "Group", "ProjectID", "Supplier", "Description", "Category",
           "Amount", "Date", "ExpectedDate", "Status", "ExpenseID", "ReceivedDate",
           "Note", "CreatedBy", "Created",
           # v505: QUE actividad espera este material, por su nº de Orden dentro de la
           # obra. ⚠️ AL FINAL (v363) y opcional: una orden sin actividad se comporta
           # exactamente como hasta v504. Se guarda el ORDEN, no el nombre: el nombre
           # se edita y se repite, y `save_activities` ya remapea los órdenes al
           # reordenar (v499), que es el mismo criterio que las predecesoras.
           "ActivityOrder",
           # ⚠️ v764 · A7 (Codex YL04): lo RECIBIDO, apuntado al recibir y ANTES de crear el gasto. Si el gasto no llega a
           # escribirse, «Record the cost now» cargaba lo PEDIDO (no había dónde leer lo recibido). Al final (v363).
           "ReceivedAmount"]

PENDIENTE, RECIBIDA, CANCELADA = "pending", "received", "cancelled"
ESTADOS = (PENDIENTE, RECIBIDA, CANCELADA)

_COL = {h: i + 1 for i, h in enumerate(HEADERS)}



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


def _ws():
    if not timeclock._secrets_present():
        return None
    try:
        return timeclock.get_sheet(SHEET, tuple(HEADERS))
    except Exception as e:
        logger.warning("orders: no se pudo abrir la hoja: %s", e)
        return None


@st.cache_data(ttl=120, show_spinner=False)
def _records_cached(libro: str) -> list:
    """⚠️ SIN cabeceras: `registros(t, cabeceras)` cae a `get_sheet`, que CREA la
    hoja (regla v145). La crea la primera ESCRITURA, no una lectura."""
    from core import hojas                      # perezoso: evita el ciclo con timeclock
    return hojas.registros(SHEET) or []




def _records():
    """Envoltorio: resuelve el libro y delega en la versión cacheada (v378).

    ⚠️ El id del libro va en la CLAVE de caché. Sin él, `st.cache_data` —que se
    comparte por PROCESO— servía al segundo cliente lo que dejó memoizado el
    primero: una fuga de datos entre inquilinos, no un problema de rendimiento.
    """
    return _records_cached(_libro_de(SHEET))
def _invalidate():
    from core import hojas                      # v339: hay que tirar también el LOTE
    hojas.invalidar(SHEET)
    try:
        _records_cached.clear()
    except Exception:
        pass


# ── Lecturas ─────────────────────────────────────────────────────
def list_for(pid, estado=None) -> list:
    out = [r for r in _records() if str(r.get("ProjectID", "")) == str(pid)]
    if estado:
        out = [r for r in out if str(r.get("Status", "")) == estado]
    return sorted(out, key=lambda r: str(r.get("Date", "")), reverse=True)


def igual_reciente(pid, proveedor, valor, descripcion, minutos: int = 15):
    """{id, minutos} de una orden IGUAL (proveedor, importe y descripción) de esta obra, no cancelada, de hace menos
    de `minutos`; o None. v703 · H5 del ciclo 7: un segundo «Record order» creó ORD-00006 idéntica sin aviso."""
    from datetime import datetime
    _n = lambda s: " ".join(str(s or "").lower().split())      # noqa: E731
    for r in list_for(pid):
        ahora = clock.now(r.get("Group"))          # la hora LOCAL del grupo, la de «Created»
        if str(r.get("Status", "")) == CANCELADA:
            continue
        if (_n(r.get("Supplier")) != _n(proveedor) or abs(_num(r.get("Amount")) - _num(valor)) > 0.005
                or _n(r.get("Description")) != _n(descripcion)):
            continue
        _c = str(r.get("Created", "") or "")[:16]
        try:
            _dt = datetime.strptime(_c, "%Y-%m-%d %H:%M")
        except ValueError:
            continue
        _m = (ahora.replace(tzinfo=None) - _dt).total_seconds() / 60.0
        if 0 <= _m <= minutos:
            return {"id": str(r.get("ID", "")), "minutos": max(1, int(round(_m)))}
    return None


def list_group(grupo, estado=None) -> list:
    out = [r for r in _records() if str(r.get("Group", "")) == str(grupo)]
    if estado:
        out = [r for r in out if str(r.get("Status", "")) == estado]
    return sorted(out, key=lambda r: str(r.get("Date", "")), reverse=True)


def comprometido(pid) -> float:
    """Lo pedido y aún no recibido de un proyecto. Solo PENDIENTE cuenta:
    lo recibido ya vive en `Gastos` y lo cancelado no se debe. ⚠️ v774 · GAS-06: lo que costará, sin el GST que se
    recupera, como el recibo en que se convierte al recibirla (`expenses.sin_impuesto`)."""
    from core import expenses as E
    return round(sum(E.sin_impuesto(r.get("Amount"), str(r.get("Group", ""))) for r in list_for(pid, PENDIENTE)), 2)


def comprometido_por_proyecto(grupo) -> dict:
    """{pid: comprometido} en UNA pasada — para las vistas de grupo, que si no
    llamarían a `comprometido()` una vez por proyecto."""
    from core import expenses as E
    out = {}
    for r in _records():
        if str(r.get("Group", "")) != str(grupo) or str(r.get("Status", "")) != PENDIENTE:
            continue
        pid = str(r.get("ProjectID", ""))
        out[pid] = round(out.get(pid, 0.0) + E.sin_impuesto(r.get("Amount"), grupo), 2)
    return out


def atrasadas(grupo) -> list:
    """Pendientes cuya fecha esperada ya pasó: lo que hay que reclamar al proveedor.

    ⚠️ Una orden **sin** fecha esperada nunca sale atrasada — no se puede afirmar
    que llega tarde si nadie dijo cuándo llegaba.
    """
    hoy, out = clock.today(grupo), []
    for r in list_group(grupo, PENDIENTE):
        f = _parse_date(r.get("ExpectedDate"))
        if f and f < hoy:
            out.append({**r, "dias": (hoy - f).days})
    return sorted(out, key=lambda x: -x["dias"])


def bloqueos(pid, grupo=None) -> dict:
    """`{nº de Orden de la actividad: [órdenes que la están bloqueando]}` (v505).

    Solo cuentan las **PENDIENTES**: una recibida ya no bloquea nada y una cancelada
    tampoco. Una orden sin actividad no bloquea a nadie — se pidió material para la obra,
    no para un paso concreto, y afirmar que bloquea «la 3» sería inventárselo.

    ⚠️ `esperada` puede ser None: igual que en `atrasadas`, **no se puede decir que algo
    llega tarde si nadie dijo cuándo llegaba**. Sin fecha, bloquea pero no está atrasada.
    """
    hoy, out = clock.today(grupo), {}
    for r in list_for(pid, PENDIENTE):
        _a = str(r.get("ActivityOrder", "") or "").strip()
        if not _a:
            continue
        # ⚠️ NO se usa `_num` aquí: degrada a 0.0 sin lanzar, así que una celda con
        # basura («tres», un pegote) quedaba ligada a una actividad **fantasma nº 0**
        # —y si alguna obra tuviera un Orden 0, la bloquearía sin motivo—. Aquí hace
        # falta saber si el texto ES un número, no un número a toda costa. Lo cazó el
        # guardián antes de desplegar.
        try:
            k = int(float(_a.replace(",", ".")))
        except (TypeError, ValueError):
            continue
        if k <= 0:
            continue                      # los Ordenes empiezan en 1 (list_activities)
        f = _parse_date(r.get("ExpectedDate"))
        out.setdefault(k, []).append({
            "id": str(r.get("ID", "")), "proveedor": str(r.get("Supplier", "")),
            "descripcion": str(r.get("Description", "")), "esperada": f,
            "tarde": bool(f and f < hoy),
        })
    return out


# ── Escrituras ───────────────────────────────────────────────────
def _next_id() -> str:
    """⚠️ Lee FRESCO, nunca de la caché: un ID sacado de datos de hasta 120 s puede
    salir REPETIDO, y el ID es la identidad (v323)."""
    from core import hojas
    mx = 0
    # ⚠️ v768 · A16 (Codex AFL05/AJL05/AKL05/ALL05): sin la lectura FRESCA no hay ID (`hojas.SinIDs`): ni el «0001»
    # sin hoja o sin leer (salía un ID que YA existe), ni la caché de v581, que puede ir atrasada.
    for r in hojas.filas_para_id(_ws(), SHEET):
        i = str(r.get("ID", ""))
        if i.startswith("ORD-"):
            try:
                mx = max(mx, int(i.split("-")[1]))
            except Exception:
                pass
    # ⚠️ v581 · saltando los IDs que otra hoja aún referencia (la auditoría incluida),
    # igual que los otros generadores desde v427: borrar la fila del ID más alto lo
    # liberaba y el alta siguiente heredaba el historial ajeno.
    # ⚠️ v768 · A16: sin un `except` que dé el ID de respaldo: `siguientes_ids_libres` ya tiene su propia red,
    # y un `max + 1` dado desde un `except` se saltaba la reserva de v654 (lo vigila verif_v768).
    from core import hojas
    return hojas.siguiente_id_libre("ORD-", mx, propia=SHEET, ancho=5)


def crear(pid, grupo, proveedor, valor, descripcion="", categoria="Materials",
          fecha_esperada="", nota="", creado_por="", actividad="") -> tuple:
    # v764 · lo que se rechaza sin la hoja, ANTES de abrirla (abrirla la migra, trampa 59)
    if _num(valor) <= 0:
        return False, t("The order value must be greater than 0.")
    if not str(proveedor).strip():
        return False, t("Enter the supplier.")
    w = _ws()
    if w is None:
        return False, t("Google Sheets is not configured.")
    from core import hojas
    try:
        oid = _next_id()
    except hojas.SinIDs:                    # v768 · A16: sin leer la hoja no hay ID, y nada se escribe
        return False, hojas.aviso_sin_ids()
    try:
        w.append_row([oid, str(grupo), str(pid), str(proveedor).strip(),
                      str(descripcion), str(categoria), str(_num(valor)),
                      clock.now(grupo).strftime("%Y-%m-%d"), str(fecha_esperada or ""),
                      PENDIENTE, "", "", str(nota), str(creado_por),
                      clock.now(grupo).strftime("%Y-%m-%d %H:%M"),
                      str(actividad or ""),           # v505: actividad que la espera
                      ""],                            # v764 · ReceivedAmount
                     value_input_option="RAW")
    except Exception as e:
        return False, f"{t('Error saving the order')}: {e}"
    _invalidate()
    return True, f"{t('Order')} {oid} {t('recorded.')}"


def _fila(w, oid):
    """(nº de fila 1-based, registro) leyendo FRESCO: decidir DÓNDE escribir con
    una caché es como se corrompen los datos (v323)."""
    try:
        recs = valores.canonizar(columnas.canonizar(w.get_all_records(numericise_ignore=["all"])), SHEET)
    except Exception as e:
        logger.warning("orders._fila: %s", e)
        return None, None
    for i, r in enumerate(recs):
        if str(r.get("ID", "")) == str(oid):
            return i + 2, r
    return None, None


def remapear_actividades(pid, mapa) -> int:
    """v772 · PRA-12: el nº de actividad de los pedidos de esa obra, tras renumerar o borrar en el cronograma ({viejo: nuevo o None}).
    El comentario de `HEADERS` daba por hecho que `save_activities` lo hacía, y no lo hacía nadie: el retraso por material señalaba
    a la actividad que había quedado con el número viejo. Lanza si no se puede leer o escribir."""
    if not [r for r in list_for(pid) if str(r.get("ActivityOrder", "") or "").strip()]:
        return 0                                    # lo normal: ningún pedido atado (y ni una llamada de más)
    from core import hojas
    w = _ws()
    if w is None:
        raise RuntimeError("PurchaseOrders")
    with hojas.cerrojo(w):
        lote = []
        for i, r in enumerate(valores.canonizar(columnas.canonizar(w.get_all_records(numericise_ignore=["all"])), SHEET)):
            v = str(r.get("ActivityOrder", "") or "").strip()
            if str(r.get("ProjectID", "")) != str(pid) or not v:
                continue
            k = int(_num(v))
            if k in mapa and mapa[k] != k:
                lote.append({"range": f"{_col_letter(_COL['ActivityOrder'])}{i + 2}", "values": [["" if mapa[k] is None else str(mapa[k])]]})
        if lote:
            w.batch_update(lote, value_input_option="RAW")
    _invalidate()
    return len(lote)


def _set(w, row, campos: dict) -> tuple:
    """Varias columnas de una fila en UNA sola llamada (patrón v80)."""
    lote = [{"range": f"{_col_letter(_COL[k])}{row}", "values": [[str(v)]]}
            for k, v in campos.items() if k in _COL]
    if not lote:
        return True, ""
    try:
        w.batch_update(lote, value_input_option="RAW")
    except Exception as e:
        return False, f"{t('Error updating')}: {e}"
    return True, ""


def valor_recibido(o: dict):
    """Lo que costó de verdad una orden RECIBIDA (el importe de su gasto), o None (v664).

    Ciclo 1: pedida por 1.850 y recibida por 1.910, la línea seguía diciendo «$1,850.00 ·
    received» y los +60 no se veían en ningún sitio de la orden."""
    gid = str((o or {}).get("ExpenseID", "")).strip()
    if not gid:
        return None
    try:
        from core import expenses as _E
        for g in _E._records():
            if str(g.get("ID", "")).strip() == gid:
                return _num(g.get("Amount"))
    except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
        raise
    except Exception as e:
        logger.warning("orders.valor_recibido %s: %s", gid, e)
    return None


def _de_uno_en_uno(fn):
    """La orden queda APARTADA mientras se recibe o se completa (v770, GAS-10): «Receive» se pulsa desde la obra y desde el
    Home, y dos personas en el mismo segundo la cargaban dos veces a la obra."""
    @functools.wraps(fn)
    def envuelta(oid, *a, **k):
        from core import hojas
        w = _ws()
        if w is None:
            return False, t("Google Sheets is not configured.")
        with hojas.en_curso(w, ("recibir", str(oid))) as libre:
            if not libre:
                return False, t("Someone is receiving this order right now: look at it in a moment.")
            return fn(oid, *a, **k)
    return envuelta


@_de_uno_en_uno
def marcar_recibida(oid, valor_real=None, creado_por="") -> tuple:
    """Marca la orden y crea su gasto. En ESTE orden (ver la nota del módulo)."""
    w = _ws()
    if w is None:
        return False, t("Google Sheets is not configured.")
    row, r = _fila(w, oid)
    if row is None:
        return False, t("Order not found.")
    if str(r.get("Status", "")) == RECIBIDA:
        _invalidate()                       # v770 · quien la ve «pending» mira la caché
        if str(r.get("ExpenseID", "")).strip():
            return False, t("That order was already received.")
        return completar_gasto.__wrapped__(oid, creado_por)      # recibida y sin su gasto: se completa, no se recibe otra vez
    if str(r.get("Status", "")) != PENDIENTE:
        return False, t("That order is no longer pending.")
    valor = _num(valor_real) if valor_real not in (None, "") else _num(r.get("Amount"))
    if valor <= 0:
        return False, t("The received value must be greater than 0.")

    ok, err = _set(w, row, {"Status": RECIBIDA,
                            "ReceivedDate": clock.now(r.get("Group")).strftime("%Y-%m-%d"),
                            "ReceivedAmount": valor})                 # v764 · A7: lo recibido, por si el gasto falla
    if not ok:
        return False, err
    _invalidate()

    ok_g, msg_g = _crear_gasto(r, valor, creado_por)
    if ok_g and not str(msg_g).strip():
        # v764 · escrito y sin encontrarlo todavía: la orden queda recibida y sin enlazar, y «Record the cost now» lo
        # enlaza (no lo carga dos veces)
        return True, (f"{t('Order received and charged to the project')} (${valor:,.2f}). "
                      + t("The expense was recorded but not linked to the order yet: «Record the cost now» links it "
                          "(it is not recorded twice)."))
    if not ok_g:
        # ⚠️ La orden queda marcada y SIN GastoID a propósito: la lista de órdenes de la
        # obra lo avisa y se puede completar. Duplicar el gasto sería peor.
        return False, (f"{t('Marked as received, but the expense was NOT recorded')} ({msg_g}). "
                       + t("Complete it from the orders list."))
    _okx, _ = _set(w, row, {"ExpenseID": msg_g})
    _invalidate()
    if not _okx:
        # ⚠️ v742 · el gasto EXISTE: si la orden no lo apunta, «complete it» crearía OTRO (duplicado). Se dice cuál.
        return True, (f"{t('Order received and charged to the project')} (${valor:,.2f}). "
                      + t("The expense {e} was recorded but not linked to the order: «Record the cost now» links "
                          "it (it is not recorded twice).", e=msg_g))
    # v703 · H7 del ciclo 7: con su «$» («(39,000.00)» salía sin él; la familia de v674)
    return True, f"{t('Order received and charged to the project')} (${valor:,.2f})."


def _crear_gasto(r, valor, creado_por="") -> tuple:
    """(ok, id_del_gasto | mensaje de error)."""
    from core import expenses as E
    ok, msg = E.add(str(r.get("ProjectID", "")), str(r.get("Group", "")), valor,
                    categoria=str(r.get("Category", "")) or E.CATEGORIAS[0],   # v487: canonico
                    proveedor=str(r.get("Supplier", "")),
                    # ⚠️ v666 · «Order», no «Orden»: el dato va en inglés, la lengua base (v453); salía «Orden ORD-00001»
                    descripcion=f"Order {r.get('ID','')} · {r.get('Description','')}".strip(" ·"),
                    creado_por=creado_por)
    if not ok:
        return False, msg
    # `E.add` no devuelve el ID, así que se recupera de la hoja recién escrita.
    # ⚠️ v764 · A7 (Codex YL05): el SUYO, por la orden y la obra (`gasto_de_la_orden`). Se cogía el mayor «G-» de TODOS
    # los gastos: con otro gasto creado a la vez, la orden se enlazaba al ajeno.
    # v769 · si ahora no se puede leer, «» = escrito y sin encontrarlo todavía (se enlaza después, no se carga dos veces)
    return True, tras_guardar(gasto_de_la_orden, r, por_defecto="")


def gasto_de_la_orden(r: dict) -> str:
    """v742 · El ID del gasto que `_crear_gasto` escribió para esta orden (misma obra y «Order <ID>» al principio de
    la descripción), o "". Para no cargarla dos veces cuando la orden no llegó a apuntarlo."""
    from core import expenses as E
    oid, pid = str(r.get("ID", "")).strip(), str(r.get("ProjectID", "")).strip()
    if not oid:
        return ""
    try:
        for x in E._records():
            _d = str(x.get("Description", "") or "").strip()
            if (str(x.get("ProjectID", "")).strip() == pid and str(x.get("ID", "")).startswith("G-")
                    and (_d == f"Order {oid}" or _d.startswith(f"Order {oid} ·"))):
                return str(x.get("ID", ""))
    except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
        raise
    except Exception as e:
        logger.warning("orders.gasto_de_la_orden(%s): %s", oid, e)
    return ""


@_de_uno_en_uno
def completar_gasto(oid, creado_por="") -> tuple:
    """Crea el gasto de una orden que quedó `recibida` sin él."""
    w = _ws()
    if w is None:
        return False, t("Google Sheets is not configured.")
    row, r = _fila(w, oid)
    if row is None:
        return False, t("Order not found.")
    if str(r.get("ExpenseID", "")).strip():
        return False, t("That order already has its expense recorded.")
    # ⚠️ v742 · si su gasto YA existe (se escribió y la orden no llegó a apuntarlo), se ENLAZA: crearlo otra vez era
    # un doble cargo. Se reconoce por su descripción («Order ORD-… · …», `_crear_gasto`) en la misma obra.
    from core import expenses as _E
    _E._invalidate()                        # v770 · con los gastos de AHORA: el de hace un momento no estaba en la caché
    _gid = gasto_de_la_orden(r)
    if _gid:
        _okx, _mx = _set(w, row, {"ExpenseID": _gid})
        _invalidate()
        return (True, t("The expense {e} was already recorded: now it is linked to the order.", e=_gid)) if _okx             else (False, _mx)
    # ⚠️ v764 · A7 (Codex YL04): lo RECIBIDO (apuntado al recibir); una orden de antes, sin él, lo pedido
    _rec = _num(r.get("ReceivedAmount"))
    ok, msg = _crear_gasto(r, _rec if _rec > 0 else _num(r.get("Amount")), creado_por)
    if not ok:
        return False, msg
    if not str(msg).strip():
        return False, t("The expense was recorded but could not be found to link it: press «Record the cost now» "
                        "again in a minute (it links it, it is not recorded twice).")
    _okx, _ = _set(w, row, {"ExpenseID": msg})
    _invalidate()
    if not _okx:                    # v742 · como al recibir: el gasto existe, que no se cree otro
        return True, t("Expense recorded, but the expense {e} was not linked to the order: do not record it again.",
                       e=msg)
    return True, t("Expense recorded.")


def cancelar(oid) -> tuple:
    w = _ws()
    if w is None:
        return False, t("Google Sheets is not configured.")
    row, r = _fila(w, oid)
    if row is None:
        return False, t("Order not found.")
    if str(r.get("Status", "")) == RECIBIDA:
        return False, t("Already received: it cannot be cancelled (undo the receipt first if it was a mistake).")
    ok, err = _set(w, row, {"Status": CANCELADA})
    if not ok:
        return False, err
    _invalidate()
    return True, t("Order cancelled.")


def nueva_fecha(oid, fecha) -> tuple:
    """v733 · La NUEVA fecha de entrega que dio el proveedor de una orden PENDIENTE. «Needs you today» decía «Chase»
    y llevaba a la obra, donde no había dónde apuntarla: la orden seguía «4 d late» después de reclamarla. Queda en su
    nota la de antes (dato: inglés, v453). De hoy en adelante: en el pasado volvería a salir atrasada."""
    f = _parse_date(fecha)
    if f is None:
        return False, t("That date could not be read.")
    w = _ws()
    if w is None:
        return False, t("Google Sheets is not configured.")
    row, r = _fila(w, oid)
    if row is None:
        return False, t("Order not found.")
    if str(r.get("Status", "")) != PENDIENTE:
        return False, t("That order is no longer pending.")
    if f < clock.today(r.get("Group")):
        return False, t("The new date cannot be in the past.")
    antes = _parse_date(r.get("ExpectedDate"))
    _l = "New date " + f.strftime("%d/%m/%Y") + (" (was " + antes.strftime("%d/%m/%Y") + ")" if antes else "")
    nota = " · ".join(x for x in (str(r.get("Note", "") or "").strip(), _l) if x)
    ok, err = _set(w, row, {"ExpectedDate": f.isoformat(), "Note": nota[:1000]})
    if not ok:
        return False, err
    _invalidate()
    return True, t("New delivery date: {d}.", d=f.strftime("%d/%m/%Y"))


def reabrir(oid) -> tuple:
    """Una orden CANCELADA vuelve a pendiente (v670, H7 del ciclo 2: cancelar era de un clic y sin vuelta atrás)."""
    w = _ws()
    if w is None:
        return False, t("Google Sheets is not configured.")
    row, r = _fila(w, oid)
    if row is None:
        return False, t("Order not found.")
    if str(r.get("Status", "")) != CANCELADA:
        return False, t("Only a cancelled order can be reopened.")
    ok, err = _set(w, row, {"Status": PENDIENTE})
    if not ok:
        return False, err
    _invalidate()
    return True, t("Order {o} reopened.", o=oid)


def de_un_gasto(gid, grupo=None):
    """La orden cuyo gasto es `gid`, o {} (v670): ese gasto no se borra suelto, se deshace la recepción."""
    gid = str(gid or "").strip()
    if not gid:
        return {}
    for o in _records():
        if str(o.get("ExpenseID", "")).strip() == gid and (grupo is None or str(o.get("Group", "")) == str(grupo)):
            return o
    return {}


def deshacer_recepcion(oid) -> tuple:
    """Una orden RECIBIDA vuelve a pendiente y su gasto se quita (v670, H9 del ciclo 2): es la ÚNICA forma de quitar el
    gasto de una orden — borrarlo suelto dejaba la orden «received» sin costo.

    ⚠️ El orden de las escrituras: primero la orden (pendiente, sin ExpenseID) y luego el gasto. Si fallara lo segundo,
    el gasto queda VISIBLE en Receipts y se dice cuál borrar; al revés, una orden «received» apuntando a un gasto que ya
    no existe no lo diría nadie."""
    w = _ws()
    if w is None:
        return False, t("Google Sheets is not configured.")
    row, r = _fila(w, oid)
    if row is None:
        return False, t("Order not found.")
    if str(r.get("Status", "")) != RECIBIDA:
        return False, t("Only a received order can have its receipt undone.")
    gid = str(r.get("ExpenseID", "")).strip()
    ok, err = _set(w, row, {"Status": PENDIENTE, "ExpenseID": "", "ReceivedDate": "", "ReceivedAmount": ""})
    if not ok:
        return False, err
    _invalidate()
    if gid:
        from core import expenses as E
        ok_e, msg_e = E.delete(gid, de_orden=True)
        if not ok_e:
            return False, t("The order is pending again, but its expense {g} could not be removed ({e}): delete it in "
                            "Receipts.", g=gid, e=msg_e)
    return True, t("Receipt of {o} undone: it is pending again and its cost was taken off the project.", o=oid)
