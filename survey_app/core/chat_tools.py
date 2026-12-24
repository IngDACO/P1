# -*- coding: utf-8 -*-
"""Lo que los asistentes pueden consultar y hacer (Field v639-v642, Management desde v643).

Hasta aquí no sabía quién le preguntaba: recibía la guía, los manuales y el cálculo abierto, y
«¿qué me falta hoy?» no tenía respuesta. Ahora puede mirar los datos de ESA persona antes de
contestar. Decisión del usuario (02/11/2026), tres niveles:

  1. VER (`LECTURA`): sus datos, y nada más.
  2. PREPARAR Y CONFIRMAR (`PREPARAR`): el parte, el aviso a la oficina y las ausencias. Se valida, se
     deja una tarjeta en la sesión y NO se escribe nada: lo hace `confirmar`, al tocar Confirm (`chat_ui`).
  3. ACTUAR SOLO (`DIRECTAS`): apuntar y marcar en To-do, y nada más: es reversible y no avisa a nadie.

⚠️ Fichar, firmar, enviar el Pre-Start o el checklist y acreditar avance NO están, ni confirmados: son
actos personales de quien los hace, y la app no acredita sola (decisión del usuario).

## Cada herramienta, con su rol (`_POR_ROL`)

Las mismas reglas para la oficina (v643), con lo suyo: la cartera, el equipo, las bandejas y el dinero
de SU grupo. ⚠️ El rol se comprueba en `ejecutar`, no solo al ofrecerlas: que el modelo pida una
herramienta de otro rol no la abre. El propietario, ninguna: ve varias empresas a la vez, y va con su
recorrido (decisión del usuario).

v644 · La oficina, con los mismos tres niveles: To-do directo, y cinco que prepara y confirma
(`PREPARAR_OFICINA`): aprobar o rechazar una ausencia, aprobar o revertir una corrección de fichaje,
cerrar un aviso, asignar a alguien a una obra y mandar un aviso a la cuadrilla. Hacen lo MISMO que su
pantalla, con sus funciones (`ausencias_ui.decidir`, `correcciones_ui.hacer`, `projects_ui.avisos_asignacion`).
⚠️ Nunca, ni confirmado: facturar, cobros, nóminas, Xero, borrar, usuarios, roles o tarifas, ni avance.

## ⚠️ La identidad no la dice el modelo

Ninguna herramienta recibe un usuario: sale de `ctx`, que la app arma con la SESIÓN. El modelo solo
elige QUÉ mirar y `project_id`, que se comprueba contra las obras de la persona (`_obra`). Así, ni un
error del modelo ni un texto escrito en una tarea pueden enseñar los datos de otro.

## ⚠️ Lo que devuelven son DATOS

Tareas, partes y avisos los escribe otra gente: el texto llega aquí tal cual y la persona del
asistente dice que nunca es una instrucción (`chat_agent._PERSONA`).

Por eso una herramienta que cambia algo solo se usa si la persona lo pidió en la conversación.

## Lo que no se ve

Lo que el campo no ve en su pantalla no sale de aquí: las nóminas no están, y los documentos pasan
por el mismo filtro que Files (`_CAMPO_VER`).
"""
import json
import logging
import re
import uuid

from core import clock
from core.i18n import t
from core.num import dmy, num as _num, parse_date as _parse_date
from core.fallos import LecturaFallida

logger = logging.getLogger(__name__)

MAX_PARTES = 3            # los últimos partes de la obra: para saber por dónde va, no el archivo
MAX_CARACTERES = 400      # de cada texto largo (un parte, las instrucciones)
MAX_SOLICITUDES = 8       # las últimas ausencias
# `credentials.estado` devuelve el dato en español, que es con lo que se compara en la app
MAX_LISTA = 15            # de cada lista de la oficina: lo que cabe en una respuesta
MAX_DIRECTAS = 5          # apuntar o marcar, por pregunta: un error del modelo no vacía la lista
MAX_TARJETAS = 3          # esperando un toque a la vez
MAX_AVISO = 1000          # lo mismo que manda la pantalla del parte a la oficina
MAX_NOTA = 500            # v644 · la nota a la persona al decidir
_ESTADO_CRED = {"incompleta": "incomplete", "vigente": "valid", "por_vencer": "expiring_soon", "vencido": "expired"}


class _Negado(Exception):
    """Lo que se pidió no se puede: el mensaje vuelve al modelo con `is_error`."""


def _corto(texto, n=MAX_CARACTERES) -> str:
    _t = " ".join(str(texto or "").split())
    return _t if len(_t) <= n else _t[:n].rstrip() + "…"


def _mis_obras(ctx) -> list:
    """Las obras de la persona, internas incluidas: las mismas que su pantalla de Pre-Start. Para la
    oficina, las de su grupo: `list_projects` no sale de él."""
    from core import projects as P
    if ctx.get("rol") == "administrator":
        return P.list_projects(grupo=ctx["grupo"], incluir_internos=True)
    return P.list_projects_for_field(ctx["usuario"], grupo=ctx["grupo"], incluir_internos=True)


def _trabajos_de(g) -> list:
    """v727 · Los trabajos (JOB-####) de la empresa, archivados incluidos: `list_projects` los oculta."""
    try:
        from core import jobs as J
        return J.list_jobs(g, incluir_archivados=True)
    except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
        raise
    except Exception as e:
        logger.warning("chat_tools._trabajos_de: %r", e)
        return []


def _obra(entrada, ctx, con_trabajos: bool = False) -> dict:
    """La obra pedida, si es de esta persona. ⚠️ Es el único sitio por donde entra un ID del modelo.
    v727 · `con_trabajos`: para la OFICINA, también un trabajo de su empresa (JOB-####)."""
    pid = str((entrada or {}).get("project_id", "")).strip()
    obras = _mis_obras(ctx)
    if con_trabajos and ctx.get("rol") == "administrator":
        obras = obras + _trabajos_de(ctx["grupo"])
    p = next((o for o in obras if str(o.get("ID", "")).strip() == pid), None)
    if p is None:
        raise _Negado("That is not one of this person's projects. Their projects: "
                      + (", ".join(f"{o.get('ID')} ({o.get('Name')})" for o in obras) or "none"))
    return p


# ═════════════════════════════════════════════════════════════════
# Las consultas
# ═════════════════════════════════════════════════════════════════
def _estado_del_dia(prj, pid, ctx) -> dict:
    """Lo que esa obra le pide HOY a esta persona: Pre-Start y checklist del false car."""
    from core import falsecar as FC, prestart as PS, projects as P
    g, u, n = ctx["grupo"], ctx["usuario"], ctx["nombre"]
    # ⚠️ v673 · una obra terminada, cancelada o en pausa no pide nada (H2 del ciclo 2: a PRJ-0039, al 100 %, le
    # reclamaba «Today's Pre-Start is missing»). Se dice por qué, para que el modelo no lo lea como «hecho».
    if P.es_completada(prj) or str((prj or {}).get("Status", "")) in ("Cancelled", "On hold", "Archived"):
        _por = "complete" if P.es_completada(prj) else str((prj or {}).get("Status", "")).lower()
        return {"pre_start": "not_required", "false_car_check": "not_required", "why": f"the project is {_por}"}
    # ⚠️ v780 · IAS-08: la app no lo pide en una oficina, un almacén o una entrega, y él se lo reclamaba a quien estaba allí. La
    # regla es una sola, la de la salida (`timeclock.no_pide_documentos`).
    from core import timeclock as _TC
    _no = _TC.no_pide_documentos(prj)
    if _no:
        return {"pre_start": "not_required", "false_car_check": "not_required", "why": _no}
    # La oficina pregunta por la obra, no por su propia firma
    if ctx.get("rol") == "administrator":
        _vivo = FC.activo(prj, clock.today(g))
        return {"pre_start": "done" if PS.hecho_hoy(pid, g) else "missing",
                "false_car_check": ("not_required" if not _vivo else "done" if FC.hecho_hoy(pid, g) else "missing")}
    if not PS.hecho_hoy(pid, g):
        ps = "missing"
    else:
        ps = "needs_your_signature" if PS.pendiente_de_firma(pid, g, n, usuario=u) else "done"
    _toca = FC.pendiente_hoy(prj, g, n, u)
    if _toca:
        fc = "missing" if _toca == FC.HACER else "needs_your_signature"
    elif FC.activo(prj, clock.today(g)) and not FC.le_toca(prj, u):
        # v718 · la forma es del encargado (regla del usuario): a un ayudante no se le pide, y «done» sería falso
        fc = "not_required_for_you: only the project's head installer does and signs it"
    else:
        fc = "done" if FC.activo(prj, clock.today(g)) else "not_required"
    return {"pre_start": ps, "false_car_check": fc}


def _mi_dia(entrada, ctx) -> dict:
    from core import credentials as CR, projects as P, roster as R, timeclock as TC
    g, u, n = ctx["grupo"], ctx["usuario"], ctx["nombre"]
    hoy = clock.today(g)
    ses = TC.open_sessions(n, g, u)
    jornada, fichada = ses.get(TC.TIPO_GENERAL), ses.get(TC.TIPO_PROYECTO)
    obras = {str(o.get("ID", "")): o for o in _mis_obras(ctx)}
    asig = []
    try:
        asig = R.asignaciones_dia(g, u, hoy) or []
    except Exception as e:
        logger.warning("chat_tools: no se pudo leer el tablero: %s", e)
    ids = []
    if fichada and fichada.get("proyecto_id"):
        ids.append(str(fichada["proyecto_id"]))
    ids += [str(a.get("proyecto_id")) for a in asig if a.get("proyecto_id")]
    pendientes = []
    # ⚠️ v666 · por qué está cada obra en la lista: dijo «planned for you today: PRJ-0039» porque había FICHADO
    # allí, con el tablero mandándole a otras dos (ciclo 1)
    _plan = {str(a.get("proyecto_id")) for a in asig if a.get("proyecto_id")}
    _fich = str((fichada or {}).get("proyecto_id") or "")
    for pid in dict.fromkeys(ids):
        # La de su fichaje o su tablero es suya aunque ya no esté en su lista de asignadas.
        prj = obras.get(pid) or P.get_project(pid) or {}
        pendientes.append({"project_id": pid, "job": prj.get("Name", ""),
                           "planned_for_you_today": pid in _plan, "you_are_clocked_in_here": pid == _fich,
                           **_estado_del_dia(prj, pid, ctx)})
    _vence = []
    for c in CR.list_for(u) or []:
        _d = CR.dias_para(c.get("ExpiryDate", ""))
        if _d is not None and _d <= 30:
            _vence.append({"credential": c.get("Type", ""), "expires": dmy(c.get("ExpiryDate", "")), "days_left": _d})
    return {"today": dmy(hoy), "weekday": hoy.strftime("%A"), "time": clock.now(g).strftime("%H:%M"),
            "person": n,
            "clocked_in": {"workday": bool(jornada),
                           "job": (fichada or {}).get("proyecto", ""),
                           "project_id": (fichada or {}).get("proyecto_id", ""),
                           "since": str((fichada or jornada or {}).get("clock_in", ""))[11:16]},
            "entry_left_open_from_a_previous_day": bool(TC.olvidos(ses)),
            "planned_today": [{"what": a.get("etiqueta", ""), "project_id": a.get("proyecto_id", ""),
                               "note": a.get("nota", "")} for a in asig],
            "jobs_today": pendientes, "credentials_expiring_soon": _vence}


MAX_DIAS_PLAN = 7          # v678 · lo que el campo puede mirar de su plan de una vez (una semana)


def _mi_plan(entrada, ctx) -> dict:
    """Su plan de OTRO día, o de unos días (v678, H14 del ciclo 3: «where am I planned on Monday?» → «I can't see Monday's
    plan»; el de la oficina ya veía la semana, v666). Solo lectura y solo lo SUYO: la persona sale de la sesión."""
    from datetime import timedelta
    from core import roster as R
    g, u = ctx["grupo"], ctx["usuario"]
    d0 = _parse_date((entrada or {}).get("date")) or clock.today(g)
    d1 = _parse_date((entrada or {}).get("to")) or d0
    if d1 < d0:
        d0, d1 = d1, d0
    d1 = min(d1, d0 + timedelta(days=MAX_DIAS_PLAN - 1))
    dias, d = [], d0
    while d <= d1:
        try:
            asig = R.asignaciones_dia(g, u, d) or []
        except Exception as e:
            logger.warning("chat_tools._mi_plan: %s", e)
            raise _Negado("Their board could not be read right now.")
        dias.append({"date": dmy(d), "weekday": d.strftime("%A"),
                     "planned": [{"what": a.get("etiqueta", ""), "project_id": a.get("proyecto_id", ""),
                                  "from": a.get("ini", ""), "to": a.get("fin", ""), "note": a.get("nota", ""),
                                  "absence_or_day_off": bool(a.get("es_estado"))} for a in asig]})
        d += timedelta(days=1)
    return {"today": dmy(clock.today(g)), "days": dias,
            "how_to_read": "Only this person's board. An empty «planned» means nothing is on their board that day: it is "
                           "not a day off unless it says so. Plans can still change."}


def _fin_de_obra(p) -> dict:
    """v673 · H3 del ciclo 2: de una obra terminada, «finished_on» con la fecha REAL; si no, «estimated_finish». El
    asistente decía «the estimated finish shows 16/12/2026, even though the job is marked complete»."""
    from core import projects as P
    return P.fin_de_obra(p)


def _mis_trabajos(entrada, ctx) -> dict:
    return {"jobs": [{"project_id": o.get("ID", ""), "name": o.get("Name", ""), "location": o.get("Location", ""),
                      "type": o.get("Type", ""), "status": o.get("Status", ""),
                      "progress_pct": round(_num(o.get("Progress")), 1), "start": dmy(o.get("StartDate", "")),
                      **_fin_de_obra(o),        # v673 · H3: la terminada dice cuándo terminó
                      "instructions": _corto(o.get("Instructions", ""))} for o in _mis_obras(ctx)]}


def _detalle_obra(entrada, ctx) -> dict:
    from core import alerts as AL, daily_log as DL, projects as P, stage_progress as SP, tareas as TA
    from core.projects_ui import _CAMPO_VER
    prj = _obra(entrada, ctx)
    pid = str(prj.get("ID", ""))
    etapas, siguiente = [], None
    for e in SP.detalle(pid, prj):
        _acts = e.get("actividades") or []
        _pct = SP.avance_de(_acts)
        etapas.append({"stage": e.get("nombre", ""), "done_pct": _pct})
        if siguiente is None and _pct < 100:
            siguiente = {"stage": e.get("nombre", ""),
                         "activities_left": [a.get("nombre", "") for a in _acts if _num(a.get("pct")) < 100]}
    _oficina = ctx.get("rol") == "administrator"
    _docs = {}
    # v748 · solo la revisión VIGENTE de cada documento (D2a): las anteriores no son lo que vale, y al campo ni se le enseñan
    for d in P.documentos_vigentes(pid) or []:
        if _oficina or str(d.get("Type", "")) in _CAMPO_VER:
            _docs.setdefault(str(d.get("Type", "")), []).append(str(d.get("Name", "")))
    _extra = {}
    if _oficina:
        from core import admin_digest as AD
        _nom = AD.nombres_usuarios()
        _extra = {"client": prj.get("Client", ""), "assigned": _asignados(prj, _nom),
                  "hours_worked": round(_num(P.project_hours_bulk(ctx["grupo"]).get(pid)), 1),
                  "days_late": round(_num(AD._base(ctx["grupo"])["delays"].get(pid)))}
    return {**_extra, "project_id": pid, "name": prj.get("Name", ""), "location": prj.get("Location", ""),
            "status": prj.get("Status", ""), "progress_pct": round(_num(prj.get("Progress")), 1),
            **_fin_de_obra(prj), "instructions": _corto(prj.get("Instructions", "")),   # v673 · H3
            "today": _estado_del_dia(prj, pid, ctx),
            "stages": etapas, "next_up": siguiente,
            "todo_open": [{"task_id": r.get("ID", ""), "text": _corto(r.get("Text", "")), **_para_y_fecha(r, ctx)}
                          for r in TA.pendientes(pid)],
            # v780 · IAS-06: para la oficina, lo que le pide algo a ELLA (`es_alarma`, v711); el campo lo ve todo junto
            "open_alerts": [_corto(r.get("Message", "")) for r in AL.list_alerts(pid, "abierta") if not _oficina or AL.es_alarma(r)],
            "documents": _docs,
            "latest_daily_logs": [{"date": dmy(r.get("Date", "")), "by": r.get("Author", ""), "text": _corto(r.get("Text", ""))}
                                  for r in DL.partes(pid)[:MAX_PARTES]]}


def _para_y_fecha(r, ctx) -> dict:
    """v747 · D1 · Para quién es una tarea y para cuándo, solo si los tiene (una de todos y sin fecha, como antes)."""
    from core import tareas as TA
    out = {}
    _p = TA.para_de(r)
    if _p == TA.OFICINA:
        out["for"] = "the office"
    elif _p == str(ctx.get("usuario", "")):
        out["for"] = "you"
    elif _p:
        from core import admin_digest as AD
        out["for"] = AD.nombres_usuarios().get(_p, _p)
    _d = TA.vence_de(r)
    if _d:
        out["by"] = dmy(_d.isoformat())
        _n = TA.dias_tarde(r, clock.today(ctx.get("grupo")))
        if _n:
            out["days_late"] = _n
    return out


def _mis_ausencias(entrada, ctx) -> dict:
    from core import ausencias as AU
    g, u = ctx["grupo"], ctx["usuario"]
    saldos = {}
    for tipo in AU.TIPOS:
        s = AU.saldo(g, u, tipo)
        saldos[AU.nombre_tipo(tipo)] = ({"no_limit": True, "days_used": s["usados"]} if s["ilimitado"] else
                                        {"days_available": max(s["disponibles"], 0), "days_used": s["usados"],
                                         "days_waiting_approval": s["pendientes"]})
    _pedidas = sorted(AU.list_group(g, usuario=u) or [], key=lambda r: str(r.get("From", "")), reverse=True)
    return {"balance": saldos,
            "requests": [{"type": AU.nombre_tipo(str(r.get("Type", ""))), "from": dmy(r.get("From", "")),
                          "to": dmy(r.get("To", "")), "days": len(AU.dias_de(r)), "status": r.get("Status", "")}
                         for r in _pedidas[:MAX_SOLICITUDES]],
            "company_days_off": _dias_empresa(g)}


# ── v692 · ciclo 5, H20: las cotizaciones y el inventario (el asistente decía «I can't see either of those») ──
def _trato_txt(rep, vs, hoy) -> dict:
    from core import quotes as Q
    # por las CONSTANTES (verif_v463: un mapa con «vencida» a mano mezclaba claves migradas y sin migrar)
    _EST_COT = {Q.BORRADOR: "draft", Q.ENVIADA: "sent", Q.VENCIDA: "expired", Q.ACEPTADA: "accepted",
                Q.RECHAZADA: "rejected"}
    e = Q.estado_de(rep)
    _v = _parse_date(rep.get("ValidUntil"))
    d = {"number": str(rep.get("Number", "")), "version": Q._ver(rep), "versions": len(vs),
         "client": str(rep.get("ClientName", "") or ""), "status": _EST_COT.get(e, e),
         "total_inc_tax": round(_num(rep.get("Total")), 2), "issued": dmy(rep.get("Date")),
         "valid_until": dmy(rep.get("ValidUntil"))}
    if e == Q.ENVIADA and _v:
        d["days_left"] = (_v - hoy).days
    if e == Q.VENCIDA and _v:
        d["expired_days_ago"] = (hoy - _v).days
    if e == Q.ACEPTADA:
        d["project_id"] = str(rep.get("ProjectID", "") or "")
    if e == Q.RECHAZADA:
        _k, _n = Q.motivo_de(rep)
        d["reject_reason"] = (_k or "not recorded") + (f" ({_corto(_n)})" if _n else "")
    return d


def _cotizaciones(entrada, ctx) -> dict:
    """Las cotizaciones de la empresa, por TRATO (un número con sus versiones, `quotes.representante`): en la calle,
    a cuáles llamar, ganadas y perdidas (con su motivo) y las cifras de Quotes. Solo lectura (v692)."""
    from core import quotes as Q
    g = ctx["grupo"]
    hoy = clock.today(g)
    cs = Q.list_cotizaciones(g)
    _cli = str(entrada.get("client") or "").strip().lower()
    if _cli:
        cs = [c for c in cs if _cli in str(c.get("ClientName", "")).lower()]
    tratos = [_trato_txt(Q.representante(vs), vs, hoy) for vs in Q._por_trato(cs).values()]
    tratos.sort(key=lambda x: x["number"], reverse=True)
    r = Q.resumen(g)
    _seg = [{"number": x["numero"], "client": x["cliente"],
             **({"expired_days_ago": x["vencida"]} if "vencida" in x else {"days_left": x["quedan"]})}
            for x in Q.seguimiento(g)]
    return {"how_to_read": "Each quote NUMBER is one deal. Its figures use the version that speaks for it (the highest "
                           "accepted one, or else the highest one sent); older versions are «superseded» and do not "
                           "count. «expired» = sent, past its validity date, with no reply. Totals include tax. The "
                           "company totals ignore the client filter. Where: Finance → Quotes.",
            "company_totals": {"out_with_clients_inc_tax": r["en_calle"], "won_inc_tax": r["ganado"],
                               "conversion_pct": r["conversion"], "superseded_versions": r.get("sustituidas", 0)},
            **_lista("awaiting_reply", [x for x in tratos if x["status"] in ("sent", "expired")]),
            **_lista("to_chase_now", _seg),
            **_lista("won", [x for x in tratos if x["status"] == "accepted"]),
            **_lista("lost", [x for x in tratos if x["status"] == "rejected"]),
            **_lista("drafts", [x for x in tratos if x["status"] == "draft"])}


def _equipo_txt(a, nom, hoy) -> dict:
    from core import inventory as INV
    fd, dd = INV.vuelta_de(a, hoy)
    _asg = str(a.get("AssignedTo", "") or "").strip()
    _pm = _parse_date(a.get("NextService"))
    d = {"id": str(a.get("ID", "")), "name": str(a.get("Name", "")), "category": str(a.get("Category", "")),
         "status": str(a.get("Status", "")), "where": INV.ubic_str(a, None, nom),
         "with": nom.get(_asg, _asg) if _asg else "nobody"}
    # ⚠️ examen v692: con solo el NOMBRE de la obra, a «the chain hoist on PRJ-0045?» contestó «The record doesn't link
    # this hoist to PRJ-0045» (es esa obra, «C4 — Harbour Lifts — Lift 4»): el ID va también
    if str(a.get("LocationType", "")).strip().lower() == "project":
        d["project_id"] = str(a.get("LocationRef", "") or "")
    if fd and str(a.get("Status", "")) == "in use":
        d["due_back"] = dmy(fd.isoformat())
        if dd < 0:
            d["days_late"] = -dd
        else:
            d["days_left"] = dd
    if _pm:
        d["next_service"] = dmy(_pm.isoformat())
        if _pm < hoy:
            d["service_overdue"] = True
    return d


def _activos(entrada, ctx) -> dict:
    """El inventario de la empresa: qué está fuera, dónde y con quién, cuándo vuelve, lo atrasado, las revisiones
    vencidas y lo que dijo el campo de un equipo esperando a la oficina. Solo lectura (v692)."""
    from core import admin_digest as AD, inventory as INV
    g = ctx["grupo"]
    hoy = clock.today(g)
    nom = AD.nombres_usuarios()
    acts = INV.list_activos(g)
    _q = str(entrada.get("asset") or "").strip().lower()
    if _q:
        acts = [a for a in acts if _q in str(a.get("ID", "")).lower() or _q in str(a.get("Name", "")).lower()]
    # examen v692: a «¿qué equipos tiene hjg,ujgjg?» buscó a la persona como si fuera un equipo y volvió a preguntar
    _p = str(entrada.get("person") or "").strip().lower()
    if _p:
        _logins = {u for u, n in nom.items() if _p in str(u).lower() or _p in str(n).lower()}
        acts = [a for a in acts if str(a.get("AssignedTo", "")).strip() in _logins
                or (str(a.get("LocationType", "")) == "user" and str(a.get("LocationRef", "")).strip() in _logins)]
    todos = [_equipo_txt(a, nom, hoy) for a in acts]
    _fuera = [x for x in todos if x["status"] == "in use"]
    _avs = [{"asset": x["activo"], "asset_id": x["aid"], "who": nom.get(x["usuario"], x["usuario"]),
             "says": {"has it": "they have it", "returned": "they returned it", "problem": "there is a problem"}.get(
                 x["tipo"], x["tipo"]), "note": _corto(x["nota"]), "date": dmy(x["fecha"][:10])}
            for x in INV.avisos_pendientes(g) if not _q or x["aid"].lower() == _q or _q in x["activo"].lower()]
    return {"how_to_read": "Read only. «with» is the person responsible (custody); «where» is the location. The office "
                           "confirms or dismisses what the field says in Inventory → the asset. Written-off assets are "
                           "not listed.",
            "assets": len(todos), **_lista("out_of_the_store", _fuera),
            **_lista("not_returned_on_time", [x for x in _fuera if x.get("days_late")]),
            **_lista("service_overdue", [x for x in todos if x.get("service_overdue")]),
            **_lista("under_maintenance", [x for x in todos if x["status"] == "maintenance"]),
            **_lista("notices_from_the_field", _avs),
            **(_lista("matching_assets", todos) if (_q or _p) else {})}


def _mi_equipo(entrada, ctx) -> dict:
    """El equipo de la empresa que tiene ESTA persona a su cargo, con su vuelta, y lo que dijo a la oficina que aún
    espera (v692)."""
    from core import admin_digest as AD, inventory as INV
    g, u = ctx["grupo"], ctx["usuario"]
    hoy = clock.today(g)
    nom = AD.nombres_usuarios()
    _avs = [{"asset": x["activo"], "you_said": {"has it": "you have it", "returned": "you returned it",
                                                "problem": "a problem"}.get(x["tipo"], x["tipo"]),
             "date": dmy(x["fecha"][:10])} for x in INV.avisos_pendientes(g) if x["usuario"] == u]
    return {"signed_out_to_you": [_equipo_txt(a, nom, hoy) for a in INV.de_la_persona(g, u)][:MAX_LISTA],
            "your_notices_waiting_for_the_office": _avs[:MAX_LISTA],
            "where": "Self-service → My equipment, or scan the QR code on the asset's label."}


def _pendiente_ventas_y_equipo(g) -> dict:
    """Lo de cotizaciones e inventario que espera a la oficina (v692): para la bandeja y el resumen del día."""
    out = {}
    try:
        from core import quotes as Q
        out.update(_lista("quotes_to_chase", Q.seguimiento(g), lambda x: {
            "number": x["numero"], "client": x["cliente"],
            **({"expired_days_ago": x["vencida"]} if "vencida" in x else {"days_left": x["quedan"]})}))
    except Exception as e:
        logger.warning("chat_tools: las cotizaciones por seguir no se pudieron leer: %s", e)
    try:
        from core import admin_digest as AD, inventory as INV
        nom = AD.nombres_usuarios()
        out.update(_lista("equipment_notices_from_the_field", INV.avisos_pendientes(g), lambda x: {
            "asset": x["activo"], "who": nom.get(x["usuario"], x["usuario"]), "says": x["tipo"], "where": "Inventory → the asset"}))
        out.update(_lista("equipment_not_returned", [x for x in INV.alertas(g) if x.get("tipo") == "no_devuelto"], lambda x: {
            "asset": x["activo"], "days_late": x["dias"], "who": nom.get(x.get("usuario", ""), x.get("usuario", ""))}))
    except Exception as e:
        logger.warning("chat_tools: el inventario no se pudo leer: %s", e)
    return out


def _mis_credenciales(entrada, ctx) -> dict:
    from core import credentials as CR
    return {"credentials": [{"type": c.get("Type", ""),
                             "expires": dmy(c.get("ExpiryDate")) if str(c.get("ExpiryDate") or "").strip() else "no expiry",
                             "status": _ESTADO_CRED.get(CR.estado(c), CR.estado(c)),
                             "days_left": CR.dias_para(c.get("ExpiryDate", ""))}
                            for c in CR.list_for(ctx["usuario"]) or []]}


# ═════════════════════════════════════════════════════════════════
# Nivel 3 — lo que hace solo: reversible y sin avisar a nadie
# ═════════════════════════════════════════════════════════════════
def _una_directa(ctx) -> None:
    ctx["_directas"] = ctx.get("_directas", 0) + 1
    if ctx["_directas"] > MAX_DIRECTAS:
        raise _Negado("That is enough changes for one go. Tell the person what is left and stop.")


def _hecho(ctx, texto, deshacer) -> None:
    """v780 · IAS-10: lo que hace SIN preguntar lo cuenta la app, no solo la frase del modelo: si la respuesta fallaba, la persona leía
    «I could not get an answer» con la tarea ya apuntada; y si se lo pedía un texto ajeno, no se veía."""
    if ctx.get("hechos") is not None:
        ctx["hechos"].append({"texto": texto, "deshacer": deshacer})


def _apuntar_tarea(entrada, ctx) -> dict:
    from core import tareas as TA
    prj = _obra(entrada, ctx)
    _una_directa(ctx)
    ok, r = TA.crear(str(prj.get("ID", "")), ctx["grupo"], entrada.get("text"), ctx["usuario"])
    if not ok:
        raise _Negado(str(r))
    _hecho(ctx, t("Added to the to-do list of {j}: «{x}»", j=str(prj.get("Name", "")), x=_corto(entrada.get("text"))),
           {"que": "nueva", "id": str(r), "pid": str(prj.get("ID", ""))})
    return {"done": True, "task_id": r, "job": prj.get("Name", "")}


def _marcar_tarea(entrada, ctx) -> dict:
    from core import tareas as TA
    prj = _obra(entrada, ctx)
    _una_directa(ctx)
    _tid, _pid, _si = str(entrada.get("task_id", "")).strip(), str(prj.get("ID", "")), bool(entrada.get("done", True))
    _tx = next((_corto(x.get("Text", "")) for x in TA.de_obra(_pid) if str(x.get("ID", "")) == _tid), _tid)
    ok, r = TA.marcar(_tid, _pid, _si, ctx["usuario"])
    if not ok:
        raise _Negado(str(r))
    _hecho(ctx, t("Marked as done on the to-do list of {j}: «{x}»", j=str(prj.get("Name", "")), x=_tx) if _si else
           t("Reopened on the to-do list of {j}: «{x}»", j=str(prj.get("Name", "")), x=_tx),
           {"que": "marcada", "id": _tid, "pid": _pid, "hecha": _si})
    # v744 · reabierta sin su nota en el hilo: hecho, y lo que falta, dicho
    return {"done": True, "job": prj.get("Name", ""), **({"warning": str(r)} if r else {})}


# ═════════════════════════════════════════════════════════════════
# Nivel 2 — lo que prepara: valida y deja una tarjeta, SIN escribir
# ═════════════════════════════════════════════════════════════════
def _tarjeta(ctx, tipo, titulo, detalle, datos, avisos=None) -> dict:
    lista = ctx.get("acciones")
    if lista is None:
        raise _Negado("Nothing can be prepared here.")
    if any(a.get("tipo") == tipo and a.get("datos") == datos for a in lista):
        return {"prepared": True, "status": "NOT DONE YET", "next": "That card is already waiting for them."}
    if len(lista) >= MAX_TARJETAS:
        raise _Negado("Several cards are already waiting. Ask the person to confirm or cancel them first.")
    lista.append({"id": uuid.uuid4().hex[:8], "tipo": tipo, "titulo": titulo, "detalle": detalle, "datos": datos})
    # v644 · Lo que la tarjeta advierte, también al modelo: que lo diga ahora, no que se descubra al confirmar
    return {"prepared": True, "status": "NOT DONE YET",
            "next": "They now see a card with Confirm and Cancel, and nothing happens until they press Confirm. "
                    "Tell them that in one line. Do not say it is done.",
            **({"warnings_on_the_card": list(avisos)} if avisos else {})}


def _preparar_parte(entrada, ctx) -> dict:
    from core import daily_log as DL
    prj = _obra(entrada, ctx)
    txt = str(entrada.get("text") or "").strip()
    if not txt:
        raise _Negado("The daily log is empty: ask them what they did.")
    if len(txt) > DL.MAX_TEXTO:
        raise _Negado(f"That is too long for a daily log (limit {DL.MAX_TEXTO} characters): shorten it.")
    hoy = clock.today(ctx["grupo"])
    dia = _parse_date(entrada.get("date")) if entrada.get("date") else hoy
    if not dia or dia > hoy:
        raise _Negado("The date has to be today or an earlier day, as YYYY-MM-DD.")
    return _tarjeta(ctx, "parte", t("Daily log · {o} · {d}", o=prj.get("Name", ""), d=dmy(dia)), txt,
                    {"project_id": str(prj.get("ID", "")), "text": txt, "date": dia.isoformat()})


def _preparar_aviso(entrada, ctx) -> dict:
    prj = _obra(entrada, ctx)
    txt = str(entrada.get("message") or "").strip()
    if not txt:
        raise _Negado("The alert is empty: ask them what the problem is.")
    if len(txt) > MAX_AVISO:
        raise _Negado(f"That is too long for an alert (limit {MAX_AVISO} characters): shorten it.")
    return _tarjeta(ctx, "aviso", t("Alert to the office · {o}", o=prj.get("Name", "")), txt,
                    {"project_id": str(prj.get("ID", "")), "message": txt})


def _dias_empresa(g, dias=120) -> list:
    """v785 · Los días en que la empresa no trabaja, desde hoy: festivos, cierres y días libres de todos."""
    from datetime import timedelta as _td
    from core import dias_empresa as DE
    hoy = clock.today(g)
    return [{"name": r.get("Name", ""), "kind": {DE.FESTIVO: "public holiday", DE.CIERRE: "company shutdown",
                                                 DE.RDO: "rostered day off"}.get(str(r.get("Kind", "")), ""),
             "from": dmy(r.get("From", "")), "to": dmy(r.get("To", "") or r.get("From", "")),
             "paid": {DE.PAGA_SALDO: "from each person's annual leave", DE.PAGA_EMPRESA: "by the company", DE.SIN_PAGA: "unpaid"}.get(
                 str(r.get("Pay", "")), "public holiday, paid by the company except to casuals")}
            for r in DE.list_group(g, hoy, hoy + _td(days=dias))]


def _preparar_ausencia(entrada, ctx) -> dict:
    from core import ausencias as AU
    tipo = {"annual_leave": AU.VACACIONES, "day_off": AU.LIBRE, "sick_leave": AU.ENFERMEDAD}.get(str(entrada.get("type")))
    if tipo is None:
        raise _Negado("The type has to be annual_leave, day_off or sick_leave.")
    d0, d1 = _parse_date(entrada.get("from")), _parse_date(entrada.get("to") or entrada.get("from"))
    if not d0 or not d1:
        raise _Negado("The dates have to be YYYY-MM-DD: ask them if they are not clear.")
    findes = bool(entrada.get("include_weekends", False))
    _err = AU.problema_solicitud(ctx["grupo"], ctx["usuario"], tipo, d0, d1, findes)
    if _err:
        raise _Negado(str(_err))
    _n = len(AU.dias_del_rango(d0, d1, findes, ctx["grupo"]))             # v785 · sin los festivos
    motivo = str(entrada.get("reason") or "").strip()
    _ex = AU.exceso(ctx["grupo"], ctx["usuario"], tipo, AU.dias_del_rango(d0, d1, findes, ctx["grupo"]))
    _lineas = [t("{a} to {b} · {n} day(s)", a=dmy(d0), b=dmy(d1), n=_n)]
    if motivo:
        _lineas.append(motivo)
    if _ex:
        _lineas.append(t("{n} day(s) over your balance: the office decides how they are paid.", n=_ex))
    return _tarjeta(ctx, "ausencia", AU.nombre_tipo(tipo), "\n".join(_lineas),
                    {"tipo": tipo, "from": d0.isoformat(), "to": d1.isoformat(), "reason": motivo, "weekends": findes})


def _seguras(reg, plan, mapa, texto) -> list:
    """Lo que la pantalla deja MARCADO de antes (`daily_log_ui._pintar`): hechos que leyó el agente, sin aviso y sin
    acreditar. ⚠️ La misma regla en los dos sitios: lo que el chat acredita es lo que Daily log enseña marcado."""
    from core import parte_agente as AG
    return [f for f in AG.propuestas(reg, plan, mapa, texto)["actividades"]
            if not f["hecha"] and f.get("fuente") == "agente" and not f.get("aviso")]


def _queda_algo(reg, plan, mapa, texto, acreditadas) -> bool:
    """¿Queda en el parte algo que su autor tiene que mirar, además de lo que acredita la tarjeta? Dudas, pendientes,
    problemas, lo empezado, lo que no entendió o un hecho con aviso: entonces el parte sigue sin revisar."""
    from core import parte_agente as AG
    p = AG.propuestas(reg, plan, mapa, texto)
    _ya = {(f["orden"], f["actividad"]) for f in acreditadas}
    return bool(p["preguntas"] or p["pendientes"] or p.get("problemas") or p.get("empezadas") or AG.sin_entender(reg)
                or any(not f["hecha"] and (f["orden"], f["actividad"]) not in _ya for f in p["actividades"]))


def _plantas_del_parte(prj, plan, hechos) -> dict:
    """v772 · CAM-02: las plantas de cada actividad que se hace planta a planta, como en Daily log (`_plantas_de`). El chat no las
    miraba: «door panels on levels 5 and 6» acreditaba el 100 % de una obra de 8 paradas."""
    from core import daily_log_ui as DLU, stage_progress as SP
    from core.num import num as _n
    return DLU._plantas_de({"actividades": hechos}, plan, int(_n(prj.get("NS"))), SP.creditos(str(prj.get("ID", ""))))


def _ofrecer_credito(lid, prj, texto, dia, ctx) -> str:
    """v646 · Tras guardar un parte desde el chat, el agente del parte lo LEE (la misma lectura que la pantalla, que queda
    guardada) y, si hay hechos sin dudas, deja una tarjeta para acreditarlos. Devuelve lo que se le dice, o "".
    ⚠️ Nunca tumba el guardado: el parte ya está en la hoja. Con más de un ascensor no se ofrece: a qué obra va cada
    trozo lo elige la persona en **Daily log**."""
    try:
        from core import daily_log_ui as DLU, parte_agente as AG, stage_progress as SP, vocabulario as V
        from core.i18n import idioma
        pid = str(prj.get("ID", ""))
        plan = DLU._plan_de(pid)
        if not plan or ctx.get("acciones") is None:
            return ""
        _a = V.ascensores(texto)
        if _a.get("separar") or _a.get("dudosos"):
            return t("It names more than one lift: choose where each part goes in **Daily log**.")
        _k = AG.clave_api()
        if not AG.disponible(_k):
            return ""
        mapa = SP.acreditado(pid)
        from core import sin_cortes
        # v770 · el parte ya está guardado; leerlo tarda y se puede dejar (cerrar el panel). Si se deja, el chat lo sabe.
        (ctx.get("apuntar") or (lambda _m: None))(t("Daily log saved. Open it in **Daily log** to confirm what it proposes."))
        sin_cortes.soltar()
        reg, _m = AG.leer(texto, plan, dia, mapa, None, None, idioma(), _k, memoria=DLU._memoria(ctx["grupo"]))
        if not reg:
            return ""
        DLU._apuntar({str(lid): reg}, {})
        seguras = _seguras(reg, plan, mapa, texto)
        if not seguras:
            return ""
        _pl = _plantas_del_parte(prj, plan, seguras)
        _tarjeta(ctx, "credito", t("Credit from your log · {o}", o=prj.get("Name", "")),
                 "\n".join("· " + f["actividad"] + (": " + DLU._etq_plantas(_pl[(f["orden"], f["actividad"])])
                                                    if (f["orden"], f["actividad"]) in _pl else "") for f in seguras)
                 + ("\n" + t("The rest of the log waits for you in **Daily log**.")
                    if _queda_algo(reg, plan, mapa, texto, seguras) else ""),
                 {"log_id": str(lid), "project_id": pid, "creditos": [[f["orden"], f["actividad"]] for f in seguras]})
        return t("The assistant read it: confirm the card below to credit {n} activities.", n=len(seguras))
    except Exception as e:
        logger.warning("chat_tools._ofrecer_credito(%s): %r", lid, e)
        return ""


def _confirmar_credito(d, ctx) -> tuple:
    """Acredita lo de la tarjeta, como **Confirm** en Daily log y con la fecha del parte. ⚠️ Lo vuelve a mirar todo: que
    el parte sea suyo y siga sin revisar (leído FRESCO), que la lectura siga valiendo, y lo ya acreditado se salta. Si no
    queda nada más que mirar, el parte queda revisado y la memoria aprende, como en la pantalla."""
    from core import daily_log as DL, daily_log_ui as DLU, parte_propuestas as PP, stage_progress as SP
    prj = _obra(d, ctx)
    pid, lid = str(prj.get("ID", "")), str(d.get("log_id", ""))
    r = next((x for x in DL.partes(pid) if str(x.get("ID", "")) == lid), None)
    if r is None or str(r.get("Author", "")) != str(ctx["usuario"]):
        return False, t("That daily log is not yours.")
    if not DL.sin_revisar_aun(lid):
        return False, t("That daily log was already reviewed.")
    plan = DLU._plan_de(pid)
    reg = DLU._lectura(r, plan) if plan else {}
    if not reg:
        return False, t("Open it in **Daily log** to confirm what it proposes.")
    texto, mapa = str(r.get("Text", "")), SP.acreditado(pid)
    _vale = {(f["orden"], f["actividad"]): f for f in _seguras(reg, plan, mapa, texto)}
    elegidas = [_vale[(int(o), str(a))] for o, a in d.get("creditos") or [] if (int(o), str(a)) in _vale]
    if not elegidas:
        return False, t("Nothing left to credit: it is already done. Check **Daily log**.")
    ticks = [(f["orden"], f["actividad"]) for f in elegidas]
    ok, msg = SP.acreditar(pid, ctx["grupo"], prj, DLU._a_medias(PP.creditos(ticks, lid), _plantas_del_parte(prj, plan, elegidas)),
                           quien=ctx["usuario"], origen=SP.PARTE, fecha=str(r.get("Date", "") or ""))
    if not ok:
        return False, str(msg)
    if _queda_algo(reg, plan, mapa, texto, elegidas):
        return True, t("Credited {n} activities. The rest of the log waits for you in **Daily log**.", n=len(ticks))
    por = {pid: {"ofrecidas": [["a", f["orden"], f["actividad"], f.get("termino", "")] for f in elegidas],
                 "marcadas": ticks, "hechas": [], "premarcadas": ticks}}
    ok2, _m = DL.marcar_revisado(lid, ctx["usuario"], propuestas=PP.registro(
        por, app=DLU._version_app(), lector="%s/p%s/chat" % (reg.get("modelo", ""), reg.get("prompt", ""))))
    if ok2:
        DLU._aprender(reg, por, ctx["grupo"], ctx["usuario"], lid)
    return True, t("Credited {n} activities from your log.", n=len(ticks))


def confirmar(accion, ctx) -> tuple:
    """Hace lo que la tarjeta dice: `(ok, mensaje)`. Solo lo llama el toque de Confirm (`chat_ui`).
    ⚠️ Con la identidad de la SESIÓN, y la obra se vuelve a comprobar: la cuadrilla pudo cambiar."""
    d = (accion or {}).get("datos") or {}
    g, u, n = ctx.get("grupo", ""), ctx.get("usuario", ""), ctx.get("nombre", "")
    if not str(u).strip() or not str(g).strip():
        return False, t("This person could not be identified.")
    tipo = (accion or {}).get("tipo")
    # ⚠️ v644 · Solo las tarjetas de SU rol: viven en la sesión, pero confirmar no se fía de ellas
    if tipo not in _TARJETAS_DE.get(str(ctx.get("rol", "")), ()):
        return False, t("This action is not recognised.")
    try:
        if tipo == "parte":
            from core import daily_log as DL
            prj = _obra(d, ctx)
            # ⚠️ v767 · Codex AC10: el mismo parte de esa persona, obra y día ya está → no se guarda otro (un 2º Confirm,
            # o el mismo texto otra vez). Lo que se quería ya es verdad.
            _ya = DL.igual(str(prj.get("ID", "")), u, d.get("date") or clock.today(g), d.get("text"))
            if _ya:
                return True, t("That daily log is already saved ({x}): nothing new was saved.", x=_ya.get("ID", ""))
            ok, r = DL.crear(str(prj.get("ID", "")), g, d.get("text"), u, dia=d.get("date"))
            if not ok:
                return False, str(r)
            # v646 · Y lo lee el agente del parte: lo que tenga claro, en una tarjeta para acreditar (decisión del usuario)
            _mas = _ofrecer_credito(str(r), prj, str(d.get("text") or ""), str(d.get("date") or ""), ctx)
            return True, (t("Daily log saved.") + " " + _mas if _mas
                          else t("Daily log saved. Open it in **Daily log** to confirm what it proposes."))
        if tipo == "aviso":
            from core import alerts
            prj = _obra(d, ctx)
            ok, r = alerts.report_problem(str(prj.get("ID", "")), g, d.get("message"), u, str(prj.get("Name", "")))
            return (True, t("Sent to the office ({a}).", a=r)) if ok else (False, str(r))
        if tipo == "ausencia":
            from core import ausencias as AU, ausencias_ui as AUI
            ok, r, aviso = AUI.registrar(g, u, n, d.get("tipo"), d.get("from"), d.get("to"), d.get("reason", ""), bool(d.get("weekends")))
            if not ok:
                return False, str(r)
            _m = (t("{x} recorded ({i}).", x=AU.nombre_tipo(d.get("tipo")), i=r) if not AU.TIPOS[d.get("tipo")]["aprobacion"]
                  else t("Request sent ({i}). We will let you know when it is resolved.", i=r))
            return True, _m + (" " + aviso if aviso else "")
        if tipo == "credito":
            return _confirmar_credito(d, ctx)
        if tipo in _CONFIRMAR_OFICINA:
            return _CONFIRMAR_OFICINA[tipo](d, ctx)
    except _Negado as e:
        return False, str(e)
    except Exception as e:
        logger.warning("chat_tools.confirmar(%s): %r", tipo, e)
        return False, t("That could not be saved. Try again in a minute.")
    return False, t("This action is not recognised.")


# ═════════════════════════════════════════════════════════════════
# La oficina (v643): su grupo, y lo que ya ve en sus pantallas
# ═════════════════════════════════════════════════════════════════
def _logins(prj) -> list:
    return [x.strip() for x in str(prj.get("FieldAssigned", "")).split(";") if x.strip()]


def _asignados(prj, nom) -> list:
    return [nom.get(x, x) for x in _logins(prj)]


def _alarmas_abiertas(g) -> list:
    """Los avisos abiertos de SU grupo: los que ve la bandeja y los únicos que se cierran desde aquí."""
    from core import alerts as AL
    return [r for r in AL._alarmas_visibles() if str(r.get("Group", "")) == str(g) and str(r.get("Status", "")) == "abierta"]


def _alarmas_para_la_oficina(g) -> tuple:
    """`(alarmas, cuántos avisos al campo sin leer)`: las de seguridad primero y luego la más nueva.

    ⚠️ v780 · IAS-06: contaba también los avisos que la oficina MANDA al campo («on hold»…): el Home decía «Alarms · 0» y él, 11. Y
    como la lista iba de la más vieja a la más nueva y se corta a 15, con 15 de esos el near miss de hoy no llegaba ni a él ni al
    correo de la mañana."""
    from core import alerts as AL
    abiertas = _alarmas_abiertas(g)
    als = sorted([r for r in abiertas if AL.es_alarma(r)], key=lambda r: str(r.get("Date", "")), reverse=True)
    return sorted(als, key=lambda r: not AL.es_seguridad(r)), len(abiertas) - len(als)


def _lista(nombre, xs, f=None, tope=0) -> dict:
    """Una lista acotada con CUÁNTAS hay al lado (v780 · IAS-11: de 23 ausencias por aprobar recibía 15 y no sabía que faltaban 8)."""
    xs = list(xs)
    return {nombre + "_count": len(xs), nombre: [f(x) if f else x for x in xs[:tope or MAX_LISTA]]}


def _cartera(entrada, ctx) -> dict:
    from core import admin_digest as AD
    b = AD._base(ctx["grupo"])
    nom = AD.nombres_usuarios()
    filas = b["proys"] if entrada.get("include_finished") else b["activos"]
    jobs = [
        {"project_id": str(p.get("ID", "")), "name": p.get("Name", ""), "client": p.get("Client", ""),
         "status": p.get("Status", ""), "progress_pct": round(_num(p.get("Progress")), 1),
         **_fin_de_obra(p), "assigned": _asignados(p, nom),           # v673 · H3
         "hours_worked": round(_num(b["horas"].get(str(p.get("ID", "")))), 1),
         "days_late": round(_num(b["delays"].get(str(p.get("ID", ""))))),
         "open_alerts": int(_num(b["alarmas"].get(str(p.get("ID", "")))))} for p in filas]
    # ⚠️ El recuento va hecho: el modelo contó 4 atrasadas con 5 delante (examen real)
    return {"count": len(jobs), "late_jobs": sum(1 for j in jobs if j["days_late"] > 0), "jobs": jobs}


def _equipo(entrada, ctx) -> dict:
    from core import admin_digest as AD, auth, ausencias as AU, credentials as CR, roster as R, timeclock as TC
    g = ctx["grupo"]
    hoy = clock.today(g)
    dia = _parse_date(entrada.get("date")) if entrada.get("date") else hoy
    if not dia:
        raise _Negado("The date has to be YYYY-MM-DD.")
    nom = AD.nombres_usuarios()
    fichados = {}
    # Quién está fichado solo tiene sentido hoy: de otro día se responde con lo planificado
    if dia == hoy:
        for s in TC.open_now(g):
            u = s.get("usuario") or s.get("nombre")
            e = fichados.setdefault(u, {"who": nom.get(u, s.get("nombre") or u), "job": "", "project_id": "", "since": ""})
            _ci = str(s.get("clock_in", ""))
            if s.get("tipo") == TC.TIPO_PROYECTO:
                e.update(job=s.get("proyecto", ""), project_id=s.get("proyecto_id", ""), since=_ci[11:16])
            elif not e["since"]:
                e["since"] = _ci[11:16]
            if _ci[:10] != hoy.isoformat():
                e["left_open_from_a_previous_day"] = True
    # ⚠️ v666 · un RANGO de hasta 7 días (`to`): solo veía un día y dijo «solo puedo ver el tablero de hoy» a una
    # pregunta de la semana (ciclo 1, justo la que destapaba H14)
    from datetime import timedelta as _td
    hasta = _parse_date(entrada.get("to")) if entrada.get("to") else dia
    if not hasta or hasta < dia or (hasta - dia).days > 6:
        raise _Negado("«to» has to be YYYY-MM-DD, on or after «date» and at most 6 days after it.")
    dias = [dia + _td(days=i) for i in range((hasta - dia).days + 1)]
    planificado = []
    _campo = [u for u in auth.list_users(g) if str(u.get("Role", "")).lower() == "field"]
    for d in dias:
        for u in _campo:
            _us = str(u.get("User", ""))
            for a in R.asignaciones_dia(g, _us, d) or []:
                planificado.append({"date": dmy(d), "who": nom.get(_us, _us), "what": a.get("etiqueta", ""),
                                    "project_id": a.get("proyecto_id", ""), "note": a.get("nota", "")})
    # una ausencia de varios días, UNA vez (por su ID; un dict y no un set, que `verif_v643` toma `.add` por escritura)
    _por_id = {str(r.get("ID", "")): r for d in dias for r in AU.ausentes_en(g, d)}
    _aus = [{"who": nom.get(str(r.get("User", "")), r.get("Name", "")), "type": AU.nombre_tipo(str(r.get("Type", ""))),
             "from": dmy(r.get("From", "")), "to": dmy(r.get("To", "")), "status": r.get("Status", "")}
            for r in _por_id.values()]
    # v666 · lo que a ESA semana le falta (lo mismo que el Radar de Planning)
    try:
        _sp = R.sin_planificar(g, R.lunes_de(dia))
        _obras = {str(o.get("ID", "")): o.get("Name", "") for o in _mis_obras(ctx)}
        _hueco = {"week_of": dmy(R.lunes_de(dia)),
                  "running_jobs_with_nobody_planned": [{"project_id": p, "job": _obras.get(p, p)} for p in _sp["obras"]],
                  "head_installers_with_no_day_on_their_job": [{"who": nom.get(u, u), "project_id": p, "job": _obras.get(p, p),
                                                                **({"away_all_week": True} if u in _sp.get("fuera", ()) else {})}
                                                               for u, p in _sp["jefes"]]}
    except Exception as e:
        logger.warning("chat_tools: sin_planificar: %s", e)
        _hueco = {}
    # ⚠️ v644 · Toda la gente de campo, por su nombre: sin ella, «put installer on PRJ-0034» no se preparó (examen
    # real), porque el modelo no sabía quién era «installer». Con el login detrás solo si el nombre se repite.
    return {"date": dmy(dia), **({"to": dmy(hasta)} if hasta != dia else {}),
            **_lista("field_staff", sorted(auth.etiqueta_usuarios(_campo).values(), key=str.lower), tope=MAX_LISTA * 2),
            "clocked_in_now": list(fichados.values()), "planned": planificado,
            "absent": _aus, "company_days_off": _dias_empresa(g), "the_week_on_the_board": _hueco,
            **_lista("credentials_expiring", CR.expiring(g), lambda c: {
                "who": nom.get(str(c.get("usuario", "")), c.get("usuario", "")), "credential": c.get("tipo", ""),
                "expires": dmy(c.get("vencimiento", "")), "days_left": c.get("dias")})}


def _bandejas(entrada, ctx) -> dict:
    from core import admin_digest as AD, ausencias as AU, correcciones as CO, falsecar as FC
    g = ctx["grupo"]
    nom = AD.nombres_usuarios()
    _quien = lambda r: nom.get(str(r.get("User", "")), r.get("Name", ""))        # noqa: E731
    _dias = FC.dias_sin_registro(g)
    _als, _al_campo = _alarmas_para_la_oficina(g)
    _cors = CO.list_group(g)
    from core import daily_log as DL, daily_log_ui as DLU
    _partes = DLU.partes_para_la_oficina(g)
    _obras = {str(o.get("ID", "")): o.get("Name", "") for o in _mis_obras(ctx)}
    return {
        **_lista("absences_to_approve", AU.pendientes(g), lambda r: {
            "id": r.get("ID", ""), "who": _quien(r), "type": AU.nombre_tipo(str(r.get("Type", ""))),
            "from": dmy(r.get("From", "")), "to": dmy(r.get("To", "")), "days": len(AU.dias_de(r)),
            "reason": _corto(r.get("Reason", ""))}),
        **_lista("time_fixes_to_review", CO.pendientes(g), lambda r: {
            "id": r.get("ID", ""), "who": _quien(r), "job": r.get("Project", ""), "field": r.get("Field", ""),
            "was": r.get("OldValue", ""), "now": r.get("NewValue", ""), "reason": _corto(r.get("Reason", "")),
            # v666 · la que lo cubre AHORA (también una generada después)
            "already_on_payslip": CO.nomina_de(r, g),
            # v644 · otra posterior volvió a cambiar ese fichaje: se revisa aquella
            "superseded_by": CO.sustituida_por(r, _cors)}),
        # ⚠️ v666 · lo que NO ve: concluyó «that week doesn't look paid» con la nómina pagada (ciclo 1)
        "payslips": "You cannot see payslips. already_on_payslip is the payslip that covers that day NOW (empty = none "
                    "covers it today). For anything else about whether someone was paid, say you cannot see payroll: "
                    "it is in Finance → Payroll.",
        **_lista("sick_days_over_balance", AU.excesos_por_decidir(g), lambda x: {"id": x["id"], "who": x["nombre"], "days": len(x["dias"])}),
        **_lista("open_alerts", _als, lambda r: {
            "id": r.get("ID", ""), "job": _obras.get(str(r.get("ProjectID", "")), r.get("ProjectID", "")),
            "project_id": r.get("ProjectID", ""), "message": _corto(r.get("Message", "")),
            "from": nom.get(str(r.get("CreatedBy", "")), r.get("CreatedBy", "")), "date": dmy(r.get("Date", ""))}),
        # v780 · los que la oficina MANDÓ al campo y nadie ha marcado: solo cuántos (no son avisos para ella)
        "notices_sent_to_the_field_still_open_count": _al_campo,
        "days_worked_without_records": {"count": len(_dias), "latest": [
            {"date": dmy(x["fecha"]), "job": x["nombre"], "project_id": x["pid"], "missing": x["falta"]} for x in _dias[:MAX_LISTA]]},
        # v646 · Los partes que su autor no revisó en 2 días: la oficina los confirma por él (decisión del usuario)
        "daily_logs_waiting_review": {"count": len(_partes), "after_days": DL.DIAS_OFICINA,
                                      "where": "Projects → the project → Status, at the bottom (Daily logs)", "latest": [
            {"log_id": r.get("ID", ""), "job": _obras.get(str(r.get("ProjectID", "")), r.get("ProjectID", "")),
             "project_id": r.get("ProjectID", ""), "author": nom.get(str(r.get("Author", "")), r.get("Author", "")),
             "date": dmy(r.get("Date", "")), "days_waiting": DL.dias_sin_revisar(r, clock.today(g))} for r in _partes[:MAX_LISTA]]},
        # v692 · ciclo 5, H20/H21: las cotizaciones por seguir y lo del inventario que espera a la oficina
        **_pendiente_ventas_y_equipo(g),
        # v722 · WhatsApp (etapa 2): lo que el asistente sacó de los chats de obra y espera a la oficina
        "whatsapp": _whatsapp_bandeja(g, _obras)}


def _whatsapp_bandeja(g, obras) -> dict:
    """Lo de WhatsApp para el asistente y el resumen de la mañana: lo que espera un Confirm, las preguntas del
    constructor sin respuesta y los compromisos de los próximos 7 días. Un fallo no tumba la bandeja."""
    try:
        from datetime import timedelta
        from core import whatsapp as WA
        hoy = clock.today(g)
        esp, sr = WA.esperan(g), WA.sin_respuesta(g)
        comp = WA.compromisos(g, hoy, hoy + timedelta(days=7))
    except Exception as e:
        logger.warning("chat_tools._whatsapp_bandeja: %r", e)
        return {"error": "could not be read"}
    _obra = lambda p: obras.get(str(p.get("ProjectID", "")), "") or "no project yet"      # noqa: E731
    return {
        "note": "Read from the company's WhatsApp work chats by its assistant. Nothing is saved until the office "
                "confirms it in the project's WhatsApp tab (Projects → the project → WhatsApp).",
        "to_confirm": {"count": len(esp), "latest": [
            {"type": p.get("Type", ""), "job": _obra(p), "project_id": p.get("ProjectID", ""),
             "from": p.get("Sender", ""), "summary": _corto(p.get("Summary", ""))} for p in esp[:MAX_LISTA]]},
        **_lista("builder_questions_with_no_answer", sr, lambda p: {
            "job": _obra(p), "project_id": p.get("ProjectID", ""), "from": p.get("Sender", ""),
            "question": _corto(p.get("Summary", "")), "site_hours_waiting": p.get("horas")}),
        **_lista("commitments_next_7_days", comp, lambda p: {
            "date": dmy(p["fecha"]), "who": p.get("Sender", ""), "what": _corto(p.get("Summary", "")),
            "job": _obra(p), "project_id": p.get("ProjectID", "")})}


def _dinero_trabajo(job, g) -> dict:
    """v727 · El dinero de un TRABAJO: el aislado, su precio contra su coste (la ganancia, como una obra con precio
    pactado) y lo facturado; el de una obra, solo su coste, que es de ELLA."""
    from core import expenses as E, finance as F, invoices as INV, jobs as J
    jid = str(job.get("ID", ""))
    c, r = E.costo_trabajo(jid, g), F.project_revenue(jid, g, job)
    par = str(job.get("ParentID", "")).strip()
    out = {"job_id": jid, "name": job.get("Name", ""), "type": job.get("Type", ""), "status": J.estado(job),
           "labour": c["mo"], "purchases": c["compras"], "cost_so_far": c["total"], "hours": c["horas"]}
    if par:
        return {**out, "part_of_project": par,
                "note": "Its cost belongs to that project (it is in its costs, at cost, like materials). It is not "
                        "invoiced on its own."}
    return {**out, "price_ex_tax": r.get("ingreso") if not r.get("sin_precio") else None,
            "no_price_yet": bool(r.get("sin_precio")), "estimated_profit": r.get("ganancia"),
            "profit_is_on": "the cost so far" if J.estado(job) in (J.HECHO, J.CERRADO, J.ARCHIVADO)
            else "the larger of the cost so far and the cost it was priced with",
            "invoiced_ex_tax": round(_num(INV.facturado_por_proyecto(g).get(jid, 0.0)), 2),
            "pending_to_invoice": round(_num(INV.pendiente_de_facturar(jid, g, job)), 2),
            "where": "Projects → Jobs → the job (Money): «Close and invoice» once it is Done"}


def _dinero(entrada, ctx) -> dict:
    from core import expenses as E, finance as F, invoices as INV
    from core import projects as _P
    g = ctx["grupo"]
    if entrada.get("project_id"):
        prj = _obra(entrada, ctx, con_trabajos=True)
        pid = str(prj.get("ID", ""))
        if _P.es_trabajo(pid):
            return _dinero_trabajo(prj, g)
        c, r = E.project_cost(pid, g), F.project_revenue(pid, g, prj)
        # ⚠️ v673 · lo FACTURADO y lo COBRADO de la obra, no solo lo pendiente (H1 del ciclo 2: con «pending 0» dijo
        # «check whether it has been billed» de una obra facturada entera)
        _suyas = [f for f in INV.list_facturas(g)
                  if any(str(ln.get("proyecto_id", "")).strip() == pid for ln in INV.lineas_de(f))]
        _cp = E.cost_projection(pid, g)
        _facs = [_factura_de_obra(f, pid) for f in _suyas]
        return {"project_id": pid, "name": prj.get("Name", ""), "budget": c["presupuesto"], "spent": c["total"], "materials": c["compras"],
                "labour": c["mano_obra"], "committed_orders": c["comprometido"], "pct_of_budget": c["pct"], "over_budget": c["over"],
                "will_go_over_with_orders": c["over_comp"], "estimated_revenue": r.get("ingreso"), "estimated_profit": r.get("ganancia"),
                # v701 · H11/H13 del ciclo 7: contra QUÉ costo sale el beneficio, y lo que costará al terminar
                "estimated_profit_is_on": {"proyectada": "the cost expected at completion", "presupuesto":
                                           "the quoted cost (too early to project)", "real": "the cost so far"}.get(
                                               r.get("ganancia_base", "real"), "the cost so far"),
                "cost_at_completion": _cp.get("proyectado"),
                # v766 · D5: por debajo del 10 % de avance (sin pasarse) la app no proyecta, como en la ficha
                "cost_at_completion_too_early": bool(_cp.get("prematuro")),
                "invoiced_ex_tax": round(_num(INV.facturado_por_proyecto(g).get(pid, 0.0)), 2),
                "collected_for_this_job": round(sum(x["this_job_collected"] for x in _facs), 2),
                "pending_to_invoice": round(_num(INV.pendiente_de_facturar(pid, g, prj)), 2),
                "invoices": _facs[:MAX_LISTA],
                # v727 · sus trabajos (entregas, andamios…): su coste ya va DENTRO de «spent» (a costo, como los materiales)
                "jobs_cost_included_in_spent": c.get("trabajos", 0.0),
                "jobs": [{"job_id": x["id"], "name": x["nombre"], "status": x["estado"], "cost": x["total"]}
                         for x in (c.get("trabajos_items") or [])[:MAX_LISTA]],
                "how_to_read": _COMO_LEER_DINERO}
    hoy = clock.today(g)
    d0 = _parse_date(entrada.get("from")) if entrada.get("from") else hoy.replace(day=1)
    d1 = _parse_date(entrada.get("to")) if entrada.get("to") else hoy
    if not d0 or not d1 or d1 < d0:
        raise _Negado("The period needs valid YYYY-MM-DD dates, with «to» on or after «from».")
    p = F.pnl(g, d0, d1)
    _hoy = F.pnl(g)             # ⚠️ v774 · IAS-07: lo que nos deben y lo que debemos es un saldo a HOY, como en la pantalla
    rent = F.group_profitability(g)
    _filas = sorted(rent["rows"], key=lambda x: _num(x.get("ganancia")))
    _nombres = {str(o.get("ID", "")): o.get("Name", "") for o in _mis_obras(ctx)}
    # v727 · y los trabajos aislados (JOB-####): su precio también se factura
    _nombres.update({str(j.get("ID", "")): j.get("Name", "") for j in _trabajos_de(g)})
    _por = sorted(((k, _num(v)) for k, v in INV.pendiente_por_proyecto(g, incluir_trabajos=True).items()
                   if _num(v) > 0), key=lambda x: -x[1])
    _abiertas = [f for f in INV.list_facturas(g) if INV.estado_cobro(f) not in ("cobrada", "anulada")]
    return {"period": {"from": dmy(d0), "to": dmy(d1)},
            # ⚠️ Dijo «no hubo horas en octubre» con 180 h en esa obra: un P&L a 0 no es que no se trabajara
            "profit_and_loss_counts": "Only invoices issued, payslips already generated and purchases, by date. Hours worked with no "
                                      "payslip yet are NOT in it: a 0 here does not mean nobody worked. Labour from hours is in the project costs.",
            # v663 · «invoiced» lleva el impuesto; el ingreso y el beneficio van SIN él (el GST es del ATO)
            "profit_and_loss": {"invoiced_incl_tax": p["facturado"], "income_ex_tax": p.get("ingresos", p["facturado"]),
                                "tax_collected_owed_to_tax_office": p.get("impuesto", 0.0),
                                "collected": p["cobrado"],
                                "payroll_cost": p["costo_nomina"], "purchases": p["compras"], "total_cost": p["costo_total"],
                                # v765 · D4: las compras sin el GST de sus recibos (como el exporte contable)
                                "purchases_ex_tax": bool(p.get("compras_sin_gst")),
                                "purchases_incl_tax": p.get("compras_bruto", p["compras"]),
                                "profit_ex_tax": p["ganancia"]},
            # ⚠️ v774 · IAS-07: salían del periodo pedido (este mes): con una factura vencida del mes pasado decía 0
            "balances_today_all_invoices": {"to_collect": _hoy["por_cobrar"], "overdue": _hoy["vencido"],
                                            "payroll_to_pay": _hoy["por_pagar"]},
            "all_time_estimate": rent["totales"],
            # v727 · los trabajos aislados, aparte (precio contra coste); el total del grupo, obras + ellos
            "standalone_jobs_estimate": rent.get("totales_trabajos"),
            "all_time_estimate_incl_standalone_jobs": rent.get("total_grupo"),
            "standalone_jobs": [{"job_id": x["id"], "name": x["nombre"], "status": x["estado"], "cost": x["costo"],
                                 "price": None if x["sin_precio"] else x["ingreso"],
                                 "estimated_profit": None if x["sin_precio"] else x["ganancia"]}
                                for x in (rent.get("trabajos") or [])[:MAX_LISTA]],
            "jobs_by_estimated_profit_lowest_first": [{"project_id": x.get("id"), "name": x.get("nombre"), "cost": x.get("costo"),
                                                       "estimated_revenue": x.get("ingreso"), "estimated_profit": x.get("ganancia"),
                                                       "margin_pct": x.get("margen_ing")} for x in _filas[:MAX_LISTA]],
            "over_budget": E.over_budget(g),
            **_lista("pending_to_invoice", _por, lambda x: {"project_id": x[0], "name": _nombres.get(x[0], x[0]), "amount": round(x[1], 2)}),
            # v647 · El total de TODAS, no de las listadas: el resumen del día lo sumaba a mano, y la lista va acotada
            "pending_to_invoice_total": round(sum(v for _, v in _por), 2),
            **_lista("open_invoices", _abiertas, lambda f: {
                "number": f.get("Number", ""), "client": f.get("ClientName", ""), "total": f.get("Total", ""),
                "collected": f.get("Collected", ""), "due": dmy(f.get("ExpiryDate", "")), "status": INV.estado_cobro(f),
                # v675 · de qué obras es (verificando v673: «I can't tell which job 0006 belongs to»)
                "jobs": _obras_de_factura(f)}),
            # v673 · H1: por CLIENTE y de siempre, con lo cobrado en facturas anuladas APARTE (supuso «if 0006 is the
            # only invoice issued to C1…» con $14,058 cobrados a C1)
            "by_client_all_time": _por_cliente(g),
            "how_to_read": _COMO_LEER_DINERO}


_COMO_LEER_DINERO = ("These are all the figures the books have. Do not explain a figure with a cause that is not in this "
                     "data (no «because it was cancelled» unless it says so), and do not guess what is not here: say you "
                     "cannot see it. An invoice can cover several projects: «invoice_collected» is the whole invoice's and "
                     "«this_job_collected» the project's share (all of it when «only_this_job»). A project's «estimated_profit» "
                     "is on «estimated_profit_is_on», never on what is spent so far while the project is not finished.")


def _factura_de_obra(f, pid) -> dict:
    """Una factura vista desde UNA obra (v673): su estado y su cobro, y lo que lleva de ESA obra (sin impuesto)."""
    from core import invoices as INV
    _esta = sum(_num(ln.get("importe")) for ln in INV.lineas_de(f) if str(ln.get("proyecto_id", "")).strip() == str(pid))
    # ⚠️ v701 · H13 del ciclo 7: «I can't tell how much of it belongs to this job» de la 0007, que es ENTERA de la obra.
    # Lo cobrado de ESTA obra = lo cobrado de la factura en la proporción de sus líneas (todo, si solo lleva esta obra).
    _sub = _num(f.get("Subtotal")) or sum(_num(ln.get("importe")) for ln in INV.lineas_de(f))
    _cob = _num(f.get("Collected"))
    return {"number": f.get("Number", ""), "date": dmy(f.get("Date", "")), "status": INV.estado_cobro(f),
            "this_job_lines_ex_tax": round(_esta, 2), "invoice_total_incl_tax": round(_num(f.get("Total")), 2),
            "invoice_collected": round(_cob, 2),
            "only_this_job": abs(_esta - _sub) < 0.01,
            "this_job_collected": round(_cob * _esta / _sub, 2) if _sub > 0 else 0.0,
            "due": dmy(f.get("ExpiryDate", ""))}


def _obras_de_factura(f) -> list:
    """Las obras que lleva una factura (por sus líneas), sin repetir (v675)."""
    from core import invoices as INV
    return list(dict.fromkeys(str(ln.get("proyecto_id", "")).strip() for ln in INV.lineas_de(f)
                              if str(ln.get("proyecto_id", "")).strip()))


def _por_cliente(g) -> list:
    """Facturado, cobrado, por cobrar y vencido por cliente, de SIEMPRE (v673, H1). Las anuladas no cuentan, y lo que
    se cobró en ellas va aparte (`collected_on_voided_invoices`): es dinero del cliente que no está en ninguna cuenta."""
    from core import invoices as INV
    from core import clientes as _CL
    # ⚠️ v768 · A17 (Codex ADL05): por el ID del cliente y con su nombre de hoy, como el resumen de Finance
    _clave = _CL.cliente_de_factura(g)
    out = {}
    for f in INV.list_facturas(g):
        _k, _n = _clave(f)
        c = out.setdefault(_k, {
            "client": _n or "—", "invoices": 0, "invoiced_incl_tax": 0.0, "collected": 0.0,
            "to_collect": 0.0, "overdue": 0.0, "voided_invoices": 0, "collected_on_voided_invoices": 0.0})
        _tot, _cob, _est = _num(f.get("Total")), _num(f.get("Collected")), INV.estado_cobro(f)
        if _est == "anulada":
            # v675 · cuántas anuladas tiene (verificando v673: de C2, con la 0003 anulada, dijo «It has no invoices»)
            c["voided_invoices"] += 1
            c["collected_on_voided_invoices"] += _cob
            continue
        c["invoices"] += 1
        c["invoiced_incl_tax"] += _tot
        c["collected"] += _cob
        c["to_collect"] += max(0.0, _tot - _cob)          # una cobrada suma 0
        if _est == "vencida":
            c["overdue"] += max(0.0, _tot - _cob)
    filas = [{k: (round(v, 2) if isinstance(v, float) else v) for k, v in c.items()} for c in out.values()]
    return sorted(filas, key=lambda x: -x["invoiced_incl_tax"])[:MAX_LISTA]


# ═════════════════════════════════════════════════════════════════
# La oficina, nivel 2 (v644): prepara las cinco, y `confirmar` las hace al tocar Confirm
# ═════════════════════════════════════════════════════════════════
def _nombre_de(r, nom) -> str:
    return nom.get(str(r.get("User", "")), r.get("Name", "")) or str(r.get("User", ""))


def _decision(entrada, opciones) -> str:
    d = str((entrada or {}).get("decision", "")).strip().lower()
    if d not in opciones:
        raise _Negado("The decision has to be " + " or ".join(opciones) + ".")
    return d


def _nota(entrada) -> str:
    n = str((entrada or {}).get("note") or "").strip()
    if len(n) > MAX_NOTA:
        raise _Negado(f"That note is too long (limit {MAX_NOTA} characters): shorten it.")
    return n


def _sin_formato(x) -> str:
    """Un aviso de la pantalla sin iconos ni negritas: la tarjeta lo enseña tal cual (`literal_md`)."""
    return re.sub(r":material/[a-z_]+:\s*", "", str(x)).replace("**", "")


def _ausencia_pendiente(entrada, ctx) -> dict:
    """⚠️ Los IDs del modelo entran solo por estas tres: lo que ESPERA en SU grupo, o nada."""
    from core import ausencias as AU
    aid = str((entrada or {}).get("absence_id", "")).strip()
    pend = AU.pendientes(ctx["grupo"])
    r = next((x for x in pend if str(x.get("ID", "")).strip() == aid), None)
    if r is None:
        raise _Negado("That is not one of the absences waiting for approval. Waiting: "
                      + (", ".join(f"{x.get('ID')} ({x.get('Name')})" for x in pend[:MAX_LISTA]) or "none"))
    return r


def _correccion_pendiente(entrada, ctx) -> dict:
    from core import correcciones as CO
    cid = str((entrada or {}).get("time_fix_id", "")).strip()
    pend = CO.pendientes(ctx["grupo"])
    r = next((x for x in pend if str(x.get("ID", "")).strip() == cid), None)
    if r is None:
        raise _Negado("That is not one of the time fixes waiting for review. Waiting: "
                      + (", ".join(f"{x.get('ID')} ({x.get('Name')})" for x in pend[:MAX_LISTA]) or "none"))
    return r


def _aviso_abierto(entrada, ctx) -> dict:
    aid = str((entrada or {}).get("alert_id", "")).strip()
    abiertas = _alarmas_abiertas(ctx["grupo"])
    r = next((x for x in abiertas if str(x.get("ID", "")).strip() == aid), None)
    if r is None:
        raise _Negado("That is not one of this company's open alerts. Open: "
                      + (", ".join(str(x.get("ID")) for x in abiertas[:MAX_LISTA]) or "none"))
    return r


def _persona_de_campo(entrada, ctx) -> tuple:
    """`(login, nombre)` de alguien de campo de SU grupo. ⚠️ El modelo da un nombre: se busca entre ellos, y
    con dos que se llamen igual se pregunta (el nombre se repite; el login es la identidad)."""
    from core import auth
    x = str((entrada or {}).get("person", "")).strip().lower()
    campo = [u for u in auth.list_users(ctx["grupo"]) if str(u.get("Role", "")).lower() == "field"]
    _et = auth.etiqueta_usuarios(campo)
    _de = lambda u: _et.get(str(u.get("User", "")), str(u.get("Name") or u.get("User", "")))   # noqa: E731
    hall = [u for u in campo if x and x in (str(u.get("User", "")).strip().lower(),
                                            str(u.get("Name", "")).strip().lower(), _de(u).strip().lower())]
    if len(hall) > 1:
        raise _Negado("More than one person is called that: " + ", ".join(_de(u) for u in hall) + ". Ask which one.")
    if not hall:
        raise _Negado("There is nobody in the field staff called that. Field staff: "
                      + (", ".join(_de(u) for u in campo[:MAX_LISTA * 2]) or "none"))
    return str(hall[0].get("User", "")), _de(hall[0])


def _preparar_decision_ausencia(entrada, ctx) -> dict:
    from core import admin_digest as AD, ausencias as AU
    r = _ausencia_pendiente(entrada, ctx)
    aprobar = _decision(entrada, ("approve", "reject")) == "approve"
    nota = _nota(entrada)
    g, usuario, quien = ctx["grupo"], str(r.get("User", "")), _nombre_de(r, AD.nombres_usuarios())
    lineas = [t("{a} to {b} · {n} day(s)", a=dmy(r.get("From", "")), b=dmy(r.get("To", "")), n=len(AU.dias_de(r)))]
    if str(r.get("Reason", "")).strip():
        lineas.append(t("Reason: {x}", x=_corto(r.get("Reason"))))
    avisos = []
    if aprobar:
        # Lo que la tarjeta de Absences enseña ANTES de aprobar: el saldo que queda y las obras que pierde
        # v774 · HOR-05: en el año en que caen los días
        for s in AU.por_periodo(g, usuario, str(r.get("Type", "")), AU.dias_de(r)):
            if s["ilimitado"]:
                continue
            _tras = s["restantes"] - s["dias"]
            lineas.append(t("Balance after this: {d} of {a} days.", d=f"{_tras:.0f}", a=f"{s['asignados']:.0f}")
                          + AU.anio_txt(s["periodo"], g))
            if _tras < 0:
                avisos.append(t("This goes over their balance."))
        _chq = AU.choques(g, usuario, r.get("From"), r.get("To"))
        _ch = list(dict.fromkeys(str(c.get("etiqueta", "")) for c in _chq))
        if _ch:
            avisos.append(t("Already planned on those days: {x}. Those days are freed on the board.", x=", ".join(_ch)))
            lineas += _quien_cubre(g, usuario, _chq)       # v678 · H16 del ciclo 3
    if nota:
        lineas.append(t("Note for them: {x}", x=nota))
    lineas += ["⚠️ " + a for a in avisos] + [t("{who} is told.", who=quien)]
    _x = AU.nombre_tipo(str(r.get("Type", "")))
    return _tarjeta(ctx, "ausencia_decidir",
                    t("Approve · {x} · {who}", x=_x, who=quien) if aprobar else t("Reject · {x} · {who}", x=_x, who=quien),
                    "\n".join(lineas), {"absence_id": str(r.get("ID", "")), "approve": aprobar, "note": nota}, avisos)


MAX_CUBRIR = 5             # v678 · días de «quién puede cubrirlo» en la tarjeta


def _quien_cubre(g, usuario, choques) -> list:
    """Quién puede cubrir cada día que la ausencia deja libre, con sus CERTIFICADOS (v678, H16 del ciclo 3): la bandeja
    lo enseñaba (`ausencias.sustitutos`) y el asistente decía «I can't see the credentials of those four». Las mismas
    tres respuestas que la bandeja: libre y con los certificados, libre sin ellos, o nadie."""
    from core import ausencias as AU
    out = []
    for c in choques[:MAX_CUBRIR]:
        # ⚠️ Lo mejor posible: si no se puede leer quién está libre, la tarjeta sale igual (sin estas líneas)
        try:
            subs = AU.sustitutos(g, c["fecha"], c.get("proyecto_id"), excluir=usuario)
        except Exception as e:
            logger.warning("chat_tools._quien_cubre: %r", e)
            return out
        _ok = [x["nombre"] for x in subs if x["cumple"]][:4]
        _no = [x["nombre"] for x in subs if not x["cumple"]][:3]
        _q = (t("free and holding the certificates: {x}", x=", ".join(_ok)) if _ok else
              t("free but WITHOUT the certificates the site requires: {x}", x=", ".join(_no)) if _no else
              t("nobody free that day"))
        out.append(t("Who could cover {d} · {j}: {q}", d=dmy(c["fecha"]), j=c.get("etiqueta", ""), q=_q))
    if len(choques) > MAX_CUBRIR:
        out.append(t("… and {n} more day(s): see Planning → Absences.", n=len(choques) - MAX_CUBRIR))
    return out


def _preparar_cambio_tablero(entrada, ctx) -> dict:
    """Mover o quitar días del tablero de una persona (v678, H10 del ciclo 3), con la regla de la pantalla
    (`roster.cambiar_dias`: desde hoy, sin tocar una ausencia). Prepara la tarjeta con cada día que cambia; no escribe."""
    from core import credentials as CR, projects as P, roster as R
    g = ctx["grupo"]
    u, quien = _persona_de_campo(entrada, ctx)
    pid = str((entrada or {}).get("project_id") or "").strip()
    a_pid = str((entrada or {}).get("move_to_project_id") or "").strip()
    prj = _obra({"project_id": pid}, ctx) if pid else {}
    dest = _obra({"project_id": a_pid}, ctx) if a_pid else {}
    if dest and (P.es_completada(dest) or str(dest.get("Status", "")) in ("Cancelled", "On hold", "Archived")):
        raise _Negado(f"{dest.get('Name', a_pid)} is not running ({dest.get('Status', '')}): nobody can be planned on it.")
    d0 = _parse_date((entrada or {}).get("from"))
    if not d0:
        raise _Negado("Say from which day (YYYY-MM-DD).")
    ok, res = R.cambiar_dias(g, u, d0, _parse_date((entrada or {}).get("to")) or d0, pid, a_pid)
    if not ok:
        raise _Negado(str(res))
    hechos = [x for x in res if not x["ausente"]]
    if not hechos:
        raise _Negado(f"Nothing on {quien}'s board matches that from {dmy(d0)}"
                      + (f" on {prj.get('Name', pid)}" if pid else "") + ": there is nothing to change.")
    tidx = R.trabajos_idx(g)
    _et = lambda its: ", ".join(R.etiqueta_de(i["asig"], tidx) + (f" {i['ini']}–{i['fin']}" if i["ini"] else "")  # noqa: E731
                                for i in its) or t("free")
    lineas = [f"{x['fecha'].strftime('%a')} {dmy(x['fecha'])}: {_et(x['antes'])} → {_et(x['despues'])}" for x in hechos]
    avisos = []
    _aus = [dmy(x["fecha"]) for x in res if x["ausente"]]
    if _aus:
        lineas.append(t("Not touched (they are absent): {x}", x=", ".join(_aus)))
    if dest:
        _req = [x.strip() for x in str(dest.get("RequiredCerts", "")).split(";") if x.strip()]
        if _req and not CR.compliance(u, _req).get("cumple"):
            avisos.append(t("{who} does not hold the certificates {o} requires: {x}", who=quien, o=dest.get("Name", ""),
                            x=", ".join(_req)))
    lineas = ["⚠️ " + a for a in avisos] + lineas + [t("Their board changes from today on; what already happened stays.")]
    _titulo = (t("Board · {who} → {o}", who=quien, o=dest.get("Name", a_pid)) if dest else
               t("Board · free {who}", who=quien) + (f" · {prj.get('Name', pid)}" if pid else ""))
    return _tarjeta(ctx, "tablero", _titulo, "\n".join(lineas),
                    {"user": u, "from": d0.isoformat(), "to": hechos[-1]["fecha"].isoformat(), "project_id": pid,
                     "move_to_project_id": a_pid}, avisos)


def _preparar_decision_fichaje(entrada, ctx) -> dict:
    from core import admin_digest as AD, correcciones as CO, correcciones_ui as CUI
    r = _correccion_pendiente(entrada, ctx)
    accion = {"approve": "aprobar", "revert": "revertir"}[_decision(entrada, ("approve", "revert"))]
    _no = CUI.no_se_puede(r, accion, CO.list_group(ctx["grupo"]))
    if _no:
        raise _Negado(_no + " Tell the person: it is reviewed in Planning → Time fixes.")
    nota = _nota(entrada)
    quien = _nombre_de(r, AD.nombres_usuarios())
    _antes = CUI._hhmm(r.get("OldValue")) if str(r.get("OldValue", "")).strip() else t("(open)")
    _qd = (t("clock in") if str(r.get("Field", "")) == CO.CAMPO_IN else t("clock out"), CUI._dia(r), CUI._tipo_txt(r),
           str(r.get("Project", "")).strip())
    lineas = [" · ".join(x for x in _qd if x),
              t("Was {a} → now {b} · {d}", a=_antes, b=CUI._hhmm(r.get("NewValue")), d=CUI._dif_horas(r))]
    if str(r.get("Reason", "")).strip():
        lineas.append(t("Reason: {x}", x=_corto(r.get("Reason"))))
    avisos = []
    _nom = CO.nomina_de(r, ctx["grupo"])                 # v666 · también la generada después
    if _nom:
        avisos.append(t("That day was already paid in {x}: check whether it needs regularising.", x=_nom))
    if nota:
        lineas.append(t("Note: {x}", x=nota))
    lineas += ["⚠️ " + a for a in avisos]
    lineas.append(t("The time goes back to {a} and {who} is told.", a=_antes, who=quien) if accion == "revertir"
                  else t("The time stays as it is. Nobody is told."))
    return _tarjeta(ctx, "fichaje_decidir",
                    t("Approve time fix · {who} · {d}", who=quien, d=_qd[1]) if accion == "aprobar"
                    else t("Revert time fix · {who} · {d}", who=quien, d=_qd[1]),
                    "\n".join(lineas), {"time_fix_id": str(r.get("ID", "")), "action": accion, "note": nota}, avisos)


def _preparar_cierre_aviso(entrada, ctx) -> dict:
    from core import admin_digest as AD
    from core import alerts as AL
    r = _aviso_abierto(entrada, ctx)
    # ⚠️ v665 · una de SEGURIDAD no se cierra sin decir qué se hizo (la misma regla que la pantalla y
    # que `alerts.resolve_alert`, que la vuelve a mirar al confirmar)
    nota = str((entrada or {}).get("note", "") or "").strip()[:1000]
    if AL.es_seguridad(r) and not nota:
        raise _Negado("This is a safety alert: it cannot be closed without a note. Ask them what was done and "
                      "who checked it, then call this again with their answer as note.")
    _o = {str(o.get("ID", "")): o.get("Name", "") for o in _mis_obras(ctx)}.get(str(r.get("ProjectID", "")), r.get("ProjectID", ""))
    _de = AD.nombres_usuarios().get(str(r.get("CreatedBy", "")), r.get("CreatedBy", ""))
    _lin = [f"{dmy(r.get('Date', ''))} · {_de}", _corto(r.get("Message", ""))]
    if nota:
        _lin.append(t("Note: {x}", x=nota))
    _lin.append(t("It is marked as resolved, by you."))
    return _tarjeta(ctx, "aviso_cerrar", t("Close alert · {o}", o=_o), "\n".join(_lin),
                    {"alert_id": str(r.get("ID", "")), "note": nota})


def _dias_del_tablero(prj, g):
    """`(desde, hasta)` que el tablero llenaría al asignar, o `None` y por qué. ⚠️ Desde HOY, como
    `roster.autopoblar_proyecto` (v644): la tarjeta dice lo que pasará, no lo que pasaba antes."""
    d0, d1 = _parse_date(prj.get("StartDate")), _parse_date(prj.get("EndDateEst"))
    if not d0 or not d1 or d1 < d0:
        return None, "sin_fechas"
    hoy = clock.today(g)
    if d1 < hoy:
        return None, "pasado"
    return (max(d0, hoy), d1), ""


def _lo_del_tablero(prj, g) -> str:
    dias, por = _dias_del_tablero(prj, g)
    if dias:
        return t("The planner fills their free weekdays from {a} to {b}.", a=dmy(dias[0]), b=dmy(dias[1]))
    if por == "pasado":
        return t("The project's end date ({b}) has passed: nothing is planned on the board. Plan them in Planning → Panel "
                 "if needed.", b=dmy(prj.get("EndDateEst")))
    return t("The project has no start or end date: nothing is planned on the board.")


def _preparar_asignacion(entrada, ctx) -> dict:
    from core import projects_ui as PU
    prj = _obra(entrada, ctx)
    u, quien = _persona_de_campo(entrada, ctx)
    pid, nombre = str(prj.get("ID", "")), str(prj.get("Name", ""))
    if u in _logins(prj):
        raise _Negado(f"{quien} is already assigned to {nombre}.")
    _req = [x.strip() for x in str(prj.get("RequiredCerts", "")).split(";") if x.strip()]
    # ⚠️ Los MISMOS avisos que la pantalla, de la misma función: ausencias, certificados, otras obras, contacto
    a = PU.avisos_asignacion([u], ctx["grupo"], exclude_pid=pid, certs_req=_req,
                             fechas=(prj.get("StartDate"), prj.get("EndDateEst")))
    avisos = ([t("Not available: {x}", x=_sin_formato(x)) for x in a["fuera"]]
              + [t("Missing the certificates this project requires: {x}", x=_sin_formato(x)) for x in a["no_cumplen"]]
              + [t("Required certificates expiring soon: {x}", x=_sin_formato(x)) for x in a["cert_pv"]]
              + [t("Other credentials to check: {x}", x=_sin_formato(x)) for x in a["cred_mal"]]
              + [t("Already on another project or job: {x}", x=_sin_formato(x)) for x in a["ocupados"]]
              + ([t("Missing contact details: they will not get the assignment or the inductions.")] if a["sin_contacto"] else []))
    lineas = ["⚠️ " + x for x in avisos] + [t("They get the project details and the inductions by email or Telegram."),
                                           _lo_del_tablero(prj, ctx["grupo"])]
    return _tarjeta(ctx, "asignar", t("Assign · {who} → {o}", who=quien, o=nombre), "\n".join(lineas),
                    {"project_id": pid, "user": u}, avisos)


def _preparar_aviso_cuadrilla(entrada, ctx) -> dict:
    from core import admin_digest as AD
    prj = _obra(entrada, ctx)
    txt = str(entrada.get("message") or "").strip()
    if not txt:
        raise _Negado("The notice is empty: ask them what to tell the crew.")
    if len(txt) > MAX_AVISO:
        raise _Negado(f"That is too long for a notice (limit {MAX_AVISO} characters): shorten it.")
    _us = _logins(prj)
    if not _us:
        raise _Negado(f"Nobody is assigned to {prj.get('Name', '')}: there is no crew to tell.")
    nom = AD.nombres_usuarios()
    return _tarjeta(ctx, "aviso_cuadrilla", t("Notice to the crew · {o}", o=prj.get("Name", "")),
                    txt + "\n" + t("To: {x}. By email or Telegram, and it stays in the project's Alerts.", x=", ".join(nom.get(x, x) for x in _us)),
                    {"project_id": str(prj.get("ID", "")), "message": txt})


# ⚠️ Al confirmar, todo se VUELVE a mirar: otro pudo decidir antes, o la cuadrilla cambió.
def _confirmar_ausencia(d, ctx) -> tuple:
    from core import ausencias_ui as AUI
    _ausencia_pendiente(d, ctx)
    return AUI.decidir(ctx["grupo"], d.get("absence_id"), bool(d.get("approve")), ctx["usuario"], d.get("note", ""))


def _confirmar_fichaje(d, ctx) -> tuple:
    from core import correcciones_ui as CUI
    _correccion_pendiente(d, ctx)
    if d.get("action") not in ("aprobar", "revertir"):
        return False, t("This action is not recognised.")
    return CUI.hacer({"cid": d.get("time_fix_id"), "accion": d.get("action"), "nota": d.get("note", "")},
                     ctx["grupo"], ctx["usuario"])


def _confirmar_cierre(d, ctx) -> tuple:
    from core import alerts as AL
    _aviso_abierto(d, ctx)
    return AL.resolve_alert(d.get("alert_id"), ctx["usuario"], gestor=True, nota=d.get("note", ""))


def _confirmar_asignacion(d, ctx) -> tuple:
    """Lo que hace **Save changes** con alguien nuevo: asignarlo, avisarle y llenar su tablero (`_autoagenda`)."""
    from core import notify, projects as P, roster as R
    prj = _obra(d, ctx)
    u, quien = _persona_de_campo({"person": d.get("user")}, ctx)
    pid, nombre = str(prj.get("ID", "")), str(prj.get("Name", ""))
    if u in _logins(prj):
        return False, t("{who} is already assigned to {o}.", who=quien, o=nombre)
    ok, _n = P.add_field_user(pid, u)
    if not ok:
        return False, t("That could not be saved. Try again in a minute.")
    partes = [t("{who} assigned to {o}.", who=quien, o=nombre)]
    try:
        if not notify.any_channel_configured():
            partes.append(t("No notification channels are configured, so nobody was told."))
        else:
            rr = notify.notify_assignment(u, prj)
            partes.append(t("They were told.") if rr.get("email") or rr.get("telegram")
                          else t("They could not be told: check their email in Planning → Workers."))
    except Exception as e:
        logger.warning("chat_tools: aviso de la asignación: %r", e)
        partes.append(t("They could not be told."))
    dias, por = _dias_del_tablero(prj, ctx["grupo"])
    if por == "pasado":
        partes.append(t("The project's end date has passed: nothing was planned on the board."))
    if dias:
        try:
            r = R.autopoblar_proyecto(ctx["grupo"], pid, [u], dias[0].isoformat(), dias[1].isoformat())
            if r.get("error"):               # v777 · PRA-09: decía «0 day(s) assigned»
                raise R.SinTablero()
            partes.append(t("Planner: {n} day(s) assigned.", n=r["llenadas"])
                          + (" " + t("{n} day(s) already taken were left alone.", n=r["ocupadas"]) if r["ocupadas"] else ""))
        except Exception as e:
            logger.warning("chat_tools: tablero de la asignación: %r", e)
            partes.append(t("The planner could not be filled: plan them in Planning → Panel."))
    return True, " ".join(partes)


def _confirmar_aviso_cuadrilla(d, ctx) -> tuple:
    from core import alerts as AL
    prj = _obra(d, ctx)
    _us = _logins(prj)                       # la cuadrilla de AHORA, no la de cuando se preparó
    if not _us:
        return False, t("Nobody is assigned to {o} now.", o=prj.get("Name", ""))
    ok, r = AL.notify_change(str(prj.get("ID", "")), ctx["grupo"], d.get("message"), ctx["usuario"], _us, str(prj.get("Name", "")))
    return ((True, t("Sent to {n} person(s) on {o}, and left in its Alerts ({a}).", n=len(_us), o=prj.get("Name", ""), a=r))
            if ok else (False, str(r)))


def _confirmar_cambio_tablero(d, ctx) -> tuple:
    """v678 · H10: se VUELVE a mirar todo (la persona, las obras y el tablero de ahora) y se escribe."""
    from core import projects as P, roster as R
    u, quien = _persona_de_campo({"person": d.get("user")}, ctx)
    pid, a_pid = str(d.get("project_id") or ""), str(d.get("move_to_project_id") or "")
    if pid:
        _obra({"project_id": pid}, ctx)
    dest = _obra({"project_id": a_pid}, ctx) if a_pid else {}
    if dest and (P.es_completada(dest) or str(dest.get("Status", "")) in ("Cancelled", "On hold", "Archived")):
        return False, t("{o} is not running any more: nothing was changed.", o=dest.get("Name", a_pid))
    ok, res = R.cambiar_dias(ctx["grupo"], u, d.get("from"), d.get("to"), pid, a_pid, aplicar=True)
    if not ok:
        return False, str(res)
    _n = len([x for x in res if not x["ausente"]])
    if not _n:
        return False, t("{who}'s board no longer has those days: nothing was changed.", who=quien)
    _sin_acceso = ""
    if a_pid and u not in _logins(dest):
        # ⚠️ v742 · si no queda en su cuenta, la respuesta lo DICE (no la verá en My projects)
        try:
            _oka = P.add_field_user(a_pid, u)[0]
        except Exception as e:
            logger.warning("chat_tools: asignar al mover el tablero: %r", e)
            _oka = False
        if not _oka:
            _sin_acceso = " " + t("But the project was not added to {who}'s account: they will not see it in My "
                                  "projects until the office assigns them in its Data.", who=quien)
    return True, ((t("{who}: {n} day(s) moved to {o}.", who=quien, n=_n, o=dest.get("Name", a_pid)) if a_pid else
                   t("{who}: {n} day(s) freed on the board.", who=quien, n=_n)) + _sin_acceso)


_CONFIRMAR_OFICINA = {"ausencia_decidir": _confirmar_ausencia, "fichaje_decidir": _confirmar_fichaje,
                      "aviso_cerrar": _confirmar_cierre, "asignar": _confirmar_asignacion,
                      "aviso_cuadrilla": _confirmar_aviso_cuadrilla,
                      "tablero": _confirmar_cambio_tablero}          # v678 · H10


def _belting_caso2(entrada, ctx) -> dict:
    """v738 · Belting caso II (el contrapeso ARRIBA, la cabina abajo), decidido el 08/12: el asistente también lo calcula.
    DTFFLCWS = [HSG − (HSS2 + HP)] − [E + HGP] ± DCSFFLP, con la MISMA cuenta que la pantalla (`belting.compute_caso2` y
    la tabla de E, `belting.elongacion`). Solo lectura: no guarda nada. Del plano de la obra salen HSG, HSS2, HP, HGP, su
    tolerancia y HQ; lo que diga la persona MANDA. Lo medido en obra (el sill de la cabina) no está en ningún plano: sin
    él no se calcula, se dice qué falta."""
    from core import belting as BL
    e_in = entrada or {}
    plano = {}
    if str(e_in.get("project_id", "")).strip():
        prj = _obra(e_in, ctx)                              # ⚠️ solo una obra suya (o de su empresa, la oficina)
        try:
            plano = json.loads(prj.get("DrawingJSON") or "{}") or {}
        except Exception:
            plano = {}
    fuente = {}

    def _val(k_in, k_plano):
        for v, de in ((e_in.get(k_in), "given"), (plano.get(k_plano) if k_plano else None, "drawing")):
            if v not in (None, ""):
                try:
                    fuente[k_in] = de
                    return float(v)
                except (TypeError, ValueError):
                    pass
        return None
    hsg, hss2, hp = _val("hsg_mm", "hsg"), _val("hss2_mm", "hss2"), _val("hp_mm", "hp")
    hgp, tol, hq = _val("hgp_mm", "hgp"), _val("hgp_tolerance_mm", "hgp_tol"), _val("hq_mm", "hq")
    e_mano = _val("e_mm", None)
    falta = [k for k, v in (("hsg_mm", hsg), ("hss2_mm", hss2), ("hp_mm", hp), ("hgp_mm", hgp), ("hq_mm", hq))
             if v is None or v <= 0]
    if hq and 0 < hq < 1000:
        falta.append("hq_mm in millimetres (%s looks like metres)" % BL.mm_txt(hq))
    e_tab, tope = BL.elongacion(hq) if hq and hq >= 1000 else (None, None)
    if e_mano is not None and e_mano > 0:
        e, por_que = e_mano, "given by the person"
    elif e_tab is not None:
        e, por_que = e_tab, "HQ %.3f m ≤ %s m in Schindler's table (STM installation, preparation)" % (hq / 1000, tope)
    else:
        e, por_que = None, ""
        if hq and hq > BL.HQ_MAX_TABLA_M * 1000:
            falta.append("e_mm: HQ is over the %s m of Schindler's table, so E (the STM elongation) is given by hand"
                         % BL.HQ_MAX_TABLA_M)
    _pos = {"above": "Above", "level": "Level", "below": "Below"}
    lifts = []
    for i, x in enumerate(e_in.get("lifts") or []):
        p = _pos.get(str((x or {}).get("position", "")).strip().lower())
        v = abs(_num((x or {}).get("dcsfflp_mm")))         # «below 12» o «−12»: la misma medida
        if p is None:
            falta.append("lift %d: where the car sill is (above, level or below the pit landing sill)" % (i + 1))
        elif p != "Level" and v <= 0:
            falta.append("lift %d: dcsfflp_mm, measured on site" % (i + 1))
        lifts.append((p, v))
    if not lifts:
        falta.append("lifts: for each lift, where the car sill is against the FFL of the pit landing sill (above, "
                     "level or below) and that distance (DCSFFLP), measured on site")
    if BL.tolerancia_mal(hgp, tol):                       # v776 · HER-11: la misma parada que la pantalla
        falta.append("hgp_tolerance_mm: it must be smaller than the HGP (%s on %s leaves a minimum HGP of %s mm)"
                     % (BL.mm_txt(tol), BL.mm_txt(hgp), BL.mm_txt(hgp - tol)))
    datos = {"HSG": hsg, "HSS2": hss2, "HP": hp, "HGP": hgp, "HGP_tolerance_minus": tol or 0.0, "HQ": hq}
    entradas = {k: {"mm": v, "from": fuente.get(c, "missing")} for (k, v), c in
                zip(datos.items(), ("hsg_mm", "hss2_mm", "hp_mm", "hgp_mm", "hgp_tolerance_mm", "hq_mm"))}
    base = {"case": "Belting case II: counterweight at the top, car at the bottom",
            "formula": "DTFFLCWS = [HSG − (HSS2 + HP)] − [E + HGP] ± DCSFFLP", "inputs": entradas}
    if falta:
        base.update({"missing": falta, "calculated": False,
                     "how_to_read": "Nothing was calculated: ask the person for what is missing (the car sill is "
                                    "measured on site, never on a drawing). Do not guess a value."})
        return base
    r = BL.compute_caso2(hsg, hss2, hp, hgp, tol or 0.0, e, lifts)
    base.update({
        "calculated": True, "E": {"mm": e, "why": por_que}, "buffer_total_mm": r["buf"], "B_mm": r["b"],
        "A_before_DCSFFLP_mm": r["a"],
        "per_lift": [dict({"lift": f["elevador"], "car_sill": ("level" if f["pos"] == "Level" else
                                                               "%s %s" % (BL.mm_txt(f["dcs"]), f["pos"].lower())),
                           "DTFFLCWS_mm": f["dtf"]},
                          **({"with_HGP_at_its_minimum_mm": f["dtf_tol"]} if r["tol"] > 0 else {}))
                     for f in r["filas"]],
        "how_to_read": "DTFFLCWS = how far BELOW the FFL of the top floor to set the counterweight striker before "
                       "installing the STMs, with the car at the bottom. B = pit FFL to the top of the CW buffer; A = "
                       "B − (E + HGP). Car sill above the pit landing sill: + DCSFFLP; below: −; level: 0. With an HGP "
                       "tolerance (like −30/0) HGP can be lower, so the striker may go down to the "
                       "with_HGP_at_its_minimum value. Nothing is saved: the person saves it from Tools → Belting → "
                       "Case II."})
    if r["tol"] > 0:
        base["A_with_HGP_at_its_minimum_mm"] = r["a_tol"]
    _neg = BL.por_encima(r)
    if _neg:                                              # v776 · HER-11: un resultado ≤ 0 salía como una cota más
        base["warning"] = ("DTFFLCWS is 0 or less on lift %s: the striker would be at or ABOVE the top FFL, so it is not a value to "
                           "use. Say so first and tell them to check HSG, HSS2, HP and HGP against the drawing."
                           % ", ".join(str(i + 1) for i in _neg))
    return base


_BELTING2 = {
    "name": "calc_belting_case2", "fn": _belting_caso2,
    "input_schema": {"type": "object", "additionalProperties": False, "properties": {
        "project_id": {"type": "string", "description": "Optional. The project ID, like PRJ-0027: HSG, HSS2, HP, HGP, "
                                                        "its tolerance and HQ come from its drawing."},
        "hsg_mm": {"type": "number", "description": "Pit depth HSG, only if the person gives it."},
        "hss2_mm": {"type": "number", "description": "CW buffer pedestal HSS2, only if the person gives it."},
        "hp_mm": {"type": "number", "description": "CW buffer fully extended HP, only if the person gives it."},
        "hgp_mm": {"type": "number", "description": "HGP, the CW buffer clearance, only if the person gives it."},
        "hgp_tolerance_mm": {"type": "number", "description": "The minus tolerance of HGP (30 for «250 −30/0»)."},
        "hq_mm": {"type": "number", "description": "Travel height HQ in millimetres, only if the person gives it."},
        "e_mm": {"type": "number", "description": "STM elongation E, only if the person gives it (needed over 150 m)."},
        "lifts": {"type": "array", "description": "One per lift, as the person measured it on site.",
                  "items": {"type": "object", "additionalProperties": False, "required": ["position"],
                            "properties": {"position": {"type": "string", "enum": ["above", "level", "below"],
                                                        "description": "The car sill against the pit landing sill."},
                                           "dcsfflp_mm": {"type": "number", "description": "That distance, in mm."}}}}}},
    "description": "Belting Case II (counterweight at the top, car at the bottom): works out DTFFLCWS, how far below the "
                   "FFL of the top floor to set the counterweight striker before installing the STMs, per lift. Read "
                   "only, it saves nothing. It takes the drawing values from the project; what the person says "
                   "overrides them. It needs, per lift, where the car sill is against the pit landing sill and that "
                   "distance, measured on site: ask for it if they have not said. Call it when they ask where to set "
                   "the counterweight or its striker for belting with the counterweight on top."}


_SIN_ENTRADA = {"type": "object", "properties": {}, "additionalProperties": False}
_POR_OBRA = {"type": "object", "additionalProperties": False, "required": ["project_id"],
             "properties": {"project_id": {"type": "string", "description": "The project ID, like PRJ-0027."}}}

LECTURA = [
    {"name": "get_my_day", "input_schema": _SIN_ENTRADA, "fn": _mi_dia,
     "description": "What this person has today: date and time, whether they are clocked in and where, what is planned "
                    "for them, and for each of today's projects and jobs whether the Pre-Start and the false car check are done or "
                    "need their signature, plus credentials expiring soon. Each job says whether it is planned for them "
                    "or they are only clocked in there: never call a job planned just because they clocked in. Call it "
                    "first for anything about today, such as «what do I have to do?», «what's missing?» or «where am I working?»."},
    # v678 · H14 del ciclo 3: su plan de otro día
    {"name": "get_my_plan", "fn": _mi_plan,
     "input_schema": {"type": "object", "additionalProperties": False, "required": ["date"],
                      "properties": {"date": {"type": "string", "description": "YYYY-MM-DD."},
                                     "to": {"type": "string", "description": "YYYY-MM-DD, optional: up to 6 days after "
                                            "date, for a stretch of days or a whole week."}}},
     "description": "What is planned for this person on another day, or on a few days (up to a week): the projects and jobs on their "
                    "board with times and notes, and any absence or day off. Only their own board, read only. Call it for "
                    "«where am I on Monday?», «what do I have next week?» or anything about a day that is not today."},
    {"name": "get_my_jobs", "input_schema": _SIN_ENTRADA, "fn": _mis_trabajos,
     "description": "The projects this person is assigned to, with ID, location, status, progress and instructions. Call it "
                    "when they ask about their projects or name one, to find its project_id."},
    {"name": "get_job_details", "input_schema": _POR_OBRA, "fn": _detalle_obra,
     "description": "One of their projects in detail: stages and what is left in the next one, open To-do tasks, open "
                    "alerts, documents they can see and the latest daily logs. Call it for anything about how a project "
                    "is going or what comes next on it."},
    {"name": "get_my_absences", "input_schema": _SIN_ENTRADA, "fn": _mis_ausencias,
     "description": "Their leave balance by type and their latest requests with status. Call it for anything about "
                    "days left, annual leave, sick leave or a request they made."},
    {"name": "get_my_credentials", "input_schema": _SIN_ENTRADA, "fn": _mis_credenciales,
     "description": "Their credentials and tickets with expiry date and status. Call it for anything about their "
                    "cards, tickets or licences."},
    # v692 · ciclo 5, H20
    {"name": "get_my_equipment", "input_schema": _SIN_ENTRADA, "fn": _mi_equipo,
     "description": "Company equipment signed out to this person or in their custody: what it is, where it is and when "
                    "it is due back, plus what they told the office about an asset that is still waiting. Read only. "
                    "Call it for anything about tools, hoists or equipment they have or have to return."},
    _BELTING2,                                                  # v738 · el belting caso II (solo lectura)
]
_ID_OBRA = {"type": "string", "description": "The project ID, like PRJ-0027."}
DIRECTAS = [
    {"name": "add_todo", "fn": _apuntar_tarea,
     "input_schema": {"type": "object", "additionalProperties": False, "required": ["project_id", "text"],
                      "properties": {"project_id": _ID_OBRA, "text": {"type": "string", "description": "One line."}}},
     "description": "Add a task to a project's To-do list, straight away and with no confirmation. Call it when the person "
                    "asks you to add a task to a project. Not for things they only want you to remember."},
    {"name": "mark_todo", "fn": _marcar_tarea,
     "input_schema": {"type": "object", "additionalProperties": False, "required": ["project_id", "task_id"],
                      "properties": {"project_id": _ID_OBRA,
                                     "task_id": {"type": "string", "description": "Like TSK-0012, from get_job_details."},
                                     "done": {"type": "boolean", "description": "False to reopen it. Defaults to true."}}},
     "description": "Mark a To-do task as done, or reopen it, straight away and with no confirmation. Call it when the "
                    "person says a task is done or asks to reopen it."},
]
PREPARAR = [
    {"name": "prepare_daily_log", "fn": _preparar_parte,
     "input_schema": {"type": "object", "additionalProperties": False, "required": ["project_id", "text"],
                      "properties": {"project_id": _ID_OBRA, "text": {"type": "string", "description": "What they said they did, in their own words."},
                                     "date": {"type": "string", "description": "YYYY-MM-DD, only if it is not for today."}}},
     "description": "Prepare the person's daily log for a project. It shows them a card to confirm and saves nothing yet. Call "
                    "it when they tell you what they did and ask you to write it up. Add nothing they did not say. Once it is "
                    "saved, the app reads it and may offer a second card to credit what it clearly says."},
    {"name": "prepare_office_alert", "fn": _preparar_aviso,
     "input_schema": {"type": "object", "additionalProperties": False, "required": ["project_id", "message"],
                      "properties": {"project_id": _ID_OBRA, "message": {"type": "string", "description": "The problem, clear and short."}}},
     "description": "Prepare an alert to the office about a problem on a project. It shows them a card to confirm and sends "
                    "nothing yet. Call it when they ask you to tell the office about a problem."},
    {"name": "prepare_absence", "fn": _preparar_ausencia,
     "input_schema": {"type": "object", "additionalProperties": False, "required": ["type", "from"],
                      "properties": {"type": {"type": "string", "enum": ["annual_leave", "day_off", "sick_leave"]},
                                     "from": {"type": "string", "description": "YYYY-MM-DD."},
                                     "to": {"type": "string", "description": "YYYY-MM-DD. Defaults to the same day."},
                                     "reason": {"type": "string"},
                                     "include_weekends": {"type": "boolean", "description": "Only if those days are worked."}}},
     "description": "Prepare a day off, annual leave or sick leave. It checks the dates and the balance and shows them a "
                    "card to confirm, and records nothing yet. Call it when they ask for time off or say they are sick."},
]
TODAS = LECTURA + DIRECTAS + PREPARAR
_DETALLE = next(h for h in LECTURA if h["name"] == "get_job_details")
def _resultados_de(fila) -> dict:
    """El bloque `resultados` de un cálculo guardado (o el dato entero, en las filas viejas)."""
    from core import toolruns as TR
    d = TR.datos_de(fila)
    return d.get("resultados", d) if isinstance(d, dict) else {}


def _calculos(entrada, ctx) -> dict:
    """v683 · H15 del ciclo 4: lo que dieron el Survey y las herramientas técnicas de UNA obra. El Management assistant
    contestaba «I can't give you the numbers. The job data only lists the saved files» y mandaba a abrir cada PDF (ni
    veía el corte de riel de −290 mm). Solo lectura: el Survey se RECALCULA de lo guardado con la misma cadena que la
    pantalla (`survey_calc.recalcular`) y los mismos hechos que el informe del cliente (`interpretation.hechos`); de
    cada herramienta, su último cálculo guardado."""
    from core import interpretation as I, projects as P, survey_calc as SC, toolruns as TR
    prj = _obra(entrada, ctx)
    pid = str(prj.get("ID", ""))
    runs = TR.list_for(pid)                                     # del más reciente al más antiguo
    out = {"project_id": pid, "name": prj.get("Name", "")}
    full = P.get_project_full(pid) or {}
    _par, _mat = full.get("params") or {}, full.get("matriz") or []
    _sv = next((r for r in runs if str(r.get("Tool", "")) == "survey"), None)
    if not _par or not _mat:
        out["survey"] = None
    else:
        rc = SC.recalcular(_par, _mat)
        if not rc:
            out["survey"] = {"note": "A survey is saved, but with its data there is no valid solution: open it in the "
                                     "Survey to see why."}
        else:
            b, lim = rc["best"], rc["limits"]
            f = I.hechos({"limits": lim, "analysis": lim, "optimizer_result": {"best": b}}, rc["all_params"])
            s = f.get("solution") or {}
            pl = rc.get("plumb") or {}
            out["survey"] = {
                "saved_on": dmy(str(_sv.get("Date", ""))[:10]) if _sv else "",
                # v775 · SUR-10: la que eligió el ingeniero; si ya no sale, se dice
                **({"note": "The solution the engineer had chosen is no longer among the best ones with these data: this is the "
                            "recommended one. Say so."} if rc.get("sol_perdida") else {}),
                "case": f.get("case"),
                "lateral_shift": s.get("lateral_shift"), "front_back_shift": s.get("front_back_shift"),
                "values_out_of_limit": s.get("values_out_of_limit"),
                "still_out_of_limit": s.get("still_out_of_limit"),
                "opening_cuts": f.get("cuts"),
                "limiting_wall": s.get("limiting_wall"),
                "plumb_lines": ({"left_real_wall_to_left_plumb_di_mm": round(_num((pl.get("verif") or {}).get("plomo_izq_pared_izq")), 2),
                                 "right_plumb_to_right_real_wall_dd_mm": round(_num((pl.get("verif") or {}).get("plomo_der_pared_der")), 2),
                                 "between_plumbs_dbp_mm": round(_num(pl.get("dbp")), 2),
                                 "check": "di + DBP + dd = BSR %g" % round(_num(pl.get("bsr")), 2)} if pl else None)}
    herr = {}
    for r in runs:                                              # el último de cada herramienta
        k = str(r.get("Tool", ""))
        if k == "survey" or k in herr:
            continue
        res, fila = _resultados_de(r), {"saved_on": dmy(str(r.get("Date", ""))[:10]), "summary": r.get("Summary", "")}
        if k == "plomada":
            fila.update({"template": res.get("plantilla"), "per_lift": res.get("elevadores")})
        elif k == "rieles":
            _ev = res.get("elevadores") or []
            _cuts = _ev if isinstance(_ev, list) else []
            fila["per_lift"] = _cuts
            fila["negative_values"] = [
                {"lift": i + 1, "rail": c[3:], "mm": _num(x.get(c))}
                for i, x in enumerate(_cuts) if isinstance(x, dict)
                for c in ("CutRZ", "CutRO", "CutRF", "CutRB", "CutRC", "CutRCW") if _num(x.get(c)) < 0]
        elif k == "buffers":
            # v752 · D2/D4: de cabina o de contrapeso, estándar o hidráulico, y lo que hay que hacer con cada uno
            from core import buffer_cut as _BC
            _s, _m = _BC.siglas(res)
            fila.update({"buffer": "counterweight" if _BC.es_contrapeso(res) else "car",
                         "type": "hydraulic (never cut: shims under it)" if _BC.es_hidraulico(res) else "standard",
                         _s: res.get("HKP"),
                         "per_buffer": [{"buffer": b.get("n"), _m: b.get("HKPR"), "difference_mm": b.get("CutBuffer"),
                                         "what_to_do": _BC.que_hacer(b, res)} for b in (res.get("buffers") or [])
                                        if isinstance(b, dict)]})
        elif k == "belting":
            fila.update({"HGP": res.get("hgp"), "HQ": res.get("hq"), "per_lift": res.get("results")})
            if res.get("caso") == 2:                            # v738 · el caso II: otra cuenta, otros datos
                fila.update({"case": "II (counterweight at the top)", "HSG": res.get("hsg"), "HSS2": res.get("hss2"),
                             "HP": res.get("hp"), "HGP_tolerance_minus": res.get("hgp_tol"), "E": res.get("e"),
                             "B": res.get("b"), "A_before_DCSFFLP": res.get("a")})
        herr[k] = fila
    out["site_tools"] = {TR.HERRAMIENTAS.get(k, k): v for k, v in herr.items()}
    out["how_to_read"] = (
        "survey = the solution saved on this project, recalculated now: the shifts, what stays out of limit, the landing door "
        "openings to cut (a limiting wall is NEVER cut) and the plumb line check. site_tools = the LATEST saved "
        "calculation of each tool on this project. Rail cutting: in Case 2 (CutRZ, CutRO, CutRF, CutRB) each number is the LENGTH the top rail "
        "must have after cutting, NEVER what to take off; a negative one means the second-to-last rail already passes the design "
        "end, so no rail goes on top (check the measurement and the sub-case). In Case 1 (CutRC, CutRCW) negative = trim that much, "
        "positive = add it. Buffers: "
        "what_to_do says it per buffer. A standard buffer is cut by the difference; a negative difference means it is "
        "already below the drawing's value (nothing to cut, check on site). A hydraulic buffer is NEVER cut: the difference "
        "is mm of shims to remove under it (positive) or add (negative). HKP/HKPR = car buffer, HGP/HGPR = counterweight. "
        "Belting: positive DSTS = below the top floor level, negative = above it. Nothing saved = null. "
        # v738 · el caso II del belting
        "Belting case II (case = II): DTFFLCWS per lift = how far below the top floor level to set the counterweight "
        "striker, with the car at the bottom. "
        # v684 · leyó «within_its_limit: false» como «el muro sigue fuera» y contó los buffers como ascensores
        "limiting_wall: how_it_is_handled says how the solution clears it; needs_attention false = nothing to check "
        "about the wall. Buffer cutting lists buffers (a pit can have more than one per lift), not lifts.")
    return out


LECTURA_OFICINA = [
    {"name": "get_portfolio", "fn": _cartera,
     "input_schema": {"type": "object", "additionalProperties": False,
                      "properties": {"include_finished": {"type": "boolean", "description": "Also finished and cancelled projects."}}},
     "description": "All the company's projects: status, progress, finish date, who is assigned, hours, days late and open alerts. "
                    "Call it first for anything about the projects as a whole: which is furthest behind, who is on what, how many are running."},
    _DETALLE,
    {"name": "get_team", "fn": _equipo,
     "input_schema": {"type": "object", "additionalProperties": False,
                      "properties": {"date": {"type": "string", "description": "YYYY-MM-DD. Defaults to today."},
                                     "to": {"type": "string", "description": "YYYY-MM-DD, optional: up to 6 days after date, "
                                            "for a stretch of days or a whole week (Monday to Sunday)."}}},
     "description": "The team on a day or up to a week: the whole field staff by name, who is clocked in now and where (today "
                    "only), who is planned on what each day, who is absent, the running projects with nobody planned that week "
                    "and the head installers with no day on their project, and credentials expiring. Call it for anything about "
                    "people or the board: who is working, who is off, who is free, what is planned this week."},
    {"name": "get_inbox", "fn": _bandejas, "input_schema": _SIN_ENTRADA,
     "description": "What is waiting for the office: absences to approve, time fixes to review, sick days over balance to decide, open "
                    "alerts, daily logs their author has not reviewed in 2 days, days worked with no Pre-Start or false car check, "
                    "and what came from the WhatsApp work chats (proposals to confirm, builder questions with no answer, "
                    "commitments with a date). Call it for anything about what is pending."},
    {"name": "get_money", "fn": _dinero,
     "input_schema": {"type": "object", "additionalProperties": False,
                      "properties": {"project_id": {"type": "string", "description": "One project, like PRJ-0027, or a job (delivery,"
                                                                                    " cages…), like JOB-0003. Without it, the whole company."},
                                     "from": {"type": "string", "description": "YYYY-MM-DD. Defaults to the 1st of this month."},
                                     "to": {"type": "string", "description": "YYYY-MM-DD. Defaults to today."}}},
     "description": "The money. For one project or job: budget, spent, materials, labour, estimated profit, what was invoiced (and each invoice with "
                    "its status and what was collected) and what is pending to invoice. For the company: profit and loss for a period, "
                    "jobs by profit, the standalone service jobs (JOB-####: price, cost, profit) apart, over budget, pending to invoice, "
                    "open invoices, and invoiced, collected, to collect and overdue by client (all time). A job's cost includes its "
                    "JOB-#### jobs. Call it for anything about costs, budget, invoices, payments or margin."},
    # v692 · ciclo 5, H20: «I can't see either of those» a cotizaciones e inventario
    {"name": "get_quotes", "fn": _cotizaciones,
     "input_schema": {"type": "object", "additionalProperties": False,
                      "properties": {"client": {"type": "string", "description": "Optional: part of a client's name."}}},
     "description": "The company's quotes by deal (a quote number with its versions): what is out with clients awaiting a "
                    "reply and how long each is still valid, which ones to chase now, what was won (with its project or job) and lost "
                    "(with the reason), drafts, and the totals of Finance → Quotes. Read only. Call it for anything about "
                    "quotes, offers, sales or what to follow up with a client."},
    {"name": "get_assets", "fn": _activos,
     "input_schema": {"type": "object", "additionalProperties": False,
                      "properties": {"asset": {"type": "string", "description": "Optional: an asset ID like ACT-0006 or "
                                                                                 "part of its name."},
                                     "person": {"type": "string", "description": "Optional: a person's name or login, "
                                                                                  "for the equipment they have."}}},
     "description": "The company's equipment (Inventory): what is out of the store, where and with whom, when it is due "
                    "back and what is late, service overdue, under maintenance, and what the field said about an asset "
                    "(has it, returned it, a problem) that is waiting for the office. Read only. Call it for anything "
                    "about tools, hoists, equipment or the inventory."},
    {"name": "get_calculations", "fn": _calculos, "input_schema": _POR_OBRA,
     "description": "What the lift survey and the site tools gave on one project (read only): the survey's shifts, what stays "
                    "out of limit, the landing door openings to cut, the limiting wall and the plumb line check; and the "
                    "latest plumb lines, rail cutting (negative values flagged), buffer cutting and belting results. Call it "
                    "for anything about a project's survey, setting out, plumb lines or cuts."},
    _BELTING2,                                                  # v738 · el belting caso II (solo lectura)
]
_NOTA = {"type": "string", "description": "Optional. A short note the person sees."}
PREPARAR_OFICINA = [
    {"name": "prepare_absence_decision", "fn": _preparar_decision_ausencia,
     "input_schema": {"type": "object", "additionalProperties": False, "required": ["absence_id", "decision"],
                      "properties": {"absence_id": {"type": "string", "description": "Like AUS-0003, from get_inbox."},
                                     "decision": {"type": "string", "enum": ["approve", "reject"]}, "note": _NOTA}},
     "description": "Prepare approving or rejecting an absence request that is waiting. It shows them a card with the balance left "
                    "and the projects and jobs it frees on the board, and decides nothing yet; on Confirm the person is told. Call it when they "
                    "ask you to approve or reject a request."},
    {"name": "prepare_time_fix_decision", "fn": _preparar_decision_fichaje,
     "input_schema": {"type": "object", "additionalProperties": False, "required": ["time_fix_id", "decision"],
                      "properties": {"time_fix_id": {"type": "string", "description": "Like COR-0002, from get_inbox."},
                                     "decision": {"type": "string", "enum": ["approve", "revert"],
                                                  "description": "revert puts back the original time: it is how a time fix is rejected."},
                                     "note": _NOTA}},
     "description": "Prepare approving or reverting a time fix that is waiting for review. The new time is already applied: approving "
                    "keeps it, reverting puts back the old one. It shows them a card and changes nothing yet. Call it when they ask "
                    "you to approve, reject or revert a time fix."},
    {"name": "prepare_close_alert", "fn": _preparar_cierre_aviso,
     "input_schema": {"type": "object", "additionalProperties": False, "required": ["alert_id"],
                      "properties": {"alert_id": {"type": "string", "description": "Like ALR-0004, from get_inbox."},
                                     "note": {"type": "string", "description": "What was done and who checked it, in their "
                                              "words. Required for a safety alert (near miss, Pre-Start NO, false car X): "
                                              "ask them first, never make it up."}}},
     "description": "Prepare marking an open alert as resolved. It shows them a card and closes nothing yet. Call it when they ask "
                    "you to close or resolve an alert."},
    {"name": "prepare_assignment", "fn": _preparar_asignacion,
     "input_schema": {"type": "object", "additionalProperties": False, "required": ["project_id", "person"],
                      "properties": {"project_id": _ID_OBRA,
                                     "person": {"type": "string", "description": "A field person's name, as the app shows it."}}},
     "description": "Prepare assigning a field person to a project. It shows them a card with the same warnings as the screen (absences, "
                    "certificates, other projects, contact details) and assigns nothing yet. On Confirm the person is told and the "
                    "planner fills their free weekdays from today to the project's end. Call it when they ask you to put someone on a "
                    "project, with the person as they said it: if it matches nobody, or more than one, it tells you who to choose from."},
    # v678 · H10 del ciclo 3
    {"name": "prepare_board_change", "fn": _preparar_cambio_tablero,
     "input_schema": {"type": "object", "additionalProperties": False, "required": ["person", "from"],
                      "properties": {"person": {"type": "string", "description": "A field person's name, as the app shows it."},
                                     "from": {"type": "string", "description": "YYYY-MM-DD, today or later."},
                                     "to": {"type": "string", "description": "YYYY-MM-DD, optional (up to a month after "
                                            "from). Defaults to the same day."},
                                     "project_id": {"type": "string", "description": "Optional: only their days on this project. "
                                                    "Without it, every project they have on those days."},
                                     "move_to_project_id": {"type": "string", "description": "Optional: put those days on "
                                                            "this project instead, with the same times. Without it, they are "
                                                            "removed from the board."}}},
     "description": "Prepare removing days from one field person's board, or moving them to another running project, from today "
                    "on. It shows them a card with every day that changes and changes nothing yet. Absences on the board are "
                    "never touched, and the past stays as it was planned. Call it when they ask you to take someone off a "
                    "project on some days, free someone's board, or move their days to another project."},
    {"name": "prepare_crew_notice", "fn": _preparar_aviso_cuadrilla,
     "input_schema": {"type": "object", "additionalProperties": False, "required": ["project_id", "message"],
                      "properties": {"project_id": _ID_OBRA,
                                     "message": {"type": "string", "description": "What to tell them, in the person's words."}}},
     "description": "Prepare a notice to everyone assigned to a project: on Confirm it goes by email or Telegram and stays in the project's "
                    "Alerts. It shows them a card and sends nothing yet. Call it when they ask you to tell a project's crew something."},
]
# v644 · Los tres niveles, como el campo: ver, To-do directo, y las cinco con tarjeta
OFICINA = LECTURA_OFICINA + DIRECTAS + PREPARAR_OFICINA
_POR_ROL = {"field": TODAS, "administrator": OFICINA}
# ⚠️ v644 · Lo que cada rol puede confirmar: `confirmar` lo mira antes de nada
_TARJETAS_DE = {"field": ("parte", "aviso", "ausencia", "credito"), "administrator": tuple(_CONFIRMAR_OFICINA)}


def definiciones(rol, usuario="") -> list:
    """Las herramientas de ese rol, sin nada interno. Sin persona identificada, ninguna; el propietario
    tampoco: va con su recorrido."""
    if not str(usuario or "").strip():
        return []
    return [{k: v for k, v in h.items() if k != "fn"} for h in _POR_ROL.get(rol, [])]


def ejecutar(nombre, entrada, ctx) -> tuple:
    """`(texto, es_error)`. ⚠️ `ctx` viene de la sesión; lo que dice el modelo solo es `entrada`. Un
    fallo vuelve al modelo como texto: mejor «no pude mirarlo» que una respuesta inventada."""
    # ⚠️ Las de SU rol: ofrecerlas no basta, un modelo puede pedir una que no se le ofreció
    _suyas = _POR_ROL.get((ctx or {}).get("rol", ""), [])
    h = next((x for x in _suyas if x["name"] == str(nombre)), None)
    if h is None:
        return f"Unknown tool: {nombre}. Available: {', '.join(x['name'] for x in _suyas)}.", True
    if not str((ctx or {}).get("usuario", "")).strip() or not str((ctx or {}).get("grupo", "")).strip():
        return "This person could not be identified.", True
    try:
        return json.dumps(h["fn"](entrada or {}, ctx), ensure_ascii=False, default=str), False
    except _Negado as e:
        return str(e), True
    except Exception as e:
        logger.warning("chat_tools.%s: %r", nombre, e)
        return "That could not be read right now. Say so; do not guess.", True
