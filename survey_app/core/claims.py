# -*- coding: utf-8 -*-
"""Cobro de obra: variaciones y reclamaciones de avance (v507).

Cierra la brecha 2 del estudio de mercado del 20/09/2026. Hasta aquí se podía facturar,
pero no **reclamar**: sin variaciones, sin *progress claims* y sin retenciones, la
reclamación mensual se seguía armando en Excel — que es justo donde el contratista pelea
su dinero.

## Las dos hojas, y por qué van juntas en un módulo

`Variations` y `Claims` contestan UNA pregunta entre las dos: «¿cuánto puedo reclamar
este mes?». Una variación existe para entrar en una reclamación; separarlas en dos
módulos obligaría a que cada uno supiera del otro para responder nada.

## ⚠️ El valor de contrato sale de la cotización ACEPTADA

Decisión del usuario. Ya está enlazada a la obra (`aceptar_y_crear_proyecto`) y es el
precio que el cliente firmó: una sola fuente de verdad, sin un dato nuevo que mantener y
que pueda contradecirla. Una obra sin cotización aceptada no puede emitir reclamaciones,
y se dice.

⚠️ Se usa el **Subtotal** (sin impuesto), no el Total. Es la misma base que usan
`finance.project_revenue` e `invoices.facturado_por_proyecto`, que suman importes de
línea. Mezclar las dos bases haría que los totales comparasen peras con manzanas — el
error que v370 dejó anotado.

## ⚠️ Una reclamación CONGELA sus números

`ContractValue`, `VariationsValue`, `PctComplete` y `RetentionPct` se guardan **en el
momento de reclamar**. No son referencias: si mañana se aprueba otra variación o el
avance sube, la reclamación que ya mandaste sigue diciendo lo mismo. Un documento cuenta
lo que se pactó, no lo que hay hoy — el mismo principio de las líneas de cotización
(v353), de la nómina y de la línea base (v501).

## La aritmética, que es la de siempre en obra

    valor          = contrato + variaciones APROBADAS
    trabajo_hecho  = valor × avance%                    (acumulado, desde el principio)
    bruto          = trabajo_hecho − lo reclamado antes  (lo nuevo de este periodo)
    retención      = bruto × retención%
    neto           = bruto − retención

⚠️ Lo acumulado se lleva en `WorkDone`, no sumando los netos: la retención se descuenta
del pago, no del trabajo hecho. Sumar netos haría que el trabajo pareciera menor cada mes
y la obra nunca llegara al 100%.
"""
import logging

import streamlit as st

from core import clock, timeclock
from core.num import col_letter as _col_letter
from core.num import num as _num, pct as _pct_txt

from core.i18n import t
from core.fallos import LecturaFallida
logger = logging.getLogger(__name__)


def _dinero(v, escapado: bool = False) -> str:
    """«$5,657.73» con miles (v672, H14 del ciclo 2: el aviso decía «net payable 5657.73»). Con DOS importes en el
    mismo mensaje, `escapado=True` (barra + «$»): dos «$» en el mismo markdown abren una fórmula (v309)."""
    return ("\\$" if escapado else "$") + "{:,.2f}".format(round(_num(v), 2))


VARIACIONES = "Variations"
V_HEADERS = ["ID", "Group", "ProjectID", "Number", "Date", "Description", "Amount",
             "Status", "DecidedBy", "DecidedDate", "Note", "CreatedBy", "Created"]

RECLAMACIONES = "Claims"
C_HEADERS = ["ID", "Group", "ProjectID", "Number", "Date", "PeriodTo", "PctComplete",
             "ContractValue", "VariationsValue", "WorkDone", "PreviouslyClaimed",
             "RetentionPct", "Retention", "ThisClaim", "Status", "Note",
             "CreatedBy", "Created",
             # v510: qué CLASE de documento es esta fila. ⚠️ AL FINAL (v363) y opcional:
             # vacío = reclamación de avance, que es lo que son todas las anteriores.
             "Type"]

# Clase de documento. Las dos piden dinero y por eso viven en la MISMA hoja: separarlas
# obligaría a numerarlas en dos series y el cliente recibiría dos «nº 3» distintos.
PROGRESO, LIBERACION = "", "retention_release"

# Variación: propuesta → aprobada | rechazada. Solo la APROBADA es dinero.
PROPUESTA, APROBADA, RECHAZADA = "proposed", "approved", "rejected"
# ⚠️ v773 · COB-10: aprobada, pero la versión NUEVA de la cotización ya la lleva en su precio: no se suma otra vez.
INCLUIDA = "in the quote"
V_ESTADOS = (PROPUESTA, APROBADA, RECHAZADA, INCLUIDA)

# Reclamación: emitida → pagada. Una anulada no cuenta para lo reclamado.
EMITIDA, PAGADA, ANULADA = "issued", "paid", "cancelled"
C_ESTADOS = (EMITIDA, PAGADA, ANULADA)

_VCOL = {h: i + 1 for i, h in enumerate(V_HEADERS)}
_CCOL = {h: i + 1 for i, h in enumerate(C_HEADERS)}

RETENCION_DEFECTO = 5.0          # el 5% habitual en obra AU; se edita por grupo


def _libro_de(_hoja) -> str:
    """El id del libro que le toca a esta hoja AHORA (v378): va en la CLAVE de caché."""
    return timeclock.libro_de(_hoja)          # v769 · una sola definición: sin poder saberlo, lanza


def is_configured() -> bool:
    return timeclock._secrets_present()


def _ws(hoja, headers):
    if not timeclock._secrets_present():
        return None
    try:
        return timeclock.get_sheet(hoja, tuple(headers))
    except Exception as e:
        logger.warning("claims: no se pudo abrir %s: %s", hoja, e)
        return None


def _motivo_sin_hoja() -> str:
    """Delega en `timeclock.motivo_sin_hoja` — UNA definición (v361, v510)."""
    return timeclock.motivo_sin_hoja()


@st.cache_data(ttl=120, show_spinner=False)
def _records_cached(libro: str, hoja: str) -> list:
    """⚠️ SIN cabeceras: `registros(t, cabeceras)` cae a `get_sheet`, que CREA la hoja
    (regla v145). La crea la primera ESCRITURA, no una lectura."""
    from core import hojas
    return hojas.registros(hoja) or []


def _records(hoja):
    return _records_cached(_libro_de(hoja), hoja)


def _invalidate():
    from core import hojas
    for h in (VARIACIONES, RECLAMACIONES):
        hojas.invalidar(h)
    try:
        _records_cached.clear()
    except Exception:
        pass


def _leer_fresco():
    """v710 · Antes de ESCRIBIR dinero (una certificación, una liberación), las lecturas que lo deciden salen de la
    hoja, no de la caché de 120 s: variaciones, certificaciones y facturas (el depósito). Es la regla de v323 («decidir
    dónde escribir con una caché es como se corrompen los datos») aplicada al IMPORTE. Reportes de uso (27/11, F-02):
    la certificación #1 de PRJ-0049 salió con el contrato SIN la variación aprobada, y la pantalla seguía en
    «Proposed» tras aprobarla; no se repitió en la 2ª vuelta, pero lo que se factura no puede depender de eso."""
    _invalidate()
    try:
        from core import invoices as _I
        _I._invalidate()
    except Exception as e:
        logger.warning("claims._leer_fresco: facturas: %s", e)


# ═════════════════════════════════════════════════════════════════
# Lecturas
# ═════════════════════════════════════════════════════════════════
def variaciones(pid, estado=None) -> list:
    out = [r for r in _records(VARIACIONES)
           if str(r.get("ProjectID", "")) == str(pid)]
    if estado:
        out = [r for r in out if str(r.get("Status", "")) == estado]
    return sorted(out, key=lambda r: _num(r.get("Number")))


def reclamaciones(pid, incluir_anuladas=False) -> list:
    out = [r for r in _records(RECLAMACIONES)
           if str(r.get("ProjectID", "")) == str(pid)]
    if not incluir_anuladas:
        out = [r for r in out if str(r.get("Status", "")) != ANULADA]
    return sorted(out, key=lambda r: _num(r.get("Number")))


def es_liberacion(r) -> bool:
    """¿Esta fila es una liberación de retención y no una reclamación de avance?"""
    return str((r or {}).get("Type", "")) == LIBERACION


def retenido(pid, hasta=None) -> dict:
    """Cuánto se ha retenido, cuánto se ha devuelto y cuánto sigue en manos del cliente.

    ⚠️ Es el ÚNICO sitio donde se decide qué queda retenido. La pantalla, el PDF y la
    comprobación de si se puede liberar preguntan aquí, porque dos fórmulas para el
    mismo número es como se acaba mostrando un saldo y cobrando otro (regla v361).

    ⚠️ Una liberación **no retiene nada**: su `Retention` es 0 y lo que devuelve va en
    `ThisClaim`. Así `neto = ThisClaim − Retention` sigue valiendo para las dos clases
    de documento, sin un solo `if` en la pantalla.
    """
    _rs = reclamaciones(pid)
    # ⚠️ v765 · A10, AFL07: `hasta` = el número de un documento → lo retenido y liberado HASTA él (los números van
    # seguidos dentro de la obra). El PDF de una liberación vieja usaba lo de HOY: con otra liberación después, su
    # «previously released» y su «still held» decían otra cosa que el día que se emitió.
    if hasta not in (None, ""):
        _rs = [r for r in _rs if _num(r.get("Number")) <= _num(hasta)]
    _ret = round(sum(_num(r.get("Retention")) for r in _rs if not es_liberacion(r)), 2)
    _lib = round(sum(_num(r.get("ThisClaim")) for r in _rs if es_liberacion(r)), 2)
    # ⚠️ Nunca negativo: si por lo que sea se liberó de más, el pendiente es CERO y no
    # una deuda al revés. Un número negativo aquí se presentaría como «te deben» en la
    # pantalla, que es exactamente lo contrario de lo que pasa.
    return {"retenido": _ret, "liberado": _lib,
            "pendiente": round(max(0.0, _ret - _lib), 2)}


def valor_variaciones(pid) -> float:
    """⚠️ Solo las APROBADAS. Una variación propuesta no es dinero: meterla en el valor
    de contrato sería reclamar trabajo que el cliente todavía no ha aceptado."""
    return round(sum(_num(v.get("Amount")) for v in variaciones(pid, APROBADA)), 2)


def retencion_pct(grupo, pid="") -> float:
    """El % de retención que se PROPONE para la próxima certificación de `pid`: el de la última de esa obra (es del
    CONTRATO: con «sin retención» en la primera, la segunda no vuelve al 5 %), si no el del grupo, si no el habitual.

    ⚠️ v773 · COB-06 (D6 del usuario: «un campo por certificación, con el 5 % puesto»): era siempre el 5 % y no había
    ninguna pantalla donde cambiarlo; con un contrato sin retención, cada factura salía un 5 % corta."""
    if pid:
        _avs = [r for r in reclamaciones(pid) if not es_liberacion(r)]
        if _avs and str(_avs[-1].get("RetentionPct", "") or "").strip():
            return _num(_avs[-1].get("RetentionPct"))
    try:
        from core import contable
        v = (contable.mapa(grupo) or {}).get("retencion_pct")
        return _num(v) if v not in (None, "") else RETENCION_DEFECTO
    except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
        raise
    except Exception:
        return RETENCION_DEFECTO


def contrato(pid) -> tuple:
    """`(valor, id de la cotización)` — el Subtotal de la cotización ACEPTADA.

    ⚠️ Sin cotización aceptada no hay contrato, y por tanto no hay nada que reclamar:
    se devuelve 0 y quien pregunte lo dice, en vez de inventar un valor.
    """
    try:
        from core import quotes as Q
        c = Q.cotizacion_de_proyecto(pid) or {}
        return (round(_num(c.get("Subtotal")), 2), str(c.get("ID", ""))) if c else (0.0, "")
    except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
        raise
    except Exception as e:
        logger.warning("claims.contrato(%s): %s", pid, e)
        return (0.0, "")


# ═════════════════════════════════════════════════════════════════
# El cálculo: qué se puede reclamar ahora
# ═════════════════════════════════════════════════════════════════
# ═════════════════════════════════════════════════════════════════
# v702 · D3 del ciclo 7 («como se hace normalmente»): la certificación ES la factura
# ═════════════════════════════════════════════════════════════════
# Una línea de factura que nace de una certificación lleva `reclamacion` = su ID (no hace falta columna nueva: el
# enlace vive en la propia factura) y su `tipo`:
L_CERT, L_DEPOSITO, L_RETENCION, L_LIBERACION = ("certificacion", "menos_deposito", "menos_retencion",
                                                 "liberacion_retencion")


def es_linea_deposito(ln) -> bool:
    """¿Es la línea de un DEPÓSITO facturado por Invoices? Se crean como «Deposit 30% — obra» (v690): las líneas
    pasan por una tabla editable y no llevan tipo, así que se reconocen por su concepto."""
    return str((ln or {}).get("concepto", "")).strip().startswith("Deposit ")


def _facturas_vivas(grupo, estricta=False) -> list:
    """Las facturas no anuladas del grupo. ⚠️ v765 · A10, AFL04: con `estricta`, un fallo de lectura LANZA en vez de
    devolver [] — el depósito de la obra contaba como 0 y la certificación se emitía sin restarlo."""
    try:
        from core import invoices as _I
        return [f for f in _I.list_facturas(grupo) if str(f.get("Status", "")).lower() != "anulada"]
    except LecturaFallida:                 # v770 · sin leer no se puede decir «esta certificación no tiene factura»
        raise
    except Exception as e:
        logger.warning("claims: no se pudieron leer las facturas: %s", e)
        if estricta:
            raise
        return []


def deposito_de(pid, grupo) -> dict:
    """{deposito, recuperado, pendiente, numeros, otras}: el depósito facturado de la obra, lo que ya restaron sus
    certificaciones, lo que falta por restar, en qué facturas está, y lo facturado por Invoices que NO es ni depósito
    ni certificación (`otras`: eso sigue avisándose, porque una certificación no sabe qué trabajo cobraba)."""
    from core import invoices as _I
    dep = rec = otras = 0.0
    nums = []
    for f in _facturas_vivas(grupo, estricta=True):
        for ln in _I.lineas_de(f):
            if str(ln.get("proyecto_id", "")).strip() != str(pid):
                continue
            imp = _num(ln.get("importe"))
            if ln.get("reclamacion"):
                if str(ln.get("tipo", "")) == L_DEPOSITO:
                    rec += -imp
            elif es_linea_deposito(ln):
                dep += imp
                if str(f.get("Number", "")) not in nums:
                    nums.append(str(f.get("Number", "")))
            else:
                otras += imp
    dep, rec = round(dep, 2), round(rec, 2)
    return {"deposito": dep, "recuperado": rec, "pendiente": round(max(0.0, dep - rec), 2), "numeros": nums,
            "otras": round(otras, 2)}


def factura_de(cid, grupo=None, incluir_anuladas=False) -> dict:
    """La factura (no anulada) que nació de esta certificación, o {}. v704 · con `incluir_anuladas`, también la
    anulada: el neto de una certificación ANULADA con depósito salía sin él (V2 del ciclo 7, $7,420.78 por $5,214.75)."""
    from core import invoices as _I
    if incluir_anuladas:
        _todas = _I.list_facturas(grupo) if grupo else _I.list_facturas()
    else:
        _todas = (_facturas_vivas(grupo) if grupo else
                  [x for x in _I.list_facturas() if str(x.get("Status", "")).lower() != "anulada"])
    for f in _todas:
        if any(str(ln.get("reclamacion", "")) == str(cid) for ln in _I.lineas_de(f)):
            return f
    return {}


CON_FACTURA_DESDE = "2026-11-24"      # v702 · desde entonces toda certificación y toda liberación nacen con su factura


def sin_su_factura(pid, grupo) -> dict:
    """v770 · COB-02: la ÚLTIMA certificación (o liberación) viva de la obra que se quedó SIN su factura, o {}. Pasaba si la
    pasada se cortaba entre las dos escrituras, o si la respuesta de la primera se perdía: la obra decía «nothing new to
    claim» y ese dinero no estaba en facturas, ni por cobrar, ni en Xero."""
    vivas = sorted(reclamaciones(pid), key=lambda r: _num(r.get("Number")))
    r = vivas[-1] if vivas else {}
    if not r or str(r.get("Status", "")) != EMITIDA or str(r.get("Created", "") or r.get("Date", ""))[:10] < CON_FACTURA_DESDE:
        return {}
    return {} if factura_de(r.get("ID"), grupo) else r


def emitir_la_que_falta(pid, grupo, creado_por="", prj=None) -> tuple:
    """Emite la factura de `sin_su_factura`, con las cifras CONGELADAS de su documento. `(ok, mensaje)`."""
    from core import hojas
    w = _ws(RECLAMACIONES, C_HEADERS)
    if w is None:
        return False, _motivo_sin_hoja()
    with hojas.cerrojo(w):
        _leer_fresco()
        r = sin_su_factura(pid, grupo)
        if not r:
            return False, t("That claim already has its invoice.")
        n, cid = int(_num(r.get("Number"))), str(r.get("ID", ""))
        _nom = _nombre_obra(pid, prj)
        if es_liberacion(r):
            _ls = _lineas_liberacion(pid, n, cid, _num(r.get("ThisClaim")), _nom)
        else:
            _bruto, _pct = _num(r.get("ThisClaim")), _num(r.get("PctComplete"))
            _dp = deposito_de(pid, grupo)
            _ls = _lineas_certificacion(pid, n, cid, {
                "pct": _pct, "valor": round(_num(r.get("ContractValue")) + _num(r.get("VariationsValue")), 2),
                "bruto": _bruto, "retencion": _num(r.get("Retention")), "retencion_pct": _num(r.get("RetentionPct")),
                "deposito": _dp, "menos_deposito": _menos_deposito(_dp, _pct)}, _nom)
    ok, num = _emitir_factura(pid, grupo, _ls, prj, creado_por, str(r.get("Note", "") or ""), marca=cid)
    return (True, t("Invoice No. {n} issued for claim #{c}.", n=num, c=n)) if ok else (False, num)


def _menos_deposito(dp, pct) -> float:
    """Lo que esta certificación recupera del depósito: en proporción al avance (al 100 %, entero). v702 · D3.

    ⚠️ v773 · COB-09: NEGATIVO cuando las certificaciones ya descontaron MÁS depósito del que hay facturado (se anuló su
    factura): esa parte se suma otra vez al neto. Con $30,000 anulados y $15,000 ya descontados, la obra se quedaba en
    $85,000 facturados de $100,000, y decía que no quedaba nada que reclamar."""
    _de_mas = round(_num(dp["recuperado"]) - _num(dp["deposito"]), 2)
    if _de_mas > 0.005:
        return -_de_mas
    return round(max(0.0, min(dp["pendiente"], dp["deposito"] * pct / 100.0 - dp["recuperado"])), 2)


def _lineas_certificacion(pid, n, cid, d, nombre) -> list:
    """Las líneas de la factura de una certificación: el periodo, menos el depósito que se recupera, menos la retención."""
    ls = [{"concepto": t("Progress claim #{n} — {p}% of {v}", n=n, p="%g" % d["pct"], v=_dinero(d["valor"]))
           + (" — " + nombre if nombre else ""), "importe": d["bruto"], "proyecto_id": str(pid),
           "tipo": L_CERT, "reclamacion": cid}]
    if d["menos_deposito"] > 0:
        ls.append({"concepto": t("Less deposit (invoice No. {n})", n=", ".join(d["deposito"]["numeros"]) or "—"),
                   "importe": -d["menos_deposito"], "proyecto_id": str(pid), "tipo": L_DEPOSITO,
                   "reclamacion": cid})
    elif d["menos_deposito"] < 0:                     # v773 · COB-09
        ls.append({"concepto": t("Deposit no longer invoiced: added back"), "importe": -d["menos_deposito"],
                   "proyecto_id": str(pid), "tipo": L_DEPOSITO, "reclamacion": cid})
    if d["retencion"] > 0:
        ls.append({"concepto": t("Less retention ({p}%)", p="%g" % d["retencion_pct"]), "importe": -d["retencion"],
                   "proyecto_id": str(pid), "tipo": L_RETENCION, "reclamacion": cid})
    return ls


def _lineas_liberacion(pid, n, cid, importe, nombre) -> list:
    return [{"concepto": t("Retention release #{n}", n=n) + (" — " + nombre if nombre else ""), "importe": importe,
             "proyecto_id": str(pid), "tipo": L_LIBERACION, "reclamacion": cid}]


def _factura_fallida(w, pid, grupo, cid, n) -> tuple:
    """La factura de `cid` dijo que no → `(número si al final SÍ está, ¿se anuló el documento?, por qué no se sabe)`. ⚠️ v770 · antes de anular el documento se mira FRESCO si la factura llegó a la hoja: con
    la respuesta perdida, la certificación se anulaba con su factura VIVA, y el reintento facturaba lo mismo otra vez."""
    try:
        _leer_fresco()
        _f = factura_de(cid, grupo)
    except LecturaFallida:
        _invalidate()
        return "", False, t("It is not sure whether the invoice of claim #{n} was issued (no reply from the sheet): check it "
                            "in Invoices before claiming again.", n=n)
    if _f:
        return str(_f.get("Number", "") or _f.get("ID", "")), False, ""
    fila, _r = _fila(w, RECLAMACIONES, cid)
    _anulada = bool(fila) and _set(w, _CCOL, fila, {"Status": ANULADA})[0]
    _invalidate()
    return "", _anulada, ""


def es_ultima(cid) -> tuple:
    """`(es la última no anulada, registro)` — solo la última se puede anular (las siguientes cuelgan de ella)."""
    r = next((x for x in _records(RECLAMACIONES) if str(x.get("ID", "")) == str(cid)), {})
    if not r:
        return False, {}
    _ult = max([_num(x.get("Number")) for x in reclamaciones(str(r.get("ProjectID", "")))], default=0)
    return _num(r.get("Number")) == _ult, r


def calcular(pid, grupo, pct=None, prj=None, ret_pct=None) -> dict:
    """Lo que se puede reclamar HOY, sin escribir nada.

    `pct` = avance a reclamar; si no se da, el avance real de la obra. `ret_pct` = la retención de ESTA certificación
    (v773 · D6); si no se da, la que se propone (`retencion_pct`). Se devuelve todo
    lo que va a congelarse, para que la pantalla enseñe exactamente lo que se guardará.
    """
    _c, _cid = contrato(pid)
    _var = valor_variaciones(pid)
    _valor = round(_c + _var, 2)

    if pct is None:
        try:
            from core import projects as P
            pct = _num((prj or P.get_project(pid) or {}).get("Progress"))
        except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
            raise
        except Exception:
            pct = 0.0
    pct = max(0.0, min(100.0, _num(pct)))

    _hecho = round(_valor * pct / 100.0, 2)
    _antes = round(max([_num(r.get("WorkDone")) for r in reclamaciones(pid)], default=0.0), 2)
    # ⚠️ El bruto no puede ser negativo: si el avance BAJA (una actividad se reabre), la
    # reclamación de este periodo es 0, no una devolución. Devolver dinero ya cobrado es
    # una nota de crédito, otro documento con otras consecuencias — no se hace en silencio.
    _bruto = round(max(0.0, _hecho - _antes), 2)
    _ret_pct = max(0.0, min(100.0, _num(ret_pct))) if ret_pct is not None else retencion_pct(grupo, pid)
    _ret = round(_bruto * _ret_pct / 100.0, 2)
    _r = retenido(pid)
    # ⚠️ v702 · D3 del ciclo 7: el DEPÓSITO facturado se recupera en proporción al avance (al 100 %, entero), como se
    # hace en obra. Ciclo 7: C7 con $20,811.60 de depósito y una certificación al 10,6 % lo cobraba dos veces.
    _fallo = ""
    try:
        # v773 · COB-09: también sin trabajo nuevo (puede quedar por devolver lo descontado de un depósito anulado)
        _dp = (deposito_de(pid, grupo) if _bruto > 0 or _antes > 0 else
               {"deposito": 0.0, "recuperado": 0.0, "pendiente": 0.0, "numeros": [], "otras": 0.0})
    except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
        raise
    except Exception as e:
        # ⚠️ v765 · A10, AFL04: sin la lectura no se sabe el depósito: se calcula a 0 para enseñar algo, pero
        # `lectura_fallida` hace que no se emita (antes se emitía sin restarlo)
        logger.warning("claims.calcular(%s): sin depósito: %s", pid, e)
        _dp = {"deposito": 0.0, "recuperado": 0.0, "pendiente": 0.0, "numeros": [], "otras": 0.0}
        _fallo = str(e) or "?"
    _menos_dep = _menos_deposito(_dp, pct)
    return {
        "contrato": _c, "cotizacion": _cid, "variaciones": _var, "valor": _valor,
        "pct": round(pct, 2), "hecho": _hecho, "antes": _antes, "bruto": _bruto,
        "retencion_pct": _ret_pct, "retencion": _ret, "neto": round(_bruto - _ret - _menos_dep, 2),
        "menos_deposito": _menos_dep, "deposito": _dp,
        "hay_contrato": bool(_cid),
        "lectura_fallida": _fallo,
        # v510: «retenido» es lo que se retuvo en total y NO cambia de significado —
        # el resto del módulo lo venía usando así. Lo que hacía falta era distinguirlo
        # de lo que SIGUE retenido, que es lo que se puede pedir de vuelta.
        "retenido_acumulado": _r["retenido"],
        "retenido_liberado": _r["liberado"],
        "retenido_pendiente": _r["pendiente"],
    }


# ═════════════════════════════════════════════════════════════════
# Escrituras
# ═════════════════════════════════════════════════════════════════
def _siguiente(hoja, headers, pid) -> int:
    """El siguiente número DENTRO de la obra, leyendo FRESCO (nunca de la caché: un
    número sacado de datos de hasta 120 s duplica documentos, v323)."""
    from core import hojas
    # ⚠️ v768 · A16 (Codex AFL05/AJL05/AKL05/ALL05): sin la lectura FRESCA no hay ID (`hojas.SinIDs`): ni el «0001»
    # sin hoja o sin leer (salía un ID que YA existe), ni la caché de v581, que puede ir atrasada.
    recs = hojas.filas_para_id(_ws(hoja, headers), hoja)
    _n = [int(_num(r.get("Number"))) for r in recs
          if str(r.get("ProjectID", "")) == str(pid)]
    return (max(_n) + 1) if _n else 1


def crear_variacion(pid, grupo, descripcion, importe, nota="", creado_por="") -> tuple:
    w = _ws(VARIACIONES, V_HEADERS)
    if w is None:
        return False, _motivo_sin_hoja()
    if not str(descripcion).strip():
        return False, t("Describe the variation.")
    # ⚠️ Un importe de 0 se admite (una variación puede no cambiar el precio y sí el
    # alcance), pero uno NEGATIVO también: es una reducción de alcance, y en obra existe.
    from core import hojas
    # ⚠️ v768 · D3 (Codex AAL05): el número (leído FRESCO) y la fila, juntos bajo el cerrojo de la hoja: dos variaciones
    # a la vez salían con el mismo número.
    with hojas.cerrojo(w):
        try:
            n = _siguiente(VARIACIONES, V_HEADERS, pid)
        except hojas.SinIDs:                    # v768 · A16: sin leer la hoja no hay ID, y nada se escribe
            return False, hojas.aviso_sin_ids()
        try:
            w.append_row([f"VAR-{pid}-{n:03d}", str(grupo), str(pid), str(n),
                          clock.now(grupo).strftime("%Y-%m-%d"), str(descripcion).strip(),
                          str(_num(importe)), PROPUESTA, "", "", str(nota), str(creado_por),
                          clock.now(grupo).strftime("%Y-%m-%d %H:%M")],
                         value_input_option="RAW")
        except Exception as e:
            return False, f"{t('Error saving the variation')}: {e}"
        _invalidate()
    return True, "%s %d %s" % (t("Variation"), n, t("recorded."))


def decidir_variacion(vid, aprobada: bool, quien="", grupo=None) -> tuple:
    """Aprueba o rechaza. ⚠️ Solo desde PROPUESTA: cambiar una ya decidida movería el
    valor de contrato por debajo de reclamaciones que ya se emitieron con él."""
    w = _ws(VARIACIONES, V_HEADERS)
    if w is None:
        return False, _motivo_sin_hoja()
    fila, r = _fila(w, VARIACIONES, vid)
    if fila is None:
        return False, t("Variation not found.")
    if str(r.get("Status", "")) != PROPUESTA:
        # v710 · la pantalla la creía «Proposed»: que deje de creerlo (F-02 de los reportes de uso)
        _invalidate()
        return False, t("That variation was already decided.")
    ok, err = _set(w, _VCOL, fila, {
        "Status": APROBADA if aprobada else RECHAZADA,
        "DecidedBy": str(quien),
        "DecidedDate": clock.now(grupo or r.get("Group")).strftime("%Y-%m-%d")})
    if not ok:
        return False, err
    _invalidate()
    return True, t("Variation approved.") if aprobada else t("Variation rejected.")


def en_la_cotizacion(pid, si: bool, vid="", quien="") -> tuple:
    """Marca variaciones aprobadas de la obra como YA INCLUIDAS en el precio de la cotización (o las vuelve a sumar):
    `vid` = una; sin él, todas las que tocan. `(ok, cuántas | error)`.

    ⚠️ v773 · COB-10: con la v1 de $100,000 y un extra aprobado de $10,000, aceptar la v2 de $110,000 «que ya lo lleva»
    dejaba el contrato en $120,000, y eso se certificaba y se facturaba."""
    w = _ws(VARIACIONES, V_HEADERS)
    if w is None:
        return False, _motivo_sin_hoja()
    from core import hojas
    _de, _a = (APROBADA, INCLUIDA) if si else (INCLUIDA, APROBADA)
    with hojas.cerrojo(w):
        try:
            from core import columnas, valores
            recs = valores.canonizar(columnas.canonizar(w.get_all_records(numericise_ignore=["all"])), VARIACIONES)
        except Exception as e:
            return False, str(e)
        _toca = [(i + 2, r) for i, r in enumerate(recs) if str(r.get("ProjectID", "")) == str(pid)
                 and str(r.get("Status", "")) == _de and (not vid or str(r.get("ID", "")) == str(vid))]
        if not _toca:
            _invalidate()
            return True, 0
        try:
            w.batch_update([{"range": f"{_col_letter(_VCOL['Status'])}{n}", "values": [[_a]]} for n, _r in _toca],
                           value_input_option="RAW")
        except Exception as e:
            _invalidate()
            return False, f"{t('Error updating')}: {e}"
    _invalidate()
    try:
        from core import auditoria
        for _n, r in _toca:
            auditoria.registrar("variacion", str(r.get("ID", "")), {"Status": [_de, _a]}, grupo=str(r.get("Group", "")))
    except Exception as e:
        logger.warning("claims.en_la_cotizacion(%s): rastro: %s", pid, e)
    return True, len(_toca)


def crear_reclamacion(pid, grupo, pct=None, periodo_hasta="", nota="",
                      creado_por="", prj=None, ret_pct=None) -> tuple:
    """Emite la reclamación CONGELANDO los números de hoy. `ret_pct` = su retención (v773 · D6; sin decirla, la que se
    propone)."""
    w = _ws(RECLAMACIONES, C_HEADERS)
    if w is None:
        return False, _motivo_sin_hoja()
    from core import hojas
    # ⚠️ v768 · D3 (Codex AAL05/ABL03): lo que decide el importe (leído FRESCO), el número y la fila, juntos bajo el
    # cerrojo de la hoja: dos emisiones a la vez partían del mismo «ya reclamado» y facturaban dos veces lo mismo, con el
    # mismo número. La factura va después, fuera: la segunda ya ve la primera y no queda nada que reclamar.
    with hojas.cerrojo(w):
        _leer_fresco()                              # v710 · lo que se factura, con la hoja de AHORA
        if sin_su_factura(pid, grupo):              # v770 · COB-02: primero, la que se quedó a medias
            return False, t("The last claim of this project has no invoice yet: issue it first («Issue its invoice»).")
        d = calcular(pid, grupo, pct, prj, ret_pct)
        if not d["hay_contrato"]:
            return False, t("This project has no accepted quote, so there is no contract value "
                            "to claim against.")
        if d["bruto"] <= 0 and d["menos_deposito"] >= 0:
            return False, t("There is nothing new to claim: the work done has already been "
                            "claimed in full.")
        _no = no_se_emite(d)
        if _no:
            return False, _no
        try:
            n = _siguiente(RECLAMACIONES, C_HEADERS, pid)
        except hojas.SinIDs:                    # v768 · A16: sin leer la hoja no hay ID, y nada se escribe
            return False, hojas.aviso_sin_ids()
        _cid_n = f"CLM-{pid}-{n:03d}"
        try:
            w.append_row([_cid_n, str(grupo), str(pid), str(n),
                          clock.now(grupo).strftime("%Y-%m-%d"), str(periodo_hasta or ""),
                          str(d["pct"]), str(d["contrato"]), str(d["variaciones"]),
                          str(d["hecho"]), str(d["antes"]), str(d["retencion_pct"]),
                          str(d["retencion"]), str(d["bruto"]), EMITIDA, str(nota),
                          str(creado_por), clock.now(grupo).strftime("%Y-%m-%d %H:%M"),
                          PROGRESO],                  # v510: clase de documento
                         value_input_option="RAW")
        except Exception as e:
            return False, f"{t('Error saving the claim')}: {e}"
        _invalidate()
    # v702 · D3: SU factura (Progress Claim / Tax Invoice): el valor de este periodo, menos el depósito que se
    # recupera y menos la retención. Así cuenta como facturado y como «por cobrar», y viaja a Xero como las demás.
    _ls = _lineas_certificacion(pid, n, _cid_n, d, _nombre_obra(pid, prj))
    ok_f, num_f = _emitir_factura(pid, grupo, _ls, prj, creado_por, nota, marca=_cid_n)
    if not ok_f:
        # la certificación no se queda a medias: sin su factura no se cobraría
        _num_f, _anulada, _duda = _factura_fallida(w, pid, grupo, _cid_n, n)
        if _duda:
            return False, _duda
        if not _num_f:
            if not _anulada:   # ⚠️ v742 · se queda emitida SIN factura (y cuenta): se dice
                return False, t("The claim could not be issued: its invoice failed ({e}). ⚠️ Claim #{n} stays issued "
                                "without its invoice: issue it, or cancel it.", e=num_f, n=n)
            return False, t("The claim could not be issued: its invoice failed ({e}).", e=num_f)
        num_f = _num_f
    return True, "%s %d: %s %s · %s" % (t("Claim"), n, t("net payable"), _dinero(d["neto"]),   # v672 · H14: $ y miles
                                        t("invoice No. {n} issued.", n=num_f))


def no_se_emite(d) -> str:
    """Por qué una certificación con algo que reclamar NO se emite («» si se puede). La usan `crear_reclamacion` y la
    pantalla, que lo dice ANTES del botón.

    ⚠️ v765 · A10 (AF12/AF13, AFL03/AFL08/AFL09): solo se miraba el BRUTO, y con la retención y el depósito restados se
    emitía una factura con neto ≤ 0 (−1.44); y (AFL04) con las facturas sin leer, sin restar el depósito."""
    if d.get("lectura_fallida"):
        return t("The invoices could not be read, so the deposit to take off is not known: nothing was issued. Try "
                 "again in a minute.")
    if d.get("bruto", 0) > 0 and _num(d.get("neto")) <= 0:
        _partes = []
        if _num(d.get("retencion")) > 0:
            _partes.append(t("retention {r}", r=_dinero(d["retencion"])))
        if _num(d.get("menos_deposito")) > 0:
            _partes.append(t("deposit recovered {x}", x=_dinero(d["menos_deposito"])))
        return t("This claim would be {b}, and after {q} the net would be {n}: an invoice has to be for more than 0, "
                 "so it is not issued. Claim more progress, or wait until there is more to claim.",
                 b=_dinero(d["bruto"]), q=" + ".join(_partes) or "—", n=_dinero(d["neto"]))
    return ""


def _nombre_obra(pid, prj=None) -> str:
    try:
        from core import projects as P
        return str((prj or P.get_project(pid) or {}).get("Name", "") or "")
    except Exception:
        return ""


def _emitir_factura(pid, grupo, lineas, prj=None, creado_por="", nota="", marca="") -> tuple:
    """`(ok, número | error)`: la factura de una certificación o de una liberación (v702, D3). Cliente de la obra,
    impuesto de su cotización, vencimiento por el plazo de pago del grupo."""
    try:
        from datetime import timedelta
        from core import invoices as _I, projects as P, quotes as Q, contable
        _p = prj or P.get_project(pid) or {}
        _cot = Q.cotizacion_de_proyecto(pid) or {}
        _plazo = contable.plazo_pago(grupo)
        _hoy = clock.today(grupo)
        ok, fid = _I.create_factura(grupo, str(_p.get("ClientID", "") or _cot.get("ClientID", "")),
                                    str(_p.get("Client", "") or _cot.get("ClientName", "")), lineas,
                                    _num(_cot.get("TaxPct")), fecha=_hoy.isoformat(),
                                    vencimiento=(_hoy + timedelta(days=_plazo)).isoformat(),
                                    nota=str(nota or ""), creado_por=str(creado_por or ""), marca=marca)
        if not ok:
            return False, fid
        return True, str((_I.get_factura(fid) or {}).get("Number", "") or fid)
    except Exception as e:
        logger.warning("claims._emitir_factura(%s): %s", pid, e)
        return False, str(e)


def puede_liberar(pid, prj=None) -> tuple:
    """`(se_puede, motivo)` — por qué SÍ o por qué NO se puede pedir la retención.

    ⚠️ Devuelve el motivo siempre, también cuando se puede: la pantalla enseña el botón
    deshabilitado **con la razón al lado** en vez de esconderlo. Un botón que no está no
    se distingue de una función que no existe, y el usuario acaba preguntando por algo
    que sí tiene (la misma decisión que en v505 con las órdenes que no bloquean).
    """
    _p = retenido(pid)["pendiente"]
    if _p <= 0:
        return False, t("There is no retention left to release on this project.")
    # ⚠️ El 100% se mira sobre el avance REAL, no sobre el estado: el estado admite
    # override manual (pausada, archivada) y una obra archivada al 90% no está acabada.
    try:
        from core import projects as P
        # ⚠️ `_prj`, no `_p`: `_p` ya es lo retenido, y el mensaje de abajo lo formatea (lo cazó verif_v510)
        _prj = prj or P.get_project(pid) or {}
        _av = _num(_prj.get("Progress"))
    except Exception as e:
        # No poder leer el avance no es «está terminada»: ante la duda, NO se libera.
        logger.warning("claims.puede_liberar(%s): %s", pid, e)
        return False, t("The project progress could not be read, so the release is on hold.")
    # ⚠️ v670 · una obra CANCELADA no llegará al 100 %: lo retenido se pide de vuelta igual (ciclo 2, H21: decía
    # «se libera al completar», que ya no pasará)
    if P.es_cancelada(_prj):
        return True, t("The project was cancelled: the retention still held can be claimed back.")
    if _av < 100:
        return False, t("Retention is released once the project is complete; this one is "
                        "at {pct}%.", pct=_pct_txt(_av))
    return True, t("{amount} of retention is still held.", amount=_dinero(_p))          # v672 · H14


def aviso_liberacion(pid, grupo, importe, prj=None) -> str:
    """Lo que hay que saber ANTES de pedir esta retención: con ella, lo facturado de la obra pasaría de su precio («» si
    no pasa). ⚠️ v773 · COB-04: la retención se ofrecía también en una factura normal («Ready to invoice»); si se facturó
    así, liberarla la cobra otra vez ($105,000 de un contrato de $100,000)."""
    try:
        from core import invoices as _I
        _ya = _num(_I.facturado_por_proyecto(grupo).get(str(pid), 0.0))
        _precio = round(contrato(pid)[0] + valor_variaciones(pid), 2)
    except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
        raise
    except Exception as e:
        logger.warning("claims.aviso_liberacion(%s): %s", pid, e)
        return ""
    _mas = round(_ya + _num(importe) - _precio, 2)
    if _precio <= 0 or _mas <= 0.005:
        return ""
    return t("With this release, {f} would be invoiced for a price of {p}: {m} over it. If the retention was already "
             "invoiced from Invoices, releasing it charges it twice.", f=_dinero(_ya + _num(importe), escapado=True),
             p=_dinero(_precio, escapado=True), m=_dinero(_mas, escapado=True))


def crear_liberacion(pid, grupo, importe=None, nota="", creado_por="", prj=None) -> tuple:
    """Pide de vuelta la retención: un documento más, en la misma serie que las demás.

    `importe` vacío = todo lo pendiente. ⚠️ Se admite PARCIAL a propósito: en obra
    australiana la retención se suele devolver en dos mitades —una en *practical
    completion* y otra al acabar el periodo de defectos, meses después—, así que un
    «todo o nada» no serviría para el caso normal.
    """
    w = _ws(RECLAMACIONES, C_HEADERS)
    if w is None:
        return False, _motivo_sin_hoja()
    from core import hojas
    # ⚠️ v768 · D3 (Codex AAL05/ABL03): lo retenido (leído FRESCO), el número y la fila, juntos bajo el cerrojo de la
    # hoja: dos liberaciones a la vez pedían dos veces lo mismo, con el mismo número.
    with hojas.cerrojo(w):
        _leer_fresco()                              # v710 · lo retenido, con la hoja de AHORA
        if sin_su_factura(pid, grupo):              # v770 · COB-02, como la certificación
            return False, t("The last claim of this project has no invoice yet: issue it first («Issue its invoice»).")
        _ok, _motivo = puede_liberar(pid, prj)
        if not _ok:
            return False, _motivo
        _pend = retenido(pid)["pendiente"]
        _imp = _pend if importe in (None, "") else round(_num(importe), 2)
        if _imp <= 0:
            return False, t("The amount to release must be greater than 0.")
        # ⚠️ Nunca más de lo retenido: pedir de vuelta dinero que nunca se retuvo no es una
        # liberación, es una factura — otro documento, con otro impuesto y otras consecuencias.
        if _imp > _pend:
            return False, t("You cannot release {amount} when only {held} is being held.",
                            amount=_dinero(_imp, escapado=True), held=_dinero(_pend, escapado=True))   # v672 · H14
        # El último documento manda sus cifras de obra: una liberación NO añade trabajo
        # ejecutado, así que repite las de la última reclamación en vez de inventar un 0
        # que luego se leería como si la obra hubiese retrocedido.
        _ult = [r for r in reclamaciones(pid) if not es_liberacion(r)]
        _prev = _ult[-1] if _ult else {}
        try:
            n = _siguiente(RECLAMACIONES, C_HEADERS, pid)
        except hojas.SinIDs:                    # v768 · A16: sin leer la hoja no hay ID, y nada se escribe
            return False, hojas.aviso_sin_ids()
        _cid_n = f"CLM-{pid}-{n:03d}"
        try:
            w.append_row([_cid_n, str(grupo), str(pid), str(n),
                          clock.now(grupo).strftime("%Y-%m-%d"), "",
                          str(_num(_prev.get("PctComplete")) or 100.0),
                          str(_num(_prev.get("ContractValue"))),
                          str(_num(_prev.get("VariationsValue"))),
                          str(_num(_prev.get("WorkDone"))),
                          str(_num(_prev.get("WorkDone"))),
                          "0", "0",                   # una liberación no retiene nada
                          str(_imp), EMITIDA, str(nota),
                          str(creado_por), clock.now(grupo).strftime("%Y-%m-%d %H:%M"),
                          LIBERACION],
                         value_input_option="RAW")
        except Exception as e:
            return False, f"{t('Error saving the release')}: {e}"
        _invalidate()
    # v702 · D3: la retención que se devuelve también se FACTURA (es dinero que el cliente retuvo y ahora paga)
    ok_f, num_f = _emitir_factura(pid, grupo, _lineas_liberacion(pid, n, _cid_n, _imp, _nombre_obra(pid, prj)), prj,
                                  creado_por, nota, marca=_cid_n)
    if not ok_f:
        _num_f, _anulada, _duda = _factura_fallida(w, pid, grupo, _cid_n, n)
        if _duda:
            return False, _duda
        if not _num_f:
            if not _anulada:   # ⚠️ v742 · como la certificación
                return False, t("The release could not be issued: its invoice failed ({e}). ⚠️ Release #{n} stays "
                                "issued without its invoice: issue it, or cancel it.", e=num_f, n=n)
            return False, t("The release could not be issued: its invoice failed ({e}).", e=num_f)
        num_f = _num_f
    return True, "%s %d: %s %s · %s" % (t("Retention release"), n, t("net payable"), _dinero(_imp),   # v672 · H14
                                        t("invoice No. {n} issued.", n=num_f))


def _fila(w, hoja, oid):
    """(nº de fila 1-based, registro) leyendo FRESCO: decidir DÓNDE escribir con una
    caché es como se corrompen los datos (v323)."""
    try:
        from core import columnas, valores
        recs = valores.canonizar(columnas.canonizar(
            w.get_all_records(numericise_ignore=["all"])), hoja)
    except Exception as e:
        logger.warning("claims._fila: %s", e)
        return None, None
    for i, r in enumerate(recs):
        if str(r.get("ID", "")) == str(oid):
            return i + 2, r
    return None, None


def _set(w, col, fila, campos: dict) -> tuple:
    """Varias columnas de una fila en UNA sola llamada (patrón v80)."""
    lote = [{"range": f"{_col_letter(col[k])}{fila}", "values": [[str(v)]]}
            for k, v in campos.items() if k in col]
    if not lote:
        return True, ""
    try:
        w.batch_update(lote, value_input_option="RAW")
    except Exception as e:
        return False, f"{t('Error updating')}: {e}"
    return True, ""


def marcar_pagada(cid) -> tuple:
    w = _ws(RECLAMACIONES, C_HEADERS)
    if w is None:
        return False, _motivo_sin_hoja()
    fila, r = _fila(w, RECLAMACIONES, cid)
    if fila is None:
        return False, t("Claim not found.")
    ok, err = _set(w, _CCOL, fila, {"Status": PAGADA})
    if not ok:
        return False, err
    _invalidate()
    return True, t("Claim marked as paid.")


def anular(cid, _con_factura=True) -> tuple:
    """⚠️ Anular la ÚLTIMA es lo único seguro: las siguientes se emitieron restando el
    `WorkDone` de ésta, así que anular una del medio dejaría un hueco en lo acumulado.

    ⚠️ v702 · D3: con ella se anula SU factura. Si esa factura ya tiene cobros, no se hace aquí: hay que decir qué
    pasa con ese dinero, y eso se decide al anular la factura en Invoices (que también cancela esta certificación).
    `_con_factura=False` lo usa `invoices.anular`, que ya está anulando la factura."""
    w = _ws(RECLAMACIONES, C_HEADERS)
    if w is None:
        return False, _motivo_sin_hoja()
    fila, r = _fila(w, RECLAMACIONES, cid)
    if fila is None:
        return False, t("Claim not found.")
    _pid = str(r.get("ProjectID", ""))
    _ultima = max([_num(x.get("Number")) for x in reclamaciones(_pid)], default=0)
    if _num(r.get("Number")) != _ultima:
        return False, t("Only the latest claim can be cancelled: the ones after it were "
                        "issued on top of this one.")
    _fac = factura_de(cid, str(r.get("Group", "")) or None) if _con_factura else {}
    if _fac:
        if round(_num(_fac.get("Collected")), 2) > 0:
            return False, t("Invoice No. {n} of this claim has {m} collected: void it in Finance → Invoices, where "
                            "you choose what happens with that money. That cancels this claim too.",
                            n=_fac.get("Number", ""), m=_dinero(_num(_fac.get("Collected"))))
        from core import invoices as _I
        ok_v, msg_v = _I.anular(str(_fac.get("ID", "")), _desde_reclamacion=True)
        if not ok_v:
            return False, msg_v
    ok, err = _set(w, _CCOL, fila, {"Status": ANULADA})
    if not ok:
        return False, err
    _invalidate()
    return True, (t("Claim cancelled, and its invoice No. {n} voided.", n=_fac.get("Number", "")) if _fac
                  else t("Claim cancelled."))
