"""Finanzas — el lado del INGRESO, sobre el lado del COSTO que ya existe.

⚠️ **La ganancia NO es un porcentaje sobre el total.** El modelo de `%` sobre la mano
de obra (`Proyectos.MargenMO` / `Grupos.MargenDefault`) se ELIMINÓ a petición del
usuario: quedaba de la Fase 1 y convivía con el modelo por RUBRO de v360, así que
había dos formas de contestar «cuánto gano con esta obra».

El ingreso se resuelve en **tres** casos, y en este orden:

1. **Cotizada** (v370) — el ingreso es el **precio que el cliente firmó**. Es un hecho,
   no una estimación: adivinarlo desde el costo sería contradecir un dato que ya se
   tiene.
2. **Por rubro** (v360) — cada persona aporta `horas × su ganancia/hora` en esta obra,
   más la **ganancia fija** de la obra (v373), que cubre el delivery y el suministro,
   donde la mano de obra no es el valor.
3. **Sin nada de lo anterior** — la obra vale su **costo**, y se AVISA de quién
   trabajaría sin ganancia. No se inventa un margen que nadie ha decidido.

En los tres casos los **materiales van a costo**, y el `%` es **consecuencia**, nunca
una entrada.

Reusa `expenses.labor_cost` / `project_expenses` / `group_expenses` (el lado del costo).
Es una estimación de facturación; las facturas reales son `invoices`.
"""
import logging

from core import auth
from core import expenses as E
from core import pasada
from core import projects as P
from core import timeclock
from core.num import num as _num
from core.i18n import t
from core.fallos import LecturaFallida

logger = logging.getLogger(__name__)




def precio_trabajo(job) -> float:
    """El precio SIN impuesto de un trabajo aislado (`JobJSON.precio.precio`: del catálogo, de la cotización o
    tecleado, T3), o 0 si no lo tiene (E1: «Close and invoice» lo pide)."""
    try:
        from core import jobs as J
        return round(_num((J.datos(job).get("precio") or {}).get("precio")), 2)
    except Exception:
        return 0.0


def precio_por_oficios(jid: str, grupo: str) -> dict:
    """Lo que se COBRARÍA por un trabajo según el oficio de cada persona (v757, D7 del tracker): sus horas del fichaje
    × el precio de venta por hora de su oficio (`Login.Trade` → `Catalogue.SellRate`), más los recibos a COSTO (la regla
    de v360: los materiales van a costo). Es una PROPUESTA para «Close and invoice» de un trabajo sin precio: la
    oficina la ve y la cambia; no se guarda sola.

    {total, mano_obra, compras, personas:[{usuario, horas, oficio, venta, importe}], sin_oficio:[usuario]}.
    `sin_oficio` = gente con horas y sin oficio con precio: sus horas NO suman (y la pantalla lo dice)."""
    from core import catalogo as CAT
    c = E.costo_trabajo(jid, grupo)
    try:
        oficios = auth.trade_map(grupo)
    except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
        raise
    except Exception as e:
        logger.warning("precio_por_oficios(%s): %s", jid, e)
        oficios = {}
    personas, sin = [], []
    for x in c.get("personas") or []:
        u = str(x.get("usuario", ""))
        h = _num(x.get("horas"))
        if h <= 0:
            continue
        it = CAT.get_item(oficios.get(u, "")) if oficios.get(u) else {}
        v = CAT.tarifa_venta(it) if it and str(it.get("Group", "")) == str(grupo) else 0.0
        if v <= 0:
            sin.append(u)
            continue
        personas.append({"usuario": u, "horas": round(h, 2), "oficio": str(it.get("Name", "")), "venta": v,
                         "importe": round(h * v, 2)})
    mo = round(sum(p["importe"] for p in personas), 2)
    return {"total": round(mo + _num(c.get("compras")), 2), "mano_obra": mo, "compras": round(_num(c.get("compras")), 2),
            "personas": personas, "sin_oficio": sin}


def _revenue_trabajo(pid: str, grupo: str, job: dict) -> dict:
    """El dinero de un TRABAJO (v727). La misma forma que `project_revenue`, `modelo` «trabajo».

    - Aislado (D3: «como cualquier servicio»): ingreso = su PRECIO; costo = horas × tarifa + recibos; ganancia =
      precio − el mayor entre lo gastado y el costo con que se valoró (el del catálogo o la cotización) mientras no
      esté hecho —la regla de v701 para una obra con precio—, y lo gastado una vez hecho. Sin precio, `sin_precio`.
    - Cancelado (o archivado tras cancelarse): vale lo FACTURADO, como una obra cancelada (v669).
    - De una obra: su dinero es de ELLA (`expenses.costo_trabajos`); aquí, ingreso 0 y `modelo` «trabajo_obra».
    """
    from core import jobs as J
    c = E.costo_trabajo(pid, grupo)
    base = {"costo_mo": c["mo"], "materiales": c["compras"], "costo": c["total"], "mo_facturable": c["mo"],
            "ganancia_fija": 0.0, "variaciones": 0.0, "por_persona": [], "sin_ganancia": [], "costo_estimado": c["total"],
            "sin_precio": False, "trabajo": True}
    if str((job or {}).get("ParentID", "")).strip():
        return {**base, "margen_pct": 0.0, "ingreso": 0.0, "ganancia": 0.0, "modelo": "trabajo_obra"}
    est = J.estado(job)
    if est == J.CANCELADO or (est == J.ARCHIVADO and J.datos(job).get("antes") == J.CANCELADO):
        from core import invoices as _INV
        _ing = round(_num(_INV.facturado_por_proyecto(grupo).get(str(pid), 0.0)), 2)
        return {**base, "ingreso": _ing, "ganancia": round(_ing - c["total"], 2), "modelo": "cancelada",
                "margen_pct": round(100.0 * (_ing - c["total"]) / c["total"], 2) if c["total"] > 0 else 0.0}
    precio = precio_trabajo(job)
    _pr = J.datos(job).get("precio") or {}
    ref = c["total"]
    if est not in (J.HECHO, J.CERRADO, J.ARCHIVADO):
        ref = max(ref, round(_num(_pr.get("costo")), 2))
    return {**base, "ingreso": precio, "costo_estimado": ref,
            "ganancia": round(precio - ref, 2) if precio > 0 else 0.0,
            "margen_pct": round(100.0 * (precio - ref) / ref, 2) if (precio > 0 and ref > 0) else 0.0,
            "modelo": "trabajo", "sin_precio": precio <= 0}


def project_revenue(pid: str, grupo: str, prj: dict = None) -> dict:
    """Costo vs ingreso estimado vs ganancia de un proyecto (si se facturara todo).

    {costo_mo, materiales, costo, margen_pct, mo_facturable, ingreso, ganancia}.
    ⚠️ v727 · un TRABAJO (JOB-####) tiene su propia regla (`_revenue_trabajo`); y el costo de una obra incluye el de
    sus trabajos (`trabajos`), a costo como los materiales: con precio pactado sale de su ganancia; a costo, su
    ingreso sube lo mismo.
    """
    from core import projects as P
    _p_est = prj if prj is not None else (P.get_project(pid) or {})
    if P.es_trabajo(pid):
        return _revenue_trabajo(pid, grupo, _p_est)
    # v727 · los trabajos de la obra (D3) van a COSTO, como los materiales
    _trab = E.costo_trabajos(pid, grupo)["total"]
    mat = round(E.project_expenses(pid)["total"] + _trab, 2)        # los materiales van a COSTO (v360)
    # ── v669 · Una obra CANCELADA ya no se factura: vale lo FACTURADO (sin impuesto). Ciclo 2: PRJ-0043
    # cancelada seguía con «Est. revenue $57,055 · profit +$17,768» y $57,055 «por facturar» en el Resumen,
    # Profitability y el asistente, con $39,286 gastados y $0 de ingreso: la pérdida no se veía en ningún sitio.
    # Lo que se le cobre aún al cliente (un cargo por cancelar) entra como una factura más y sube el ingreso.
    if P.es_cancelada(_p_est):
        from core import invoices as _INV
        _mo = E.labor_cost(pid, grupo)
        _ing = round(_num(_INV.facturado_por_proyecto(grupo).get(str(pid), 0.0)), 2)
        _costo = round(_mo + mat, 2)
        return {"costo_mo": round(_mo, 2), "materiales": round(mat, 2), "costo": _costo,
                "margen_pct": round(100.0 * (_ing - _costo) / _costo, 2) if _costo > 0 else 0.0,
                "mo_facturable": round(_mo, 2), "ingreso": _ing, "ganancia": round(_ing - _costo, 2),
                "modelo": "cancelada", "ganancia_fija": 0.0, "variaciones": 0.0,
                "por_persona": [], "sin_ganancia": []}
    gh  = P.ganancia_hora(pid, prj)
    # v373: ganancia FIJA de la obra. Se SUMA al modelo que aplique (rubro o margen),
    # porque responde a otra pregunta: «además de lo que gano con las horas, ¿cuánto
    # vale esta obra por sí misma?». Cubre el delivery y el suministro, donde el
    # margen sobre la mano de obra no tiene sobre qué aplicarse.
    fija = P.ganancia_fija(pid, prj)

    # ── v370: si la obra nació de una cotización ACEPTADA, el ingreso es el PRECIO
    # PACTADO, no una estimación desde el costo. Es un hecho, no una conjetura: el
    # cliente ya firmó ese número y adivinarlo con costo+margen es contradecir un dato
    # que ya se tiene (misma regla que v361: UNA definición del ingreso).
    # ⚠️ Sin esto, una obra cuyo valor NO está en las horas vale exactamente lo que
    # costó — los materiales van a costo en los DOS modelos (`ingreso = mo×(1+m) + mat`),
    # así que un delivery o un suministro salían con ganancia $0. Medido: PRJ-0016 en
    # $0 con $2.960 pactados, y el delivery de Bespoke en $380 habiendo facturado $5.200.
    # ⚠️ Se usa el **Subtotal** (sin impuesto) porque `invoices.facturado_por_proyecto`
    # suma los IMPORTES DE LÍNEA, también sin impuesto. Mezclar las dos bases haría que
    # `pendiente_de_facturar = ingreso − facturado` comparara peras con manzanas.
    try:
        from core import quotes as _Q
        _cot = _Q.cotizacion_de_proyecto(pid)
    except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
        raise
    except Exception as e:                        # cotizaciones sin configurar: no rompe
        logger.warning("project_revenue: no se pudo leer la cotización de %s: %s", pid, e)
        _cot = {}
    if _cot:
        _mo = E.labor_cost(pid, grupo)
        # ⚠️ v669 · + las variaciones APROBADAS: el cliente aceptó pagarlas, así que son precio pactado igual que la
        # cotización (ciclo 2: aprobada una de $2,500, la obra seguía en «Not invoiced $51,350» y la factura, el P&L
        # y la rentabilidad se quedaban cortos). La misma suma que `claims.calcular` («valor = contrato + variaciones»).
        try:
            from core import claims as _CL
            _var = round(_num(_CL.valor_variaciones(pid)), 2)
        except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
            raise
        except Exception as e:
            logger.warning("project_revenue: no se pudieron leer las variaciones de %s: %s", pid, e)
            _var = 0.0
        _ing = round(_num(_cot.get("Subtotal")) + _var, 2)
        _costo = round(_mo + mat, 2)
        # ⚠️ v701 · H11 del ciclo 7: la ganancia era `precio − costo HASTA HOY`, así que cuanto MENOS avanzada la obra,
        # MÁS ganaba: C7 al 0 % con $39,554 gastados (el ascensor), +$34,138 con $12,282 cotizados; Darling Park al 0 %,
        # +$79,034 (y el asistente lo repetía). Lo que falta por gastar cuenta: sin terminar, el mayor entre lo gastado
        # y lo que costará al terminar (`expenses.costo_al_terminar`, desde el 10 % de avance); antes, el presupuesto
        # (el costo cotizado). Terminada, lo real. `costo` sigue siendo lo GASTADO (lo leen las otras pantallas).
        _ref, _base = _costo, "real"
        _av = _num(_p_est.get("Progress"))
        if _av < 100:
            try:
                _c = E.project_cost(pid, grupo)
                if E.publica_prevision(_av, _c.get("total"), _c.get("presupuesto")):     # v774 · GAS-18: la regla de Costs
                    _pr = E.costo_al_terminar(_c, _av, E.desglose_cotizado(pid))["proyectado"]
                    if _pr is not None and _pr > _ref:
                        _ref, _base = round(_pr, 2), "proyectada"
                elif _num(_c.get("presupuesto")) > _ref:
                    _ref, _base = round(_num(_c.get("presupuesto")), 2), "presupuesto"
            except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
                raise
            except Exception as e:
                logger.warning("project_revenue: sin costo al terminar para %s: %s", pid, e)
        return {"costo_mo": round(_mo, 2), "materiales": round(mat, 2), "costo": _costo,
                # el % es CONSECUENCIA del precio pactado, no una entrada
                "margen_pct": round(100.0 * (_ing - _ref) / _ref, 2) if _ref > 0 else 0.0,
                "mo_facturable": round(_mo, 2), "ingreso": round(_ing, 2),
                "ganancia": round(_ing - _ref, 2), "modelo": "cotizado",
                # v701 · con qué costo sale la ganancia: «real» (terminada o sin nada mejor), «proyectada» o «presupuesto»
                "costo_estimado": _ref, "ganancia_base": _base,
                "cotizacion_numero": str(_cot.get("Number", "")), "cotizacion_version": int(_num(_cot.get("Version"), 1)) or 1,
                "cotizacion": str(_cot.get("ID", "")), "variaciones": _var,
                # ⚠️ La ganancia fija NO se suma aquí: la cotización ES el precio que el
                # cliente firmó. Sumarle algo encima inventaría un ingreso que nadie
                # aceptó. Se devuelve para poder AVISAR de que no se está usando.
                "ganancia_fija": 0.0, "fija_ignorada": round(fija, 2),
                # ⚠️ `sin_ganancia` avisa de que un trabajo se facturaría A COSTO. Con el
                # precio cerrado eso no puede pasar: se cobra lo pactado trabaje quien
                # trabaje, así que aquí no hay nada que avisar.
                "por_persona": [], "sin_ganancia": []}

    if gh:
        # ── v360: ganancia por RUBRO. El trabajador es un rubro: cada persona
        # aporta `horas × su ganancia/hora` en ESTA obra. El % ya no se teclea:
        # se deriva para poder mostrarlo.
        lb = E.labor_breakdown(pid, grupo)
        mo, gan_mo, detalle = 0.0, 0.0, []
        for it in lb.get("items", []):
            u, h, c = str(it.get("usuario", "")), _num(it.get("horas")), _num(it.get("costo"))
            g = _num(gh.get(u))
            mo += c
            gan_mo += h * g
            detalle.append({"usuario": u, "horas": round(h, 2), "costo": round(c, 2),
                            "ganancia_hora": g, "ganancia": round(h * g, 2)})
        mo, gan_mo = round(mo, 2), round(gan_mo, 2)
        costo   = round(mo + mat, 2)
        gan_tot = round(gan_mo + fija, 2)
        ingreso = round(costo + gan_tot, 2)
        return {"costo_mo": mo, "materiales": mat, "costo": costo,
                # el % pasa a ser CONSECUENCIA, no entrada
                # ⚠️ `margen_pct` sigue siendo ganancia de MANO DE OBRA sobre la mano de
                # obra, EXACTAMENTE como antes de v373: cambiarle el denominador para
                # meter la ganancia fija movería el % de todas las obras que no la usan,
                # en silencio (lo contrario de la regla de v360). El margen del conjunto
                # va en una clave APARTE.
                "margen_pct": round(100.0 * gan_mo / mo, 2) if mo > 0 else 0.0,
                "margen_total_pct": round(100.0 * gan_tot / costo, 2) if costo > 0 else 0.0,
                "mo_facturable": round(mo + gan_mo, 2), "ingreso": ingreso,
                "ganancia": gan_tot, "ganancia_mo": gan_mo,
                "ganancia_fija": round(fija, 2),
                "modelo": "rubro+fija" if fija > 0 else "rubro", "por_persona": detalle,
                # gente con horas y SIN ganancia puesta: su trabajo se facturaría a
                # costo y nadie lo notaría hasta ver el total (patrón v346)
                "sin_ganancia": [d["usuario"] for d in detalle
                                 if d["ganancia_hora"] <= 0 and d["horas"] > 0]}

    # ── Sin ganancia definida: la obra vale su COSTO ──────────────
    # ⚠️ Aquí vivía el MODELO VIEJO (`mo × (1 + MargenMO/100)`), eliminado a petición
    # del usuario: la ganancia ya no es un % sobre el total, es un IMPORTE por rubro
    # (v360) — por hora de cada persona, o fija por obra (v373).
    #
    # Sin ganancia/hora, sin cotización y sin fija, el ingreso estimado es el costo:
    # no se inventa un margen que nadie ha decidido. `sin_ganancia` lo AVISA con los
    # nombres, que es el patrón de v346 — un cero silencioso no se nota hasta ver el
    # total.
    mo    = E.labor_cost(pid, grupo)
    costo = round(mo + mat, 2)
    _lb   = E.labor_breakdown(pid, grupo)
    _con_horas = [str(i.get("usuario", "")) for i in _lb.get("items", [])
                  if _num(i.get("horas")) > 0]
    return {"costo_mo": round(mo, 2), "materiales": round(mat, 2), "costo": costo,
            "margen_pct": 0.0, "mo_facturable": round(mo, 2),
            "ingreso": round(costo + fija, 2),
            "margen_total_pct": round(100.0 * fija / costo, 2) if costo > 0 else 0.0,
            "ganancia": round(fija, 2), "ganancia_fija": round(fija, 2),
            "modelo": "fija" if fija > 0 else "a_costo",
            "por_persona": [], "sin_ganancia": _con_horas}


@pasada.en_una
def group_profitability(grupo: str) -> dict:
    """Rentabilidad de todos los proyectos del grupo. {rows:[...], totales:{...}}.

    Eficiente: reusa `expenses.group_expenses` (1 lectura cacheada que ya trae
    compras + mano de obra por proyecto) y aplica el margen por proyecto.
    """
    ge = E.group_expenses(grupo)
    # ⚠️ v360: esto REIMPLEMENTABA la fórmula del ingreso (`mo * (1 + m/100) + mat`).
    # Con el modelo por rubro dejó de coincidir: el detalle del proyecto decía
    # 3.628,80 y esta pantalla 3.475,68 — dos cifras de dinero para la misma obra.
    # Es el fallo de los cinco `_num` divergentes de v323, con importes. Ahora hay
    # UNA sola definición: `project_revenue`. No cuesta llamadas nuevas (lee de las
    # mismas cachés que `group_expenses`).
    prjs = {str(p.get("ID", "")): p
            for p in P.list_projects(grupo=grupo, incluir_archivados=True, incluir_trabajos=True)}
    rows, t_costo, t_ing = [], 0.0, 0.0
    trabajos = []
    for r in ge["proyectos"]:
        # ⚠️ v422: una localización interna NO tiene rentabilidad — no se le factura a
        # nadie. Sin este corte saldría como una obra a **margen 0%** (con su aviso),
        # con pérdida garantizada, y arrastraría el total del grupo hacia abajo. Su
        # costo sí cuenta como estructura, y por eso `group_expenses` sí la trae.
        if r.get("interno"):
            continue
        pid = str(r["id"])
        # v727 · un trabajo AISLADO va en su bloque (T5: «en Finance el aislado aparte»), precio contra costo
        if r.get("trabajo"):
            _j = prjs.get(pid) or {}
            rev = project_revenue(pid, grupo, _j)
            if rev.get("modelo") == "trabajo_obra":
                continue                   # el de una obra que ya no está: su costo sí sale en Expenses
            try:
                from core import jobs as _J
                _est = _J.estado(_j)
            except Exception:
                _est = str(_j.get("Status", ""))
            trabajos.append({"id": pid, "nombre": r["nombre"], "tipo": str(_j.get("Type", "")), "estado": _est,
                             "costo": rev["costo"], "costo_estimado": rev.get("costo_estimado", rev["costo"]),
                             "ingreso": rev["ingreso"], "ganancia": rev["ganancia"], "modelo": rev.get("modelo"),
                             "sin_precio": bool(rev.get("sin_precio")),
                             "margen_ing": (round(100.0 * rev["ganancia"] / rev["ingreso"], 1)
                                            if rev["ingreso"] > 0 else None)})
            continue
        rev = project_revenue(pid, grupo, prjs.get(pid))
        costo, ingreso = rev["costo"], rev["ingreso"]
        _mod = rev.get("modelo", "margen")
        rows.append({"id": pid, "nombre": r["nombre"], "costo": costo,
                     # v701 · H11: el costo con el que sale la ganancia (en una cotizada sin terminar, al terminar)
                     "costo_estimado": rev.get("costo_estimado", costo),
                     # v669 · para marcar en la tabla la cancelada (vale lo facturado) y la archivada
                     "estado": str((prjs.get(pid) or {}).get("Status", "")),
                     "margen": rev["margen_pct"], "ingreso": ingreso,
                     "ganancia": rev["ganancia"],
                     # v360: qué modelo aplica («rubro» = importe por trabajador;
                     # «margen» = el % viejo). La pantalla lo dice para que un margen
                     # que ya no se teclea no parezca editable.
                     "modelo": _mod,
                     "sin_ganancia": rev.get("sin_ganancia", []),
                     # ⚠️ v579 · «sin ganancia» es la obra que NO TIENE NINGUNA (ni por
                     # hora, ni fija, ni precio pactado). Antes se decidía por `margen`
                     # (ganancia de MANO DE OBRA sobre la mano de obra), que vale 0 con
                     # una ganancia FIJA: en producción, «ESTIMATED PROFIT $50» y debajo
                     # la misma obra «with no profit set… $0».
                     "a_costo": _mod == "a_costo",
                     # el margen del CONJUNTO sobre el ingreso: la misma definición que
                     # el «Margin %» del Resumen (resultado / facturado), no otra
                     "margen_ing": (round(100.0 * rev["ganancia"] / ingreso, 1)
                                    if ingreso > 0 else None),
                     # ⚠️ v579 · con ganancia por hora, quien tiene horas y NO tiene la
                     # suya se factura A COSTO, y la pantalla del grupo no lo decía (en
                     # una obra «a costo» o con solo la fija es lo esperado: no se avisa)
                     "a_costo_personas": (list(rev.get("sin_ganancia", []))
                                          if str(_mod).startswith("rubro") else [])})
        t_costo += costo
        t_ing += ingreso
    # ⚠️ v701 · H11: la ganancia total es la SUMA de las de cada obra; ya no es ingreso − costo gastado (una obra
    # cotizada sin terminar resta lo que costará al terminar, no lo gastado hasta hoy)
    # v727 · los trabajos aislados, aparte: `totales` sigue siendo el de las OBRAS (lo que la tabla suma), y el
    # del grupo entero va en `total_grupo`. Un trabajo sin precio no suma ganancia (se avisa: «set its price»).
    _tc = [x for x in trabajos if not x["sin_precio"]]
    tt = {"costo": round(sum(x["costo"] for x in trabajos), 2), "ingreso": round(sum(x["ingreso"] for x in _tc), 2),
          "ganancia": round(sum(_num(x["ganancia"]) for x in _tc), 2),
          # los que tienen precio de verdad (un cancelado vale lo facturado: suma, pero no «tiene precio»)
          "n_precio": sum(1 for x in _tc if x.get("modelo") == "trabajo"),
          "n_sin_precio": len(trabajos) - len(_tc)}
    tot = {"costo": round(t_costo, 2), "ingreso": round(t_ing, 2),
           "ganancia": round(sum(_num(x["ganancia"]) for x in rows), 2)}
    return {"rows": rows, "totales": tot, "trabajos": trabajos, "totales_trabajos": tt,
            "total_grupo": {k: round(tot[k] + tt[k], 2) for k in ("costo", "ingreso", "ganancia")}}


def _fecha(txt):
    """'YYYY-MM-DD…' (o DD/MM/YYYY) → date, o None si no se puede leer. v767 · A15: `num.parse_date`."""
    from core.num import parse_date
    return parse_date(txt)


def _en_rango(txt, desde, hasta) -> bool:
    """¿Esa fecha cae en [desde, hasta]? Sin rango, todo entra.

    ⚠️ Una fila SIN fecha legible entra solo cuando NO hay periodo: con un periodo
    elegido, contarla sería inventarse en qué mes ocurrió — y en un P&L eso es
    cuadrar mal las cuentas, no un detalle de presentación.
    """
    if desde is None and hasta is None:
        return True
    d = _fecha(txt)
    if d is None:
        return False
    return (desde is None or d >= desde) and (hasta is None or d <= hasta)


def periodo_anterior(desde, hasta):
    """El periodo INMEDIATAMENTE anterior, de la misma duración (v341).

    Un administrador no pregunta «¿cuánto gané en agosto?», pregunta «¿voy mejor o
    peor que en julio?». El P&L tenía periodos pero ninguna comparación, así que la
    respuesta había que sacarla cambiando el filtro y acordándose del número.

    Se desplaza la ventana su propia duración hacia atrás: del 01/08 al 16/08 (16
    días) compara con del 16/07 al 31/07. ⚠️ Con «Todo» (sin fechas) no hay anterior
    posible — devuelve (None, None) y la UI no ofrece comparación.
    """
    if not desde or not hasta:
        return None, None
    from datetime import timedelta
    dias = (hasta - desde).days + 1
    return desde - timedelta(days=dias), desde - timedelta(days=1)


def _restar_meses(d, n: int):
    """`d` con `n` meses menos; el día se ajusta al último del mes si no existe (31/03 →
    28/02). v566 · para comparar un tramo con el MISMO tramo del periodo anterior."""
    import calendar
    m, y = d.month - n, d.year
    while m < 1:
        m += 12
        y -= 1
    return d.replace(year=y, month=m, day=min(d.day, calendar.monthrange(y, m)[1]))


def periodo_comparable(desde, hasta, modo=None):
    """El tramo con el que tiene SENTIDO comparar (v566).

    ⚠️ `periodo_anterior` desplaza la ventana su propia duración, y para un periodo «en
    curso» eso compara con algo que nadie pregunta: «This year» (01/01 → 13/10/2026)
    salía comparado con 21/03/2025 → 31/12/2025 (visto en el recorrido de Summary), y
    «This month» (01/10 → 13/10) con 18/09 → 30/09. Lo que se pregunta es «¿voy mejor que
    el año pasado a estas alturas?»: el MISMO tramo del mes, trimestre o año anterior.
    Sin `modo` (un rango cualquiera), lo de siempre.
    """
    if not desde or not hasta:
        return None, None
    _n = {"mes": 1, "trimestre": 3, "anio": 12}.get(modo)
    if _n:
        import calendar
        _h = _restar_meses(hasta, _n)
        # ⚠️ v774 · GAS-15: acabado el mes, el tramo es el mes ENTERO: del 01 al 30/11 se compara con octubre hasta el 31,
        # no hasta el 30 (una nómina que cierra el 31 quedaba fuera y el coste de octubre salía sin ella)
        if hasta.day == calendar.monthrange(hasta.year, hasta.month)[1]:
            _h = _h.replace(day=calendar.monthrange(_h.year, _h.month)[1])
        return _restar_meses(desde, _n), _h
    return periodo_anterior(desde, hasta)


def variacion(actual, previo) -> dict:
    """{dif, pct, mejor} entre dos cifras. `pct` es None si no hay base con la que
    comparar (dividir por cero no es «infinito por ciento», es «no se puede decir»)."""
    a, p = _num(actual), _num(previo)
    dif = round(a - p, 2)
    pct = round(100.0 * dif / abs(p), 1) if abs(p) > 0.005 else None
    # ⚠️ v701 · H12 del ciclo 7: «▲ 13337% vs previous» (una base de ~$250) y «▼ 19502%» (un beneficio que cambia
    # de signo) no dicen nada. Con la base por debajo del 10 % de la cifra de hoy, o con el signo cambiado, se dice
    # la DIFERENCIA en dinero (`en_dinero`), no el %.
    en_dinero = bool(abs(dif) > 0.005 and (abs(p) < 0.1 * abs(a) or (a * p < 0)))
    return {"dif": dif, "pct": None if en_dinero else pct, "mejor": dif > 0, "en_dinero": en_dinero}


def pnl_comparado(grupo: str, desde=None, hasta=None, modo=None) -> dict:
    """El P&L del periodo + el del anterior + la variación de cada cifra (v341).

    ⚠️ Cuesta 0 llamadas nuevas a Sheets: `pnl` lee de los mismos lectores cacheados
    (lote de v339), así que calcular el periodo anterior es solo volver a filtrar
    en memoria lo que ya está descargado.
    """
    act = pnl(grupo, desde, hasta)
    d0, h0 = periodo_comparable(desde, hasta, modo)          # v566
    if d0 is None:
        return {"actual": act, "previo": None, "var": {}, "rango_previo": None}
    prev = pnl(grupo, d0, h0)
    campos = ("facturado", "ingresos", "cobrado", "costo_total", "costo_nomina", "compras", "ganancia")
    return {"actual": act, "previo": prev,
            "var": {k: variacion(act.get(k), prev.get(k)) for k in campos},
            "rango_previo": (d0, h0)}


def _sin_impuesto(f) -> float:
    """El importe de una factura SIN impuesto (v663): su `Subtotal`; si falta (filas viejas),
    el total menos su `Tax`, y si tampoco, el total entre (1 + TaxPct)."""
    sub = str(f.get("Subtotal", "")).strip()
    if sub != "":
        return _num(sub)
    tot = _num(f.get("Total"))
    if str(f.get("Tax", "")).strip() != "":
        return round(tot - _num(f.get("Tax")), 2)
    pct = _num(f.get("TaxPct"))
    return round(tot / (1 + pct / 100.0), 2) if pct > 0 else tot


def pnl(grupo: str, desde=None, hasta=None) -> dict:
    """Estado de resultados (P&L) del grupo: ingresos − costos = ganancia.

    Basado en lo REALMENTE facturado (facturas) y en las nóminas generadas + las
    compras — a diferencia de `group_profitability`, que es la estimación por margen.
    Además: cuentas por cobrar (facturas) y por pagar (nóminas). Imports perezosos
    de invoices/payroll para no crear ciclos (ambos dependen de este módulo).

      Facturado   = Σ Total de facturas (no anuladas), CON impuesto (lo que se cobra)
      Ingresos    = Σ Subtotal (SIN impuesto) — v663
      Costo MO    = Σ Base + devengos + aportes de las nóminas (costo patronal)
      Costo total = Costo MO + compras (hoja Gastos)
      Ganancia    = Ingresos (sin impuesto) − Costo total

    ⚠️ v663 · La ganancia salía de `facturado` (CON el GST): el impuesto cobrado no es del
    negocio, se le debe al ATO. Medido en el ciclo 1: 14.058 $ facturados = 12.780 + 1.278 de
    GST, y el resumen daba 11.549 $ de beneficio (82 %) en vez de 10.271 $. La rentabilidad por
    obra (`project_revenue`) ya usaba el subtotal: ahora las dos cuentan igual.

    v309 — `desde`/`hasta` (date) acotan el periodo. Un P&L sin fechas decía
    "desde siempre", que no es un estado de resultados. Qué fecha manda en cada cosa:
      - factura → `Fecha` (cuándo se emitió)
      - nómina  → `PeriodoHasta` (el coste se devenga en el periodo que cierra,
        no el día que se pagó: si no, un pago tardío saltaría de mes)
      - compra  → `Fecha` del gasto
    ⚠️ Las compras se recorren de la hoja Gastos FILTRANDO por los proyectos del
    grupo — el mismo conjunto de filas que suma `group_expenses`, para que sin
    periodo el total salga idéntico al de antes (verificado en el test).
    """
    from core import invoices as INV
    from core import payroll as PR

    # ⚠️ v426 — LAS ANULADAS SE EXCLUYEN AQUÍ, A MANO.
    # Este comentario decía «excluye anuladas» y era FALSO: `list_facturas` NO filtra
    # por estado (a diferencia de `list_nominas`, que sí tiene `incluir_anuladas`).
    # O sea que el P&L contaba como ingreso las facturas ANULADAS — y anular es
    # justamente cómo se corrige una factura mal emitida. Medido en la hoja real: una
    # anulada de $1.100 con $400 cobrados inflaba `facturado`, `cobrado` y la
    # `ganancia` del grupo. Asimetría fea: los COSTOS anulados sí se excluían (las
    # nóminas), así que el error solo iba en la dirección de parecer más rentable.
    # ⚠️ No se arregla cambiando el DEFAULT de `list_facturas`: la lista de Facturas y
    # el detalle del cliente NECESITAN mostrarlas, y ocultarlas de raíz sería el fallo
    # de v340 (lo que se puede ocultar tiene que poder verse).
    facs = [f for f in INV.list_facturas(grupo)
            if str(f.get("Status", "")).lower() != "anulada"
            and _en_rango(f.get("Date"), desde, hasta)]
    facturado = round(sum(_num(f.get("Total")) for f in facs), 2)
    ingresos  = round(sum(_sin_impuesto(f) for f in facs), 2)        # v663
    impuesto  = round(facturado - ingresos, 2)
    cobrado   = round(sum(_num(f.get("Collected")) for f in facs), 2)
    vencido   = round(sum(_num(f.get("Total")) - _num(f.get("Collected"))
                          for f in facs if INV.estado_cobro(f) == "vencida"), 2)

    nbase = ndev = nap = por_pagar = pagado = 0.0
    for n in PR.list_nominas(grupo):                     # excluye anuladas
        if not _en_rango(n.get("PeriodTo"), desde, hasta):
            continue
        nbase += _num(n.get("Base"))
        for c in PR.conceptos_de(n):
            _tp = str(c.get("tipo", "")).lower()
            if _tp == "devengo":
                ndev += _num(c.get("monto"))
            elif _tp == "aporte":
                nap += _num(c.get("monto"))
        if str(n.get("Status", "")).lower() == "pagada":
            pagado += _num(n.get("Net"))
        else:
            por_pagar += _num(n.get("Net"))
    costo_nomina = round(nbase + ndev + nap, 2)

    # Compras = TODAS las del grupo (v310, definición ÚNICA: la misma que usa la
    # pantalla de Gastos). Antes esto filtraba por los proyectos del grupo, y en v309
    # yo lo dejé incluyendo archivados mientras la pantalla de Gastos los excluía →
    # la misma pregunta tenía tres respuestas distintas en la app. Se cuenta por la
    # columna `Grupo`, así que una compra sin proyecto tampoco se pierde (la pantalla
    # la muestra aparte como huérfana).
    _filas_c = [r for r in E._records()
                if str(r.get("Group", "")).strip() == str(grupo).strip()
                and _en_rango(r.get("Date"), desde, hasta)]
    compras_bruto = round(sum(_num(r.get("Amount")) for r in _filas_c), 2)
    # ⚠️ v765 · D4 (Codex AP13): los ingresos iban SIN GST y las compras CON él (7.360 de diferencia en el trimestre de
    # cliente1, y el beneficio salía menor de lo que es). Ahora las compras van como en el exporte contable
    # (`contable.compra_sin_impuesto`: los recibos llevan el GST dentro salvo que la empresa diga lo contrario), y la
    # pantalla lo dice. Si no se puede leer el criterio, van como están y `compras_sin_gst` es False.
    _sin_gst = False
    compras = compras_bruto
    _de_cat = lambda f: _num(f.get("Amount"))                   # noqa: E731 · v782 · B13: cada categoría, con la misma regla
    try:
        from core import contable as _CT
        _pct, _dentro = _CT.criterio_compras(grupo)
        if _dentro and _num(_pct):
            compras = round(sum(_CT.compra_sin_impuesto(r.get("Amount"), _num(_pct), True)[0] for r in _filas_c), 2)
            _sin_gst = True
            _de_cat = lambda f: _CT.compra_sin_impuesto(f.get("Amount"), _num(_pct), True)[0]       # noqa: E731
    except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
        raise
    except Exception as e:
        logger.warning("finance.pnl(%s): el impuesto de las compras no se pudo leer: %s", grupo, e)
    _cats = {}
    for r in _filas_c:
        _k = str(r.get("Category", "") or "").strip() or E.SIN_CATEGORIA
        _cats[_k] = _cats.get(_k, 0.0) + _num(_de_cat(r))
    costo_total = round(costo_nomina + compras, 2)
    ganancia = round(ingresos - costo_total, 2)                       # v663: sin el GST
    return {"facturado": facturado, "ingresos": ingresos, "impuesto": impuesto, "cobrado": cobrado,
            "por_cobrar": round(facturado - cobrado, 2), "vencido": vencido,
            "costo_nomina": costo_nomina, "compras": compras, "costo_total": costo_total,
            "compras_por_categoria": {k: round(v, 2) for k, v in _cats.items()},
            # v765 · D4: lo gastado con su impuesto y si `compras` va sin él
            "compras_bruto": compras_bruto, "compras_gst": round(compras_bruto - compras, 2),
            "compras_sin_gst": _sin_gst,
            "ganancia": ganancia, "por_pagar": round(por_pagar, 2), "pagado": round(pagado, 2),
            # v309: de dónde sale, para el desglose de la pantalla
            "por_cliente": _por_cliente(facs, grupo)}


def conciliacion_mo(grupo: str, desde=None, hasta=None) -> dict:
    """El puente entre **lo que pagas** y **lo que cargas a las obras** (v313).

    Modelo del negocio (fijado por el usuario): se paga **toda la jornada fichada**,
    esté o no imputada a un proyecto, **más los aportes de ley**; y al cliente se le
    cobran **las horas imputadas a su obra** por la tarifa, más un factor de ganancia.
    Las dos cifras son correctas y responden preguntas distintas — el problema era que
    no había forma de ver por qué no coinciden. Esta es la cadena, y CIERRA:

        cargado a obras (horas de proyecto × tarifa)
        − horas cobradas que no se pagaron   (imputadas SIN jornada abierta)
        + horas pagadas que no se cargaron   (jornada sin imputar: traslados, espera)
        = base a pagar
        + aportes de ley (super)
        = costo real de la mano de obra

    ⚠️ `sin_explicar` NO es decorado: si alguien editó a mano una nómina, la cadena
    deja de cerrar y hay que DECIRLO en vez de cuadrar el número a la fuerza.
    """
    from core import payroll as PR

    # ⚠️ v766 · Codex AYL05: horas EXACTAS × tarifa, como la nómina (`payroll.generar`); con las redondeadas a 2
    # decimales, la cadena se descuadraba en céntimos que no son de nadie
    # ⚠️ v774 · GAS-05: y a la tarifa de cada día (`importes`), no a la de hoy
    hp = timeclock.jornada_y_proyecto(grupo, desde, hasta, exactas=True, tarifas=auth.tarifas(grupo))
    rates = auth.rate_map(grupo)

    # v325: quien ya NO está dado de alta no es un «falta ponerle tarifa» — no hay
    # fila donde ponerla. Se cuenta aparte para que el pendiente siga siendo
    # accionable y no arrastre gente que nadie puede arreglar.
    conocidas = auth.claves_conocidas()
    cargado = cobrado_no_pagado = pagado_no_cargado = interno = 0.0
    sin_tarifa, de_baja = [], []
    sin_tarifa_claves = {}          # v566 · {nombre: login} para abrir su ficha en Users
    for clave, h in hp.items():
        _tar = _num(rates.get(clave, 0))
        _im = h["importes"]
        cargado += _im["proyecto"]
        # v422: el trabajo en oficina/almacén se paga y NO se le carga a ningún
        # cliente. Queda dentro de `pagado_no_cargado` (que es lo que es) y además se
        # devuelve suelto, para poder decir a QUÉ se fue ese hueco en vez de dejarlo
        # como un residuo anónimo — hoy son 172 h en el grupo real.
        interno += _im["interno"]
        _d = _im["proyecto"] - _im["jornada"]
        if _d > 0:
            cobrado_no_pagado += _d
        else:
            pagado_no_cargado += -_d
        if _tar <= 0 and (h["jornada"] > 0 or h["proyecto"] > 0):
            _vivo = (not conocidas or clave in conocidas
                     or str(h.get("nombre", "")) in conocidas)
            (sin_tarifa if _vivo else de_baja).append(h["nombre"])
            if _vivo:
                sin_tarifa_claves[h["nombre"]] = clave

    # Lo REALMENTE liquidado en nóminas del periodo (por `PeriodoHasta`, como el P&L)
    base_nom = aportes = ausencias = otros = 0.0
    for n in PR.list_nominas(grupo):
        if not _en_rango(n.get("PeriodTo"), desde, hasta):
            continue
        base_nom += _num(n.get("Base"))
        for c in PR.conceptos_de(n):
            _t = str(c.get("tipo", "")).lower()
            if _t == "aporte":
                aportes += _num(c.get("monto"))
            # v430: vacaciones y bajas pagadas. Van como DEVENGO y NO en `Base`
            # (`Base` es lo trabajado, que es contra lo que se contrasta la jornada
            # fichada), así que sin contarlas aquí el «costo real» las perdería —
            # y es dinero que sale de caja igual que el resto.
            elif _t == "devengo" and str(c.get("origen", "")) == "ausencia":
                ausencias += _num(c.get("monto"))
            # ⚠️ v766 · Codex ADL04: los DEMÁS devengos (un bono, una dieta) salen de caja igual y el P&L los cuenta
            # (`costo_nomina` = base + devengos + aportes): sin ellos, «real cost of labour» decía 400 con el P&L en 450
            elif _t == "devengo":
                otros += _num(c.get("monto"))

    base_teorica = cargado - cobrado_no_pagado + pagado_no_cargado
    return {
        "cargado":            round(cargado, 2),
        # v422: la parte de `pagado_no_cargado` que SÍ tiene explicación: estructura.
        "interno":            round(interno, 2),
        "cobrado_no_pagado":  round(cobrado_no_pagado, 2),
        "pagado_no_cargado":  round(pagado_no_cargado, 2),
        "base_teorica":       round(base_teorica, 2),
        "base_nomina":        round(base_nom, 2),
        "ausencias":          round(ausencias, 2),
        "otros_devengos":     round(otros, 2),
        "aportes":            round(aportes, 2),
        # = el `costo_nomina` del P&L del mismo periodo (v766, ADL04)
        "costo_real":         round(base_nom + ausencias + otros + aportes, 2),
        # lo que la cadena no explica: nóminas editadas a mano, o trabajo aún sin nómina
        "sin_explicar":       round(base_teorica - base_nom, 2),
        "sin_tarifa":         sorted(set(sin_tarifa)),
        "sin_tarifa_claves":  sin_tarifa_claves,
        "de_baja":            sorted(set(de_baja)),
    }


@pasada.en_una
def resultado_por_proyecto(grupo: str) -> list:
    """Cada obra: lo facturado contra lo que costó. `[{id, nombre, facturado, mo,
    compras, costo, resultado, margen}]`, solo las que tienen algo.

    ⚠️ **ACUMULADO a propósito: ignora el selector de periodo.** Casar un ingreso con
    los costos que lo produjeron es justo lo que un P&L por mes natural NO puede hacer:
    en el grupo real la factura es del 09/08 y las compras del 28/07, así que «Este mes»
    daba una ganancia de $1.710 cuando la obra entera dejó $210,42. Una obra se mide de
    principio a fin, no por meses.

    ⚠️ El costo aquí es el **cargado a la obra** (horas imputadas × tarifa + compras),
    NO lo que sale de caja: los aportes de ley y las horas sin imputar no son de ninguna
    obra en concreto — los cubre el margen. Ver `conciliacion_mo`.
    """
    from core import invoices as INV

    fac = INV.facturado_por_proyecto(grupo)
    out = []
    # v727 · con los trabajos: el de una obra suma a la de ella (`costo_trabajos`); el aislado, su fila
    _todos = P.list_projects(grupo=grupo, incluir_archivados=True, incluir_trabajos=True)
    _obras = {str(p.get("ID", "")) for p in _todos if not P.es_trabajo(p)}
    for p in _todos:
        pid = str(p.get("ID", ""))
        if P.es_trabajo(p) and str(p.get("ParentID", "")).strip() in _obras:
            continue
        f = _num(fac.get(pid, 0))
        mo = _num(E.labor_cost(pid, grupo))
        co = _num(E.project_expenses(pid).get("total"))
        if not P.es_trabajo(p):
            _tr = E.costo_trabajos(pid, grupo)
            mo, co = round(mo + _tr["mo"], 2), round(co + _tr["compras"], 2)
        if f <= 0 and mo <= 0 and co <= 0:
            continue                       # obra sin movimiento: no aporta nada al cuadro
        costo = round(mo + co, 2)
        out.append({"id": pid, "nombre": str(p.get("Name", "")), "trabajo": P.es_trabajo(p),
                    "facturado": round(f, 2), "mo": round(mo, 2), "compras": round(co, 2),
                    "costo": costo, "resultado": round(f - costo, 2),
                    "margen": (round(100.0 * (f - costo) / f, 1) if f > 0 else None)})
    return sorted(out, key=lambda r: -r["facturado"])


def sin_facturar(grupo: str) -> list:
    """`[(nombre, importe)]` de obras con trabajo hecho y aún NO facturado.

    Es dinero ganado que no se ha pedido. No estaba en ninguna pantalla: había que
    entrar a crear una factura para enterarse.
    """
    return [(n, v) for _pid, n, v in sin_facturar_ids(grupo)]


def sin_facturar_ids(grupo: str) -> list:
    """`[(id, nombre, importe)]` — lo mismo con el ID (v566): el Resumen lleva a facturar
    CADA obra (antes «→ Ir a Facturas» dejaba en «No invoices yet» sin decir qué)."""
    # ⚠️ v397: delega en `invoices`, que es LA definición del pendiente por obra. Antes repetía el bucle aquí y la
    # cartera habría sido una tercera copia — el patrón que causó los cinco `_num` divergentes de v323.
    # ⚠️ v669 · Es lo GANADO y sin facturar (`certificable`), no el contrato entero: bajo «Work done and not invoiced
    # yet» salía Darling Park por $79,036 con la obra al 0 % (ciclo 2, H22). El contrato por delante va en
    # `contrato_sin_ganar_ids`.
    return _por_obra(grupo, "certificable")


def contrato_sin_ganar_ids(grupo: str) -> list:
    """`[(id, nombre, importe)]` — lo que el contrato aún tiene por facturar y NO se ha ganado (v669): se facturaría
    por adelantado. Va aparte de `sin_facturar_ids` en el Resumen."""
    return _por_obra(grupo, "adelanto")


def retenido_ids(grupo: str) -> list:
    """`[(id, nombre, importe)]` — la retención que guardan los clientes (v773 · COB-04): trabajo hecho que se pide
    liberándola al terminar, no con una factura. Aparte de lo listo para facturar y de lo que falta por ganar."""
    return _por_obra(grupo, "retenido")


@pasada.en_una
def _por_obra(grupo: str, clave: str) -> list:
    from core import invoices as INV
    _din = pasada.memo(("dinero_por_obra", str(grupo)), lambda: INV.dinero_por_proyecto(grupo))     # v774 · GAS-19
    # v727 · y los trabajos aislados. ⚠️ v728 · el NOMBRE de una obra puede repetirse (el ID es la identidad): con
    # `etiqueta_proyectos` lleva su ID si se repite; el de un trabajo va limpio, la pantalla le pone siempre su JOB.
    _todos = P.list_projects(grupo=grupo, incluir_archivados=True, incluir_trabajos=True)
    _nom = P.etiqueta_proyectos([p for p in _todos if not P.es_trabajo(str(p.get("ID", "")))])
    _nom.update({str(p.get("ID", "")): str(p.get("Name", "")) for p in _todos if P.es_trabajo(str(p.get("ID", "")))})
    out = [(pid, _nom.get(pid, pid), round(_num(d.get(clave)), 2)) for pid, d in _din.items()
           if _num(d.get(clave)) > 0.005]
    return sorted(out, key=lambda x: -x[2])


def _por_cliente(facs, grupo=None) -> list:
    """[(cliente, facturado)] ordenado desc. Del lado del INGRESO se puede desglosar
    honestamente porque la factura lleva cliente.

    ⚠️ Por el lado del COSTO no se puede repartir igual: las nóminas son por PERSONA
    y no por obra, así que un "ganancia por proyecto" saldría inventado. Por eso el
    desglose de costo que se muestra es su composición (nóminas vs compras) y no un
    reparto por proyecto.
    """
    # ⚠️ v768 · A17 (Codex ADL05): por el ID del cliente, con el nombre de hoy (`clientes.cliente_de_factura`): por el
    # NOMBRE de cada factura, un cliente renombrado salía dos veces (110 y 55) y su ficha decía 165.
    from core import clientes as _CL
    _clave = _CL.cliente_de_factura(grupo)
    agg, nombre = {}, {}
    for f in facs:
        k, nom = _clave(f)
        agg[k] = agg.get(k, 0.0) + _num(f.get("Total"))
        nombre.setdefault(k, nom)
    return sorted(((nombre[k] or t("(no client)"), round(v, 2)) for k, v in agg.items() if v), key=lambda x: -x[1])
