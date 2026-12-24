"""Cotizaciones: del catálogo al precio que ve el cliente (v353, fase 2).

Cierra por delante el ciclo que ya existía —obra → costo → factura— empezando donde
empieza el dinero de verdad. Estructuralmente es hermana de `invoices`: mismas líneas en
JSON, mismos totales con impuesto, mismo PDF. Lo que cambia es que aquí el precio se
CONSTRUYE (costo + margen) en vez de escribirse a mano.

## ⚠️ La línea guarda su propia copia del precio

Cada línea congela `costo_unit`, `margen_pct` y `precio_total` **en el momento de
cotizar**. NO es una referencia al catálogo. Si mañana sube el costo del riel, la
cotización que mandaste la semana pasada sigue diciendo lo mismo — un documento cuenta lo
que se pactó, no lo que hay hoy. Es el mismo principio del historial de inventario
(v306/v350) y de la nómina.

## El margen manda aquí

Decisión del usuario: el margen se pone **línea a línea** (a un cliente le cobras 20% y a
otro 35% por lo mismo). ⚠️ Al aceptar, el margen efectivo YA NO se copia al proyecto: el
ingreso de una obra cotizada es el **precio pactado**, que `finance.project_revenue` lee de
esta misma cotización (v370). Guardar además un % sería un segundo número diciendo lo
mismo, y bastaría editar uno para que dejaran de coincidir.

## Estados

`borrador → enviada → aceptada | rechazada`, y **vencida** se DERIVA de la fecha de
validez (no se guarda), igual que `invoices.estado_cobro`: un estado calculado no puede
quedarse desactualizado en la hoja.
"""
import functools
import json
import logging
from datetime import timedelta

import streamlit as st

from core import clock, timeclock
from core import columnas
from core import valores
from core.num import col_letter as _col_letter
from core.num import num as _num
from core.num import parse_date as _parse_date

from core.i18n import t, etiqueta as _etq
from core.fallos import LecturaFallida, tras_guardar
logger = logging.getLogger(__name__)

SHEET = "Quotes"
HEADERS = ["ID", "Group", "ClientID", "ClientName", "Number", "Date", "ValidUntil",
           "LinesJSON", "Subtotal", "TaxPct", "Tax", "Total", "MarginPct",
           "Status", "ProjectID", "Version", "Source", "Note", "CreatedBy", "Created",
           # ⚠️ v664 · los datos del PLANO con que se cotizó (los de `plan_data.extraer_todo`):
           # viajan a la obra al aceptar. Ciclo 1: la obra nacía sin ellos y había que subir el
           # plano otra vez (y sin modelo, y con NS = 2). Al final → migra sola.
           "DrawingJSON",
           # v689 · por qué la rechazó el cliente (ciclo 5, H16): `MOTIVOS_RECHAZO` + « — nota». Al final → migra sola.
           "RejectReason"]

BORRADOR, ENVIADA, ACEPTADA, RECHAZADA = "draft", "sent", "accepted", "rejected"
VENCIDA = "vencida"                       # ⚠️ derivado, nunca se guarda
# ⚠️ v689 · derivado, nunca se guarda (ciclo 5, H3): una versión que ya no habla por su trato
SUSTITUIDA = "superseded"
ESTADOS = (BORRADOR, ENVIADA, ACEPTADA, RECHAZADA)
VALIDEZ_DIAS = 30
# v689 · el motivo de un rechazo: la CLAVE se guarda (dato canónico) y la pantalla la traduce
MOTIVOS_RECHAZO = ("price", "timing", "competitor", "scope", "no reply", "other")
# v689 · la campana avisa de una enviada sin respuesta a la que le quedan estos días, o vencida hace estos
AVISO_DIAS_QUEDAN, AVISO_DIAS_VENCIDA = 7, 14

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
        logger.warning("quotes: no se pudo abrir la hoja: %s", e)
        return None


@st.cache_data(ttl=120, show_spinner=False)
def _records_cached(libro: str) -> list:
    """⚠️ SIN cabeceras: con ellas cae a `get_sheet`, que CREA la hoja (regla v145)."""
    from core import hojas
    return hojas.registros(SHEET) or []




def _records():
    """Envoltorio: resuelve el libro y delega en la versión cacheada (v378).

    ⚠️ El id del libro va en la CLAVE de caché. Sin él, `st.cache_data` —que se
    comparte por PROCESO— servía al segundo cliente lo que dejó memoizado el
    primero: una fuga de datos entre inquilinos, no un problema de rendimiento.
    """
    return _records_cached(_libro_de(SHEET))
def _invalidate():
    from core import hojas                 # v339: tirar también el LOTE compartido
    hojas.invalidar(SHEET)
    for fn in (_records_cached, resumen):
        try:
            fn.clear()
        except Exception as e:             # v344: deja rastro, no lo tragues
            logger.warning("quotes._invalidate: no se pudo limpiar %s: %s", fn, e)


# ── Construir las líneas ─────────────────────────────────────────
def margen_de(costo, ganancia) -> float:
    """% de margen que representa ganar `ganancia` sobre `costo`. **La única fórmula.**

    ⚠️ Con costo 0 el margen no existe (no se puede dividir): se devuelve 0 y el precio
    acaba siendo la ganancia a secas. El catálogo ya impide artículos sin costo, así que
    esto solo se da con cantidad 0 — que la pantalla descarta.
    """
    c = _num(costo)
    return round(100.0 * _num(ganancia) / c, 2) if c > 0.005 else 0.0


def linea_de(item: dict, cantidad=1, margen_pct=None, ganancia=None) -> dict:
    """Una línea de cotización a partir de un artículo del catálogo.

    Se puede fijar el precio por **margen %** o por **ganancia en dinero** (v355, que es
    como el usuario lo pide: «pongo lo que quiero ganar y el % sale solo»). Si llegan
    los dos, manda la ganancia — es el dato que la persona escribió.

    ⚠️ v757 · D7 del tracker: un SERVICIO con precio de venta por hora (`SellRate`) sale a horas × ese precio, y el
    margen es consecuencia: el precio de venta lo decidió la empresa en el catálogo, y un margen por defecto lo
    pisaría. Solo una ganancia ESCRITA (la tecleada, o la que conserva `actualizar_precios`) manda sobre él. La
    línea guarda el precio de venta usado (`tarifa_venta`): es parte del SNAPSHOT.

    ⚠️ SNAPSHOT: se copian el costo y el margen, no una referencia. Ver el módulo.
    """
    from core import catalogo as CAT
    cant = _num(cantidad, 0.0)
    costo = CAT.costo_de(item, cant)
    _venta = CAT.tarifa_venta(item)
    _serv = str(item.get("Type", "")) == CAT.SERVICIO
    if ganancia is not None:
        m = margen_de(costo, ganancia)
        precio = round(costo + _num(ganancia), 2)
    elif _venta > 0:
        precio = CAT.precio_venta_de(item, cant)
        m = margen_de(costo, precio - costo)
    else:
        m = _num(margen_pct, 0.0)
        precio = round(costo * (1.0 + m / 100.0), 2)
    return {
        "catalogo_id": str(item.get("ID", "")),
        "tipo": str(item.get("Type", "")),
        "concepto": str(item.get("Name", "")),
        "descripcion": str(item.get("Description", "")),
        "unidad": str(item.get("Unit", "")),
        "cantidad": cant,
        # las horas viajan en la línea: son la base del «cotizado vs real» (fase 3)
        "horas": CAT.horas_de(item, cant),
        "costo_unit": _num(item.get("UnitCost")) if not _serv
                      else round(_num(item.get("EstHours")) * _num(item.get("HourlyRate")), 2),
        "costo_total": costo,
        "margen_pct": m,
        "precio_total": precio,
        # v757 · D7: el precio de venta por hora con que salió (0 = por margen). `actualizar_precios` lo usa
        "tarifa_venta": _venta if (ganancia is None and _venta > 0) else 0.0,
        # ⚠️ v764 · A6d (Codex AO13/AO16/AOL03/AOL04): lo de UNA unidad, SIN redondear, para escalar la cantidad sin
        # arrastrar el redondeo (el costo unitario de 1,33 h × $89,37 es 118,8621: con 118,86, 120 servicios salían
        # 14 263,20 en vez de 14 263,45; y la ganancia, 33,33 → 8,33 → 33,32). Solo se redondea el importe de la línea.
        "costo_unit_x": (_num(item.get("EstHours")) * _num(item.get("HourlyRate"))) if _serv
                        else _num(item.get("UnitCost")),
        "horas_unit": _num(item.get("EstHours")) if _serv else 0.0,
        # ⚠️ v773 · XER-02: con cantidad 0 (la que el plano no dice), la de UNA unidad: con 0.0, al poner después las 10 la
        # línea salía a precio de costo
        "ganancia_unit": ((_num(ganancia) / cant) if ganancia is not None else (precio - costo) / cant)
                         if cant > 0 else (
                             CAT.precio_venta_de(item, 1) - CAT.costo_de(item, 1) if _venta > 0
                             else CAT.costo_de(item, 1) * _num(margen_pct, 0.0) / 100.0),
    }


def recalcular(linea: dict, ganancia=None) -> dict:
    """Reaplica el precio sobre el costo YA CONGELADO (no vuelve al catálogo).

    Con `ganancia` fija el precio por dinero y deriva el % (v355); sin ella, aplica el
    `margen_pct` que la línea ya lleva.
    """
    l = dict(linea)
    costo = _num(l.get("costo_total"))
    if ganancia is not None:
        l["margen_pct"] = margen_de(costo, ganancia)
        l["precio_total"] = round(costo + _num(ganancia), 2)
        # v764 · A6d: lo tecleado es la ganancia de ESTA cantidad; por unidad, sin redondear
        _cq = _num(l.get("cantidad"))
        if _cq > 0:
            l["ganancia_unit"] = _num(ganancia) / _cq
    else:
        l["precio_total"] = round(costo * (1.0 + _num(l.get("margen_pct")) / 100.0), 2)
    # v757 · D7: si el precio ya no es horas × el precio de venta con que salió (alguien tecleó otra ganancia), la
    # línea deja de seguirlo: «Update prices» no le pisará lo tecleado
    _v = _num(l.get("tarifa_venta"))
    if _v > 0 and abs(_num(l.get("precio_total")) - round(_num(l.get("horas")) * _v, 2)) > 0.01:
        l["tarifa_venta"] = 0.0
    return l


def escalar(linea: dict, cantidad, ganancia=None) -> dict:
    """Cambia la cantidad usando el costo unitario **YA CONGELADO** (v356).

    ⚠️ NO vuelve al catálogo. Antes el editor reconstruía la línea desde el artículo, así
    que tocar una celda de un borrador adoptaba en silencio los precios nuevos del
    catálogo — el total cambiaba sin que nadie lo pidiera. Adoptar precios nuevos es
    ahora una decisión explícita (`actualizar_precios`).
    """
    l = dict(linea)
    cant_ant = _num(l.get("cantidad")) or 1.0
    cant = _num(cantidad, 0.0)
    # ⚠️ v764 · A6d: desde lo de UNA unidad SIN redondear (`linea_de` lo guarda); una línea de antes cae a su importe
    # entre su cantidad, que es más fino que el costo unitario ya redondeado. Solo se redondea el importe.
    cu = _num(l.get("costo_unit_x")) if "costo_unit_x" in l else (
        _num(l.get("costo_total")) / cant_ant if _num(l.get("costo_total")) else _num(l.get("costo_unit")))
    hu = _num(l.get("horas_unit")) if "horas_unit" in l else _num(l.get("horas")) / cant_ant
    l["cantidad"] = cant
    l["costo_total"] = round(cu * cant, 2)
    l["horas"] = round(hu * cant, 2)
    l["costo_unit_x"], l["horas_unit"] = cu, hu       # la línea de antes también, a partir de ahora (ida y vuelta)
    if ganancia is None:
        # v703 · D2 del ciclo 7 («Que escale»): cambiar SOLO la cantidad conserva la ganancia POR UNIDAD
        gu = _num(l.get("ganancia_unit")) if "ganancia_unit" in l else ganancia_de(linea) / cant_ant
        l["ganancia_unit"] = gu
        return recalcular(l, ganancia=round(gu * cant, 2)) | {"ganancia_unit": gu}
    return recalcular(l, ganancia=ganancia)


def desactualizadas(c: dict) -> list:
    """Líneas cuyo costo ya no coincide con el catálogo de HOY.

    Devuelve [{i, linea, costo_hoy, item, motivo}]. No cambia nada: solo mira, para que
    la pantalla pueda decirlo en vez de que el usuario lo descubra por el total.
    """
    from core import catalogo as CAT
    out = []
    for i, l in enumerate(lineas_de(c)):
        it = CAT.get_item(l.get("catalogo_id"))
        if not it:
            out.append({"i": i, "linea": l, "item": None, "costo_hoy": None,
                        "motivo": t("no longer in the catalogue")})
            continue
        _q = _num(l.get("cantidad"))
        hoy = CAT.costo_de(it, _q)
        # ⚠️ v764 · A6e: un artículo que cambió de TIPO (producto ↔ servicio) no se «refresca»: su costo se calcula de
        # otra forma y la línea dejaría de ser lo que se cotizó (Codex BEL04: Kit A pasó a «Montaje B», +2,5 h)
        if str(it.get("Type", "")) != str(l.get("tipo", "")):
            out.append({"i": i, "linea": l, "item": it, "costo_hoy": None, "horas_hoy": None, "otro_tipo": True,
                        "motivo": (t("it is a service in the catalogue now") if str(it.get("Type", "")) == CAT.SERVICIO
                                   else t("it is a product in the catalogue now"))})
            continue
        # v757 · D7: una línea que salió del precio de venta también se queda vieja si ESE cambia
        _v0 = _num(l.get("tarifa_venta"))
        _vend = _v0 > 0 and abs(CAT.tarifa_venta(it) - _v0) > 0.005
        # ⚠️ v764 · A6f (Codex AXL04/AX12/BE14): y si cambian las HORAS del servicio (1,5 h → 1,8 h y el borrador
        # seguía con 4,50 h sin avisar: el aviso de v580 miraba el costo)
        _h = CAT.horas_de(it, _q)
        _hcambia = str(it.get("Type", "")) == CAT.SERVICIO and abs(_h - _num(l.get("horas"))) > 0.005
        if abs(hoy - _num(l.get("costo_total"))) > 0.005 or _vend or _hcambia:
            out.append({"i": i, "linea": l, "item": it, "costo_hoy": hoy,
                        "horas_hoy": _h if _hcambia else None, "otro_tipo": False,
                        "motivo": (t("the catalogue now takes {h} h for these {q}", h=f"{_h:g}", q=f"{_q:g}")
                                   if _hcambia else t("changed in the catalogue"))})
    return out


def actualizar_precios(cid) -> tuple:
    """Trae los precios de hoy del catálogo. **Solo en borrador** y bajo petición.

    ⚠️ Conserva la GANANCIA en dinero (v355: es lo que la persona decidió ganar); el
    margen % se recalcula sobre el costo nuevo. Una línea cuyo artículo ya no exista se
    deja intacta y se dice — no se descarta en silencio.
    """
    c = get_cotizacion(cid)
    if not c:
        return False, t("Quote not found.")
    if estado_de(c) != BORRADOR:
        return False, t("Prices can only be updated on a draft. This one was "
                        "already sent: create a new version.")
    des = desactualizadas(c)
    if not des:
        return False, t("Prices are already up to date.")
    lineas = lineas_de(c)
    n, huerf, otro_tipo, nombres, horas = 0, [], [], [], []
    for d in des:
        if not d["item"]:
            huerf.append(str(d["linea"].get("concepto", "")))
            continue
        if d.get("otro_tipo"):
            otro_tipo.append(str(d["linea"].get("concepto", "")))
            continue
        l = lineas[d["i"]]
        # v757 · D7: la que salió del precio de venta (y nadie tocó su ganancia) vuelve a salir del de HOY; las demás
        # conservan la ganancia en dinero (v355)
        from core import catalogo as _CAT
        if _num(l.get("tarifa_venta")) > 0 and _CAT.tarifa_venta(d["item"]) > 0:
            nueva = linea_de(d["item"], _num(l.get("cantidad")))
        else:
            nueva = linea_de(d["item"], _num(l.get("cantidad")), ganancia=ganancia_de(l))
        # ⚠️ v764 · A6e (Codex BEL04): SOLO los importes (y las horas, de las que sale el costo de un servicio). El
        # concepto, la descripción, el tipo y la unidad son los de la línea: lo que se le ofreció al cliente. Lo que
        # cambió en el catálogo se dice.
        for _k in ("concepto", "descripcion", "tipo", "unidad"):
            if _k in l:
                nueva[_k] = l[_k]
        if str(d["item"].get("Name", "")).strip() and str(d["item"].get("Name", "")) != str(l.get("concepto", "")):
            nombres.append(t("«{a}» is called «{b}» in the catalogue", a=str(l.get("concepto", "")),
                             b=str(d["item"].get("Name", ""))))
        if abs(_num(nueva.get("horas")) - _num(l.get("horas"))) > 0.005:
            horas.append(t("«{a}» {h0} h → {h1} h", a=str(l.get("concepto", "")),
                           h0=f"{_num(l.get('horas')):g}", h1=f"{_num(nueva.get('horas')):g}"))
        lineas[d["i"]] = nueva
        n += 1
    if not n:
        _m = [t("No line could be updated.")]
        if otro_tipo:
            _m.append(t("Their type changed in the catalogue (add them again from the catalogue if you want the new "
                        "one): {x}.", x=", ".join(otro_tipo)))
        if huerf:
            _m.append(t("Untouched (no longer in the catalogue)") + ": " + ", ".join(huerf) + ".")
        return False, " ".join(_m)
    ok, msg = guardar_lineas(cid, lineas)
    if not ok:
        return False, msg
    txt = f"{n} " + t("line(s) updated with today's prices.")
    if horas:
        txt += " " + t("Hours: {x}.", x="; ".join(horas))
    if nombres:
        txt += " " + t("The lines keep their names: {x}.", x="; ".join(nombres))
    if otro_tipo:
        txt += " " + t("Untouched, their type changed in the catalogue (add them again from the catalogue if you "
                       "want the new one): {x}.", x=", ".join(otro_tipo))
    if huerf:
        txt += (" " + t("Untouched (no longer in the catalogue)") + ": "
                + ", ".join(huerf) + ".")
    return True, txt


def sin_importe(lineas) -> bool:
    """v764 · A6b (Codex W10/WL05): ¿ninguna línea con importe? Una cotización así no se guarda ni se envía (salía
    guardada y «enviada» a $0.00)."""
    return not any(_num(l.get("precio_total")) > 0.005 and _num(l.get("cantidad")) > 0 for l in lineas or [])



def sin_cantidad(lineas) -> list:
    """Los conceptos de las líneas con cantidad 0 (v773 · XER-02). Una línea sin cantidad se queda en la cotización y para el
    guardado: la decisión del usuario de v509 («la línea entra con cantidad CERO y marcada, nunca omitida: abarataría en
    silencio y se descubre al facturar») solo duraba una pasada, porque el editor descartaba la fila."""
    return [str(l.get("concepto", "") or "—") for l in lineas or [] if _num(l.get("cantidad")) <= 0]


def aviso_sin_cantidad(lineas) -> str:
    _f = sin_cantidad(lineas)
    return (t("Set the quantity of: {l}. (To take a line out, tick «Remove».)", l=", ".join(_f)) if _f else "")


def ganancia_de(linea: dict) -> float:
    """Lo que se gana en esa línea, en dinero. Derivado: no se guarda aparte para que
    no pueda desacompasarse del precio (la lección de los helpers divergentes de v323)."""
    return round(_num(linea.get("precio_total")) - _num(linea.get("costo_total")), 2)


def totales(lineas: list, impuesto_pct=0.0) -> dict:
    """Todo lo que hay que saber de una cotización, en una sola pasada."""
    costo = round(sum(_num(l.get("costo_total")) for l in lineas or []), 2)
    sub = round(sum(_num(l.get("precio_total")) for l in lineas or []), 2)
    imp = round(sub * _num(impuesto_pct) / 100.0, 2)
    horas = round(sum(_num(l.get("horas")) for l in lineas or []), 2)
    return {"costo": costo, "subtotal": sub, "impuesto": imp,
            "total": round(sub + imp, 2), "ganancia": round(sub - costo, 2),
            # margen efectivo de la cotización: es de LECTURA (el precio al cliente sale
            # de la ganancia por línea, v355). No se copia a ningún sitio.
            "margen_pct": round(100.0 * (sub - costo) / costo, 2) if costo > 0 else 0.0,
            "horas": horas}


def con_item(grupo, item_id) -> list:
    """Las cotizaciones del grupo con alguna línea de ese artículo, la más nueva primero
    (v582: la ficha del artículo dice dónde se usa). Cada línea guarda `catalogo_id`."""
    out = []
    for c in list_cotizaciones(grupo):
        if any(str(l.get("catalogo_id", "")) == str(item_id) for l in lineas_de(c)):
            out.append(c)
    return out


def lineas_de(c: dict) -> list:
    try:
        return json.loads(c.get("LinesJSON", "") or "[]")
    except Exception as e:
        logger.warning("quotes: LineasJSON inválido en %s: %s", c.get("ID"), e)
        return []


# ── Lecturas ─────────────────────────────────────────────────────
def estado_de(c: dict) -> str:
    """⚠️ `vencida` se DERIVA de la validez; nunca se guarda (como `estado_cobro`)."""
    est = str(c.get("Status", "") or BORRADOR).lower()
    if est in (ACEPTADA, RECHAZADA):
        return est
    v = _parse_date(c.get("ValidUntil"))
    if est == ENVIADA and v and v < clock.today():
        return VENCIDA
    return est


def list_cotizaciones(grupo=None, cliente_id=None, incluir_rechazadas=True) -> list:
    out = list(_records())
    if grupo:
        out = [c for c in out if str(c.get("Group", "")) == str(grupo)]
    if cliente_id:
        out = [c for c in out if str(c.get("ClientID", "")) == str(cliente_id)]
    if not incluir_rechazadas:
        out = [c for c in out if estado_de(c) != RECHAZADA]
    # v580 · con la misma fecha, la de número (y versión) más alto primero: ordenar solo
    # por fecha dejaba la más NUEVA la última (visto con cuatro del mismo día)
    return sorted(out, key=lambda c: (str(c.get("Date", "")), _num(c.get("Number")),
                                      _num(c.get("Version"), 1)), reverse=True)


def get_cotizacion(cid) -> dict:
    return next((c for c in _records() if str(c.get("ID", "")) == str(cid)), {})


def _ver(c) -> int:
    return int(_num((c or {}).get("Version"), 1)) or 1


def _trato(c) -> tuple:
    """La CLAVE del trato de una cotización: su grupo y su número (todas sus versiones son un trato).
    Sin número (no debería pasar), la cotización es un trato ella sola."""
    _n = str((c or {}).get("Number", "") or "").strip()
    return (str((c or {}).get("Group", "")), _n or "#" + str((c or {}).get("ID", "")))


def representante(versiones) -> dict:
    """La versión que habla por el TRATO (v689, ciclo 5 H3).

    La aceptada más alta si hay alguna (con D1, una variación aceptada sustituye a la anterior); si no, la más
    alta que salió de la oficina; y si todas son borradores, la más alta. Las cifras de Quotes cuentan UN trato
    por número con esta versión: contaban cada versión, y la 0007 sumaba 186.811 «en la calle» con sus v1, v2 y
    v4 viejas, la 0008 salía ganada dos veces y rechazar la v3 de un trato ganado bajaba la conversión."""
    vs = list(versiones or [])
    if not vs:
        return {}
    _ac = [c for c in vs if estado_de(c) == ACEPTADA]
    if _ac:
        return max(_ac, key=_ver)
    _fuera = [c for c in vs if estado_de(c) != BORRADOR]
    return max(_fuera or vs, key=_ver)


def _por_trato(cs) -> dict:
    out = {}
    for c in cs:
        out.setdefault(_trato(c), []).append(c)
    return out


def vistas(cs) -> dict:
    """{ID: el estado que se ENSEÑA} (v689). Un borrador es borrador; la versión que habla por su trato y las
    posteriores a ella (una variación pendiente o rechazada) dicen su estado; las ANTERIORES, «superseded»."""
    out = {}
    for _vs in _por_trato(cs).values():
        rep = representante(_vs)
        for c in _vs:
            e = estado_de(c)
            if (e == BORRADOR or str(c.get("ID", "")) == str(rep.get("ID", ""))
                    or _ver(c) > _ver(rep)):
                out[str(c.get("ID", ""))] = e
            else:
                out[str(c.get("ID", ""))] = SUSTITUIDA
    return out


def vista(c, todas=None) -> str:
    """El estado que se enseña de UNA cotización (v689): mira sus versiones hermanas."""
    if not c:
        return BORRADOR
    _vs = [x for x in (todas if todas is not None else _records()) if _trato(x) == _trato(c)]
    if not any(str(x.get("ID", "")) == str(c.get("ID", "")) for x in _vs):
        _vs.append(c)
    return vistas(_vs).get(str(c.get("ID", "")), estado_de(c))


def renombrar_cliente_borradores(grupo, cliente_id, nombre) -> int:
    """v690 · El nombre nuevo de un cliente en sus cotizaciones en BORRADOR (las enviadas conservan el suyo: son el
    documento que el cliente tiene). Una escritura. Devuelve cuántas cambiaron. ⚠️ v773 · XER-07: LANZA si no puede (devolvía
    0, y `renombrar` decía «Updated: 0» como si no hubiera ninguna)."""
    w = _ws()
    if w is None:
        raise RuntimeError(timeclock.motivo_sin_hoja())
    recs = valores.canonizar(columnas.canonizar(w.get_all_records(numericise_ignore=["all"])), SHEET)
    lote = [{"range": f"{_col_letter(_COL['ClientName'])}{i + 2}", "values": [[str(nombre)]]}
            for i, r in enumerate(recs)
            if str(r.get("Group", "")) == str(grupo) and str(r.get("ClientID", "")) == str(cliente_id)
            and estado_de(r) == BORRADOR and str(r.get("ClientName", "")) != str(nombre)]
    if not lote:
        return 0
    w.batch_update(lote, value_input_option="RAW")
    _invalidate()
    return len(lote)


def version_vigente(c) -> dict:
    """La versión que habla por el trato de `c` (v689): la que cuentan las cifras."""
    return representante([x for x in _records() if _trato(x) == _trato(c)]) if c else {}


def obra_del_trato(c) -> tuple:
    """`(ID de la obra, versión aceptada que la creó o la lleva)` de OTRA versión del mismo trato, o ("", {}) (v689).

    D1 del usuario (ciclo 5): una versión nueva de una cotización ya aceptada es una VARIACIÓN; aceptarla
    actualiza esa obra y nunca crea otra (la 0008 v3 ofrecía «Turn it into a project» con PRJ-0046 viva)."""
    if not c:
        return "", {}
    from core import projects as P
    _hs = sorted((x for x in _records() if _trato(x) == _trato(c) and str(x.get("ID", "")) != str(c.get("ID", ""))
                  and estado_de(x) == ACEPTADA and str(x.get("ProjectID", "") or "").strip()),
                 key=_ver, reverse=True)
    for x in _hs:
        _pid = str(x.get("ProjectID", "")).strip()
        if P.get_project(_pid):
            return _pid, x
    return "", {}


def cotizacion_de_proyecto(pid) -> dict:
    """La cotización ACEPTADA que generó este proyecto, o {} si no nació de una.

    ⚠️ v689 · con una VARIACIÓN aceptada (D1), la de versión más alta: es el precio que vale ahora.

    ⚠️ v370. El enlace existía solo en un sentido: al aceptar, la cotización guarda su
    `ProyectoID` (v354), pero el proyecto no guarda de qué cotización viene. Así que
    `project_revenue` estimaba el ingreso desde el costo **teniendo delante el precio que
    el cliente ya había firmado**. En una obra cuyo valor no está en las horas (un
    delivery, un suministro) eso daba «vale exactamente lo que costó»: PRJ-0016 salía en
    $0 con una cotización aceptada de $2.960.

    No se añade columna al proyecto: se busca sobre `_records()`, que ya está cacheado
    (0 llamadas nuevas a Sheets), y así no hay dos sitios que puedan desincronizarse.
    """
    pid = str(pid or "").strip()
    if not pid:
        return {}
    _acs = [c for c in _records()
            if str(c.get("ProjectID", "")).strip() == pid and estado_de(c) == ACEPTADA]
    return max(_acs, key=_ver) if _acs else {}


@st.cache_data(ttl=120, show_spinner=False)
def resumen(grupo) -> dict:
    """Lo que importa de un cotizador: cuánto hay en la calle y cuánto se gana.

    ⚠️ v689 · por TRATO (un número), con la versión que habla por él (`representante`): por versión, la 0007
    sumaba en la calle sus versiones viejas y la 0008 salía ganada dos veces (ciclo 5, H3). `n` sigue siendo el
    número de cotizaciones de la lista; `sustituidas`, cuántas ya no cuentan."""
    cs = [c for c in _records() if str(c.get("Group", "")) == str(grupo)]
    por_estado, en_calle, ganado = {}, 0.0, 0.0
    for _vs in _por_trato(cs).values():
        rep = representante(_vs)
        e = estado_de(rep)
        por_estado[e] = por_estado.get(e, 0) + 1
        if e in (ENVIADA, VENCIDA):
            en_calle += _num(rep.get("Total"))
        elif e == ACEPTADA:
            ganado += _num(rep.get("Total"))
    decididas = por_estado.get(ACEPTADA, 0) + por_estado.get(RECHAZADA, 0)
    _sus = sum(1 for v in vistas(cs).values() if v == SUSTITUIDA)
    return {"n": len(cs), "por_estado": por_estado, "sustituidas": _sus,
            "en_calle": round(en_calle, 2), "ganado": round(ganado, 2),
            # ⚠️ None, no 0: sin cotizaciones decididas la tasa NO es "0%", es que
            # todavía no se puede calcular (la trampa de v320 con «sin asignar»).
            "conversion": (round(100.0 * por_estado.get(ACEPTADA, 0) / decididas, 1)
                           if decididas else None)}


def seguimiento(grupo) -> list:
    """Los tratos que piden una llamada al cliente (v689, ciclo 5 H21): la versión que habla por el trato está
    enviada y le quedan ≤ `AVISO_DIAS_QUEDAN` días de validez, o venció hace ≤ `AVISO_DIAS_VENCIDA`, sin respuesta.
    [{id, numero, cliente, total, quedan (≥0) | vencida (días)}], lo más urgente primero. Para la campana."""
    hoy = clock.today(grupo)
    cs = [c for c in _records() if str(c.get("Group", "")) == str(grupo)]
    out = []
    for _vs in _por_trato(cs).values():
        rep = representante(_vs)
        e = estado_de(rep)
        _v = _parse_date(rep.get("ValidUntil"))
        if e not in (ENVIADA, VENCIDA) or not _v:
            continue
        _d = (_v - hoy).days
        _base = {"id": str(rep.get("ID", "")), "cliente": str(rep.get("ClientName", "") or ""),
                 "numero": str(rep.get("Number", "")) + (f" v{_ver(rep)}" if _ver(rep) > 1 else ""),
                 "total": _num(rep.get("Total"))}
        if e == ENVIADA and 0 <= _d <= AVISO_DIAS_QUEDAN:
            out.append({**_base, "quedan": _d, "orden": _d})
        elif e == VENCIDA and 0 < -_d <= AVISO_DIAS_VENCIDA:
            out.append({**_base, "vencida": -_d, "orden": -100 + _d})
    return sorted(out, key=lambda x: x["orden"])


def motivo_de(c) -> tuple:
    """`(clave, nota)` del rechazo guardado (v689), o ("", "")."""
    _r = str((c or {}).get("RejectReason", "") or "").strip()
    if not _r:
        return "", ""
    _k, _, _n = _r.partition(" — ")
    return _k.strip(), _n.strip()


def rechazos_por_motivo(grupo) -> dict:
    """{clave: nº de TRATOS perdidos por ese motivo} (v689, H16): solo los tratos rechazados (su representante)."""
    cs = [c for c in _records() if str(c.get("Group", "")) == str(grupo)]
    out = {}
    for _vs in _por_trato(cs).values():
        rep = representante(_vs)
        if estado_de(rep) == RECHAZADA:
            _k = motivo_de(rep)[0] or "unknown"
            out[_k] = out.get(_k, 0) + 1
    return out


# ── Escrituras ───────────────────────────────────────────────────
def _ids_frescos(grupo=None) -> tuple:
    """IDs y números LEÍDOS DE LA HOJA, saltándose la caché: un ID sacado de datos de
    hasta 120 s puede salir REPETIDO, y el ID es la identidad (v323).

    ⚠️ v773 · COB-16: el NÚMERO, solo con las de su empresa (como las facturas): con dos en el mismo libro, la primera
    cotización de la segunda salía con el 0004, y su serie le decía cuánto cotiza la otra."""
    from core import hojas
    # ⚠️ v768 · A16 (Codex AFL05/AJL05/AKL05/ALL05): sin la lectura FRESCA no hay ID (`hojas.SinIDs`): ni el «0001»
    # sin hoja o sin leer (salía un ID que YA existe), ni la caché de v581, que puede ir atrasada.
    recs = hojas.filas_para_id(_ws(), SHEET)
    mx_id = mx_num = 0
    for r in recs:
        i = str(r.get("ID", ""))
        if i.startswith("COT-"):
            try:
                mx_id = max(mx_id, int(i.split("-")[1]))
            except Exception:
                pass
        if grupo is not None and str(r.get("Group", "")) != str(grupo):
            continue
        try:
            mx_num = max(mx_num, int(_num(r.get("Number"))))
        except Exception:
            pass
    return mx_id, mx_num


def _id_libre(mx_id: int) -> str:
    """El COT- siguiente que nadie referencia (v581).

    ⚠️ Visto en cliente1: la auditoría guarda COT-0001…0003 de cotizaciones de prueba
    ya borradas, y con `max + 1` la primera cotización REAL habría sido otra vez la
    COT-0001 — con el historial de cambios de aquellas pegado.
    """
    # ⚠️ v768 · A16: sin un `except` que dé el ID de respaldo: `siguientes_ids_libres` ya tiene su propia red,
    # y un `max + 1` dado desde un `except` se saltaba la reserva de v654 (lo vigila verif_v768).
    from core import hojas
    return hojas.siguiente_id_libre("COT-", mx_id, propia=SHEET)


def _plano_json(plano) -> str:
    """Los datos del plano, como texto para la hoja (v664); "" si no hay o no se pueden guardar."""
    if not plano:
        return ""
    if isinstance(plano, str):
        return plano
    try:
        return json.dumps(plano, ensure_ascii=False, default=str)
    except (TypeError, ValueError):
        return ""


def plano_de(c: dict) -> dict:
    """Los datos del plano con que se cotizó, o {} (v664)."""
    try:
        d = json.loads(str((c or {}).get("DrawingJSON") or "") or "{}")
        return d if isinstance(d, dict) else {}
    except (TypeError, ValueError):
        return {}


def crear(grupo, cliente_id, cliente_nombre, lineas, impuesto_pct=0.0,
          validez=None, nota="", creado_por="", origen="", numero=None,
          version=1, plano=None) -> tuple:
    # ⚠️ v664 · lo que no se puede guardar se rechaza ANTES de abrir la hoja: abrirla migra su
    # cabecera (la columna DrawingJSON), y una petición inválida no tiene por qué escribir nada.
    if not lineas:
        return False, t("Add at least one line to the quote.")
    if sin_cantidad(lineas):                        # v773 · XER-02
        return False, aviso_sin_cantidad(lineas)
    if sin_importe(lineas):                         # v764 · A6b
        return False, t("A quote needs at least one line with an amount.")
    if not str(cliente_nombre or "").strip():
        return False, t("Choose who the quote is for.")
    w = _ws()
    if w is None:
        return False, timeclock.motivo_sin_hoja()   # v510: no mientas, puede ser un 429
    _tot = totales(lineas, impuesto_pct)
    from core import hojas
    # ⚠️ v768 · D3: el NÚMERO de la cotización (y la versión de una nueva, `version=None`) no tiene reserva como el ID
    # (v654): leídos FRESCOS y escritos bajo el cerrojo de la hoja, dos altas a la vez no salen con el mismo número, ni
    # sacar la v2 dos veces a la vez da dos «v2».
    with hojas.cerrojo(w):
        try:
            mx_id, mx_num = _ids_frescos(grupo)
            cid = _id_libre(mx_id)
            if version is None:
                version = _version_siguiente(grupo, numero)
        except hojas.SinIDs:                    # v768 · A16: sin leer la hoja no hay ID, y nada se escribe
            return False, hojas.aviso_sin_ids()
        # v580 · una VERSIÓN nueva conserva el número de la cotización (la «0003 v2»); antes
        # sacaba otro y la v2 de la 0003 salía como «0005 v2»
        num = str(numero) if numero else f"{mx_num + 1:04d}"
        hoy = clock.today(grupo)
        val = validez or (hoy + timedelta(days=VALIDEZ_DIAS))
        try:
            w.append_row([cid, str(grupo), str(cliente_id), str(cliente_nombre), num,
                          hoy.isoformat(), str(val), json.dumps(lineas, ensure_ascii=False),
                          str(_tot["subtotal"]), str(_num(impuesto_pct)), str(_tot["impuesto"]),
                          str(_tot["total"]), str(_tot["margen_pct"]), BORRADOR, "",
                          str(int(_num(version, 1)) or 1),
                          str(origen), str(nota), str(creado_por),
                          clock.now(grupo).strftime("%Y-%m-%d %H:%M"),
                          _plano_json(plano),                          # v664
                          ""],                                         # v689 · RejectReason (H16)
                         value_input_option="RAW")
        except Exception as e:
            return False, f"{t('Error saving the quote')}: {e}"
    _invalidate()
    return True, cid


def _fila(w, cid):
    """(nº de fila, registro) leyendo FRESCO (regla v323)."""
    try:
        recs = valores.canonizar(columnas.canonizar(w.get_all_records(numericise_ignore=["all"])), SHEET)
    except Exception as e:
        logger.warning("quotes._fila: %s", e)
        return None, None
    for i, r in enumerate(recs):
        if str(r.get("ID", "")) == str(cid):
            return i + 2, r
    return None, None


def _set(w, row, campos: dict) -> tuple:
    lote = [{"range": f"{_col_letter(_COL[k])}{row}", "values": [[str(v)]]}
            for k, v in campos.items() if k in _COL]
    if not lote:
        return True, ""
    try:
        w.batch_update(lote, value_input_option="RAW")
    except Exception as e:
        return False, f"{t('Error updating')}: {e}"
    return True, ""


def guardar_lineas(cid, lineas, impuesto_pct=None, nota=None) -> tuple:
    """Reemplaza las líneas y recalcula los totales. Solo en BORRADOR."""
    # ⚠️ v764 · A6b: sin una línea con importe no se guarda (antes de abrir la hoja, trampa 59)
    if sin_cantidad(lineas):                        # v773 · XER-02
        return False, aviso_sin_cantidad(lineas)
    if sin_importe(lineas):
        return False, t("A quote needs at least one line with an amount.")
    w = _ws()
    if w is None:
        return False, timeclock.motivo_sin_hoja()   # v510: no mientas, puede ser un 429
    row, c = _fila(w, cid)
    if row is None:
        return False, t("Quote not found.")
    if estado_de(c) != BORRADOR:
        # ⚠️ Una cotización ya enviada es un documento que el cliente tiene en la mano:
        # cambiarla por debajo es como reescribir una factura emitida. Se saca una
        # versión nueva (`nueva_version`), que además deja rastro de lo que cambió.
        return False, t("This quote is no longer a draft. Create a new version "
                        "to change it.")
    imp = _num(c.get("TaxPct")) if impuesto_pct is None else _num(impuesto_pct)
    _tot = totales(lineas, imp)
    _campos = {
        "LinesJSON": json.dumps(lineas, ensure_ascii=False),
        "Subtotal": _tot["subtotal"], "TaxPct": imp, "Tax": _tot["impuesto"],
        "Total": _tot["total"], "MarginPct": _tot["margen_pct"]}
    # v580 · la nota para el cliente se cambia en el borrador (iba al PDF sin poder verse)
    if nota is not None:
        _campos["Note"] = str(nota)
    ok, err = _set(w, row, _campos)
    if not ok:
        return False, err
    _invalidate()
    return True, t("Quote updated.")


def set_estado(cid, estado, motivo="", nota_motivo="", incluye_variaciones=None) -> tuple:
    """Cambia el estado. v689 · un rechazo guarda su MOTIVO (`MOTIVOS_RECHAZO`, ciclo 5 H16) y volver a «sent» lo
    borra; y ACEPTAR una versión de un trato que ya tiene obra es aceptar una VARIACIÓN (D1): `aceptar_variacion`."""
    if estado not in ESTADOS:
        return False, f"{t('Invalid status')}: {estado}."
    if estado == RECHAZADA and motivo and motivo not in MOTIVOS_RECHAZO:
        return False, f"{t('Invalid reason')}: {motivo}."
    if estado == ACEPTADA:
        _c0 = get_cotizacion(cid)
        if (_c0 and estado_de(_c0) in (ENVIADA, VENCIDA) and not str(_c0.get("ProjectID", "") or "").strip()
                and obra_del_trato(_c0)[0]):
            return aceptar_variacion(cid, incluye_variaciones)
    w = _ws()
    if w is None:
        return False, timeclock.motivo_sin_hoja()   # v510: no mientas, puede ser un 429
    row, c = _fila(w, cid)
    if row is None:
        return False, t("Quote not found.")
    antes = estado_de(c)
    # ⚠️ v764 · A6b: un borrador sin una línea con importe no se envía (Codex W10/WL05: «enviada» a $0.00)
    if estado == ENVIADA and antes == BORRADOR and sin_cantidad(lineas_de(c)):
        return False, aviso_sin_cantidad(lineas_de(c))
    if estado == ENVIADA and antes == BORRADOR and sin_importe(lineas_de(c)):
        return False, t("A quote needs at least one line with an amount.")
    if antes == ACEPTADA and estado != ACEPTADA and str(c.get("ProjectID", "")).strip():
        return False, (t("This quote already created project") + " "
                       + f"{c.get('ProjectID')}: "
                       + t("its status cannot be changed."))
    _campos = {"Status": estado}
    if estado == RECHAZADA:
        _n = " ".join(str(nota_motivo or "").split())
        _campos["RejectReason"] = (str(motivo or "") + (f" — {_n}" if _n else "")).strip()
    elif str(c.get("RejectReason", "") or "").strip():
        _campos["RejectReason"] = ""
    ok, err = _set(w, row, _campos)
    if not ok:
        return False, err
    _invalidate()
    # ⚠️ FUERA del try del guardado y DESPUÉS de invalidar (v342/v344).
    try:
        from core import auditoria
        _aud = {"Status": [antes, estado]}
        if "RejectReason" in _campos:
            _aud["RejectReason"] = [str(c.get("RejectReason", "") or ""), _campos["RejectReason"]]
        auditoria.registrar("cotizacion", cid, _aud, grupo=str(c.get("Group", "")))
    except Exception as e:
        logger.warning("quotes: no se pudo auditar el estado de %s: %s", cid, e)
    return True, t("Quote marked as {e}.", e=_etq(estado))


def extras_aprobados(c) -> list:
    """Las variaciones APROBADAS de la obra de ese trato, que se suman a su precio (v773 · COB-10); [] si no hay obra."""
    from core import claims as _CL
    _pid = obra_del_trato(c)[0] if c else ""
    return _CL.variaciones(_pid, _CL.APROBADA) if _pid else []


def aceptar_variacion(cid, incluye_variaciones=None) -> tuple:
    """Acepta una VERSIÓN de un trato que ya tiene obra (v689, D1 del usuario): la enlaza a esa obra, que pasa a
    valer su precio (`cotizacion_de_proyecto` coge la versión aceptada más alta) y a tener su COSTO cotizado de
    presupuesto (la regla de `aceptar_y_crear_proyecto`). Nunca crea otra obra. Idempotente.

    ⚠️ v773 · COB-10: con extras ya APROBADOS en la obra hay que decir si esta versión los lleva (`incluye_variaciones`):
    si sí, dejan de sumarse. Sin preguntarlo, una v2 de $110,000 «con la puerta extra» dejaba el contrato en $120,000."""
    c = get_cotizacion(cid)
    if not c:
        return False, t("Quote not found.")
    if estado_de(c) not in (ENVIADA, VENCIDA):
        return False, t("Only a sent quote can be accepted.")
    pid, prev = obra_del_trato(c)
    if not pid:
        return False, t("No other version of this quote has a project to update.")
    lineas = lineas_de(c)
    if not lineas:
        return False, t("The quote has no lines.")
    _extras = extras_aprobados(c)
    if _extras and incluye_variaciones is None:
        return False, t("Say first whether this version already includes the {n} approved variation(s) of the project.",
                        n=len(_extras))
    _tot = totales(lineas, _num(c.get("TaxPct")))
    w = _ws()
    if w is None:
        return False, timeclock.motivo_sin_hoja()
    row, _r = _fila(w, cid)
    if row is None:
        return False, t("Quote not found.")
    if str((_r or {}).get("ProjectID", "") or "").strip():        # un 2º toque
        return False, t("This version is already linked to {p}.", p=str(_r.get("ProjectID")))
    ok, err = _set(w, row, {"Status": ACEPTADA, "ProjectID": pid})
    if not ok:
        return False, err
    _invalidate()
    from core import projects as P
    from core import claims as _CL
    _mal_v = ""
    if _extras and incluye_variaciones:
        _ok_v, _res_v = _CL.en_la_cotizacion(pid, True)
        _mal_v = "" if _ok_v else str(_res_v)
    _ok_p, _msg_p = P.update_project(pid, {"Budget": str(_tot["costo"])})   # ⚠️ el COSTO, como al crearla
    if not _ok_p:
        logger.warning("quotes.aceptar_variacion: el presupuesto de %s no se actualizó: %s", pid, _msg_p)
    try:
        from core import auditoria
        auditoria.registrar("cotizacion", cid, {"Status": [estado_de(c), ACEPTADA], "ProjectID": ["", pid]},
                            grupo=str(c.get("Group", "")))
    except Exception as e:
        logger.warning("quotes: no se pudo auditar la variación %s: %s", cid, e)
    _p = tras_guardar(P.get_project, pid) or {}
    _var = tras_guardar(_CL.valor_variaciones, pid) or 0.0
    _msg = t("Version {v} accepted as a variation of v{a}: {p} now goes by its price ({price}) and has its quoted "
             "cost ({cost}) as budget.", v=_ver(c), a=_ver(prev), p=str(_p.get("Name") or pid),
             price=f"${_tot['subtotal']:,.2f}", cost=f"${_tot['costo']:,.2f}")
    if _var:                        # v773 · COB-10: el precio que resulta, dicho
        _msg += " " + t("With the approved variations ({v}), its contract is {c}.", v=f"${_var:,.2f}",
                        c=f"${_tot['subtotal'] + _var:,.2f}")
    if _mal_v:
        _msg += " " + t("⚠️ Its approved variations could not be taken out of the price ({e}): do it in the project, Costs → "
                        "Progress claims → Variations.", e=_mal_v)
    if not _ok_p:
        _msg += " " + t("The project's budget could not be updated: change it in its Data.")
    return True, _msg


def cliente_hoy(c) -> str:
    """El nombre que tiene HOY el cliente de esa cotización (por su ID); si la ficha no se encuentra, el que traía. La v2
    (v767) y la obra o el trabajo que nacen de ella (v773 · XER-12: nacían con el nombre viejo)."""
    try:
        from core import clientes as _CL
        _f = _CL.get_cliente(str(c.get("ClientID", "") or "")) if str(c.get("ClientID", "") or "").strip() else {}
        if _f and str(_f.get("Group", "")) == str(c.get("Group", "")) and str(_f.get("Name", "") or "").strip():
            return str(_f.get("Name"))
    except Exception as e:
        logger.warning("quotes.cliente_hoy(%s): %s", c.get("ID"), e)
    return str(c.get("ClientName", "") or "")


def nueva_version(cid, creado_por="") -> tuple:
    """Clona la cotización como versión siguiente, en borrador.

    El cliente pide cambios y sale la v2. La anterior **se conserva**: es el documento
    que llegó a mandarse.
    """
    c = get_cotizacion(cid)
    if not c:
        return False, t("Quote not found.")
    # ⚠️ v767 · Codex AKL04: la v2 es un documento NUEVO: lleva el nombre del cliente de hoy (por su ID), no el que
    # tenía cuando se mandó la v1.
    _cli = cliente_hoy(c)
    # ⚠️ v768 · D3: la versión la calcula `crear` (`version=None`), bajo el cerrojo de la hoja con el alta: sacar la v2
    # dos veces a la vez daba dos «v2». Y sin leer la hoja, `crear` contesta `aviso_sin_ids` (A16).
    ok, nuevo = crear(c.get("Group"), c.get("ClientID"), _cli,
                      lineas_de(c), _num(c.get("TaxPct")),
                      nota=str(c.get("Note", "")), creado_por=creado_por,
                      origen=str(c.get("ID", "")), numero=str(c.get("Number", "")) or None,
                      version=None,
                      plano=str(c.get("DrawingJSON") or ""))         # v664: el plano sigue con ella
    if not ok:
        return False, nuevo
    return True, nuevo


def _version_siguiente(grupo, numero) -> int:
    """La versión que le toca a una cotización nueva de ese NÚMERO (v580): la más alta que
    exista + 1, leída FRESCA — sacar la v2 dos veces de la v1 daría dos «v2»."""
    from core import hojas
    mx = 1
    if not str(numero or "").strip():
        return mx + 1
    # ⚠️ v768 · A16: sin la lectura FRESCA no hay versión (`hojas.SinIDs`): devolvía la 2 aunque la v2 ya existiera.
    recs = hojas.filas_para_id(_ws(), SHEET)
    for r in recs:
        if str(r.get("Group", "")) == str(grupo) and str(r.get("Number", "")) == str(numero):
            mx = max(mx, int(_num(r.get("Version"), 1)))
    return mx + 1


def proyecto_perdido(c: dict) -> bool:
    """¿La cotización apunta a una obra que YA NO EXISTE? (v580) Pasa si se borra la obra
    que nació de ella: la cotización se quedaba «aceptada», atada a nada y sin poder
    cambiar de estado (`set_estado` lo impide mientras haya obra)."""
    pid = str(c.get("ProjectID", "") or "").strip()
    if not pid:
        return False
    from core import projects as P
    return not P.get_project(pid)


def desvincular_proyecto(cid) -> tuple:
    """Suelta la obra de una cotización, SOLO si esa obra ya no existe (v580)."""
    w = _ws()
    if w is None:
        return False, timeclock.motivo_sin_hoja()
    row, c = _fila(w, cid)
    if row is None:
        return False, t("Quote not found.")
    if not proyecto_perdido(c):
        return False, t("That project still exists: it cannot be unlinked.")
    antes = str(c.get("ProjectID", ""))
    ok, err = _set(w, row, {"ProjectID": ""})
    if not ok:
        return False, err
    _invalidate()
    try:
        from core import auditoria
        auditoria.registrar("cotizacion", cid, {"ProjectID": [antes, ""]},
                            grupo=str(c.get("Group", "")))
    except Exception as e:
        logger.warning("quotes: no se pudo auditar la desvinculación de %s: %s", cid, e)
    return True, t("Project {p} unlinked from the quote.", p=antes)


# ── Fase 3: ganarla y comparar contra lo real (v354) ─────────────
def _una_vez(fn):
    """La cotización queda APARTADA mientras se convierte, y su fila se relee antes de crear nada (v770, XER-10).

    ⚠️ Crear la obra son varias escrituras: dos personas pulsando «Create the project» con segundos de diferencia pasaban las
    dos la comprobación (de la caché) y salían dos obras; la cotización apuntaba a la última y la otra se quedaba sin ella."""
    @functools.wraps(fn)
    def envuelta(cid, *a, **k):
        from core import hojas
        w = _ws()
        if w is None:
            return False, timeclock.motivo_sin_hoja()
        with hojas.en_curso(w, ("convertir", str(cid))) as libre:
            if not libre:
                return False, t("Someone is creating the project of this quote right now: look at the quote in a moment.")
            row, r = _fila(w, cid)
            if row is None:
                return False, t("Quote not found.")
            if str((r or {}).get("ProjectID", "") or "").strip():
                _invalidate()                 # la pantalla la creía sin obra
                return False, t("This quote already created project") + f" {r.get('ProjectID')}."
            return fn(cid, *a, **k)
    return envuelta


@_una_vez
def aceptar_y_crear_proyecto(cid, nombre="", tipo="Installation", fecha_inicio=None,
                             ns=0, ubicacion="", creado_por="",
                             condicionales=(), fecha_fin=None) -> tuple:
    """Acepta la cotización y da de alta el proyecto con lo que ya se pactó.

    ⚠️ **El presupuesto del proyecto es el COSTO cotizado, no el precio de venta.**
    `expenses.project_cost` compara `Presupuesto` contra compras + mano de obra, o sea
    contra el costo. Si aquí se pusiera el precio al cliente, la alerta de «sobre
    presupuesto» solo saltaría cuando ya estuvieras perdiendo dinero, en vez de cuando
    te estás comiendo el margen — que es cuando aún se puede reaccionar (la lección de
    v144 con la proyección).

    ⚠️ **Idempotente**: si la cotización ya generó un proyecto, no crea otro. Un doble
    clic no puede duplicar una obra.

    ⚠️ v587 · Las MISMAS reglas que el alta normal: un tipo con plan necesita NS (≥ 2) y
    la respuesta tracción/hidráulico si lleva desmontaje; uno sin plan, su `fecha_fin`.
    Antes una instalación con NS 0 nacía SIN plan (sus partes no se leen) y un desmontaje
    sin la demolición en el plan. Se comprueba aquí y no solo en la pantalla.
    """
    c = get_cotizacion(cid)
    if not c:
        return False, t("Quote not found.")
    if str(c.get("ProjectID", "")).strip():
        return False, (t("This quote already created project")
                       + f" {c.get('ProjectID')}.")
    # ⚠️ v689 · otra versión de este trato ya tiene obra (D1): una segunda obra para el mismo trabajo no
    _pid_t = obra_del_trato(c)[0]
    if _pid_t:
        return False, t("This project already exists: {p}. Accepting this version updates it instead.", p=_pid_t)
    lineas = lineas_de(c)
    if not lineas:
        return False, t("The quote has no lines.")
    _tot = totales(lineas, _num(c.get("TaxPct")))

    from core import projects as P
    from core import schedule as S
    # ⚠️ v580 · el tipo, CANÓNICO: el formulario mandaba «Instalación» (el valor viejo) y
    # `genera_cronograma` solo conoce «Installation» — una instalación nacida de una
    # cotización salía SIN cronograma (una actividad «Execution»; PRJ-0024 en producción,
    # el fallo de v454 por otro camino).
    tipo = valores.canon(tipo)
    ini = fecha_inicio or clock.today(c.get("Group"))
    if P.genera_cronograma(tipo):
        if _num(ns) < 2:
            return False, t("The number of stops (NS) is needed: it sets the schedule.")
        from core import stages as _ST
        _faltan = _ST.falta_por_decidir(tipo, condicionales)
        if _faltan:
            return False, t("Answer this first: {q}",
                            q=" · ".join(t(p["pregunta"]) for p in _faltan))
    elif fecha_fin is not None and fecha_fin < ini:
        return False, t("The finish date is before the start date.")
    acts, fin, plan_json = None, "", ""
    # Solo la instalación tiene cronograma estándar (regla v306): a un delivery o un
    # ripout se le inventarían 11 actividades y ensuciarían avance, SPI y el radar.
    # ⚠️ Antes comparaba el LITERAL "Installation" en vez de la constante: dos
    # definiciones de la misma regla, y por ahí es por donde v454 se quedó sin
    # cronograma. Ahora delega en `projects.genera_cronograma`, igual que el alta.
    if P.genera_cronograma(tipo):
        # v512: el cronograma sale del CATÁLOGO de etapas, no de `PHASES`. Son las
        # 14 etapas (18 con desmontaje) y su avance ya no se teclea: se calcula desde
        # las actividades de abajo.
        _filas = S.filas_de_etapas(tipo, int(_num(ns)), condicionales)
        from core import dias_empresa
        sch = S.build_schedule(int(_num(ns)), ini, {}, custom_rows=_filas,
                               cal=dias_empresa.calendario(str(c.get("Group", "")), ini))      # v785 · sin festivos ni cierres
        acts, fin = sch["activities"], sch["fecha_fin"].isoformat()
        plan_json = P.plan_nuevo(tipo, condicionales)
    else:
        # ⚠️ …pero NO con CERO actividades. El avance es Σ(peso·avance)/Σpeso sobre las
        # actividades, así que sin ninguna la obra se queda clavada en 0% para siempre,
        # el campo no tiene dónde reportar y el bloque «cotizado vs real» de esta misma
        # cotización nunca puede pintar su titular (depende del avance).
        # La regla es de v306 y el alta MANUAL sí la aplicaba; este camino se quedó sin
        # ella — media unificación, el patrón de v419. Con UNA actividad la obra avanza
        # 0→100 sin fingir un plan de obra que nadie ha hecho.
        # v587 · con su fecha de fin, como el alta normal (salía sin ella: PRJ-0033).
        _ff = fecha_fin or ini
        acts = [{"nombre": "Execution", "duracion": max(1, (_ff - ini).days + 1), "peso": 1}]
        fin = _ff.isoformat()

    _pl = plano_de(c)                                   # v664: el plano con que se cotizó
    ok, res = P.create_project(
        c.get("Group"), str(nombre).strip() or f"{c.get('ClientName','')} — No. {c.get('Number','')}",
        cliente=cliente_hoy(c), cliente_id=str(c.get("ClientID", "")),      # v773 · XER-12: con su nombre de hoy
        modelo=str(_pl.get("modelo") or ""),
        ubicacion=str(ubicacion), ns=int(_num(ns)), fecha_inicio=ini.isoformat(),
        fecha_fin_est=fin, activities=acts,
        presupuesto=str(_tot["costo"]),          # ⚠️ el COSTO (ver arriba)
        # ⚠️ Aquí se escribía `margen_mo` (el modelo viejo). Ya no: el ingreso de una obra
        # cotizada es el PRECIO PACTADO (v370), que `project_revenue` lee de la propia
        # cotización. Guardar además un % sería un segundo número diciendo lo mismo, y de
        # los dos saldría una cifra distinta en cuanto uno se editara.
        tipo=str(tipo), creado_por=creado_por, stage_plan=plan_json)
    if not ok:
        return False, f"{t('Could not create the project')}: {res}"
    if _pl:
        # ⚠️ v664 · los datos del plano pasan a la obra: con ellos las 5 herramientas no piden el
        # PDF. Best-effort: la obra ya existe; si esto fallara se sube el plano en Files, como antes.
        try:
            from core import plan_data as _PD
            _PD.guardar(res, _pl)
        except Exception as e:
            logger.warning("quotes: el plano de %s no pasó a %s: %s", cid, res, e)

    w = _ws()
    row, _r = _fila(w, cid)
    # ⚠️ v742 · el `_set` también puede fallar: la cotización seguía «sin obra» y otro clic creaba OTRA obra
    _okl = row is not None and _set(w, row, {"Status": ACEPTADA, "ProjectID": res})[0]
    if _okl:
        _invalidate()
    else:
        # el proyecto ya existe: decirlo, no fingir que no pasó nada
        return False, (f"{t('Project')} {res} "
                       + t("was created, but it could not be linked to the "
                           "quote. Link it by hand."))
    try:
        from core import auditoria
        auditoria.registrar("cotizacion", cid,
                            {"Status": [estado_de(c), ACEPTADA], "ProjectID": ["", res]},
                            grupo=str(c.get("Group", "")))
    except Exception as e:
        # Aceptar una cotización CREA el proyecto: si el apunte se pierde sin log,
        # no queda constancia de quién convirtió esa venta en obra.
        logger.warning("quotes: no se pudo auditar la aceptación de %s: %s", cid, e)
    return True, res


@_una_vez
def aceptar_y_crear_trabajo(cid, tipo_id, titulo, ubicacion="", creado_por="") -> tuple:
    """v727 · E2: la cotización aceptada pasa a un TRABAJO (JOB-####) AISLADO, que se factura solo, a su precio.

    El precio, el de la cotización (sin impuesto); el coste cotizado y las horas de sus líneas van con él
    (`JobJSON.precio`, «origen quote»: lo que ya llevaba JOB-0003, convertido en v726) y la cotización apunta al
    trabajo. Lo que se haga de más en una obra en curso es una VARIACIÓN de esa obra, no un trabajo. Las mismas
    protecciones que `aceptar_y_crear_proyecto`: idempotente y una sola obra/trabajo por trato.
    """
    c = get_cotizacion(cid)
    if not c:
        return False, t("Quote not found.")
    if str(c.get("ProjectID", "")).strip():
        return False, (t("This quote already created project") + f" {c.get('ProjectID')}.")
    _pid_t = obra_del_trato(c)[0]
    if _pid_t:
        return False, t("This project already exists: {p}. Accepting this version updates it instead.", p=_pid_t)
    lineas = lineas_de(c)
    if not lineas:
        return False, t("The quote has no lines.")
    _tot = totales(lineas, _num(c.get("TaxPct")))
    from core import jobs as J
    precio = {"origen": "quote", "cotizacion": str(cid), "numero": str(c.get("Number", "")),
              "precio": round(_num(_tot["subtotal"]), 2), "costo": round(_num(_tot["costo"]), 2),
              "horas": round(sum(_num(li.get("horas")) for li in lineas), 2)}
    ok, res = J.crear(str(c.get("Group", "")), tipo_id,
                      str(titulo).strip() or f"{c.get('ClientName', '')} — No. {c.get('Number', '')}",
                      cliente=cliente_hoy(c), cliente_id=str(c.get("ClientID", "")),
                      direccion=str(ubicacion or ""), precio=precio, creado_por=creado_por)
    if not ok:
        return False, res
    w = _ws()
    row, _r = _fila(w, cid)
    # ⚠️ v742 · también si el `_set` falla (otro clic creaba otro trabajo)
    if row is None or not _set(w, row, {"Status": ACEPTADA, "ProjectID": res})[0]:
        return False, (t("Job {j} was created, but it could not be linked to the quote. Link it by hand.", j=res))
    _invalidate()
    try:
        from core import auditoria
        auditoria.registrar("cotizacion", cid, {"Status": [estado_de(c), ACEPTADA], "ProjectID": ["", res]},
                            grupo=str(c.get("Group", "")))
    except Exception as e:
        logger.warning("quotes: no se pudo auditar la aceptación de %s (trabajo): %s", cid, e)
    return True, res


def comparacion(cid) -> dict:
    """Cotizado contra real. Lo que convierte el cotizador en herramienta de gestión.

    Devuelve {} si la cotización aún no generó proyecto: sin obra no hay con qué
    comparar, y devolver ceros sería fingir un dato (la trampa de v320).
    """
    c = get_cotizacion(cid)
    pid = str((c or {}).get("ProjectID", "")).strip()
    if not pid:
        return {}
    grupo = str(c.get("Group", ""))
    _tot = totales(lineas_de(c), _num(c.get("TaxPct")))
    from core import expenses as E
    from core import projects as P
    try:
        real = E.project_cost(pid, grupo)
        prj = P.get_project(pid) or {}
        horas_real = P.project_hours(str(prj.get("Name", "")), grupo, pid=pid)
    except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
        raise
    except Exception as e:
        logger.warning("quotes.comparacion(%s): %s", cid, e)
        return {}

    def _dif(cot, rl):
        return {"cotizado": round(cot, 2), "real": round(rl, 2),
                "dif": round(rl - cot, 2),
                # ⚠️ None, no 0: sin base no hay porcentaje que valga (v341)
                "pct": round(100.0 * (rl - cot) / cot, 1) if abs(cot) > 0.005 else None}

    av = _num(prj.get("Progress"))
    if P.es_trabajo(pid):
        # v727 · un trabajo no tiene avance: está hecho (Done, Closed o archivado) o no
        from core import jobs as _J
        av = 100.0 if _J.estado(prj) in (_J.HECHO, _J.CERRADO, _J.ARCHIVADO) else 0.0
    # ⚠️ A mitad de obra, `ingreso − costo` NO es la ganancia: es lo que todavía no has
    # gastado. Con el proyecto al 0% y $900 de costo daba $3.499 «de ganancia» contra
    # $893 cotizados, en verde — un número cierto que cuenta una historia falsa (la
    # familia de v320 y v324). Lo que sí es accionable es la PROYECCIÓN al ritmo
    # actual, igual que `expenses.cost_projection` hace con el presupuesto (v144).
    # ⚠️ v701 · H19 del ciclo 7: la definición ÚNICA (`expenses.costo_al_terminar`: la mano de obra al ritmo, las
    # compras sin extrapolar, al menos lo cotizado de material), y desde el 10 % de avance como en Costs (v697).
    from core import expenses as _E
    costo_proy = (_E.costo_al_terminar(real, av, _E.desglose_cotizado(pid))["proyectado"]
                  if _E.publica_prevision(av, real["total"], real.get("presupuesto")) else None)       # v774 · GAS-18
    gan_proy = round(_tot["subtotal"] - costo_proy, 2) if costo_proy is not None else None
    # ⚠️ v728 · un TRABAJO no tiene avance ni proyección: su ganancia es SU regla (`finance._revenue_trabajo`, la de
    # su ficha): precio − el mayor entre lo gastado y lo cotizado mientras no esté hecho; hecho, lo gastado. Antes el
    # bloque decía «there is no progress and no cost yet» con «—» mientras la ficha del trabajo daba $51.
    _trab = {}
    if P.es_trabajo(pid):
        try:
            from core import finance as _F
            _rv = _F.project_revenue(pid, grupo, prj)
            _trab = {"trabajo": True, "ganancia_trabajo": round(_num(_rv.get("ganancia")), 2),
                     "costo_ref": round(_num(_rv.get("costo_estimado")), 2)}
        except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
            raise
        except Exception as e:
            logger.warning("quotes.comparacion(%s) trabajo: %s", cid, e)
            _trab = {"trabajo": True, "ganancia_trabajo": None, "costo_ref": None}
    return {
        **_trab,
        "proyecto_id": pid, "proyecto": str(prj.get("Name", "")),
        "avance": av,
        "terminado": av >= 100,
        "horas": _dif(_tot["horas"], horas_real),
        "costo": _dif(_tot["costo"], real["total"]),
        # el ingreso es fijo: es lo que el cliente aceptó pagar
        "ingreso": _tot["subtotal"],
        "ganancia_cotizada": _tot["ganancia"],
        # ⚠️ None mientras no haya avance o costo: sin base, proyectar es inventar.
        "costo_proyectado": costo_proy,
        "ganancia_proyectada": gan_proy,
        # solo tiene sentido llamarla «real» cuando la obra terminó
        "ganancia_real": round(_tot["subtotal"] - real["total"], 2) if av >= 100 else None,
    }
