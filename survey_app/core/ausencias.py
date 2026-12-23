"""Ausencias del equipo: vacaciones, día libre y baja por enfermedad (v430).

## Por qué

Hasta ahora la única forma de que alguien constara ausente era que un administrador
le pusiera `OFF` o `LEAVE` a mano en el tablero. O sea: la persona avisaba por fuera
(mensaje, llamada) y alguien tenía que acordarse de reflejarlo. Sin rastro de quién
pidió qué, ni de si se aprobó, ni de cuántos días le quedan.

## Los tres tipos NO tienen el mismo flujo, y eso es deliberado

⚠️ La **baja por enfermedad no se pide por adelantado**: nadie sabe el lunes que el
jueves estará en cama. Se avisa esa mañana o al volver. Meterla en un flujo de
«solicitar → esperar aprobación» haría que la app estorbe justo el día que alguien
está enfermo, y dejaría el tablero mintiendo hasta que un admin entrara a aprobar.
Por eso la enfermedad **se registra ya** (`aprobacion: False`) y el administrador la
ve y la confirma después. Vacaciones y día libre sí van con aprobación previa.

## El saldo se DERIVA, no se guarda

`saldo()` = asignación anual − días ya aprobados de ese tipo en el año. Un saldo
guardado es un número que se desincroniza en cuanto alguien cancela una solicitud o
un admin corrige un rango — el mismo motivo por el que `invoices.estado_cobro` y
`quotes` derivan su estado en vez de almacenarlo (v353).

## Qué NO hace este módulo

No toca el roster ni la nómina: eso lo hacen quienes saben de eso
(`ausencias_ui` → `roster.guardar_persona`, y `payroll` al generar). Aquí solo vive
la solicitud y su estado, para que haya UNA definición de «quién está ausente».
"""
import logging
from datetime import timedelta

import streamlit as st

from core import clock, timeclock
from core import columnas
from core import valores
from core.num import dmy, parse_date as _parse_date

from core.i18n import t
from core.fallos import LecturaFallida
logger = logging.getLogger(__name__)

SHEET = "Absences"
HEADERS = ["ID", "Group", "User", "Name", "Type", "From", "To", "Days",
           "Reason", "Status", "ResolvedBy", "ResolvedDate", "AdminNote",
           "CreatedBy", "Created",
           # ⚠️ `Findes` NO es un detalle: sin ella, un rango pedido «con fines de
           # semana» descuenta 12 días del saldo y la nómina paga 8, porque cada
           # lado recuenta el rango con un criterio distinto. Lo cazó ejercitar la
           # nómina de verdad, no leer el código. Va AL FINAL (migra sola) y su
           # valor se añadió a la fila en el mismo cambio (lección v363: cabecera y
           # fila posicional siempre juntas). Una fila anterior no la trae → "" →
           # días hábiles, que era el comportamiento por defecto.
           "IncludesWeekends",
           # v633 · Qué decide la oficina sobre los días de baja que pasan del saldo (`paid` |
           # `unpaid`; vacío = sin decidir, y no se pagan). Solo la DECISIÓN: cuáles son esos
           # días se deriva, como el saldo (`sobre_saldo`).
           "OverBalancePay"]

_COL = {h: i + 1 for i, h in enumerate(HEADERS)}

# ── Estados de la solicitud ──────────────────────────────────────
PENDIENTE, APROBADA, RECHAZADA, CANCELADA = ("pending", "approved",
                                             "rejected", "cancelled")
ESTADOS = (PENDIENTE, APROBADA, RECHAZADA, CANCELADA)
# Las que ocupan el calendario: una rechazada o cancelada no bloquea a nadie.
VIGENTES = (PENDIENTE, APROBADA)
# v633 · Lo que la oficina decide sobre los días de baja que pasan del saldo
EXCESO_PAGA, EXCESO_NO = "paid", "unpaid"

# ── Los tipos ────────────────────────────────────────────────────
# `estado_roster` reusa los estados que el tablero YA pinta (`roster.ESTADOS`) en vez
# de inventar otros: el histórico, los colores y `_opciones` siguen funcionando sin
# tocarlos. El tipo concreto viaja en la NOTA del día.
# `dias_anio` y `pagado` son los valores de arranque (AU, jornada completa) y se
# pueden ajustar por grupo — como el margen y el impuesto (v353). ⚠️ Esto NO es un
# motor de convenio: es un registro con saldo, y la app no calcula derechos legales.
# ⚠️ El icono es un EMOJI, no un `:material/…:`. Medido en el Cloud: las OPCIONES de
# un `st.selectbox` se pintan como texto plano —sin nodo de icono y con la fuente del
# cuerpo—, así que el `:material/sick:` salía LITERAL en pantalla. En `st.radio` sí
# se interpreta (v234, verificado en vivo), pero en un selectbox no. Un solo campo, y
# emoji, que se pinta en cualquier sitio.
VACACIONES, ENFERMEDAD, LIBRE = "vacaciones", "enfermedad", "libre"
TIPOS = {
    VACACIONES: {"nombre": "Annual leave", "estado_roster": "LEAVE",
                 "aprobacion": True,  "pagado": True,  "dias_anio": 20,
                 "emoji": "🌴"},
    ENFERMEDAD: {"nombre": "Sick leave", "estado_roster": "LEAVE",
                 # ⚠️ Sin aprobación previa: ver el docstring del módulo.
                 "aprobacion": False, "pagado": True,  "dias_anio": 10,
                 "emoji": "🤒"},
    LIBRE:      {"nombre": "Day off", "estado_roster": "OFF",
                 "aprobacion": True,  "pagado": False, "dias_anio": 0,
                 "emoji": "📅"},
}

def nombre_tipo(tipo) -> str:
    """El nombre visible de un tipo de ausencia, en el idioma de la PANTALLA.

    ⚠️ La traducción va aquí y NO dentro de `TIPOS`: ese dict se construye al
    importar el módulo, cuando no hay sesión, así que un `t()` ahí quedaría
    congelado en el idioma de ese instante (el fallo de `auth.SESION_OCUPADA`,
    v445). `TIPOS` guarda el texto BASE, que es el dato; esto lo traduce al pintarlo.

    ⚠️ En los CORREOS no se usa: un aviso que sale de la empresa va en el idioma
    base, pase lo que pase (regla v436).
    """
    return t(str(TIPOS.get(str(tipo), {}).get("nombre", tipo)))


# Horas que vale un día de ausencia PAGADA en la nómina. Se usa solo para eso.
HORAS_DIA = 8.0


def _libro_de(_hoja) -> str:
    return timeclock.libro_de(_hoja)          # v769 · una sola definición: sin poder saberlo, lanza


def is_configured() -> bool:
    return timeclock._secrets_present()


def _ws():
    if not timeclock._secrets_present():
        return None
    try:
        return timeclock.get_sheet(SHEET, tuple(HEADERS))
    except Exception as e:
        logger.warning("ausencias: no se pudo abrir la hoja: %s", e)
        return None


@st.cache_data(ttl=120, show_spinner=False)
def _records_cached(libro: str) -> list:
    """⚠️ SIN cabeceras: `registros(t, cabeceras)` cae a `get_sheet`, que CREA la
    hoja (regla v145). La crea la primera ESCRITURA, no una lectura."""
    from core import hojas
    return hojas.registros(SHEET) or []


def _records():
    """⚠️ El id del libro va en la CLAVE de caché (v378): sin él, `st.cache_data`
    —compartida por proceso— serviría al segundo cliente lo del primero."""
    return _records_cached(_libro_de(SHEET))


def _invalidate():
    from core import hojas                      # v339: tirar también el LOTE
    hojas.invalidar(SHEET)
    try:
        _records_cached.clear()
    except Exception:
        pass


# ── Utilidades de fechas ─────────────────────────────────────────
def dias_del_rango(desde, hasta, incluir_findes: bool = False) -> list:
    """Los días naturales de un rango, de lunes a viernes salvo que se pidan todos.

    ⚠️ Por defecto NO cuenta sábado ni domingo: descontar del saldo un fin de semana
    que nadie iba a trabajar es cobrarle a alguien días que no gasta. El tablero sí
    admite fin de semana desde v390, así que se puede pedir con `incluir_findes`.
    """
    d0, d1 = _parse_date(desde), _parse_date(hasta)
    if not d0 or not d1 or d1 < d0:
        return []
    out, d = [], d0
    while d <= d1:
        if incluir_findes or d.weekday() < 5:
            out.append(d)
        d += timedelta(days=1)
    return out


def incluye_findes(r: dict) -> bool:
    """¿Ese rango se pidió contando sábado y domingo? (columna `Findes`).

    Una fila anterior a la columna devuelve False, que es lo que hacía entonces.
    """
    return str(r.get("IncludesWeekends", "")).strip().upper() in ("SI", "SÍ", "TRUE", "1")


def _solapan(a0, a1, b0, b1) -> bool:
    """Intersección de intervalos CERRADOS (el criterio de v364 en las nóminas)."""
    return a0 <= b1 and b0 <= a1


# ── Lecturas ─────────────────────────────────────────────────────
def list_group(grupo, estado=None, usuario=None) -> list:
    out = [r for r in _records() if str(r.get("Group", "")) == str(grupo)]
    if estado:
        out = [r for r in out if str(r.get("Status", "")) == estado]
    if usuario is not None:
        out = [r for r in out if str(r.get("User", "")) == str(usuario)]
    return sorted(out, key=lambda r: str(r.get("From", "")), reverse=True)


def pendientes(grupo) -> list:
    """Lo que espera decisión del administrador."""
    return [r for r in list_group(grupo, estado=PENDIENTE)]


def get(aid: str) -> dict:
    return next((r for r in _records() if str(r.get("ID", "")) == str(aid)), {})


def ausentes_en(grupo, dia=None) -> list:
    """Quién está fuera un día concreto (aprobadas y pendientes de enfermedad).

    ⚠️ Cuenta las PENDIENTES además de las aprobadas: una solicitud sin resolver ya
    es un aviso de que esa persona probablemente no esté, y el admin necesita verlo
    ANTES de asignarle una obra — no después de aprobarla.
    """
    dia = dia or clock.today(grupo)
    out = []
    for r in _records():
        if str(r.get("Group", "")) != str(grupo):
            continue
        if str(r.get("Status", "")) not in VIGENTES:
            continue
        d0, d1 = _parse_date(r.get("From")), _parse_date(r.get("To"))
        if d0 and d1 and d0 <= dia <= d1:
            out.append(r)
    return out


def _mismo_dia_mes(anio, mes, dia):
    """La fecha (anio, mes, dia), retrocediendo si ese día no existe ese año.

    ⚠️ Existe por el **29 de febrero**: quien entró un 29/02 no tiene aniversario en
    los años normales, y `date(2027, 2, 29)` lanza. Se usa el 28.
    """
    from datetime import date as _date
    while dia > 28:
        try:
            return _date(anio, mes, dia)
        except ValueError:
            dia -= 1
    from datetime import date as _d2
    return _d2(anio, mes, dia)


def periodo_saldo(grupo, usuario, ref=None) -> dict:
    """El «año de vacaciones» vigente de esa persona: {desde, hasta, origen}.

    ⚠️ Va por el **ANIVERSARIO de alta** de cada uno (decisión del usuario, v433), que
    es lo habitual en AU: quien entró un 15 de marzo cuenta de 15/03 a 14/03. No por
    año natural — con el año natural, el saldo de todo el equipo se reiniciaba el 1 de
    enero aunque cada uno lleve en la empresa desde un mes distinto.

    ⚠️ Sin `FechaIngreso` NO se inventa un aniversario: se cae al año natural y se
    dice (`origen: "natural"`), para que la pantalla pueda avisar de que ese saldo es
    una estimación. Un saldo que parece exacto y no lo es es peor que uno que avisa
    (la lección de v325 y de «sin tarifa» vs «de baja»).
    """
    from datetime import date as _date
    ref = ref or clock.today(grupo)
    try:
        from core import auth
        fi = auth.fecha_ingreso(usuario)
    except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
        raise
    except Exception as e:
        logger.warning("ausencias.periodo_saldo: %s", e)
        fi = None
    if fi:
        anio = ref.year if (ref.month, ref.day) >= (fi.month, fi.day) else ref.year - 1
        d0 = _mismo_dia_mes(anio, fi.month, fi.day)
        d1 = _mismo_dia_mes(anio + 1, fi.month, fi.day) - timedelta(days=1)
        return {"desde": d0, "hasta": d1, "origen": "aniversario", "ingreso": fi}
    return {"desde": _date(ref.year, 1, 1), "hasta": _date(ref.year, 12, 31),
            "origen": "natural", "ingreso": None}


def sobre_saldo(grupo, usuario, tipo) -> dict:
    """v633 · {id de la ausencia: [días que pasan del saldo]} de un tipo que se registra sin
    aprobación (la baja): las otras no pasan del saldo, `solicitar` no lo deja.

    ⚠️ DERIVADO, como `saldo` (ver el módulo): se recorren las aprobadas por orden y gastan saldo
    hasta agotarlo, periodo a periodo. Guardar «10 de más» se desincroniza: cancelar otra baja
    devuelve días y esos 10 seguirían sin pagarse. Solo se guarda la DECISIÓN de la oficina."""
    cfg = TIPOS.get(tipo, {})
    tope = float(cfg.get("dias_anio", 0) or 0)
    if tope <= 0 or cfg.get("aprobacion", True):
        return {}
    filas = sorted((r for r in _records() if str(r.get("Group", "")) == str(grupo)
                    and str(r.get("User", "")) == str(usuario)
                    and str(r.get("Type", "")) == str(tipo)
                    and str(r.get("Status", "")) == APROBADA),
                   key=lambda r: (str(r.get("From", "")), str(r.get("ID", ""))))
    gastados, p, out = {}, None, {}
    for r in filas:
        for d in dias_del_rango(r.get("From"), r.get("To"), incluye_findes(r)):
            if p is None or not p["desde"] <= d <= p["hasta"]:
                p = periodo_saldo(grupo, usuario, d)
            if gastados.get(p["desde"], 0) < tope:
                gastados[p["desde"]] = gastados.get(p["desde"], 0) + 1
            else:
                out.setdefault(str(r.get("ID", "")), []).append(d)
    return out


def sin_pagar(grupo, usuario, tipo) -> dict:
    """v633 · {id: días que NO se pagan}: los que pasan del saldo, salvo que la oficina haya dicho
    que sí. ⚠️ Sin decidir tampoco se pagan (decisión del usuario): un pago de más cuesta más de
    recuperar que uno que se añade después."""
    m = sobre_saldo(grupo, usuario, tipo)
    if not m:
        return {}
    pagados = {str(r.get("ID", "")) for r in _records()
               if str(r.get("OverBalancePay", "")).strip() == EXCESO_PAGA}
    return {a: set(d) for a, d in m.items() if a not in pagados}


def exceso_de(r) -> dict:
    """v633 · {dias, decision} de una ausencia: lo que pasa del saldo y qué decidió la oficina
    (`paid` | `unpaid` | "" sin decidir)."""
    dias = []
    if str(r.get("Status", "")) == APROBADA:
        dias = sobre_saldo(r.get("Group"), r.get("User"), str(r.get("Type", ""))).get(
            str(r.get("ID", "")), [])
    return {"dias": dias, "decision": str(r.get("OverBalancePay", "")).strip()}


def excesos_por_decidir(grupo, desde=None, hasta=None) -> list:
    """v633 · Las bajas con días sobre el saldo sin decidir, con `dias` dentro del rango si se da.
    Las usan Payroll y el parte de horas para decirlo ANTES de pagar."""
    d0, d1 = _parse_date(desde), _parse_date(hasta)
    out = []
    for r in _records():
        if str(r.get("Group", "")) != str(grupo):
            continue
        ex = exceso_de(r)
        _d = [d for d in ex["dias"] if not (d0 and d1) or d0 <= d <= d1]
        if _d and not ex["decision"]:
            out.append({"id": str(r.get("ID", "")), "usuario": str(r.get("User", "")),
                        "nombre": str(r.get("Name") or r.get("User", "")), "dias": _d})
    return out


def dias_usados(grupo, usuario, tipo, desde=None, hasta=None, estado=APROBADA) -> float:
    """Días APROBADOS de ese tipo DENTRO del periodo [desde, hasta] (base del saldo).
    `estado`: los que siguen esperando decisión (v627), para `saldo`.

    ⚠️ Cuenta los DÍAS que caen dentro, no las filas cuyo `Desde` cae en el año. Antes
    una ausencia se descontaba ENTERA del año en que empezaba, así que unas vacaciones
    de Navidad (28/12 → 08/01, 10 días hábiles) le quitaban **los 10 a 2026** y **0 a
    2027**, cuando en realidad son 4 y 6. El total salía bien y el reparto por año, no.

    ⚠️ Solo las aprobadas: contar las pendientes haría que el saldo bajara antes de
    que nadie decidiera nada, y una solicitud rechazada devolvería días que nunca se
    gastaron. La enfermedad se registra ya aprobada, así que cuenta desde el aviso.

    ⚠️ v633 · Un día sobre el saldo que no se paga no gasta saldo: si no, 20 días de baja con 10 de
    saldo dejaban «usados 20» aunque se pagaran 10.
    """
    if desde is None or hasta is None:
        p = periodo_saldo(grupo, usuario)
        desde, hasta = p["desde"], p["hasta"]
    d0, d1 = _parse_date(desde), _parse_date(hasta)
    if not d0 or not d1:
        return 0.0
    tot = 0
    _fuera = sin_pagar(grupo, usuario, tipo) if estado == APROBADA else {}
    for r in _records():
        if (str(r.get("Group", "")) != str(grupo)
                or str(r.get("User", "")) != str(usuario)
                or str(r.get("Type", "")) != str(tipo)
                or str(r.get("Status", "")) != estado):
            continue
        # los MISMOS días que se pidieron (con o sin fin de semana), recortados al
        # periodo — la misma regla que usa el pago (`horas_pagadas_grupo`)
        _no = _fuera.get(str(r.get("ID", "")), ())
        tot += sum(1 for d in dias_del_rango(r.get("From"), r.get("To"),
                                             incluye_findes(r))
                   if d0 <= d <= d1 and d not in _no)
    return round(float(tot), 1)


def saldo(grupo, usuario, tipo, ref=None) -> dict:
    """{asignados, usados, restantes, pendientes, disponibles, periodo} — DERIVADO, nunca
    guardado (ver módulo).

    v627 · `restantes` sigue siendo lo que de verdad queda; `disponibles` descuenta además lo
    que espera decisión: con 20 días se podían pedir 20 y otros 20 en otras fechas, y el saldo
    seguía diciendo 20 (las pendientes no bajan `restantes`, ver `dias_usados`)."""
    cfg = TIPOS.get(tipo, {})
    asignados = float(cfg.get("dias_anio", 0) or 0)
    p = periodo_saldo(grupo, usuario, ref)
    usados = dias_usados(grupo, usuario, tipo, p["desde"], p["hasta"])
    pend = dias_usados(grupo, usuario, tipo, p["desde"], p["hasta"], estado=PENDIENTE)
    return {"asignados": asignados, "usados": usados,
            "restantes": round(asignados - usados, 1), "pendientes": pend,
            "disponibles": round(asignados - usados - pend, 1),
            "ilimitado": asignados <= 0, "periodo": p}


def por_periodo(grupo, usuario, tipo, fechas) -> list:
    """`[{**saldo, dias, exceso}]`: lo que esas FECHAS gastan en cada año de vacaciones que tocan, en orden.

    ⚠️ v774 · HOR-05: el saldo se miraba siempre en el año de HOY. El 01/12, con 20 días libres, tres peticiones de 20 días del
    año que viene pasaban las tres (60 días de 20), y al revés: gastados los de este, se negaban los del que viene."""
    out = []
    for d in sorted(_parse_date(x) for x in fechas or []):
        if not out or not out[-1]["periodo"]["desde"] <= d <= out[-1]["periodo"]["hasta"]:
            out.append({**saldo(grupo, usuario, tipo, ref=d), "dias": 0})
        out[-1]["dias"] += 1
    for x in out:
        x["exceso"] = 0 if x["ilimitado"] else max(0, int(x["dias"] - max(x["disponibles"], 0)))
    return out


def exceso(grupo, usuario, tipo, fechas) -> int:
    """v627 · Cuántos de esos días pasan del saldo disponible de SU año (0 si el tipo no tiene tope)."""
    return sum(x["exceso"] for x in por_periodo(grupo, usuario, tipo, fechas))


def anio_txt(p, grupo) -> str:
    """«(leave year 10/01/2027 → 09/01/2028)», solo si no es el año de hoy (v774 · HOR-05: de cuál se habla)."""
    if p["desde"] <= clock.today(grupo) <= p["hasta"]:
        return ""
    return " " + t("(leave year {a} → {b})", a=dmy(p["desde"]), b=dmy(p["hasta"]))


def solapadas(grupo, usuario, desde, hasta, excluir=None, recs=None) -> list:
    """Ausencias VIGENTES de esa persona que pisan el rango pedido.

    ⚠️ Mismo criterio que v364 con las nóminas: comprobar la terna exacta no basta,
    porque el caso que hace daño es el rango que se MONTA sobre otro. Pedir dos veces
    los mismos días descontaría el saldo dos veces.
    """
    d0, d1 = _parse_date(desde), _parse_date(hasta)
    if not d0 or not d1:
        return []
    out = []
    # v768 · D3: `recs` = una lectura FRESCA (la de `solicitar`, bajo el cerrojo); sin ella, la caché
    for r in (_records() if recs is None else recs):
        if (str(r.get("Group", "")) != str(grupo)
                or str(r.get("User", "")) != str(usuario)
                or str(r.get("Status", "")) not in VIGENTES):
            continue
        if excluir and str(r.get("ID", "")) == str(excluir):
            continue
        e0, e1 = _parse_date(r.get("From")), _parse_date(r.get("To"))
        if e0 and e1 and _solapan(d0, d1, e0, e1):
            out.append(r)
    return out


def horas_pagadas_grupo(grupo, desde, hasta) -> dict:
    """Horas de ausencia PAGADA de TODO el grupo en un periodo, en UNA pasada.

    ⚠️ Esto es lo que evita que aprobar unas vacaciones signifique cobrar $0: la base
    de la nómina sale de las horas FICHADAS (`timeclock.horas_por_usuario_rango`), y
    quien está de vacaciones no ficha. Devuelve `{usuario: {horas, dias, por_tipo,
    nombre, recortados}}`.

    ⚠️ **UN DÍA VALE UNA JORNADA, NUNCA DOS** (decisión del usuario, v432). Si esa
    persona además FICHÓ ese día, la ausencia paga solo lo que FALTA hasta la jornada:
    fichó 3 h → se le añaden 5; fichó 8,75 → no se le añade nada. Sin esto se cobraba
    dos veces el mismo día — medido en la hoja real: 8,75 h trabajadas + 8 h de baja =
    $670 por un día, y ninguna línea de la colilla se veía mal (solo el total del día
    delataba). Es el fallo de v364 con otra forma.
    ⚠️ Lo recortado se DEVUELVE (`recortados`) en vez de aplicarse en silencio: un
    ajuste de dinero que nadie ve es la mitad del problema que se viene a arreglar.

    ⚠️ Solo cuenta los días que caen DENTRO del periodo pedido: una ausencia a caballo
    de dos nóminas se reparte, no se paga entera en la primera.

    ⚠️ Es de GRUPO y no por persona a propósito: `payroll.generar` la necesita para
    todo el equipo, y llamarla en el bucle recorrería la lista una vez por trabajador.
    `horas_pagadas` (una persona) sale de aquí, para que haya UNA definición de qué
    día de ausencia se paga (la lección de los cinco `_num` divergentes de v323).
    ⚠️ v484 — AGREGA desde `horas_pagadas_dia`, que es donde vive el criterio. Antes
    lo calculaba aquí, y el parte de horas necesita el mismo dato día a día: dos
    implementaciones del mismo «qué se paga» acaban pagando días distintos (v323).
    """
    out = {}
    for clave, e in horas_pagadas_dia(grupo, desde, hasta).items():
        horas = 0.0
        for _porh in e["dias"].values():
            for _h in _porh.values():
                horas = round(horas + _h, 2)
        out[clave] = {"horas": horas, "dias": e["dias_contados"],
                      "por_tipo": dict(e["por_tipo"]), "nombre": e["nombre"],
                      "recortados": list(e["recortados"])}
    return out


def horas_pagadas_dia(grupo, desde, hasta) -> dict:
    """La ausencia PAGADA día a día y por tipo, que es la forma que pide un parte.

    `{usuario: {nombre, dias: {date: {tipo: horas}}, por_tipo: {tipo: n_dias},
      dias_contados: n, recortados: [...]}}`

    ⚠️ **Aquí vive el criterio de v432** —«un día vale UNA jornada, nunca dos»— y
    `horas_pagadas_grupo` agrega desde aquí. Si cada una lo calculara por su cuenta,
    la nómina y el parte de horas podrían pagar días distintos, y eso no lo delata
    ninguna línea de la colilla: solo el total del día.

    ⚠️ `por_tipo` y `dias_contados` cuentan TODOS los días del rango, incluidos los
    que pagan 0 porque esa persona trabajó la jornada entera. Es la semántica de
    siempre y se conserva a propósito: son días de ausencia CONCEDIDOS, que es lo que
    descuenta del saldo, y no horas pagadas.

    ⚠️ Y no lleva tope por día: dos ausencias aprobadas sobre el mismo día pagarían
    dos veces, pero `solicitar` **ya impide** los solapes (`solapadas`), así que poner
    el tope aquí sería arreglar un caso que la app no permite — y cambiaría el agregado
    que la nómina ya usa. Si algún día se edita la hoja a mano, ese tope es su propio
    cambio con su propia prueba.

    ⚠️ v633 · Un día de baja que pasa del saldo no está aquí hasta que la oficina diga que se paga
    (`sin_pagar`). Nómina, parte de horas y Xero salen de esta función: con este filtro basta.
    Quien solo tiene esos días no aparece, y así no se le emite una colilla de $0.
    """
    d0, d1 = _parse_date(desde), _parse_date(hasta)
    if not d0 or not d1:
        return {}
    # jornada ya fichada, día a día, para no pagar dos veces el mismo día
    try:
        # ⚠️ v774 · HOR-02/GAS-02: solo jornadas CERRADAS. Una olvidada abierta contaba «hasta ahora» (24 h al día) y dejaba a
        # 0 las vacaciones pagadas de los días siguientes, que ninguna colilla recuperaba
        fichadas = timeclock.horas_por_usuario_dia(grupo, d0, d1, solo_cerradas=True)
    except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
        raise
    except Exception as e:
        # ⚠️ Si esto falla NO se paga a ciegas la jornada completa: se deja el día sin
        # recorte y se dice en `recortados`, para que el aviso de la nómina lo saque.
        logger.warning("ausencias: no se pudieron leer las horas fichadas: %s", e)
        fichadas = {}
    out, _fuera = {}, {}
    for r in _records():
        if (str(r.get("Group", "")) != str(grupo)
                or str(r.get("Status", "")) != APROBADA):
            continue
        tipo = str(r.get("Type", ""))
        if not TIPOS.get(tipo, {}).get("pagado"):
            continue
        # ⚠️ Los MISMOS días que se descontaron del saldo, no un recuento propio:
        # si el rango se pidió con fin de semana, `Dias` los cuenta y la paga
        # también. Lo contrario le quitaba 12 días de saldo pagándole 8.
        clave = str(r.get("User", ""))
        if (clave, tipo) not in _fuera:
            _fuera[(clave, tipo)] = sin_pagar(grupo, clave, tipo)
        _no = _fuera[(clave, tipo)].get(str(r.get("ID", "")), ())
        _d = [d for d in dias_del_rango(r.get("From"), r.get("To"),
                                        incluye_findes(r))
              if d0 <= d <= d1 and d not in _no]
        if not _d:
            continue
        e = out.setdefault(clave, {"nombre": str(r.get("Name") or clave),
                                   "dias": {}, "por_tipo": {},
                                   "dias_contados": 0.0, "recortados": []})
        _suyas = fichadas.get(clave, {})
        for d in _d:
            _ya = float(_suyas.get(d, 0.0) or 0.0)
            _pag = max(0.0, HORAS_DIA - _ya)
            # ⚠️ Se guarda incluso el 0: ese día EXISTE como ausencia concedida, y el
            # parte tiene que poder decir «no pagó nada porque trabajó la jornada».
            _pd = e["dias"].setdefault(d, {})
            _pd[tipo] = round(_pd.get(tipo, 0.0) + _pag, 2)
            if _ya > 0:
                e["recortados"].append({"fecha": d, "fichadas": round(_ya, 2),
                                        "pagadas": round(_pag, 2), "tipo": tipo})
        e["por_tipo"][tipo] = e["por_tipo"].get(tipo, 0) + len(_d)
        e["dias_contados"] += len(_d)
    return out


def horas_pagadas(grupo, usuario, desde, hasta) -> dict:
    """Lo mismo, para UNA persona. Delega para no duplicar el criterio."""
    return (horas_pagadas_grupo(grupo, desde, hasta).get(str(usuario))
            or {"horas": 0.0, "dias": 0.0, "por_tipo": {},
                "nombre": str(usuario), "recortados": []})


def etiqueta_ausencias(por_tipo: dict) -> str:
    """«Annual leave (5 d) · Sick leave (2 d)» — el concepto de la COLILLA.

    ⚠️ Va en el idioma BASE a propósito, y por eso lee `TIPOS[...]["nombre"]` crudo
    en vez de `nombre_tipo()`: esto se imprime en la colilla y se guarda como
    concepto de la nómina, o sea un DOCUMENTO — su idioma no puede depender de cómo
    tenga la pantalla quien pulsa «generar» (regla v436).

    ⚠️ La variable del generador se llama `_tp` y no `t`: aquí no tapa nada (una
    comprensión tiene su propio ámbito, trampa nº3), pero el día que alguien meta un
    `t(...)` dentro de este generador se encontraría con el tipo de ausencia en vez
    de la función, y eso no lo ve ni `compileall` ni el import.
    """
    return " · ".join(
        f"{TIPOS.get(_tp, {}).get('nombre', _tp)} ({int(n)} d)"
        for _tp, n in sorted((por_tipo or {}).items()))


# ── Enganche con el PLANIFICADOR ─────────────────────────────────
def choques(grupo, usuario, desde, hasta) -> list:
    """Obras a las que esa persona YA está asignada dentro del rango.

    ⚠️ Esto es «todo lo que implica» aprobar: si alguien pide una semana en la que ya
    tiene tres obras, aprobar sin mirar deja esas obras sin nadie **y nadie se entera**
    hasta el lunes. Se le enseña al administrador ANTES de decidir.

    Devuelve `[{fecha, dia, asig, etiqueta, proyecto_id}]`, solo lo que es TRABAJO:
    un `OFF` o un `LEAVE` que ya estuviera puesto no es un choque, es lo mismo que se
    está pidiendo.
    """
    from core import roster as R
    out = []
    dias = dias_del_rango(desde, hasta, incluir_findes=True)
    if not dias:
        return out
    # Una lectura por SEMANA, no por día (con 15 días serían 15 lecturas).
    for lunes in sorted({R.lunes_de(d) for d in dias}):
        try:
            sem = R.get_semana(grupo, lunes)
        except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
            raise
        except Exception as e:
            logger.warning("ausencias.choques: %s", e)
            continue
        celdas = (sem.get(str(usuario), {}) or {})
        tidx = None
        for d in dias:
            if R.lunes_de(d) != lunes:
                continue
            dia = R.DIAS_TODOS[d.weekday()]
            raw = R._norm_cell(celdas.get(dia, {}))
            for it in raw.get("items", []):
                asig = str(it.get("asig", "") or "")
                if not asig or asig in R.ESTADOS:      # OFF/LEAVE no es un choque
                    continue
                if tidx is None:
                    tidx = R.trabajos_idx(grupo)
                out.append({"fecha": d, "dia": dia, "asig": asig,
                            "etiqueta": R.etiqueta_de(asig, tidx),
                            "proyecto_id": R.proyecto_de(asig, tidx)})
    return out


def aplicar_al_roster(a: dict, quitar: bool = False) -> tuple:
    """Escribe (o retira) la ausencia en el planificador. Devuelve (ok, n_dias|error).

    ⚠️ **PISA lo que hubiera** en esos días, a propósito: si la ausencia está aprobada,
    esa persona no está, y dejar la obra asignada haría que el tablero, la ruta del día
    y «plan vs real» siguieran contando con ella. Lo que se pisó se le enseña antes al
    administrador (`choques`), para que decida el sustituto con la información delante
    en vez de descubrirlo el lunes.

    ⚠️ `quitar=True` NO devuelve la asignación anterior: se limpia el día. Restaurar
    una obra que quizá ya se reasignó a otra persona sería peor que dejar el hueco —
    un hueco se ve en la cobertura del día; un doble asignado, no.

    Una escritura por SEMANA (`guardar_persona` escribe la fila entera), no por día.
    """
    from core import roster as R
    tipo = str(a.get("Type", ""))
    cfg = TIPOS.get(tipo, {})
    estado = cfg.get("estado_roster", "OFF")
    usuario = str(a.get("User", ""))
    grupo = str(a.get("Group", ""))
    # Se recorren TODOS los días del rango, fin de semana incluido (para QUITAR lo que puso, aunque sea de antes de
    # v676); al PONER, el sábado y el domingo solo si la ausencia los incluye o ese día tenía trabajo (v676, abajo).
    dias = dias_del_rango(a.get("From"), a.get("To"), incluir_findes=True)
    if not dias:
        return False, t("The range has no days.")
    nota = f"{cfg.get('nombre', tipo)} · {a.get('ID', '')}"
    n = 0
    for lunes in sorted({R.lunes_de(d) for d in dias}):
        try:
            _de_esta = []

            def _cambia(celdas, _lun=lunes, _n=_de_esta):
                # ⚠️ v769 · HOR-04: `celdas` es la fila de la HOJA, leída bajo el cerrojo; antes salía de la caché
                for d in dias:
                    if R.lunes_de(d) != _lun:
                        continue
                    dia = R.DIAS_TODOS[d.weekday()]
                    if quitar:
                        # solo se retira lo que puso ESTA ausencia (por su ID en la nota)
                        _c = R._norm_cell(celdas.get(dia, {}))
                        if str(a.get("ID", "")) in str(_c.get("nota", "")):
                            celdas.pop(dia, None)
                            _n.append(dia)
                    elif d.weekday() >= 5 and not incluye_findes(a) and not [
                            it for it in R._norm_cell(celdas.get(dia, {}))["items"] if it["asig"] not in R.ESTADOS]:
                        # ⚠️ v676 · el fin de semana, solo si la ausencia lo incluye o ese día tenía trabajo (que se
                        # libera): marcarlo siempre llenaba sábado y domingo de «Leave» y abría sus columnas (H15 del ciclo 3)
                        continue
                    else:
                        celdas[dia] = {"asig": estado, "nota": nota}
                        _n.append(dia)
                return celdas

            ok, msg = R.cambiar_persona(grupo, lunes, usuario, _cambia)
            n += len(_de_esta)
            if not ok:
                return False, msg
        except Exception as e:
            logger.warning("ausencias.aplicar_al_roster: %s", e)
            return False, str(e)
    return True, n


def sustitutos(grupo, fecha, proyecto_id=None, excluir=None) -> list:
    """Quién podría cubrir ese día: libre, sin ausencia y con los certificados.

    Reusa lo que ya sabe la app en vez de inventar un criterio nuevo: `roster` dice
    quién tiene el día ocupado y `credentials.compliance` si cumple lo que la obra
    exige (v219). Devuelve `[{usuario, nombre, cumple, faltan}]`.
    """
    from core import roster as R, auth
    fuera = {str(x.get("User", "")) for x in ausentes_en(grupo, fecha)}
    try:
        gente = [u for u in auth.list_users(grupo)
                 if str(u.get("Role", "")) == "field"
                 and str(u.get("Active", "SI")).upper() != "NO"]
    except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
        raise
    except Exception:
        return []
    try:
        sem = R.get_semana(grupo, R.lunes_de(fecha))
    except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
        raise
    except Exception:
        sem = {}
    dia = R.DIAS_TODOS[fecha.weekday()]
    _req = []
    if proyecto_id:
        try:
            from core import projects as P
            _p = P.get_project(proyecto_id) or {}
            _req = [x.strip() for x in str(_p.get("RequiredCerts", "")).split(";") if x.strip()]
        except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
            raise
        except Exception:
            _req = []
    out = []
    for u in gente:
        us = str(u.get("User", ""))
        if us == str(excluir) or us in fuera:
            continue
        if R._norm_cell((sem.get(us, {}) or {}).get(dia, {})).get("items"):
            continue                                   # ese día ya tiene algo
        cumple, faltan = True, []
        if _req:
            try:
                from core import credentials as C
                _c = C.compliance(us, _req)
                cumple = bool(_c.get("cumple"))
                faltan = [t for t, e in (_c.get("por_tipo") or {}).items()
                          if e in ("falta", "vencido")]
            except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
                raise
            except Exception:
                pass
        out.append({"usuario": us, "nombre": str(u.get("Name") or us),
                    "cumple": cumple, "faltan": faltan})
    # los que cumplen primero: el admin ve antes a quien puede ir de verdad
    return sorted(out, key=lambda x: (not x["cumple"], x["nombre"]))


# ── Escrituras ───────────────────────────────────────────────────
def _next_id(recs) -> str:
    """AUS-#### sin reciclar (v427/v428): el ID de una ausencia se referencia desde el
    roster (en la nota del día), así que reutilizarlo mezclaría dos historiales."""
    mx = 0
    for r in recs:
        i = str(r.get("ID", ""))
        if i.startswith("AUS-"):
            try:
                mx = max(mx, int(i.split("-")[1]))
            except Exception:
                pass
    # ⚠️ v768 · A16: sin un `except` que dé el ID de respaldo: `siguientes_ids_libres` ya tiene su propia red,
    # y un `max + 1` dado desde un `except` se saltaba la reserva de v654 (lo vigila verif_v768).
    from core import hojas
    return hojas.siguiente_id_libre("AUS-", mx, propia=SHEET)


def msg_solape(grupo, usuario, desde, hasta, recs=None) -> str:
    """Por qué esas fechas pisan otra ausencia VIGENTE de esa persona, o "" (v677, H12 del ciclo 3). Aparte para que la
    vista previa de «My absences» lo diga ANTES de enviar: prometía «17 left after this» y el motor la paraba."""
    _sol = solapadas(grupo, usuario, desde, hasta, recs=recs)
    if not _sol:
        return ""
    _r = _sol[0]
    return (f"{t('There is already an absence overlapping those dates')}: "
            f"{_r.get('ID')} ({TIPOS.get(str(_r.get('Type')), {}).get('nombre', _r.get('Type'))}, "
            f"{dmy(_r.get('From'))} → {dmy(_r.get('To'))}, {t(str(_r.get('Status')))}).")


def problema_solicitud(grupo, usuario, tipo, desde, hasta, incluir_findes=False) -> str:
    """Por qué no se puede registrar esa ausencia, o "". v640 · Aparte de `solicitar` y sin escribir
    nada: el asistente lo pregunta ANTES de ofrecer la tarjeta, y así no hay dos listas de reglas."""
    if tipo not in TIPOS:
        return f"{t('Unknown absence type')}: {tipo}"
    # ⚠️ Dos motivos DISTINTOS para no tener días, y decirlos como si fueran el mismo
    # manda a corregir lo que no está mal. Lo cazó el ejercicio: hoy era sábado, así
    # que una baja por enfermedad de HOY a HOY salía «la fecha de fin no puede ser
    # anterior a la de inicio» — con las fechas perfectamente bien. Quien se pone malo
    # un fin de semana no podía registrarlo, y encima el mensaje mentía.
    _d0, _d1 = _parse_date(desde), _parse_date(hasta)
    if not _d0 or not _d1:
        return t("The dates could not be read.")
    if _d1 < _d0:
        return t("The end date cannot be earlier than the start date.")
    dias = dias_del_rango(desde, hasta, incluir_findes)
    if not dias:
        return t("That range only covers the weekend. If those days are "
                        "worked, tick «include weekends».")
    _sol = msg_solape(grupo, usuario, desde, hasta)
    if _sol:
        return _sol

    cfg = TIPOS[tipo]
    # ⚠️ v627 · Lo que se PIDE no pasa del saldo, aquí y no solo en la pantalla. La enfermedad no
    # se pide: se registra siempre —quien está enfermo está enfermo, y el tablero tiene que
    # decirlo— y lo que pasa del saldo lo decide la oficina (`decidir_exceso`).
    _mal = next((x for x in por_periodo(grupo, usuario, tipo, dias) if x["exceso"]), None)
    if _mal and cfg["aprobacion"]:
        return t("You are asking for {n} and you have {m} available (what is waiting for "
                        "approval counts).", n=_mal["dias"], m=f"{max(_mal['disponibles'], 0):.0f}") + anio_txt(_mal["periodo"], grupo)
    return ""


def solicitar(grupo, usuario, nombre, tipo, desde, hasta, motivo="",
              incluir_findes=False, por_oficina="") -> tuple:
    """Crea la solicitud. Devuelve (ok, id|error).

    ⚠️ La enfermedad nace **aprobada**: no se pide permiso para estar enfermo (ver el
    docstring del módulo). El administrador la ve igual y puede rechazarla después si
    hace falta, pero mientras tanto el tablero YA dice la verdad.

    `por_oficina` = el login de quien la registra EN NOMBRE de la persona (v677, H2 del ciclo 3: una baja avisada
    por teléfono). Nace aprobada por esa persona, con las MISMAS reglas (`problema_solicitud`), y queda quién la creó.
    """
    if tipo not in TIPOS:
        return False, f"{t('Unknown absence type')}: {tipo}"
    w = _ws()
    if w is None:
        return False, t("Google Sheets is not configured.")
    _err = problema_solicitud(grupo, usuario, tipo, desde, hasta, incluir_findes)
    if _err:
        return False, _err
    _d0, _d1 = _parse_date(desde), _parse_date(hasta)
    dias = dias_del_rango(desde, hasta, incluir_findes)
    cfg = TIPOS[tipo]
    estado = PENDIENTE if (cfg["aprobacion"] and not por_oficina) else APROBADA
    hoy = clock.now(grupo).strftime("%Y-%m-%d %H:%M")
    from core import hojas
    # ⚠️ v768 · D3 (Codex AAL05, el mismo caso): el solape, otra vez contra la hoja FRESCA, y el alta, juntos bajo el
    # cerrojo de la hoja: dos envíos a la vez (un doble toque, o la persona y la oficina) pasaban los dos la comprobación
    # de arriba, que es de la caché, y la misma ausencia salía dos veces (y el saldo bajaba dos veces).
    with hojas.cerrojo(w):
        try:
            _fr = valores.canonizar(columnas.canonizar(w.get_all_records(numericise_ignore=["all"])), SHEET)
        except Exception as e:
            return False, f"{t('Error saving')}: {e}"
        _sol = msg_solape(grupo, usuario, desde, hasta, recs=_fr)
        if _sol:
            return False, _sol
        fila = [_next_id(_fr),
                str(grupo), str(usuario), str(nombre or usuario), str(tipo),
                _d0.strftime("%Y-%m-%d"), _d1.strftime("%Y-%m-%d"), str(len(dias)),
                str(motivo or ""), estado,
                # una que nace aprobada la «resuelve» el propio sistema, y se dice; la de la oficina, quien la registró
                (str(por_oficina) if por_oficina else t("(automatic)") if estado == APROBADA else ""),
                (hoy if estado == APROBADA else ""),
                "", str(por_oficina or usuario), hoy,
                ("SI" if incluir_findes else "NO"), ""]
        if len(fila) != len(HEADERS):
            return False, (f"{t('Internal error: the row has')} {len(fila)} "
                           f"{t('values and the header has')} "
                           f"{len(HEADERS)} {t('columns.')}")
        try:
            w.append_row(fila, value_input_option="RAW")
        except Exception as e:
            return False, f"{t('Error saving')}: {e}"
    _invalidate()
    return True, fila[0]


def resolver(aid, aprobar: bool, quien, nota="") -> tuple:
    """Aprueba o rechaza una solicitud PENDIENTE. Devuelve (ok, mensaje).

    ⚠️ Solo actúa sobre lo pendiente. Mi primera versión aceptaba cualquier estado
    «vigente», y como una APROBADA lo es, se podía **rechazar unas vacaciones ya
    concedidas** —con los días puestos en el tablero y la persona con los billetes
    comprados— desde el mismo botón, sin más aviso. Para deshacer una aprobada está
    `cancelar`, que es explícito y conserva el histórico.
    """
    w = _ws()
    if w is None:
        return False, t("Google Sheets is not configured.")
    try:
        recs = valores.canonizar(columnas.canonizar(w.get_all_records(numericise_ignore=["all"])), SHEET)   # FRESCO: es escritura
    except Exception as e:
        return False, t("Error reading: {e}", e=e)
    fila = next((i + 2 for i, r in enumerate(recs)
                 if str(r.get("ID", "")) == str(aid)), None)
    if fila is None:
        return False, t("Request not found.")
    actual = str(recs[fila - 2].get("Status", ""))
    if actual != PENDIENTE:
        return False, (f"{t('That request is already')} **{actual}**; "
                       + t("it cannot be resolved again. To undo an approved "
                           "absence, cancel it."))
    nuevo = APROBADA if aprobar else RECHAZADA
    from core.num import col_letter as _cl
    try:
        w.batch_update([
            {"range": f"{_cl(_COL['Status'])}{fila}", "values": [[nuevo]]},
            {"range": f"{_cl(_COL['ResolvedBy'])}{fila}", "values": [[str(quien)]]},
            {"range": f"{_cl(_COL['ResolvedDate'])}{fila}",
             "values": [[clock.now().strftime("%Y-%m-%d %H:%M")]]},
            {"range": f"{_cl(_COL['AdminNote'])}{fila}", "values": [[str(nota or "")]]},
        ], value_input_option="RAW")
    except Exception as e:
        return False, f"{t('Error saving')}: {e}"
    _invalidate()
    return True, (t("Absence approved.") if aprobar else t("Request rejected."))


def propia(r) -> bool:
    """¿La aprobó la misma persona que se ausenta? (v774 · HOR-14, D10). La baja, que nace aprobada, no la aprueba nadie."""
    _u, _q = str((r or {}).get("User", "")).strip().lower(), str((r or {}).get("ResolvedBy", "")).strip().lower()
    return bool(_u) and _u == _q and str((r or {}).get("Status", "")) == APROBADA


def decidir_exceso(aid, como, quien) -> tuple:
    """v633 · La oficina decide si se pagan los días de baja que pasan del saldo: `como` = paid |
    unpaid, o "" para volver a decidir. Devuelve (ok, mensaje).

    ⚠️ El correo mandaba a decidirlo a Planning · Absences, donde solo había «Cancel», y la nómina
    pagaba todo: 20 días con 10 de saldo (medido en producción)."""
    if como not in (EXCESO_PAGA, EXCESO_NO, ""):
        return False, t("Unknown decision.")
    w = _ws()
    if w is None:
        return False, t("Google Sheets is not configured.")
    try:
        recs = valores.canonizar(columnas.canonizar(w.get_all_records(numericise_ignore=["all"])), SHEET)   # FRESCO: es escritura
    except Exception as e:
        return False, t("Error reading: {e}", e=e)
    fila = next((i + 2 for i, r in enumerate(recs)
                 if str(r.get("ID", "")) == str(aid)), None)
    if fila is None:
        return False, t("Request not found.")
    if str(recs[fila - 2].get("Status", "")) != APROBADA:
        return False, t("That absence is no longer approved.")
    from core.num import col_letter as _cl
    try:
        w.batch_update([
            {"range": f"{_cl(_COL['OverBalancePay'])}{fila}", "values": [[como]]},
            {"range": f"{_cl(_COL['ResolvedBy'])}{fila}", "values": [[str(quien)]]},
            {"range": f"{_cl(_COL['ResolvedDate'])}{fila}",
             "values": [[clock.now().strftime("%Y-%m-%d %H:%M")]]},
        ], value_input_option="RAW")
    except Exception as e:
        return False, f"{t('Error saving')}: {e}"
    _invalidate()
    if not como:
        return True, t("Decision undone: those days are not paid until you decide.")
    return True, t("Those days will be paid.") if como == EXCESO_PAGA else t("Those days stay unpaid.")


def cancelable_por_el_campo(r, hoy=None) -> bool:
    """v627 · ¿Puede su dueño cancelarla? Una pendiente, siempre: nadie ha contado con ella. Una
    aprobada, solo mientras no haya empezado.

    ⚠️ Decisión del usuario: el botón salía también en las ya disfrutadas, y cancelar una devolvía
    los días al saldo y quitaba esas horas de la nómina. Lo que ya pasó lo corrige la oficina."""
    _e = str(r.get("Status", ""))
    if _e == PENDIENTE:
        return True
    d0 = _parse_date(r.get("From"))
    return _e == APROBADA and bool(d0) and d0 > (hoy or clock.today(r.get("Group")))


def cancelar(aid, quien, gestor=False) -> tuple:
    """Cancela una solicitud propia (o ya aprobada: los planes cambian).

    ⚠️ Cancelar NO borra la fila: se marca. Así el histórico se conserva y el saldo
    vuelve a subir solo, porque `dias_usados` cuenta únicamente las aprobadas.

    `gestor` = la oficina, que puede con todo lo vigente; su dueño, con
    `cancelable_por_el_campo`.
    """
    w = _ws()
    if w is None:
        return False, t("Google Sheets is not configured.")
    try:
        recs = valores.canonizar(columnas.canonizar(w.get_all_records(numericise_ignore=["all"])), SHEET)
    except Exception as e:
        return False, t("Error reading: {e}", e=e)
    fila = next((i + 2 for i, r in enumerate(recs)
                 if str(r.get("ID", "")) == str(aid)), None)
    if fila is None:
        return False, t("Request not found.")
    if str(recs[fila - 2].get("Status", "")) not in VIGENTES:
        return False, t("That request is no longer active.")
    if not gestor and not cancelable_por_el_campo(recs[fila - 2]):
        return False, t("It has already started: ask the office if it needs changing.")
    from core.num import col_letter as _cl
    try:
        w.batch_update([
            {"range": f"{_cl(_COL['Status'])}{fila}", "values": [[CANCELADA]]},
            {"range": f"{_cl(_COL['ResolvedBy'])}{fila}", "values": [[str(quien)]]},
            {"range": f"{_cl(_COL['ResolvedDate'])}{fila}",
             "values": [[clock.now().strftime("%Y-%m-%d %H:%M")]]},
        ], value_input_option="RAW")
    except Exception as e:
        return False, f"{t('Error saving')}: {e}"
    _invalidate()
    return True, t("Absence cancelled.")
