"""Rastro de cambios: quién tocó qué y cuándo (v342).

## Por qué

`CreadoPor` dice quién CREÓ una fila. No había nada que dijera quién la **cambió**.
En una app donde el **margen**, la **tarifa**, el **presupuesto** y el **avance**
deciden lo que se le cobra a un cliente y lo que se le paga a un trabajador,
*«¿quién puso este margen al 0%?»* es una pregunta que se va a hacer — y hasta ahora
no tenía respuesta.

## Alcance: lo que toca el DINERO, no las 70 escrituras

Registrar los 70 puntos de escritura sería una fila de auditoría por cada clic y una
hoja imposible de leer. Se registran los campos cuyo cambio mueve dinero o cambia el
estado del negocio (`CAMPOS_CLAVE`). Un cambio de nota o de teléfono no entra.

## Coste: 1 escritura por cambio, y solo si algo cambió de verdad

⚠️ `registrar()` compara antes/después y **no escribe nada si el valor es el mismo**.
Guardar un formulario sin tocar nada no ensucia el histórico ni gasta cuota. Y toda
una edición va en UNA fila (los campos en un JSON), no una fila por campo.

⚠️ **Nunca rompe la operación**: si la auditoría falla, el cambio ya se hizo y se
registra el fallo en el log. Perder la anotación es malo; perder el guardado del
usuario porque falló la anotación sería peor.
"""
import json
import logging

import streamlit as st

from core import clock, timeclock

logger = logging.getLogger(__name__)

SHEET = "AuditTrail"
HEADERS = ["ID", "Group", "Date", "User", "Entity", "EntityID",
           "Action", "ChangesJSON"]

# Solo lo que mueve dinero o cambia el estado del negocio.
#
# ⚠️ CADA NOMBRE TIENE QUE SER UNA COLUMNA REAL. Un nombre que no existe en ninguna
# hoja no audita nada — y peor: hace que se anote un cambio que NUNCA se escribió,
# porque `update_project` descarta en silencio las claves que no conoce. Pasó en
# v343 con `MargenPct`, que no existe: **la columna del margen es `MargenMO`**, así
# que justo el campo para el que se construyó esta hoja («¿quién puso el margen a
# 0?») era el único que no se estaba vigilando. Lo cazó ejercitar la escritura
# contra la hoja real, no ningún test. `verif_v344.py` lo comprueba desde ahora.
CAMPOS_CLAVE = {
    # proyecto
    # ⚠️ "MargenMO" salió de aquí al retirar el modelo viejo: ya no se escribe desde
    # ningún sitio, así que vigilarlo sería ruido. Lo que sí mueve dinero hoy es la
    # ganancia por rubro, que ya está más abajo.
    "Budget", "Progress", "Status", "ManualStatus",
    "StartDate", "EndDateEst", "Client", "ClientID", "Name",
    "FieldAssigned", "GroupingID", "WeightInGrouping",
    # persona. ⚠️ `FechaIngreso` (v433) decide el año de vacaciones de esa persona,
    # o sea cuántos días le quedan: moverla mueve su saldo, así que entra aquí en el
    # MISMO lote en que se crea (la regla que v344/v352/v373 aprendieron a base de
    # descubrir campos de dinero sin rastro).
    # ⚠️ `PayrollID` (v484) decide a QUIÉN le paga el proveedor de nómina: no es un
    # importe, pero equivocarlo paga a otra persona. Si un campo mueve dinero entra
    # aquí en el MISMO lote en que se crea — la regla que v344, v352 y v373
    # aprendieron descubriendo campos de dinero sin rastro.
    # ⚠️ v785 · el oficio (`Trade`, v757) decide lo que se le cobra al cliente por esa persona y NO estaba: `set_trade` llamaba a
    # `registrar` y `diff` lo tiraba en silencio. Quinta vez del mismo hueco. Y con él, lo que nace en v785: si es casual (cobra o no
    # los festivos), sus días de vacaciones y de baja al año, y su último día.
    "HourlyRate", "Role", "Group", "Active", "StartedOn", "PayrollID", "Trade", "CasualHistory", "AnnualLeaveDays", "SickLeaveDays",
    "LeftOn",
    # factura / nómina  (el cobro y el pago se siguen por `Estado` + `Cobrado`)
    "Total", "Collected", "TaxPct", "Net", "Base",
    # catálogo (v352): el precio de lo que vendes mueve dinero tanto como el margen.
    # ⚠️ Faltaban al principio y la prueba lo cazó: se cambió un costo de 185,50 a
    # 199,90 y el histórico quedó vacío. Es el mismo fallo que `MargenPct` en v344 —
    # el enganche estaba, el nombre del campo no. El guardián solo comprobaba una
    # dirección (que cada CAMPO_CLAVE exista); ahora también mira que los campos de
    # dinero del catálogo estén en la lista.
    "UnitCost", "EstHours", "HourlyRate",
    # ganancia del proyecto (v373). ⚠️ `GananciaHoraJSON` decide desde v360 lo que se
    # le cobra al cliente por cada hora y llevaba 13 versiones SIN auditar: el mismo
    # hueco que `MargenMO` en v344 y `CostoUnit` en v352, tercera vez. Si un campo
    # mueve dinero, entra aquí en el MISMO lote en que se crea.
    "HourlyProfitJSON", "FixedProfit",
    # ⚠️ v609 · `StagePlanJSON` (v512) decide con qué JUEGO DE PESOS se mide la obra, o sea
    # su avance, que se reclama: cambiarlo mueve dinero. Llevaba sin auditar desde que nació
    # — el hueco de v344/v352/v373 por cuarta vez — y lo destapó la primera migración de
    # catálogo (`stage_progress.migrar_catalogo`), cuyo rastro salía sin el plan.
    "StagePlanJSON",
}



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
        logger.warning("auditoria: no se pudo abrir la hoja: %s", e)
        return None


@st.cache_data(ttl=120, show_spinner=False)
def _records_cached(libro: str) -> list:
    """⚠️ SIN cabeceras a propósito.

    `hojas.registros(titulo, cabeceras)` cae a `get_sheet` cuando la hoja no está
    en el lote, y `get_sheet` **la CREA** — o sea, un "lector" que escribe (regla
    v145). La hoja la crea `registrar()`, que es la escritura. Mientras no se haya
    anotado nada, el historial está vacío y esa es la verdad.
    """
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
    from core import hojas
    hojas.invalidar(SHEET)
    try:
        _records_cached.clear()
    except Exception:
        pass


def _usuario() -> str:
    try:
        return str(st.session_state.get("auth", {}).get("usuario", "") or "")
    except Exception:
        return ""


def _igual(par) -> bool:
    """¿Un `[antes, después]` es el MISMO valor? Como texto, sin espacios, y 40 == 40.0 (v672). Lo que no es un par
    se apunta tal cual."""
    if not isinstance(par, (list, tuple)) or len(par) != 2:
        return False
    a = str("" if par[0] is None else par[0]).strip()
    b = str("" if par[1] is None else par[1]).strip()
    if a == b:
        return True
    try:
        return a != "" and b != "" and abs(float(a) - float(b)) < 1e-9
    except ValueError:
        return False


def diff(antes: dict, despues: dict) -> dict:
    """{campo: [antes, despues]} solo de los CAMPOS_CLAVE que de verdad cambiaron.

    Compara como TEXTO porque así es como viven en la hoja: `40` y `40.0` son el
    mismo valor para el usuario y no deben generar una entrada de histórico.
    """
    out = {}
    for k, nuevo in (despues or {}).items():
        if k not in CAMPOS_CLAVE:
            continue
        viejo = (antes or {}).get(k, "")
        # ⚠️ v610 · `None` → vacío, pero un CERO es un cero: con `str(nuevo or "")` un avance
        # nuevo de 0.0 salía «vacío» y se anotaba «0.0 → 0.0» como un cambio (visto en el
        # rastro de la migración de v609: PRJ-0030 y PRJ-0032).
        a = str("" if viejo is None else viejo).strip()
        b = str("" if nuevo is None else nuevo).strip()
        try:                                     # 40 == 40.0 == "40"
            if a != "" and b != "" and abs(float(a) - float(b)) < 1e-9:
                continue
        except ValueError:
            pass
        if a != b:
            out[k] = [viejo, nuevo]
    return out


def registrar(entidad: str, entidad_id: str, cambios: dict,
              grupo: str = "", accion: str = "editar") -> bool:
    """Anota un cambio. Devuelve True si se escribió (False si no había nada)."""
    # ⚠️ v672 · un campo cuyo valor NO cambia no se apunta, venga de `diff` o armado a mano (H30 del ciclo 2:
    # convertir una cotización ya aceptada apuntaba «Status: accepted → accepted»). Mismo criterio que `diff`:
    # texto, y 40 == 40.0.
    cambios = {k: v for k, v in (cambios or {}).items() if not _igual(v)}
    if not cambios:
        return False                             # nada cambió → no se ensucia el histórico
    w = _ws()
    if w is None:
        return False
    try:
        fila = [f"AUD-{int(clock.now().timestamp())}", str(grupo or ""),
                clock.now().strftime("%Y-%m-%d %H:%M:%S"), _usuario(),
                str(entidad), str(entidad_id), str(accion),
                json.dumps(cambios, ensure_ascii=False)[:4000]]
        w.append_row(fila, value_input_option="RAW")
        _invalidate()
        return True
    except Exception as e:
        # ⚠️ El cambio del usuario YA se hizo. No se re-lanza.
        logger.warning("auditoria: no se pudo anotar %s/%s: %s", entidad, entidad_id, e)
        return False


def historial(grupo: str = None, entidad: str = None, entidad_id: str = None,
              limite: int = 200) -> list:
    """Cambios, del más reciente al más antiguo, con los cambios ya parseados."""
    out = []
    for r in _records():
        if grupo and str(r.get("Group", "")) != str(grupo):
            continue
        if entidad and str(r.get("Entity", "")) != str(entidad):
            continue
        if entidad_id and str(r.get("EntityID", "")) != str(entidad_id):
            continue
        try:
            cam = json.loads(r.get("ChangesJSON", "") or "{}")
        except Exception:
            cam = {}
        out.append({**r, "cambios": cam})
    out.sort(key=lambda x: str(x.get("Date", "")), reverse=True)
    return out[:limite]
