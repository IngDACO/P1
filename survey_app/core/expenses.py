"""
Gastos / compras por proyecto → control de costos (compras + mano de obra).

- Recibos por proyecto (foto/PDF a Drive + valor + categoría). Los cargan admin
  y campo.
- Costo de mano de obra = Σ (horas de cada persona en el proyecto × su tarifa/hora,
  `auth.TarifaHora`). Costo total = compras + mano de obra.
- Presupuesto por proyecto (`Proyectos.Presupuesto`) → % consumido + alerta al pasarse.
- Reporte del grupo con desglose por categoría + export CSV (para contabilidad).

Hoja `Gastos`.
"""
import logging

import streamlit as st

from core import timeclock
from core import clock
from core import columnas
from core import pasada
from core import valores
from core.num import col_letter as _col_letter, num as _num

from core.i18n import t
from core.fallos import LecturaFallida
logger = logging.getLogger(__name__)

SHEET   = "Expenses"
HEADERS = ["ID", "ProjectID", "Group", "Date", "Category", "Supplier",
           "Description", "Amount", "DriveID", "File", "CreatedBy", "Created"]
CATEGORIAS = ["Materials", "Tools", "Transport", "Fuel",
              "Subcontractor", "Rental", "Other"]
# ⚠️ v487: la categoria de una compra SIN categoria. Era "Otros" en dos sitios, y
# como el canonico es "Other" la torta partia la misma categoria en DOS trozos,
# los dos rotulados «Other».
SIN_CATEGORIA = "Other"
_ECOL = {h: i + 1 for i, h in enumerate(HEADERS)}      # v568 · columna por cabecera
_FOLDER = "COPEX Recibos"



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
        logger.warning("expenses: no se pudo abrir la hoja: %s", e)
        return None


@st.cache_data(ttl=120, show_spinner=False)
def _records_cached(libro: str) -> list:
    """Registros de SHEET (por lote, v339)."""
    from core import hojas          # perezoso: evita el ciclo con timeclock
    return hojas.registros(SHEET, HEADERS) or []




def _records():
    """Envoltorio: resuelve el libro y delega en la versión cacheada (v378).

    ⚠️ El id del libro va en la CLAVE de caché. Sin él, `st.cache_data` —que se
    comparte por PROCESO— servía al segundo cliente lo que dejó memoizado el
    primero: una fuga de datos entre inquilinos, no un problema de rendimiento.
    """
    return _records_cached(_libro_de(SHEET))
def _invalidate():
    # ⚠️ v339: además de la caché propia hay que tirar el LOTE compartido
    # (`hojas._lote`). Si no, tras escribir, el dato seguiría saliendo del lote
    # cacheado hasta 120 s y parecería que no se guardó.
    from core import hojas
    hojas.invalidar(SHEET)
    # ⚠️ v344: y las DERIVADAS. `group_expenses` y `over_budget` cachean el agregado,
    # así que limpiar solo `_records` dejaba el total del grupo y la alerta de
    # sobre-presupuesto con el valor viejo hasta 120 s tras cargar un recibo.
    for fn in (_records_cached, group_expenses, over_budget):
        try:
            fn.clear()
        except Exception as e:
            logger.warning("expenses._invalidate: no se pudo limpiar %s: %s", fn, e)


# ── Lecturas ─────────────────────────────────────────────────────
def list_for(pid) -> list:
    return [r for r in _records() if str(r.get("ProjectID", "")) == str(pid)]


def list_group(grupo) -> list:
    """Todas las compras del grupo, la fila cruda.

    Hermana de `list_for(pid)`, para quien necesita el DETALLE del grupo y no el
    agregado de `group_expenses`. ⚠️ Incluye las de proyectos archivados y las
    HUÉRFANAS (sin `ProjectID`): el criterio de v310 —archivar no des-gasta el
    dinero, y una compra sin obra sigue siendo del grupo— y por eso el filtro es
    por la columna `Group`, que es lo que define de quién es el gasto.
    """
    g = str(grupo or "").strip().lower()
    return [r for r in _records() if str(r.get("Group", "")).strip().lower() == g]


def by_user(grupo, usuario) -> dict:
    """Recibos cargados POR este usuario en el grupo: {n, total}.

    Para la ficha de usuario (v153): que ha aportado cada persona. `CreadoPor`
    se guarda desde v105 y no se leia por usuario en ningun sitio.
    """
    n, total = 0, 0.0
    for r in _records():
        if str(r.get("Group", "")) == str(grupo) and str(r.get("CreatedBy", "")) == str(usuario):
            n += 1
            total += _num(r.get("Amount"))
    return {"n": n, "total": round(total, 2)}


def sin_impuesto(importe, grupo) -> float:
    """Lo que esa compra CUESTA: sin el GST que se recupera (v774 · GAS-06, D4 del usuario: «también dentro del proyecto»).

    La misma cuenta que el exporte y el P&L (`contable.compra_sin_impuesto`): si los recibos de la empresa lo llevan dentro,
    se saca. Con él dentro, una obra a costo le cobraba al cliente el GST dos veces (un recibo de $1,100 salía en la factura
    a $1,100 + 10 %), y el mismo ascensor costaba $42,900 en la obra y $39,000 en el P&L."""
    from core import contable as _CT

    def _crit():
        try:
            return _CT.criterio_compras(grupo)
        except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
            raise
        except Exception as e:
            logger.warning("expenses.sin_impuesto(%s): %s", grupo, e)
            return 0.0, False
    pct, dentro = pasada.memo(("criterio_compras", str(grupo)), _crit)
    return _CT.compra_sin_impuesto(importe, _num(pct), True)[0] if dentro and _num(pct) else round(_num(importe), 2)


def lleva_impuesto(grupo) -> bool:
    """¿Los recibos de la empresa llevan el GST dentro? (para rotularlos: «incl. GST» el recibo, «ex GST» el coste)."""
    try:
        from core import contable as _CT
        pct, dentro = _CT.criterio_compras(grupo)
        return bool(dentro and _num(pct))
    except LecturaFallida:
        raise
    except Exception:
        return False


def project_expenses(pid) -> dict:
    """{total, bruto, por_categoria{cat:val}, items[]} de las compras del proyecto. ⚠️ v774 · GAS-06: `total` y las categorías,
    lo que CUESTAN (`sin_impuesto`); `bruto`, lo que dicen los recibos (`items`, tal cual)."""
    items = list_for(pid)
    por, total = {}, 0.0
    for r in items:
        v = sin_impuesto(r.get("Amount"), str(r.get("Group", "")))
        c = str(r.get("Category", "")) or SIN_CATEGORIA
        por[c] = por.get(c, 0.0) + v
        total += v
    return {"total": round(total, 2), "bruto": round(sum(_num(r.get("Amount")) for r in items), 2),
            "por_categoria": {k: round(v, 2) for k, v in por.items()}, "items": items}


def _mismo_proyecto(fila, pid: str, nombre: str) -> bool:
    """¿Este fichaje pertenece al proyecto? **Por ID (v145), nombre de respaldo.**

    Delega en `timeclock.es_del_proyecto` para que el costo de mano de obra y las
    horas del proyecto usen exactamente el mismo criterio y no puedan divergir.
    """
    return timeclock.es_del_proyecto(fila, pid, nombre)


def _horas_de(r) -> float:
    """Horas de una fila de fichaje; las sesiones ABIERTAS cuentan lo transcurrido.

    ⚠️ v766 · Codex AYL05: EXACTAS (`timeclock.horas_fila`, la definición de la nómina y de Horas). Con las `Hours`
    guardadas a 2 decimales, 451 min a 48 $/h costaban 360.96 en la obra y 360.80 en Horas."""
    if str(r.get("Status", "")).strip().upper() == "ABIERTO":
        return timeclock.elapsed_seconds(r.get("Clock In")) / 3600.0
    return timeclock.horas_fila(r)


def filas_de(pid, nombre, grupo) -> list:
    """Los fichajes de esa obra. v774 · GAS-19: dentro de una pasada de grupo (`core.pasada`), el fichaje se reparte por obra
    una sola vez; antes cada obra lo recorría y lo copiaba entero."""
    from core import projects as P

    def _reparte():
        por, sin_id = {}, []
        for r in P._fichaje_records():
            if str(r.get("Group", "")) != str(grupo):
                continue
            _p = str(timeclock.pid_of(r) or "").strip()
            (por.setdefault(_p, []) if _p else sin_id).append(r)
        return por, sin_id
    por, sin_id = pasada.memo(("fichaje_por_obra", str(grupo)), _reparte)
    return [r for r in por.get(str(pid), []) + sin_id if _mismo_proyecto(r, pid, nombre)]


def labor_breakdown(pid, grupo) -> dict:
    """Mano de obra POR PERSONA. `labor_cost` solo devolvia el total, asi que
    **quien consumia las horas era invisible** aunque el dato estuviera ahi.

    Devuelve {items:[{usuario,horas,tarifa,costo}], total, horas, sin_tarifa[]}.
    `sin_tarifa` = gente con horas y tarifa 0: su trabajo suma 0 al costo, y sin
    avisar parece que el proyecto no cuesta mano de obra.
    """
    from core import projects as P
    from core import auth
    prj = P.get_project(pid)
    if not prj:
        return {"items": [], "total": 0.0, "horas": 0.0,
                "sin_tarifa": [], "de_baja": []}

    from core import pasada
    nombre = P.nombre_de_respaldo(pid, prj.get("Name", ""), grupo)      # v767 · AIL04: un nombre repetido no casa
    # ⚠️ v774 · GAS-05 (D3): cada hora, a la tarifa que tenía ESE DÍA. Con la de hoy, subirle la tarifa a alguien reescribía
    # el coste de las obras terminadas, y las que van a costo volvían a «facturar» horas ya facturadas.
    tarifas = pasada.memo(("tarifas", str(grupo)), lambda: auth.tarifas(grupo))

    # ⚠️ v362: unificar a la MISMA persona. Los fichajes anteriores a v106 no tienen
    # la columna `Usuario`, así que caían bajo su NOMBRE y la persona salía partida en
    # dos filas: en producción, `campo1` (4 filas, 32,16 h) y `lksdfkldsf` (2 filas,
    # 8,97 h) son la misma. Mientras esto solo se sumaba, el total salía bien y no se
    # notaba; desde v360 hay que decidir la ganancia POR PERSONA, y partida significa
    # ponérsela dos veces — o dejarse la mitad del trabajo facturándose a costo sin
    # que nada lo delate. Mismo patrón que v145 (fichajes sin ProyectoID).
    # ⚠️ v363: esto era una copia LOCAL. La misma regla estaba escrita seis veces
    # (aquí y en las 5 de `timeclock`), y arreglar v362 solo aquí dejó a la pantalla
    # de Horas y a la conciliación partiendo a la misma persona en dos. Ahora hay UNA
    # definición — `timeclock.clave_de` — igual que `num.py` unificó los cinco `_num`.
    _por_nombre = timeclock.mapa_nombres(grupo)

    def _clave(r):
        return timeclock.clave_de(r, _por_nombre)

    acc = {}
    for r in filas_de(pid, nombre, grupo):
        segs = timeclock._row_segmentos(r)
        if sum(h for _d, h in segs) <= 0:
            continue
        acc.setdefault(_clave(r), []).extend(segs)

    # v325: separar «falta ponerle tarifa» (se arregla en Usuarios) de «esta
    # persona ya no está dada de alta» (no hay fila donde ponerla). Antes las dos
    # caían en el mismo aviso y la segunda mandaba a un sitio donde no hay nada
    # que hacer.
    conocidas = auth.claves_conocidas()
    items, sin_tarifa, de_baja = [], [], []
    for u, segs in acc.items():
        h = sum(x for _d, x in segs)
        tramos = tarifas.por_tarifa(u, segs)
        costo = round(sum(r * x for r, x, _a, _b in tramos), 2)
        _rs = list(dict.fromkeys(r for r, _x, _a, _b in tramos))
        items.append({"usuario": u, "horas": round(h, 2), "costo": costo,
                      # con más de una (la suya cambió durante la obra), la media de esas horas, y cuáles
                      "tarifa": _rs[0] if len(_rs) == 1 else round(costo / h, 2), "tarifas": _rs})
        if min(_rs) <= 0:
            (sin_tarifa if (not conocidas or u in conocidas) else de_baja).append(u)
    items.sort(key=lambda x: (-x["costo"], -x["horas"]))
    return {"items": items,
            "total": round(sum(x["costo"] for x in items), 2),
            "horas": round(sum(x["horas"] for x in items), 2),
            "sin_tarifa": sin_tarifa, "de_baja": de_baja}


def labor_cost(pid, grupo) -> float:
    """Costo de mano de obra = Σ (horas de cada persona en el proyecto × su tarifa/hora)."""
    return labor_breakdown(pid, grupo)["total"]


def cost_projection(pid, grupo) -> dict:
    """Cuanto va a costar el proyecto AL TERMINAR, al ritmo de gasto actual.

    ⚠️ Es la pregunta que la pestaña no respondia. La barra de presupuesto solo
    se ponia roja al pasarse, o sea **cuando ya no se puede hacer nada**. Si
    llevas el 60% del presupuesto con el 30% de avance, se sabe hoy.

    proyectado = costo_actual / (avance/100).  Devuelve None si avance = 0.
    """
    from core import projects as P
    c   = project_cost(pid, grupo)
    av  = _num(P.get_project(pid).get("Progress"))
    out = dict(c)
    out["avance"] = av
    # ⚠️ v701 · H19 del ciclo 7: ya no es `total × 100 / avance` (ver `costo_al_terminar`)
    _ct = costo_al_terminar(c, av, desglose_cotizado(pid))
    # v766 · D5: antes del 10 % (y sin pasarse del presupuesto) no hay cifra de cierre; `prematuro` lo dice
    out["prematuro"] = bool(_ct["proyectado"] is not None and not publica_prevision(av, c["total"], c["presupuesto"]))
    if _ct["proyectado"] is None or out["prematuro"]:
        out.update({"proyectado": None, "desvio": None, "pct_proj": None,
                    "por_punto": round(c["total"] / av, 2) if out["prematuro"] else None, "metodo": None})
        return out
    proy = _ct["proyectado"]
    pres = c["presupuesto"]
    out.update({
        "proyectado": proy,
        "desvio":   round(proy - pres, 2) if pres > 0 else None,
        "pct_proj": round(100 * proy / pres) if pres > 0 else None,
        "por_punto": round(c["total"] / av, 2),      # costo por punto de avance
        "metodo": _ct["metodo"],
    })
    return out


# ⚠️ v701 · el mismo umbral que `projects_ui.AVANCE_MIN_PROYECCION` (v697): por debajo, proyectar es ruido
AVANCE_MIN_PROYECCION = 10


def publica_prevision(av, total, pres) -> bool:
    """¿Se ENSEÑA la cifra de cierre? (v766, D5 del usuario: «la regla de la ficha en todas partes»).

    Desde `AVANCE_MIN_PROYECCION` % de avance, sí; antes, solo si lo GASTADO ya pasa del presupuesto (eso no es una
    proyección, es un hecho). Codex AS12/AS18/ASL04: la cartera y Expenses publicaban «$1,700, at risk» al 5 % y «$807»
    al 1 % mientras la ficha decía «too early» hasta el 10 %. UNA definición para la ficha, la cartera, Expenses y el
    asistente: `cost_projection` y `group_expenses` la aplican."""
    pres = _num(pres)
    return _num(av) >= AVANCE_MIN_PROYECCION or (pres > 0 and _num(total) > pres)


def desglose_cotizado(pid) -> dict:
    """{servicio, material} del COSTO cotizado de la obra (la versión aceptada vigente), o {} si no viene de una
    cotización. Servicio = las líneas de tipo servicio (las horas); material = el resto (equipos, suministros)."""
    try:
        from core import quotes as _Q, catalogo as _CAT
        _cot = _Q.cotizacion_de_proyecto(pid)
        if not _cot:
            return {}
        _ls = _Q.lineas_de(_cot)
    except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
        raise
    except Exception as e:
        logger.warning("desglose_cotizado(%s): %s", pid, e)
        return {}
    srv = round(sum(_num(ln.get("costo_total")) for ln in _ls if str(ln.get("tipo", "")) == _CAT.SERVICIO), 2)
    mat = round(sum(_num(ln.get("costo_total")) for ln in _ls if str(ln.get("tipo", "")) != _CAT.SERVICIO), 2)
    return {"servicio": srv, "material": mat} if (srv > 0 or mat > 0) else {}


def costo_al_terminar(c: dict, av, desglose=None) -> dict:
    """Lo que costará la obra AL TERMINAR. Puro: `c` es `project_cost`, `av` el avance (%). {proyectado, metodo}.

    ⚠️ v701 · H19 del ciclo 7: era `total × 100 / avance` para TODO, y las compras no crecen con el avance — el
    ascensor ($39,000) se compra al principio. C7 al 11 % decía «$373,315, $311,905 over budget». Ahora:
    - la MANO DE OBRA, al ritmo actual (gastada × 100 / avance);
    - las COMPRAS, lo comprado más lo pedido, sin extrapolar; si la obra viene de una cotización, al menos lo que
      la cotización tiene de material (`desglose_cotizado`). Sin cotización, lo que falta por comprar no se conoce y
      no se inventa (probado en la foto: «al menos el presupuesto» ponía Parramatta, al 74 % con $3,661, en $95,000);
    - terminada (100 %), lo real. Sin avance o sin costo, None.
    Una sola definición para Costs, la vista del grupo, «Quoted vs. actual» y el beneficio estimado (Profitability,
    el asistente): eran tres reglas de tres copiadas.
    """
    av = _num(av)
    total, mo = _num(c.get("total")), _num(c.get("mano_obra"))
    compras, comp = _num(c.get("compras")), _num(c.get("comprometido"))
    # v727 · lo de los trabajos de la obra (un andamio, una entrega) va TAL CUAL, como una compra: no crece con el
    # avance de la instalación (T5)
    trab = _num(c.get("trabajos"))
    if av >= 100:
        return {"proyectado": round(total, 2), "metodo": "real"}
    if av <= 0 or total <= 0:
        return {"proyectado": None, "metodo": None}
    mo_proj = mo * 100.0 / av
    if desglose:
        proy = mo_proj + max(compras + comp, _num(desglose.get("material"))) + trab
        return {"proyectado": round(proy, 2), "metodo": "cotizada"}
    return {"proyectado": round(mo_proj + compras + comp + trab, 2), "metodo": "sin_cotizacion"}


def spend_curve(pid, grupo) -> dict:
    """Costo ACUMULADO por fecha (compras + mano de obra), para la curva de gasto.

    v774 · PRB-15: con lo de los TRABAJOS de la obra (un andamio, una entrega), que está en su coste desde v727: la curva
    acababa en $1,000 al lado de «Total cost $2,400».

    Las compras traen su Fecha y cada fichaje aporta horas×tarifa en el dia de su
    Clock In, asi que la curva sale de datos que ya existian.
    """
    from core import projects as P
    from core import auth
    prj = P.get_project(pid)
    if not prj:
        return {}
    tarifas = auth.tarifas(grupo)              # v774 · GAS-05: la de cada día

    dia = {}                                   # fecha "YYYY-MM-DD" -> {compras, mo}
    _pn = timeclock.mapa_nombres(grupo)      # v363: identidad resuelta una sola vez
    _todas = [prj]
    if not P.es_trabajo(pid):
        from core import jobs as J
        _todas += J.de_obra(grupo, pid)
    from core.num import parse_date as _pdt
    for p in _todas:
        _id = str(p.get("ID", ""))
        nombre = P.nombre_de_respaldo(_id, p.get("Name", ""), grupo)      # v767 · AIL04
        for r in list_for(_id):
            _f = _pdt(r.get("Date"))
            if _f:
                f = _f.isoformat()
                dia.setdefault(f, {"compras": 0.0, "mo": 0.0})
                dia[f]["compras"] += sin_impuesto(r.get("Amount"), grupo)        # v774 · GAS-06
        for r in filas_de(_id, nombre, grupo):
            clave = timeclock.clave_de(r, _pn)
            # La M.O. cae en el DÍA real trabajado: un fichaje que cruza medianoche se
            # reparte por día (v164). El total no cambia (Σsegmentos = horas de la fila),
            # solo el reparto de la curva por fecha.
            for d, h in timeclock._row_segmentos(r):
                if h <= 0:
                    continue
                f = d.isoformat()
                dia.setdefault(f, {"compras": 0.0, "mo": 0.0})
                dia[f]["mo"] += h * tarifas.en(clave, d)

    if not dia:
        return {}
    fechas = sorted(dia)
    acc_c = acc_m = 0.0
    compras, mo, total = [], [], []
    for f in fechas:
        acc_c += dia[f]["compras"]
        acc_m += dia[f]["mo"]
        compras.append(round(acc_c, 2))
        mo.append(round(acc_m, 2))
        total.append(round(acc_c + acc_m, 2))
    return {"fechas": fechas, "compras": compras, "mano_obra": mo, "total": total,
            "presupuesto": _num(prj.get("Budget"))}



def costo_trabajo(jid, grupo) -> dict:
    """Lo que ha costado UN trabajo (v727): sus horas del fichaje × la tarifa de cada uno + sus recibos.
    {mo, compras, total, horas, personas[], sin_tarifa[]} — la misma regla que una obra (`labor_breakdown`,
    `project_expenses`), sin copiarla."""
    lb = labor_breakdown(jid, grupo)
    co = project_expenses(jid)["total"]
    return {"mo": lb["total"], "compras": co, "total": round(lb["total"] + co, 2), "horas": lb["horas"],
            "personas": lb["items"], "sin_tarifa": lb["sin_tarifa"]}


def costo_trabajos(pid, grupo) -> dict:
    """Lo que han costado los TRABAJOS que forman parte de la obra `pid` (v727; D3 del 02/12: «como parte de sus
    costos»). {total, mo, compras, horas, items:[{id, nombre, tipo, estado, mo, compras, total, horas}]}.

    ⚠️ Van en el COSTE de la obra (Costs, Expenses, Profitability, el P&L por obra), y NO en su avance, su «behind» ni
    su curva S (T5: un trabajo no es instalación). Los archivados y cancelados también: sus horas ya se trabajaron."""
    from core import projects as P
    vacio = {"total": 0.0, "mo": 0.0, "compras": 0.0, "horas": 0.0, "items": []}
    if not pid or P.es_trabajo(pid):
        return vacio
    try:
        from core import jobs as J
        jobs = J.de_obra(grupo, pid)
    except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
        raise
    except Exception as e:
        logger.warning("costo_trabajos(%s): %s", pid, e)
        return vacio
    items = []
    for j in jobs:
        jid = str(j.get("ID", ""))
        c = costo_trabajo(jid, grupo)
        items.append({"id": jid, "nombre": str(j.get("Name", "")), "tipo": str(j.get("Type", "")),
                      "estado": J.estado(j), "mo": c["mo"], "compras": c["compras"], "total": c["total"],
                      "horas": c["horas"]})
    return {"total": round(sum(x["total"] for x in items), 2), "mo": round(sum(x["mo"] for x in items), 2),
            "compras": round(sum(x["compras"] for x in items), 2), "horas": round(sum(x["horas"] for x in items), 2),
            "items": items}


def project_cost(pid, grupo, comprometido=None) -> dict:
    """{compras, mano_obra, trabajos, total, presupuesto, pct, over} + lo COMPROMETIDO (v343).

    ⚠️ `total` es lo GASTADO (compras con recibo + mano de obra + los trabajos de la obra),
    que es lo que leen la conciliación, el P&L y todas las pantallas. Lo pedido y aún
    no recibido se añade aparte (`comprometido` / `total_comp` / `over_comp`) para que
    el sobrecosto se vea ANTES de que llegue la factura, no después.
    ⚠️ v727 · `compras` y `mano_obra` son los PROPIOS de la obra; lo de sus trabajos (D3) va en `trabajos`
    (`trabajos_mo`, `trabajos_compras`, `trabajos_items`) y SÍ en `total`: total = compras + mano_obra + trabajos.

    `comprometido=` permite pasarlo ya calculado (las vistas de grupo lo sacan de una
    sola pasada con `orders.comprometido_por_proyecto`).
    """
    from core import projects as P
    compras = project_expenses(pid)["total"]
    mo = labor_cost(pid, grupo)
    tr = costo_trabajos(pid, grupo)
    total = round(compras + mo + tr["total"], 2)
    pres = _num(P.get_project(pid).get("Budget"))
    pct = round(100 * total / pres) if pres > 0 else None
    if comprometido is None:
        try:
            from core import orders as O
            comprometido = O.comprometido(pid)
        except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
            raise
        except Exception:
            comprometido = 0.0
    comp = round(_num(comprometido), 2)
    total_comp = round(total + comp, 2)
    return {"compras": compras, "mano_obra": mo, "total": total,
            "trabajos": tr["total"], "trabajos_mo": tr["mo"], "trabajos_compras": tr["compras"],
            "trabajos_items": tr["items"],
            "presupuesto": pres, "pct": pct, "over": bool(pres > 0 and total > pres),
            "comprometido": comp, "total_comp": total_comp,
            "pct_comp": round(100 * total_comp / pres) if pres > 0 else None,
            # ya está comprometido más de lo que queda: aún no se ha pasado, pero
            # con lo que hay pedido se pasará seguro.
            "over_comp": bool(pres > 0 and total_comp > pres and total <= pres)}


@st.cache_data(ttl=120, show_spinner=False)
@pasada.en_una
def over_budget(grupo) -> list:
    """Proyectos ACTIVOS del grupo sobre presupuesto (para el radar del admin): una terminada ya no se puede corregir."""
    from core import projects as P
    out = []
    for p in P.list_projects(grupo=grupo):
        if str(p.get("Status", "")) in ("Completed", "Cancelled"):
            continue
        c = project_cost(p.get("ID"), grupo)
        if c["over"]:
            out.append({"id": p.get("ID"), "nombre": p.get("Name"),
                        "total": c["total"], "presupuesto": c["presupuesto"], "pct": c["pct"]})
    return out


@st.cache_data(ttl=120, show_spinner=False)
@pasada.en_una
def group_expenses(grupo) -> dict:
    """Costos de todos los proyectos del grupo + desglose por categoría.

    Cada fila lleva tambien `avance` y `proyectado` (lo que costara AL TERMINAR al
    ritmo actual, = total·100/avance). La proyeccion existe desde v144 pero la
    vista de grupo no la usaba: respondia "cuanto llevas" en vez de "cuanto vas a
    gastar", que es la pregunta de gestion.
    """
    from core import projects as P
    # ⚠️ v310: **incluir_archivados=True**. `list_projects` los oculta desde v149, así
    # que las compras de un proyecto archivado desaparecían del KPI «Costo actual»
    # mientras SÍ salían en la torta (que suma por la columna Grupo). Auditada la hoja
    # real: los $1.500 del grupo eran de PRJ-0001, archivado → el KPI decía $0.
    # Archivar un proyecto NO des-gasta el dinero: ese costo sigue siendo del grupo.
    # ⚠️ v422: **incluir_internos=True**, y por DOS motivos distintos:
    #   1. el gasto de la oficina o el almacén es costo REAL del grupo — excluirlo de
    #      «Costo actual» repetiría exactamente el fallo de v310 con los archivados;
    #   2. `_ids` (abajo) se construye desde esta lista, así que sin las internas sus
    #      compras se contarían como HUÉRFANAS y la pantalla avisaría de «$X en N
    #      compras sin proyecto» — un aviso falso sobre dinero perfectamente imputado.
    # Cada fila sale marcada con `interno`, y quien habla de rentabilidad de obra
    # (`group_profitability`) las descarta.
    proys, por_cat, filas = P.list_projects(grupo=grupo, incluir_archivados=True,
                                            incluir_internos=True), {}, []
    # ⚠️ v727 · los TRABAJOS (JOB-####). Desde v726 `list_projects` los oculta, así que sus horas y recibos se
    # quedaban fuera de todas las cifras y sus compras salían como «sin obra». El de una obra suma a SU fila
    # (`project_cost` → `trabajos`); el AISLADO —o el de una obra que ya no está— tiene su fila, marcada `trabajo`.
    _todos_trab = [j for j in P.list_projects(grupo=grupo, incluir_archivados=True, incluir_trabajos=True)
                   if P.es_trabajo(j)]
    _ids_obra = {str(p.get("ID", "")) for p in proys}
    proys = proys + [j for j in _todos_trab if str(j.get("ParentID", "")).strip() not in _ids_obra]
    # v343: UNA pasada por las órdenes para todo el grupo, en vez de una consulta por
    # proyecto dentro del bucle (el patrón de `project_hours_bulk`).
    try:
        from core import orders as O
        _comp = O.comprometido_por_proyecto(grupo)
    except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
        raise
    except Exception:
        _comp = {}
    for p in proys:
        c  = project_cost(p.get("ID"), grupo, comprometido=_comp.get(str(p.get("ID", "")), 0.0))
        av = _num(p.get("Progress"))
        # ⚠️ v701 · H19 del ciclo 7: la misma definición que la obra (`costo_al_terminar`), no `total × 100 / avance`
        proyectado = costo_al_terminar(c, av, desglose_cotizado(p.get("ID")))["proyectado"]
        # v766 · D5: la misma regla que la ficha (`publica_prevision`); `prematuro` = la habría, pero es pronto
        _prem = bool(proyectado is not None and not publica_prevision(av, c["total"], c["presupuesto"]))
        if _prem:
            proyectado = None
        filas.append({"id": p.get("ID"), "nombre": p.get("Name"),
                      "compras": c["compras"], "mano_obra": c["mano_obra"],
                      "total": c["total"], "presupuesto": c["presupuesto"],
                      "pct": c["pct"], "over": c["over"],
                      "comprometido": c["comprometido"], "total_comp": c["total_comp"],
                      "over_comp": c["over_comp"],
                      "avance": av, "proyectado": proyectado, "prematuro": _prem,
                      # v422: costo de ESTRUCTURA, no de obra. La marca viaja en la
                      # fila para que cada consumidor decida, en vez de que cada uno
                      # se invente su forma de reconocerlas.
                      "interno": P.es_interno(p),
                      # v727 · un trabajo aislado (su fila); lo de los trabajos de una obra, en la de ella
                      "trabajo": P.es_trabajo(p), "trabajos": c.get("trabajos", 0.0),
                      "trabajos_mo": c.get("trabajos_mo", 0.0), "trabajos_compras": c.get("trabajos_compras", 0.0),
                      # se saldra del presupuesto al ritmo actual (aunque hoy aun no)
                      "over_proj": bool(c["presupuesto"] > 0 and proyectado
                                        and proyectado > c["presupuesto"])})
    # Huérfanos (v310): compras del grupo que NO cuelgan de ningún proyecto suyo —
    # sin `ProyectoID` o apuntando a uno borrado. Antes se sumaban a la torta y no
    # aparecían en ninguna fila, así que el total por proyectos y el de la torta no
    # cuadraban y nadie podía ver por qué. Ahora se DEVUELVEN para poder mostrarlos:
    # dinero registrado no se descarta en silencio.
    # v727 · TODOS los trabajos cuentan como «de una obra» (el de una obra, en ella): sus compras no son huérfanas
    _ids = {str(p.get("ID", "")) for p in proys} | {str(j.get("ID", "")) for j in _todos_trab}
    huerf_n, huerf_tot = 0, 0.0
    for r in _records():
        if str(r.get("Group", "")) == str(grupo):
            cat = str(r.get("Category", "")) or SIN_CATEGORIA
            _v = sin_impuesto(r.get("Amount"), grupo)                    # v774 · GAS-06, como cada obra
            por_cat[cat] = por_cat.get(cat, 0.0) + _v
            if str(r.get("ProjectID", "")) not in _ids:
                huerf_n += 1
                huerf_tot += _v
    return {"proyectos": filas,
            "por_categoria": {k: round(v, 2) for k, v in por_cat.items()},
            "huerfanos": {"n": huerf_n, "total": round(huerf_tot, 2)},
            # `compras_grupo` = TODAS las compras del grupo (la definición única).
            # Σ(compras por proyecto) + huérfanos, por construcción.
            "compras_grupo": round(sum(v for v in por_cat.values()), 2)}


# ── Escrituras ───────────────────────────────────────────────────
def _next_id(recs) -> str:
    """G-##### incremental, **saltando los referenciados** (v427).

    ⚠️ Un recibo SÍ se borra de verdad (`delete`), así que su ID se recicla — y las
    órdenes de compra guardan el `GastoID` del gasto que crearon al recibirlas (v343).
    Reutilizarlo enlazaría una orden con un recibo que no es el suyo.
    """
    mx = 0
    for r in recs:
        i = str(r.get("ID", ""))
        if i.startswith("G-"):
            try:
                mx = max(mx, int(i.split("-")[1]))
            except Exception:
                pass
    # ⚠️ v768 · A16: sin un `except` que dé el ID de respaldo: `siguientes_ids_libres` ya tiene su propia red,
    # y un `max + 1` dado desde un `except` se saltaba la reserva de v654 (lo vigila verif_v768).
    from core import hojas
    return hojas.siguiente_id_libre("G-", mx, propia=SHEET, ancho=5)


def upload_receipt(pid, filename, data, mime="application/octet-stream") -> str:
    try:
        from core import drive_store
        if not drive_store.is_available():
            return ""
        safe = f"{pid}_{filename}".replace("/", "-").replace(" ", "_")
        return drive_store.upload_to(drive_store.folder(_FOLDER), safe, data, mime)
    except Exception as e:
        logger.warning("expenses.upload_receipt: %s", e)
        return ""


def add(pid, grupo, valor, categoria="Materials", proveedor="", descripcion="",
        drive_id="", archivo="", creado_por="", fecha="") -> tuple:
    w = _ws()
    if w is None:
        return False, t("Google Sheets is not configured.")
    if _num(valor) <= 0:
        return False, t("The receipt value must be greater than 0.")
    try:
        gid = _next_id(valores.canonizar(columnas.canonizar(w.get_all_records(numericise_ignore=["all"])), SHEET))
        w.append_row([gid, str(pid), str(grupo),
                      str(fecha or clock.now().strftime("%Y-%m-%d")),
                      str(categoria), str(proveedor), str(descripcion),
                      str(_num(valor)), str(drive_id), str(archivo), str(creado_por),
                      clock.now().strftime("%Y-%m-%d %H:%M")],
                     value_input_option="RAW")
    except Exception as e:
        return False, f"{t('Error saving')}: {e}"
    _invalidate()
    # v568 · en inglés: «Recibo agregado» salía en español al guardar un recibo en Costs
    # v674 · con «$» (verificando v673 desde el campo: «Receipt added (4.50).»). Un solo importe: el «$» no abre fórmula
    return True, t("Receipt added: {x}.").replace("{x}", "${:,.2f}".format(_num(valor)))


def huerfanos(grupo) -> list:
    """Las compras del grupo que NO cuelgan de ninguna obra suya (v568): sin `ProjectID`
    o de una obra borrada (`delete_project` no se lleva sus compras).

    ⚠️ El MISMO conjunto de obras que `group_expenses` (archivadas e internas incluidas):
    si no, una compra de la oficina saldría aquí como «sin obra» — el aviso falso que
    v422 ya evitó en el recuento. Las más recientes primero.
    """
    from core import projects as P
    # v727 · con los trabajos: una compra de un trabajo es suya (y, si es de una obra, de ella)
    _ids = {str(p.get("ID", "")) for p in P.list_projects(grupo=grupo, incluir_archivados=True,
                                                          incluir_internos=True, incluir_trabajos=True)}
    out = [dict(r) for r in _records()
           if str(r.get("Group", "")) == str(grupo) and str(r.get("ProjectID", "")) not in _ids]
    return sorted(out, key=lambda r: str(r.get("Date", "")), reverse=True)


def asignar_proyecto(gid, pid, grupo) -> tuple:
    """Pone una compra SIN obra en una obra del grupo (v568).

    El aviso de Gastos decía «assign them from the receipt» y no había forma de hacerlo:
    esas compras ni siquiera se veían (los recibos solo salen en la ficha de su obra).

    ⚠️ Solo HUÉRFANAS: mover un recibo que ya es de una obra a otra cambiaría el coste de
    las dos, y eso no es lo que esta pantalla ofrece. ⚠️ Y solo a una obra del MISMO grupo
    (cerrojo de aislamiento, v351): el ID llega de la pantalla, pero se comprueba aquí.
    """
    from core import projects as P
    w = _ws()
    if w is None:
        return False, t("Google Sheets is not configured.")
    prj = P.get_project(pid) or {}
    if not prj or str(prj.get("Group", "")) != str(grupo):
        return False, t("That project or job is not in this company.")
    # v727 · también a un TRABAJO (JOB-####): el mismo conjunto que `huerfanos`
    _ids = {str(p.get("ID", "")) for p in P.list_projects(grupo=grupo, incluir_archivados=True,
                                                          incluir_internos=True, incluir_trabajos=True)}
    from core import hojas
    with hojas.cerrojo(w):                # v768 · D3: la lectura que encuentra la fila y la escritura, juntas (`hojas.cerrojo`)
        try:
            recs = valores.canonizar(columnas.canonizar(w.get_all_records(numericise_ignore=["all"])), SHEET)
        except Exception as e:
            return False, t("Error reading: {e}").replace("{e}", str(e))
        for i, r in enumerate(recs):
            if str(r.get("ID", "")) != str(gid):
                continue
            if str(r.get("Group", "")) != str(grupo):
                return False, t("Receipt not found.")
            if str(r.get("ProjectID", "")) in _ids:
                return False, t("That purchase already belongs to a project or job.")
            try:
                w.update_cell(i + 2, _ECOL["ProjectID"], str(pid))
            except Exception as e:
                return False, t("Error saving") + f": {e}"
            _invalidate()
            return True, (t("Purchase {g} assigned to {p}.").replace("{g}", str(gid))
                          .replace("{p}", str(prj.get("Name") or pid)))
    return False, t("Receipt not found.")


def adjuntar(gid, drive_id, archivo) -> tuple:
    """Pone el comprobante (la factura del proveedor) a un gasto que no lo tiene (v670, H8 del ciclo 2: el gasto de una
    orden recibida salía «no receipt» y no había forma de adjuntarle nada). Lee FRESCO para decidir la fila (v323)."""
    w = _ws()
    if w is None:
        return False, t("Google Sheets is not configured.")
    if not str(drive_id or "").strip():
        return False, t("The file could not be uploaded.")
    from core import hojas
    with hojas.cerrojo(w):                # v768 · D3: la lectura que encuentra la fila y la escritura, juntas (`hojas.cerrojo`)
        try:
            recs = valores.canonizar(columnas.canonizar(w.get_all_records(numericise_ignore=["all"])), SHEET)
        except Exception as e:
            return False, t("Error reading: {e}", e=e)
        for i, r in enumerate(recs):
            if str(r.get("ID", "")) == str(gid):
                try:
                    w.batch_update([
                        {"range": f"{_col_letter(_ECOL['DriveID'])}{i + 2}", "values": [[str(drive_id)]]},
                        {"range": f"{_col_letter(_ECOL['File'])}{i + 2}", "values": [[str(archivo)]]},
                    ], value_input_option="RAW")
                except Exception as e:
                    return False, t("Error saving") + f": {e}"
                _invalidate()
                return True, t("Supplier invoice attached.")
    return False, t("Receipt not found.")


def delete(gid, de_orden=False) -> tuple:
    """Borra un recibo. ⚠️ v670 · el GASTO de una orden recibida no se borra suelto (la orden se quedaba «received»
    sin costo): se deshace su recepción (`orders.deshacer_recepcion`, que pasa `de_orden=True`)."""
    if not de_orden:
        try:
            from core import orders as _O
            _o = _O.de_un_gasto(gid)
        except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
            raise
        except Exception as e:
            logger.warning("expenses.delete: no se pudo mirar si %s es de una orden: %s", gid, e)
            _o = {}
        if _o:
            return False, t("It is the cost of order {o}: undo the order's receipt in Purchase orders instead.",
                            o=str(_o.get("ID", "")))
    w = _ws()
    if w is None:
        return False, t("Google Sheets is not configured.")
    from core import hojas
    did = None
    with hojas.cerrojo(w):                # v768 · D3: la lectura que encuentra la fila y la escritura, juntas (`hojas.cerrojo`)
        try:
            recs = valores.canonizar(columnas.canonizar(w.get_all_records(numericise_ignore=["all"])), SHEET)
        except Exception as e:
            return False, t("Error reading: {e}", e=e)
        for i, r in enumerate(recs):
            if str(r.get("ID", "")) == str(gid):
                did = str(r.get("DriveID", "")).strip()
                try:
                    w.delete_rows(i + 2)
                except Exception as e:
                    return False, f"Error: {e}"
                _invalidate()
                break
    if did is None:
        return False, t("Receipt not found.")
    _borrar_archivo(did)
    return True, t("Receipt deleted.")


def _borrar_archivo(did) -> None:
    """⚠️ v769 · DAT-08: el archivo de Drive se borra DESPUÉS de la fila y FUERA del cerrojo: con Drive lento, nadie más podía
    guardar un gasto en hasta 70 s. Si falla, queda un archivo sin fila, y se apunta."""
    if not did:
        return
    try:
        from core import drive_store
        drive_store.delete(did)
    except Exception as e:
        logger.warning("expenses: el archivo %s se queda en Drive: %s", did, e)


def _esc(s) -> str:
    return (str(s).replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;"))


def _money(v, dec=0) -> str:
    """$1.2k / $340 — etiquetas cortas para que quepan en los ejes.

    `dec` (v559) son los decimales por debajo de $1.000: el eje los pide cuando sus
    marcas están a menos de $1 unas de otras (si no, salían «$0 $1 $1 $2 $2 $2»)."""
    v = float(v or 0)
    if abs(v) >= 1_000_000:
        return f"${v/1_000_000:.1f}M"
    if abs(v) >= 1_000:
        return f"${v/1_000:.1f}k"
    return f"${v:.{dec}f}"


def _dmy(iso) -> str:
    """«2026-09-30» → «30/09/2026» (v559). Lo que no se pueda leer, tal cual."""
    s = str(iso or "")
    if len(s) >= 10 and s[4] == "-" and s[7] == "-":
        return f"{s[8:10]}/{s[5:7]}/{s[:4]}"
    return s


def _dec_eje(paso) -> int:
    """Decimales para que dos marcas seguidas del eje no se lean iguales (v559)."""
    paso = abs(float(paso or 0))
    if paso >= 1 or paso <= 0:
        return 0
    return 1 if paso >= 0.1 else 2


def spend_svg(curva: dict, proyectado=None, titulo: str = "") -> str:
    """Curva de gasto ACUMULADO: mano de obra + compras apiladas, contra el
    presupuesto y contra lo que costara al terminar al ritmo actual.

    Mismo lenguaje que el cronograma (v143). Sin <defs>/<marker> → compatible
    con Streamlit y svglib.
    """
    fechas = curva.get("fechas") or []
    if len(fechas) < 2:
        return ""

    mo, tot = curva["mano_obra"], curva["total"]
    pres    = float(curva.get("presupuesto") or 0)

    VW, ML, MR, MT, MB = 760, 74, 108, 50, 44
    VH = 300
    pw, ph = VW - ML - MR, VH - MT - MB

    techo = max(tot[-1], pres, float(proyectado or 0)) * 1.12 or 1.0
    n = len(fechas)

    # ⚠️ v560 · el eje X va por TIEMPO, no por posición: con el índice, del 30/09 al 06/10
    # (6 días sin gasto) había la misma distancia que del 06/10 al 07/10, y la curva
    # parecía subir de golpe donde en realidad había una semana parada. Si alguna fecha
    # no se pudiera leer, se vuelve al índice (mejor un eje regular que ninguno).
    from datetime import date as _date
    try:
        _ds = [_date(int(f[:4]), int(f[5:7]), int(f[8:10])) for f in fechas]
        _dia = [(d - _ds[0]).days for d in _ds]
        _span = max(1, _dia[-1])
    except Exception:
        _dia, _span = list(range(n)), max(1, n - 1)

    def sx(i):   return ML + (_dia[i] / _span) * pw
    def sy(v):   return MT + ph - (float(v) / techo) * ph

    C_MO, C_CO, C_PRES, C_ROJO = "#2e6da4", "#BA7517", "#6b7280", "#c0392b"
    p = [f'<svg viewBox="0 0 {VW} {VH}" xmlns="http://www.w3.org/2000/svg" '
         f'style="width:100%;max-width:{VW}px;font-family:Arial,Helvetica,sans-serif;'
         f'display:block;margin:0 auto">',
         f'<rect x="0" y="0" width="{VW}" height="{VH}" fill="#ffffff"/>',
         f'<text x="18" y="24" font-size="13" fill="#1a3a5c" font-weight="bold">'
         f'CUMULATIVE SPEND</text>',
         # v559 · las fechas en DD/MM/YYYY (salían en ISO) y «1 entry» en singular.
         f'<text x="18" y="38" font-size="8.5" fill="#5b6472">'
         f'{_esc(titulo) + " · " if titulo else ""}{_dmy(fechas[0])} → {_dmy(fechas[-1])}'
         f' · {n} {"entry" if n == 1 else "entries"}</text>']

    # rejilla horizontal
    _dec = _dec_eje(techo / 4.0)
    for k in range(5):
        v  = techo * k / 4.0
        yy = sy(v)
        p.append(f'<line x1="{ML}" y1="{yy:.1f}" x2="{VW-MR}" y2="{yy:.1f}" '
                 f'stroke="{"#c3ccd8" if k == 0 else "#f0f2f6"}" stroke-width="1"/>')
        p.append(f'<text x="{ML-6}" y="{yy+3:.1f}" text-anchor="end" font-size="8" '
                 f'fill="#667080">{_money(v, _dec)}</text>')

    base = sy(0)
    # mano de obra (abajo) y compras encima: se ve el reparto, no solo el total
    p.append(f'<polygon points="{sx(0):.1f},{base:.1f} '
             + " ".join(f"{sx(i):.1f},{sy(mo[i]):.1f}" for i in range(n))
             + f' {sx(n-1):.1f},{base:.1f}" fill="{C_MO}" fill-opacity="0.30"/>')
    p.append(f'<polygon points="'
             + " ".join(f"{sx(i):.1f},{sy(mo[i]):.1f}" for i in range(n)) + " "
             + " ".join(f"{sx(i):.1f},{sy(tot[i]):.1f}" for i in range(n - 1, -1, -1))
             + f'" fill="{C_CO}" fill-opacity="0.30"/>')
    p.append('<polyline points="'
             + " ".join(f"{sx(i):.1f},{sy(tot[i]):.1f}" for i in range(n))
             + f'" fill="none" stroke="#1a3a5c" stroke-width="2.6"/>')
    p.append(f'<circle cx="{sx(n-1):.1f}" cy="{sy(tot[-1]):.1f}" r="4" fill="#ffffff" '
             f'stroke="#1a3a5c" stroke-width="2"/>')
    p.append(f'<text x="{sx(n-1)+8:.1f}" y="{sy(tot[-1])-6:.1f}" font-size="9.5" '
             f'fill="#1a3a5c" font-weight="bold">{_money(tot[-1])}</text>')

    # presupuesto
    if pres > 0:
        yy = sy(pres)
        p.append(f'<line x1="{ML}" y1="{yy:.1f}" x2="{VW-MR}" y2="{yy:.1f}" '
                 f'stroke="{C_PRES}" stroke-width="1.4" stroke-dasharray="6,4"/>')
        # v559 · «Presup.» y «Fin» seguían en español dentro del dibujo.
        p.append(f'<text x="{VW-MR+5}" y="{yy+3:.1f}" font-size="8.5" fill="{C_PRES}" '
                 f'font-weight="bold">{t("Budget")} {_money(pres)}</text>')

    # a este ritmo terminas aqui
    if proyectado:
        yy    = sy(proyectado)
        tarde = pres > 0 and float(proyectado) > pres
        col   = C_ROJO if tarde else "#1e8449"
        p.append(f'<line x1="{sx(n-1):.1f}" y1="{sy(tot[-1]):.1f}" '
                 f'x2="{VW-MR:.1f}" y2="{yy:.1f}" stroke="{col}" stroke-width="1.6" '
                 f'stroke-dasharray="6,4" stroke-opacity="0.85"/>')
        p.append(f'<circle cx="{VW-MR:.1f}" cy="{yy:.1f}" r="3.5" fill="{col}"/>')
        p.append(f'<text x="{VW-MR+5}" y="{yy+3:.1f}" font-size="8.5" fill="{col}" '
                 f'font-weight="bold">{t("Finish")} {_money(proyectado)}</text>')

    # eje de fechas · v560: con el eje por TIEMPO los puntos pueden juntarse, así que las
    # etiquetas van por DISTANCIA (≥ 36 unidades entre una y otra, «dd/mm» mide ~25), con
    # la última siempre: es la fecha que más importa.
    _MIN = 36.0
    _et = []
    for i in range(n):
        if not _et or sx(i) - sx(_et[-1]) >= _MIN:
            _et.append(i)
    if _et[-1] != n - 1:
        if sx(n - 1) - sx(_et[-1]) < _MIN and len(_et) > 1:
            _et.pop()
        _et.append(n - 1)
    for i in _et:
        p.append(f'<line x1="{sx(i):.1f}" y1="{base:.1f}" x2="{sx(i):.1f}" '
                 f'y2="{base+4:.1f}" stroke="#9aa7b8" stroke-width="1"/>')
        p.append(f'<text x="{sx(i):.1f}" y="{base+15:.1f}" text-anchor="middle" '
                 f'font-size="7.5" fill="#5b6472">{fechas[i][8:10]}/{fechas[i][5:7]}</text>')

    lgx = ML
    for et, col in ((t("Labour"), C_MO), (t("Purchases"), C_CO)):
        p.append(f'<rect x="{lgx:.1f}" y="{VH-16}" width="13" height="7" fill="{col}" '
                 f'fill-opacity="0.45"/>')
        p.append(f'<text x="{lgx+18:.1f}" y="{VH-10}" font-size="8" fill="#5b6472">{et}</text>')
        lgx += 34 + len(et) * 5.4

    p.append("</svg>")
    return "".join(p)
