# -*- coding: utf-8 -*-
"""Los días en que la EMPRESA no trabaja (v785): festivos, cierres (el parón de Navidad) y días libres de todos (RDO).

Hasta v784 no existían: el plan contaba el 25/12 como un día de obra, unas vacaciones del 21/12 al 01/01 gastaban 10 días en vez de 7,
un festivo que nadie ficha no se pagaba, y un cierre había que registrarlo persona por persona.

**Aquí vive QUÉ días son, y nada más.** Quien los usa pregunta aquí:
- el plan de una obra (`calendario`): ninguno de los tres cuenta, como el sábado y el domingo (D1 del usuario, 24/12);
- el saldo de vacaciones (`ausencias.dias_del_rango`): un FESTIVO no se descuenta;
- la nómina (`ausencias.horas_pagadas_dia`): un festivo de lunes a viernes paga 8 h a quien no es casual (D3).

Un cierre o un RDO, además, deja a cada persona su ausencia (`cierres.cerrar`), porque se paga de una forma u otra en cada uno (D2) y
cada persona puede tener lo suyo. El festivo no: se deriva de esta hoja, y quien entra mañana lo tiene sin que nadie haga nada.

⚠️ Un festivo solo cuenta si está en la hoja. No se aplican los del pasado: las obras y las colillas de antes de v785 se quedan como
estaban. `por_cargar` da los oficiales desde hoy, y la oficina los carga de una vez.

Módulo casi HOJA: no importa `ausencias`, `roster` ni `projects` (ellos lo importan a él).
"""
import logging
from datetime import date, timedelta

import streamlit as st

from core import clock, columnas, pasada, timeclock
from core.calendario import Calendario
from core.i18n import t
from core.num import col_letter, dmy, parse_date

logger = logging.getLogger(__name__)

SHEET = "CompanyDays"
HEADERS = ["ID", "Group", "Kind", "Name", "From", "To", "Pay", "Except", "Status", "CreatedBy", "Created", "EndedBy", "Ended"]
_COL = {h: i + 1 for i, h in enumerate(HEADERS)}

FESTIVO, CIERRE, RDO = "holiday", "shutdown", "rdo"
CLASES = (CIERRE, RDO, FESTIVO)
PAGA_SALDO, PAGA_EMPRESA, SIN_PAGA = "leave", "paid", "unpaid"
PAGAS = (PAGA_SALDO, PAGA_EMPRESA, SIN_PAGA)
ACTIVO, QUITADO = "active", "removed"

# Los festivos OFICIALES de todo el estado, con su fecha y su nombre. ⚠️ Solo los publicados: un año que no está aquí no se calcula, se
# dice (`falta_anio`) y se añade a mano. NSW 2026 y 2027: nsw.gov.au/about-nsw/public-holidays, leída el 24/12/2026. El «Bank
# Holiday» de agosto no está: es solo de los bancos.
_NSW = {
    2026: (("01-01", "New Year's Day"), ("01-26", "Australia Day"), ("04-03", "Good Friday"), ("04-04", "Easter Saturday"),
           ("04-05", "Easter Sunday"), ("04-06", "Easter Monday"), ("04-25", "Anzac Day"), ("04-27", "Anzac Day (additional day)"),
           ("06-08", "King's Birthday"), ("10-05", "Labour Day"), ("12-25", "Christmas Day"), ("12-26", "Boxing Day"),
           ("12-28", "Boxing Day (additional day)")),
    2027: (("01-01", "New Year's Day"), ("01-26", "Australia Day"), ("03-26", "Good Friday"), ("03-27", "Easter Saturday"),
           ("03-28", "Easter Sunday"), ("03-29", "Easter Monday"), ("04-25", "Anzac Day"), ("04-26", "Anzac Day (additional day)"),
           ("06-14", "King's Birthday"), ("10-04", "Labour Day"), ("12-25", "Christmas Day"), ("12-26", "Boxing Day"),
           ("12-27", "Christmas Day (additional day)"), ("12-28", "Boxing Day (additional day)")),
}
OFICIALES = {"NSW": {parse_date(f"{a}-{md}"): n for a, xs in _NSW.items() for md, n in xs}}
# El estado sale de la zona horaria de la empresa. Solo Sídney: con otra no se adivina, y los festivos se añaden a mano.
_REGION = {"Australia/Sydney": "NSW"}


def nombre_clase(k) -> str:
    """El nombre visible de la clase, en el idioma de la pantalla."""
    return {FESTIVO: t("Public holiday"), CIERRE: t("Shutdown"), RDO: t("Rostered day off (RDO)")}.get(str(k), str(k))


def nombre_paga(k) -> str:
    return {PAGA_SALDO: t("From each person's annual leave"), PAGA_EMPRESA: t("Paid by the company"),
            SIN_PAGA: t("Unpaid")}.get(str(k), str(k))


# ── Lectura ──────────────────────────────────────────────────────
def is_configured() -> bool:
    return timeclock._secrets_present()


def _ws():
    if not timeclock._secrets_present():
        return None
    try:
        return timeclock.get_sheet(SHEET, tuple(HEADERS))
    except Exception as e:
        logger.warning("dias_empresa: no se pudo abrir la hoja: %s", e)
        return None


@st.cache_data(ttl=120, show_spinner=False)
def _records_cached(libro: str) -> list:
    """⚠️ SIN cabeceras: leer no crea la hoja (regla v145); la crea la primera escritura. Está en `hojas.HOJAS_LECTURA`."""
    from core import hojas
    return hojas.registros(SHEET) or []


def _records() -> list:
    return _records_cached(timeclock.libro_de(SHEET))          # ⚠️ el libro, en la clave (v378)


def _invalidate():
    from core import hojas
    hojas.invalidar(SHEET)
    try:
        _records_cached.clear()
    except Exception:
        pass


def _rango(r) -> tuple:
    a, b = parse_date(r.get("From")), parse_date(r.get("To"))
    return a, (b or a)


def list_group(grupo, desde=None, hasta=None, clase=None, quitados=False) -> list:
    """Los días de la empresa, por fecha. `desde`/`hasta`: los que tocan ese rango."""
    out = []
    for r in _records():
        if str(r.get("Group", "")) != str(grupo) or (not quitados and str(r.get("Status", "")) != ACTIVO):
            continue
        if clase and str(r.get("Kind", "")) != clase:
            continue
        a, b = _rango(r)
        if not a or (desde and b < desde) or (hasta and a > hasta):
            continue
        out.append(r)
    return sorted(out, key=lambda r: (str(r.get("From", "")), str(r.get("ID", ""))))


def get(grupo, cid) -> dict:
    return next((r for r in _records() if str(r.get("ID", "")) == str(cid) and str(r.get("Group", "")) == str(grupo)), {})


def _fechas(a, b):
    while a and b and a <= b:
        yield a
        a += timedelta(days=1)


def _por_fecha(grupo) -> dict:
    """`{fecha: fila}` de todo lo activo. Un festivo dentro de un cierre MANDA: ese día es festivo (se paga y no gasta saldo)."""
    def _calcula():
        m = {}
        for r in list_group(grupo):
            _f = str(r.get("Kind", "")) == FESTIVO
            for d in _fechas(*_rango(r)):
                if _f or d not in m:
                    m[d] = r
        return m
    return pasada.memo(("dias_empresa", timeclock.libro_de(SHEET), str(grupo)), _calcula)


def de_dia(grupo, d) -> dict:
    """La fila de ese día (un festivo antes que un cierre), o {}."""
    return _por_fecha(grupo).get(d) or {}


def festivos(grupo) -> dict:
    """`{fecha: nombre}` de los festivos cargados."""
    return {d: str(r.get("Name", "")) for d, r in _por_fecha(grupo).items() if str(r.get("Kind", "")) == FESTIVO}


def no_laborables(grupo) -> frozenset:
    """Todo lo que no cuenta en el plan de una obra (D1): festivos, cierres y RDO."""
    return frozenset(_por_fecha(grupo))


def calendario(grupo, inicio, pausas=(), hoy=None) -> Calendario:
    """El calendario del plan de una obra de esa empresa. Todo plan sale de aquí, para que ninguno cuente la Navidad."""
    return Calendario(inicio, pausas, hoy, no_laborables(grupo))


def es_laborable(grupo, d) -> bool:
    """¿La empresa trabaja ese día? De lunes a viernes y sin cerrar."""
    return d.weekday() < 5 and d not in _por_fecha(grupo)


def anterior_laborable(grupo, d) -> date:
    """El último día que se trabajó antes de `d` (o `d`): lo que un aviso de «ayer nadie fichó» tiene que mirar."""
    for _i in range(60):
        if es_laborable(grupo, d):
            return d
        d -= timedelta(days=1)
    return d


def siguiente_laborable(grupo, d) -> date:
    """El primer día que se trabaja desde `d` (o `d`): a dónde abre la ruta un sábado, o la mañana de Navidad."""
    for _i in range(60):
        if es_laborable(grupo, d):
            return d
        d += timedelta(days=1)
    return d


def libra(grupo, usuario, d) -> dict:
    """El día de empresa por el que ESA persona no trabaja ese día, o {} (también si es de los que sí trabajan en él)."""
    r = de_dia(grupo, d)
    return {} if r and str(usuario) in exceptos(r) else r


def exceptos(r) -> set:
    """Quién SÍ trabaja en ese cierre."""
    return {x.strip() for x in str(r.get("Except", "") or "").split(";") if x.strip()}


# ── Festivos oficiales ───────────────────────────────────────────
def region(grupo) -> str:
    """El estado cuyos festivos conoce la app, según la zona de la empresa ("" si no lo sabe)."""
    return _REGION.get(clock._zone_name(grupo), "")


def por_cargar(grupo, hoy=None) -> list:
    """`[(fecha, nombre)]` oficiales de hoy en adelante que la empresa todavía no tiene."""
    hoy = hoy or clock.today(grupo)
    ya = festivos(grupo)
    return [(d, n) for d, n in sorted((OFICIALES.get(region(grupo)) or {}).items()) if d >= hoy and d not in ya]


def falta_anio(grupo, hoy=None) -> int:
    """El primer año, de este o el que viene, cuyos festivos la app NO conoce (0 si los tiene). Se dice, para añadirlos a mano."""
    hoy = hoy or clock.today(grupo)
    con = {d.year for d in (OFICIALES.get(region(grupo)) or {})} | {d.year for d in festivos(grupo)}
    for a in (hoy.year, hoy.year + 1):
        if a not in con:
            return a
    return 0


# ── Escritura ────────────────────────────────────────────────────
def problema(grupo, clase, nombre, desde, hasta, paga="", recs=None) -> str:
    """Por qué no se puede añadir, o "". Sin escribir nada: la ventana lo enseña antes del botón."""
    if clase not in CLASES:
        return t("Unknown kind of company day.")
    a, b = parse_date(desde), parse_date(hasta)
    if not a or not b:
        return t("The dates could not be read.")
    if b < a:
        return t("The end date cannot be earlier than the start date.")
    if (b - a).days > 120:
        return t("That is more than four months: check the dates.")
    if not str(nombre or "").strip():
        return t("Give it a name: it is what everybody will read.")
    if clase != FESTIVO and paga not in PAGAS:
        return t("Say how those days are paid.")
    for r in (list_group(grupo) if recs is None else recs):
        if str(r.get("Group", "")) != str(grupo) or str(r.get("Status", "")) != ACTIVO:
            continue
        # un festivo dentro de un cierre es lo normal (el 1 de enero); dos festivos el mismo día, o dos cierres encima, no
        if (str(r.get("Kind", "")) == FESTIVO) != (clase == FESTIVO):
            continue
        x, y = _rango(r)
        if x and x <= b and a <= y:
            return t("«{n}» already covers {a} → {b}.", n=str(r.get("Name", "")), a=dmy(x), b=dmy(y))
    return ""


def anadir(grupo, filas, quien) -> tuple:
    """Añade días de empresa. `filas` = `[{clase, nombre, desde, hasta, paga, excepto}]`. (ok, [IDs] | mensaje).

    Una lectura fresca y una escritura, bajo el cerrojo de la hoja: dos personas de la oficina cargando a la vez los festivos los
    ponían dos veces."""
    from core import hojas
    if not filas:
        return False, t("There is nothing to add.")
    for f in filas:
        _mal = problema(grupo, f["clase"], f["nombre"], f["desde"], f["hasta"], f.get("paga", ""), recs=[])
        if _mal:
            return False, _mal                       # lo que se puede rechazar sin abrir la hoja (trampa 59)
    w = _ws()
    if w is None:
        return False, t("Google Sheets is not configured.")
    hoy = clock.now(grupo).strftime("%Y-%m-%d %H:%M")
    with hojas.cerrojo(w):
        try:
            recs = columnas.canonizar(w.get_all_records(numericise_ignore=["all"]))
        except Exception as e:
            return False, f"{t('Error saving')}: {e}"
        for f in filas:
            _mal = problema(grupo, f["clase"], f["nombre"], f["desde"], f["hasta"], f.get("paga", ""), recs=recs)
            if _mal:
                return False, _mal
        mx = 0
        for r in recs:
            _i = str(r.get("ID", ""))
            if _i.startswith("CDY-") and _i[4:].isdigit():
                mx = max(mx, int(_i[4:]))
        try:
            ids = hojas.siguientes_ids_libres("CDY-", mx, len(filas), propia=SHEET)
        except hojas.SinIDs:
            return False, hojas.aviso_sin_ids()
        nuevas = [[_id, str(grupo), f["clase"], str(f["nombre"]).strip(), parse_date(f["desde"]).isoformat(),
                   parse_date(f["hasta"]).isoformat(), (PAGA_EMPRESA if f["clase"] == FESTIVO else f.get("paga", "")),
                   ";".join(f.get("excepto") or ()), ACTIVO, str(quien), hoy, "", ""] for _id, f in zip(ids, filas)]
        try:
            w.append_rows(nuevas, value_input_option="RAW")
        except Exception as e:
            return False, f"{t('Error saving')}: {e}"
    _invalidate()
    return True, ids


def poner_excepto(grupo, cid, excepto) -> tuple:
    """Quién SÍ trabaja ese día de empresa (sustituye a los que hubiera). (ok, mensaje). Lo que cambia en las ausencias de cada uno lo
    hace `cierres.cambiar_excepto`."""
    from core import hojas
    w = _ws()
    if w is None:
        return False, t("Google Sheets is not configured.")
    with hojas.cerrojo(w):
        try:
            recs = columnas.canonizar(w.get_all_records(numericise_ignore=["all"]))
        except Exception as e:
            return False, t("Error reading: {e}", e=e)
        fila = next((i + 2 for i, r in enumerate(recs) if str(r.get("ID", "")) == str(cid) and str(r.get("Group", "")) == str(grupo)
                     and str(r.get("Status", "")) == ACTIVO), None)
        if fila is None:
            return False, t("That company day was not found.")
        try:
            w.batch_update([{"range": f"{col_letter(_COL['Except'])}{fila}", "values": [[";".join(sorted(set(excepto or ())))]]}],
                           value_input_option="RAW")
        except Exception as e:
            return False, f"{t('Error saving')}: {e}"
    _invalidate()
    return True, ""


def quitar(grupo, cid, quien) -> tuple:
    """Lo da por quitado (no borra la fila). (ok, mensaje). Lo que dejó en las ausencias lo deshace `cierres.reabrir`."""
    from core import hojas
    w = _ws()
    if w is None:
        return False, t("Google Sheets is not configured.")
    with hojas.cerrojo(w):
        try:
            recs = columnas.canonizar(w.get_all_records(numericise_ignore=["all"]))
        except Exception as e:
            return False, t("Error reading: {e}", e=e)
        fila = next((i + 2 for i, r in enumerate(recs) if str(r.get("ID", "")) == str(cid) and str(r.get("Group", "")) == str(grupo)), None)
        if fila is None:
            return False, t("That company day was not found.")
        if str(recs[fila - 2].get("Status", "")) != ACTIVO:
            return False, t("It had already been removed.")
        try:
            w.batch_update([{"range": f"{col_letter(_COL[c])}{fila}", "values": [[v]]} for c, v in (
                ("Status", QUITADO), ("EndedBy", str(quien)), ("Ended", clock.now(grupo).strftime("%Y-%m-%d %H:%M")))],
                value_input_option="RAW")
        except Exception as e:
            return False, f"{t('Error saving')}: {e}"
    _invalidate()
    return True, t("Company day removed.")
