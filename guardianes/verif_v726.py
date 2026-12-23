# -*- coding: utf-8 -*-
"""v726 · Los TRABAJOS que no son obra (entregas, jaulas, andamios…): decisiones D1–D4 y T1–T5 del usuario (02/12/2026).

  (1) ⚠️ el cerrojo (como v422 con las localizaciones): `list_projects` los OCULTA por defecto —la cartera, el avance,
      «behind schedule» y el SPI siguen siendo de obras (T5)— y los dan quienes los piden: el fichaje, el Pre-Start,
      las horas por ID, el tablero, el nombre del Home; en las DOS direcciones;
  (2) el ciclo de un trabajo (`core/jobs.py`): validar, crear (en el tablero si tiene día y cuadrilla), programar,
      desde el tablero, al fichar «In progress», «Done» con su constancia (D4), lo CIERRA la oficina (T4), pausa,
      cancelar (sale del tablero), archivar; sus días para el campo; el Pre-Start según su TIPO;
  (3) el tablero: `anadir_trabajo` AÑADE sin pisar (de lunes a viernes, y el fin de semana solo si empieza o acaba en
      él; desde hoy); copiar la semana no arrastra trabajos; el índice resuelve su nombre y el color de su tipo;
  (4) el fichaje: el Pre-Start para salir y su aviso, según el tipo;
  (5) la pantalla Projects → Jobs: cifras que filtran, la ficha con su línea de tiempo y las acciones de su estado
      (cerrar solo «Done»), el alta con el precio del catálogo (T3), los tipos, el cerrojo de empresa, un enlace viejo a
      la PRJ convertida (T1) y la tarjeta del campo (fichar, «Done»);
  (6) las piezas en su sitio: la sub-pestaña y su URL, `JobTypes` en el lote, el catálogo viejo (TRB) retirado del
      tablero (T2), la pestaña Costs de la obra con sus trabajos, «My jobs» del campo.
Sin red ni hoja real: todo sustituido.
"""
import ast
import html
import io
import json
import os
import sys
from datetime import date, datetime

RAIZ = os.path.join("C:" + os.sep, "Users", "diego", "P1", "survey_app")
os.chdir(RAIZ)
sys.path.insert(0, RAIZ)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

n_ok, fallos = 0, []


def chk(q, cond, det=""):
    global n_ok
    if cond:
        n_ok += 1
        print("   ok   %s" % q)
    else:
        fallos.append(q)
        print("   FALLO %s%s" % (q, ("  -> " + str(det)) if det else ""))


def sec(x):
    print("\n" + x)
    print("-" * 70)


def fuente(rel):
    return io.open(os.path.join(RAIZ, rel), encoding="utf-8").read()


def llamadas_con(rel, funcion, kw="incluir_trabajos"):
    """Las llamadas DENTRO de `funcion` (o del módulo si None) que pasan `kw=True` (trampa 4: por AST)."""
    arbol = ast.parse(fuente(rel))
    nodos = [arbol]
    if funcion:
        nodos = [n for n in ast.walk(arbol) if isinstance(n, ast.FunctionDef) and n.name == funcion]
    out = 0
    for raiz in nodos:
        for n in ast.walk(raiz):
            if isinstance(n, ast.Call):
                for k in n.keywords:
                    if k.arg == kw and isinstance(k.value, ast.Constant) and k.value.value is True:
                        out += 1
    return out, bool(nodos)


import streamlit as st                                              # noqa: E402
st.session_state["auth"] = {"usuario": "ofi", "nombre": "Ofi", "rol": "administrator", "grupo": "G"}
from core import clock, timeclock                                   # noqa: E402
from core import jobs as J                                          # noqa: E402
from core import projects as P                                      # noqa: E402
from core import roster as R                                        # noqa: E402

_REAL = {"lp": P.list_projects, "gp": P.get_project, "cp": P.create_project, "up": P.update_project,
         "rv": P._registros_visibles, "tipos": J._tipos, "at": R.anadir_trabajo, "lim": R.limpiar_proyecto,
         "today": clock.today, "now": clock.now, "ws": R._ws_roster, "inv": R._invalidate, "tr": R._trab_records}

# ── (1) el cerrojo ────────────────────────────────────────────────────────────
sec("1. El cerrojo: fuera por defecto, dentro donde se piden (las dos direcciones)")
FILAS0 = [{"ID": "PRJ-0001", "Group": "G", "Name": "Obra", "Type": "Installation", "Status": "In progress",
           "FieldAssigned": "ana"},
          {"ID": "PRJ-0002", "Group": "G", "Name": "Almacén", "Type": "Warehouse", "Status": "Open",
           "FieldAssigned": "ana"},
          {"ID": "JOB-0001", "Group": "G", "Name": "Deliver rails", "Type": "Delivery", "Status": "Scheduled",
           "FieldAssigned": "ana"}]
P._registros_visibles = lambda hoja, grupo: [dict(r) for r in FILAS0]
_ids = lambda xs: sorted(str(x.get("ID")) for x in xs)            # noqa: E731
chk("por defecto, la cartera NO ve el trabajo", _ids(P.list_projects("G")) == ["PRJ-0001"],
    _ids(P.list_projects("G")))
chk("…con `incluir_trabajos=True`, sí (y sin las internas si no se piden)",
    _ids(P.list_projects("G", incluir_trabajos=True)) == ["JOB-0001", "PRJ-0001"])
chk("…y con las dos llaves, todo", _ids(P.list_projects("G", incluir_internos=True, incluir_trabajos=True))
    == ["JOB-0001", "PRJ-0001", "PRJ-0002"])
chk("el campo: por defecto sus obras, sin el trabajo", _ids(P.list_projects_for_field("ana", "G")) == ["PRJ-0001"])
chk("…pidiéndolo, también su trabajo",
    "JOB-0001" in _ids(P.list_projects_for_field("ana", "G", incluir_trabajos=True)))
chk("`es_trabajo` acepta el dict y el ID suelto, y no confunde una PRJ",
    P.es_trabajo(FILAS0[2]) and P.es_trabajo("JOB-0007") and not P.es_trabajo("PRJ-0001")
    and not P.es_trabajo(""))
P._registros_visibles = _REAL["rv"]

# ⚠️ CADUCADO por v767 (a propósito): el Pre-Start usa la MISMA lista que Fichaje (Codex AI18/AIL02/AIL03), así que
# los trabajos le llegan de `timeclock_ui._proyectos_para`: se comprueba que `_projects_for` devuelve esa lista tal cual.
_ps_t = ast.parse(io.open(os.path.join(RAIZ, "core", "prestart_ui.py"), encoding="utf-8").read())
_ps_f = next(n for n in ast.walk(_ps_t) if isinstance(n, ast.FunctionDef) and n.name == "_projects_for")
_ps_r = [ast.unparse(n.value) for n in ast.walk(_ps_f) if isinstance(n, ast.Return)]
chk("el Pre-Start de un trabajo: `_projects_for` devuelve la lista de Fichaje tal cual",
    # v774 · al día (HOR-08): y la obra donde está fichado hoy
    _ps_r == ["con_la_fichada(timeclock_ui._proyectos_para(rol, usuario, grupo)[0], usuario, grupo)"], _ps_r)
for rel, fn, minimo, por in (("core/timeclock_ui.py", "_proyectos_para", 3, "dónde se ficha (campo, oficina, dueño)"),
                             ("core/projects.py", "project_hours_bulk", 1, "las horas por ID"),
                             ("core/roster.py", "trabajos_idx", 1, "el tablero resuelve su nombre"),
                             ("core/jobs.py", "list_jobs", 1, "la lista de trabajos")):
    n, hay = llamadas_con(rel, fn)
    chk("los PIDE %s (`%s`: %d)" % (por, fn, n), hay and n >= minimo, (hay, n))
n, _ = llamadas_con("core/operaciones_ui.py", None)
chk("el Home los pide UNA vez: el nombre por ID de Today's crew (la cartera del Home, no)", n == 1, n)
# ⚠️ CADUCADO por v727 (a propósito): Finance → Hours añade un día olvidado también a un trabajo
# (`dia_olvidado_section`): es la ÚNICA llamada de projects_ui que los pide; la cartera, el avance y el SPI, no.
_n_pu, _ = llamadas_con("core/projects_ui.py", None)
_n_do, _hay_do = llamadas_con("core/projects_ui.py", "dia_olvidado_section")
chk("⚠️ core/projects_ui.py los pide SOLO en el día olvidado de Hours (T5 para la cartera, el avance y el SPI)",
    _hay_do and _n_pu == 1 and _n_do == 1, (_n_pu, _n_do))
# v727 · y Finance → Expenses (expenses.py) los pide para el gasto de cada trabajo y para asignarle una compra; la
# regla T5 (cartera, avance, SPI) la siguen comprobando admin_digest y schedule
for rel in ("core/admin_digest.py", "core/schedule.py"):
    if os.path.exists(os.path.join(RAIZ, rel)):
        n, _ = llamadas_con(rel, None)
        chk("⚠️ %s NO los pide (la cartera, el avance, el SPI y el dinero son de obras: T5)" % rel, n == 0, n)
chk("los tipos de obra ya no ofrecen «Delivery» ni «Other» (son tipos de TRABAJO)",
    "Delivery" not in P.TIPOS and "Other" not in P.TIPOS and len(P.TIPOS) == 3, P.TIPOS)
chk("las columnas nuevas, al FINAL de Projects (una migración segura)",
    P.PROJECTS_HEADERS[-2:] == ["ParentID", "JobJSON"])

# ── (2) el ciclo de un trabajo ───────────────────────────────────────────────
sec("2. El ciclo de un trabajo (core/jobs.py)")
HOY = date(2026, 12, 2)                                            # miércoles
clock.today = lambda *a, **k: HOY
clock.now = lambda *a, **k: datetime(2026, 12, 2, 10, 30)
TIPOS = [{"ID": "JT-0001", "Group": "G", "Name": "Delivery", "Color": "#e67e22", "Mode": "project", "Certs": "",
          "Checklist": "Load list checked\nDocket signed", "ServiceID": "CAT-1", "PreStart": "NO", "Active": "SI"},
         {"ID": "JT-0002", "Group": "G", "Name": "Cages", "Color": "#9b59b6", "Mode": "standalone",
          "Certs": "Working at Heights", "Checklist": "Measure", "ServiceID": "", "PreStart": "SI", "Active": "SI"},
         {"ID": "JT-0009", "Group": "OTRA", "Name": "Delivery", "Color": "#000000", "Mode": "project", "Certs": "",
          "Checklist": "", "ServiceID": "", "PreStart": "NO", "Active": "SI"}]
J._tipos = lambda: [dict(x) for x in TIPOS]
FILAS = {"PRJ-0001": {"ID": "PRJ-0001", "Group": "G", "Name": "Bondi L2", "Type": "Installation",
                      "Status": "In progress", "Client": "Meridian", "ClientID": "CLI-1", "Location": "1 George St",
                      "Lat": "-33.8", "Lng": "151.2"},
         "PRJ-0099": {"ID": "PRJ-0099", "Group": "OTRA", "Name": "Ajena", "Type": "Installation",
                      "Status": "In progress"}}
ESCR, TABLERO, LIMPIO = [], [], []


def _lp(grupo=None, agrupacion_id=None, incluir_archivados=False, incluir_internos=False, incluir_trabajos=False):
    out = []
    for r in FILAS.values():
        if grupo is not None and r.get("Group") != grupo:
            continue
        if not incluir_archivados and r.get("Status") == "Archived":
            continue
        if not incluir_trabajos and P.es_trabajo(r):
            continue
        out.append(dict(r))
    return out


def _cp(grupo, nombre, **kw):
    n = 1 + sum(1 for k in FILAS if k.startswith(kw.get("prefijo_id", "PRJ-")))
    jid = "%s%04d" % (kw.get("prefijo_id", "PRJ-"), n)
    FILAS[jid] = {"ID": jid, "Group": grupo, "Name": nombre, "Client": kw.get("cliente", ""),
                  "ClientID": kw.get("cliente_id", ""), "Location": kw.get("ubicacion", ""),
                  "Lat": kw.get("lat", ""), "Lng": kw.get("lng", ""),
                  "FieldAssigned": ";".join(kw.get("campo_asignados") or []), "StartDate": kw.get("fecha_inicio", ""),
                  "EndDateEst": kw.get("fecha_fin_est", ""), "Status": kw.get("estado", ""), "ManualStatus": "",
                  "Type": kw.get("tipo", ""), "ParentID": kw.get("parent_id", ""), "JobJSON": kw.get("job_json", ""),
                  "RequiredCerts": kw.get("certs_req", ""), "Instructions": kw.get("instrucciones", "")}
    return True, jid


def _up(pid, campos):
    ESCR.append((pid, dict(campos)))
    FILAS[pid].update({k: str(v) for k, v in campos.items()})
    return True, "ok"


P.list_projects = _lp
P.get_project = lambda pid: dict(FILAS.get(str(pid), {}))
P.create_project = _cp
P.update_project = _up
QUITA = []
R.anadir_trabajo = lambda *a, **k: QUITA.append(k.get("quitar_desde")) or TABLERO.append(a) or {"anadidas": 1}
R.limpiar_proyecto = lambda *a, **k: LIMPIO.append((a, k))

chk("validar: un tipo de OTRA empresa no vale", J.valida("G", "JT-0009", "x") == J.t("Choose the type of job."))
chk("validar: sin decir qué es, no", "Say what" in J.valida("G", "JT-0001", "  "))
chk("validar: el fin antes del inicio, no", "end date" in J.valida("G", "JT-0001", "x", desde="2026-12-05",
                                                                    hasta="2026-12-04"))
chk("validar: «25:00» no es una hora", "HH:MM" in J.valida("G", "JT-0001", "x", h_ini="25:00", h_fin="10:00"))
chk("validar: una franja al revés, no", "ends before" in J.valida("G", "JT-0001", "x", h_ini="13:00", h_fin="09:00"))
chk("validar: una obra de OTRA empresa como «parte de», no",
    "project it belongs" in J.valida("G", "JT-0001", "x", parent_id="PRJ-0099"))
chk("validar: lo correcto pasa", J.valida("G", "JT-0001", "x", "PRJ-0001", "2026-12-02", "2026-12-02",
                                          "13:00", "16:00") == "")

ok, j1 = J.crear("G", "JT-0001", "Deliver rails", parent_id="PRJ-0001", desde=date(2026, 12, 3),
                 h_ini="13:00", h_fin="16:00", crew=["ana", "beto"], creado_por="ofi")
jb = FILAS.get(j1, {})
d1 = J.datos(jb)
chk("crear: un JOB-#### (no una PRJ)", ok and str(j1).startswith("JOB-"), j1)
chk("…con día y cuadrilla nace «Scheduled»", J.estado(jb) == J.PROGRAMADO, J.estado(jb))
chk("…y va al tablero de ESAS personas, ESE día, con su franja",
    TABLERO and TABLERO[-1] == ("G", j1, ["ana", "beto"], "2026-12-03", "2026-12-03", "13:00", "16:00"), TABLERO)
chk("…parte de una obra: su cliente y su dirección (y coordenadas) salen de ella",
    jb.get("Client") == "Meridian" and jb.get("Location") == "1 George St" and jb.get("Lat") == "-33.8"
    and jb.get("ParentID") == "PRJ-0001")
chk("…su tipo, su checklist (del tipo) y su franja, en JobJSON",
    d1.get("tipo_id") == "JT-0001" and d1.get("checklist") == ["Load list checked", "Docket signed"]
    and d1.get("franja") == ["13:00", "16:00"] and jb.get("Type") == "Delivery")
chk("…y su historia: creado y programado, con quién", [h["e"] for h in d1.get("historia", [])] == ["Created",
                                                                                                  "Scheduled"]
    and d1["historia"][0]["u"] == "ofi")
_n0 = len(TABLERO)
ok, j2 = J.crear("G", "JT-0002", "Install 2 cages", cliente="Coastal", precio={"origen": "typed", "precio": 4800},
                 creado_por="ofi")
chk("sin día: «To schedule», y NO va al tablero", J.estado(FILAS[j2]) == J.POR_PROGRAMAR and len(TABLERO) == _n0)
chk("…aislado (sin obra), con su precio y las credenciales de su tipo",
    J.es_aislado(FILAS[j2]) and J.datos(FILAS[j2]).get("precio") == {"origen": "typed", "precio": 4800}
    and FILAS[j2].get("RequiredCerts") == "Working at Heights")
ok, j3 = J.crear("G", "JT-0001", "Sin tablero", desde="2026-12-04", crew=["ana"], al_tablero=False)
chk("«no ponerlo en el tablero» se respeta", len(TABLERO) == _n0 and J.estado(FILAS[j3]) == J.PROGRAMADO)
ok, _m = J.crear("G", "JT-0001", "Ajeno", parent_id="PRJ-0099")
chk("crear dentro de una obra de otra empresa: NO", not ok)

ok, _m = J.programar(j2, "ofi", "2026-12-07", "2026-12-08", "07:00", "15:00", ["carl"])
chk("programar uno «To schedule» con día y cuadrilla → «Scheduled»", ok and J.estado(FILAS[j2]) == J.PROGRAMADO)
chk("…quita lo suyo del tablero desde HOY y lo vuelve a poner con lo nuevo",
    # ⚠️ v777 · al día (PLA-08): quitar y poner van en la MISMA escritura (`quitar_desde`); eran dos y, si fallaba la segunda, el
    # trabajo desaparecía del tablero
    not LIMPIO and QUITA[-1] == HOY
    and TABLERO[-1] == ("G", j2, ["carl"], "2026-12-07", "2026-12-08", "07:00", "15:00"), (LIMPIO[-1:], TABLERO[-1:]))
ok, _m = J.programar(j2, "ofi", "", "", "", "", [])
chk("…y sin día ni nadie, vuelve a «To schedule»", ok and J.estado(FILAS[j2]) == J.POR_PROGRAMAR)

_e0 = len(ESCR)
J.desde_tablero(j2, "dani", ["2026-12-09", "2026-12-10"], "ofi")
chk("asignado en el TABLERO: entra en la cuadrilla, sus días cubren esos y pasa a «Scheduled» (una escritura)",
    len(ESCR) == _e0 + 1 and "dani" in J.cuadrilla(FILAS[j2]) and FILAS[j2]["StartDate"] == "2026-12-09"
    and FILAS[j2]["EndDateEst"] == "2026-12-10" and J.estado(FILAS[j2]) == J.PROGRAMADO, ESCR[_e0:])
_e0 = len(ESCR)
J.desde_tablero(j2, "dani", ["2026-12-10"], "ofi")
chk("…y si nada cambia, NO escribe", len(ESCR) == _e0)

J.al_fichar(j1, "ana")
chk("al FICHAR en él: «In progress»", J.estado(FILAS[j1]) == J.EN_CURSO)
ok, msg = J.cerrar(j1, "ofi")
chk("⚠️ la oficina NO lo cierra si no está «Done» (T4)", not ok and J.estado(FILAS[j1]) == J.EN_CURSO, msg)
ok, msg = J.marcar_hecho(j1, "ana", "   ")
chk("«Done» sin una línea, NO (D4: la constancia)", not ok and J.estado(FILAS[j1]) == J.EN_CURSO)
ok, msg = J.marcar_hecho(j1, "ana", "Delivered, docket signed", marcados=["Docket signed"])
_h = J.datos(FILAS[j1]).get("hecho", {})
chk("«Done» con su línea: quién, la nota y lo marcado", ok and J.estado(FILAS[j1]) == J.HECHO
    and _h.get("u") == "ana" and _h.get("nota") == "Delivered, docket signed" and _h.get("checklist") == ["Docket signed"])
J.al_fichar(j1, "ana")
chk("fichar en uno «Done» no lo devuelve a «In progress»", J.estado(FILAS[j1]) == J.HECHO)
ok, _m = J.reabrir(j1, "ofi")
chk("reabrir: de «Done» a «In progress»", ok and J.estado(FILAS[j1]) == J.EN_CURSO)
J.marcar_hecho(j1, "ana", "ok")
ok, _m = J.cerrar(j1, "ofi")
chk("cerrar: de «Done» a «Closed»", ok and J.estado(FILAS[j1]) == J.CERRADO)
ok, _m = J.marcar_hecho(j1, "ana", "otra vez")
chk("…y cerrado ya no se marca hecho", not ok)

ok, _m = J.pausar(j3, "ofi")
chk("pausar: «On hold» (Status y ManualStatus) y recuerda dónde estaba",
    ok and J.estado(FILAS[j3]) == J.EN_PAUSA and FILAS[j3]["ManualStatus"] == J.EN_PAUSA
    and J.datos(FILAS[j3]).get("antes") == J.PROGRAMADO)
ok, _m = J.marcar_hecho(j3, "ana", "x")
chk("…en pausa no se marca hecho", not ok)
ok, _m = J.reanudar(j3, "ofi")
chk("reanudar: vuelve a donde estaba, sin ManualStatus", ok and J.estado(FILAS[j3]) == J.PROGRAMADO
    and FILAS[j3]["ManualStatus"] == "")
_l0 = len(LIMPIO)
ok, _m = J.cancelar(j3, "ofi", "client called it off")
chk("cancelar: «Cancelled» y SALE del tablero desde hoy", ok and J.estado(FILAS[j3]) == J.CANCELADO
    and len(LIMPIO) == _l0 + 1 and LIMPIO[-1][1].get("desde") == HOY)
ok, _m = J.archivar(j2, "ofi")
chk("archivar uno abierto, NO", not ok)
ok, _m = J.archivar(j3, "ofi")
chk("archivar uno cancelado, sí (y la lista normal ya no lo ve)",
    ok and j3 not in [x["ID"] for x in J.list_jobs("G")] and j3 in [x["ID"] for x in J.list_jobs("G", True)])
ok, _m = J.restaurar(j2, "ofi")
chk("restaurar uno abierto, NO", not ok)
ok, _m = J.restaurar(j3, "ofi")
chk("v340 · restaurar uno ARCHIVADO: vuelve a como estaba (Cancelled), y la lista normal lo ve otra vez",
    ok and J.estado(FILAS[j3]) == J.CANCELADO and FILAS[j3]["ManualStatus"] == J.CANCELADO
    and j3 in [x["ID"] for x in J.list_jobs("G")], (FILAS[j3]["Status"], FILAS[j3]["ManualStatus"]))
ok, _m = J.restaurar(j3, "ofi")
chk("…y uno CANCELADO vuelve a «To schedule» (sin ManualStatus; programarlo lo pone en el tablero)",
    ok and J.estado(FILAS[j3]) == J.POR_PROGRAMAR and FILAS[j3]["ManualStatus"] == "", J.estado(FILAS[j3]))

FILAS["JOB-0050"] = {"ID": "JOB-0050", "Group": "G", "Name": "Lejos", "Type": "Delivery", "Status": "Scheduled",
                     "FieldAssigned": "dani", "StartDate": "2026-12-30", "EndDateEst": "2026-12-30",
                     "JobJSON": json.dumps({"tipo_id": "JT-0001"})}
FILAS["JOB-0051"] = {"ID": "JOB-0051", "Group": "G", "Name": "Hoy", "Type": "Delivery", "Status": "Scheduled",
                     "FieldAssigned": "dani", "StartDate": "2026-12-02", "EndDateEst": "2026-12-02",
                     "JobJSON": json.dumps({"tipo_id": "JT-0001", "desde": "PRJ-0028"})}
FILAS["JOB-0052"] = {"ID": "JOB-0052", "Group": "G", "Name": "Atrasado", "Type": "Delivery", "Status": "In progress",
                     "FieldAssigned": "dani", "StartDate": "2026-11-28", "EndDateEst": "2026-11-30",
                     "JobJSON": json.dumps({"tipo_id": "JT-0001"})}
_dp = [x["ID"] for x in J.de_persona("G", "dani")]
chk("sus trabajos (el campo): el de HOY primero (antes que uno empezado antes), el sin fecha, y no el de dentro de "
    "4 semanas", _dp and _dp[0] == "JOB-0051" and j2 in _dp and "JOB-0050" not in _dp, _dp)
chk("…uno «In progress» que ya debía haber acabado SIGUE (no se esconde lo que está a medias)", "JOB-0052" in _dp, _dp)
chk("…ni los de otro", j1 not in _dp)
chk("el Pre-Start según el TIPO: una entrega no, unas jaulas sí, un tipo que no se encuentra SÍ",
    not J.necesita_prestart(FILAS["JOB-0051"]) and J.necesita_prestart(FILAS[j2])
    and J.pide_prestart({}) is True)
chk("un enlace viejo a la PRJ convertida encuentra su trabajo (T1)", J.por_alias("PRJ-0028") == "JOB-0051"
    and J.por_alias("PRJ-7777") == "")
chk("la etiqueta: «JOB-… · tipo · qué» (corta, sin el ID)", J.etiqueta(FILAS["JOB-0051"]) == "JOB-0051 · Delivery · Hoy"
    and J.etiqueta(FILAS["JOB-0051"], corta=True) == "Delivery · Hoy")

# ── (3) el tablero ────────────────────────────────────────────────────────────
sec("3. El tablero")
R.anadir_trabajo = _REAL["at"]


class _WS:
    def __init__(self, filas):
        self.filas, self.lotes, self.nuevas = filas, [], []

    def get_all_values(self):
        return [list(r) for r in self.filas]

    def batch_update(self, lote, value_input_option=None):
        self.lotes.extend(lote)

    def append_rows(self, filas, value_input_option=None):
        self.nuevas.extend(filas)


_SEM = "2026-11-30"
ws = _WS([["ID", "Group", "Week", "User", "DataJSON"],
          ["ROS-0001", "G", _SEM, "ana", json.dumps({"mie": {"items": [{"a": "PRJ-0001", "i": "", "f": ""}],
                                                             "nota": "llevar llaves"}})]])
R._ws_roster = lambda: ws
R._invalidate = lambda *a, **k: None
_r = R.anadir_trabajo("G", "JOB-0001", ["ana"], date(2026, 11, 30), date(2026, 12, 6), "13:00", "16:00")
_d = json.loads(ws.lotes[0]["values"][0][0]) if ws.lotes else {}
_mie = R._norm_cell(_d.get("mie"))
chk("AÑADE sin pisar: el miércoles tiene su obra Y el trabajo, y la nota sigue",
    _mie["asigs"] == ["PRJ-0001", "JOB-0001"] and _mie["nota"] == "llevar llaves", _mie)
chk("…con su franja", [(i["ini"], i["fin"]) for i in _mie["items"] if i["asig"] == "JOB-0001"] == [("13:00", "16:00")])
chk("desde HOY: el lunes y el martes ya pasaron, no", "lun" not in _d and "mar" not in _d, sorted(_d))
chk("de lunes a viernes, y el domingo porque ACABA en él (el sábado no)",
    {"jue", "vie", "dom"} <= set(_d) and "sab" not in _d, sorted(_d))
chk("una escritura por persona y semana (1 batch_update, nada nuevo)",
    len(ws.lotes) == 1 and not ws.nuevas and _r.get("anadidas") == 4, (_r, len(ws.lotes)))
ws.filas[1][4] = ws.lotes[0]["values"][0][0]
ws.lotes = []
_r = R.anadir_trabajo("G", "JOB-0001", ["ana"], date(2026, 12, 2), date(2026, 12, 4))
chk("…otra vez lo mismo: «ya está», no escribe", _r.get("ya") == 3 and not ws.lotes, _r)
_r = R.anadir_trabajo("G", "JOB-0001", ["beto"], date(2026, 11, 2), date(2026, 11, 3))
chk("un trabajo YA pasado no se pone", _r.get("anadidas") == 0 and not ws.nuevas, _r)
_r = R.anadir_trabajo("G", "JOB-0001", ["beto"], date(2026, 12, 3), date(2026, 12, 3))
chk("quien no tiene semana: una fila NUEVA de la empresa", len(ws.nuevas) == 1 and ws.nuevas[0][1:4] == ["G", _SEM,
                                                                                                        "beto"], ws.nuevas)
R._ws_roster, R._invalidate = _REAL["ws"], _REAL["inv"]
_sc = R._sin_cerradas({"lun": {"items": [{"a": "PRJ-0001", "i": "", "f": ""}, {"a": "JOB-0001", "i": "", "f": ""}],
                               "nota": "n"}}, set(), {})
chk("copiar la semana NO arrastra un trabajo (va en SUS días)", R._norm_cell(_sc.get("lun"))["asigs"] == ["PRJ-0001"])
R._trab_records = lambda: []
_ix = R.trabajos_idx("G")
chk("el índice del tablero resuelve el trabajo: su nombre corto y el color de su TIPO",
    _ix.get("JOB-0051", {}).get("Name") == "Delivery · Hoy" and _ix["JOB-0051"].get("Color") == "#e67e22",
    _ix.get("JOB-0051"))
R._trab_records = _REAL["tr"]

# ── (4) el fichaje ────────────────────────────────────────────────────────────
sec("4. El fichaje: el Pre-Start según el tipo")
from core import falsecar as FC, prestart as PS                    # noqa: E402
_ps = (PS.is_configured, PS.hecho_hoy, FC.is_configured)
PS.is_configured, PS.hecho_hoy, FC.is_configured = (lambda: True), (lambda *a, **k: False), (lambda: False)
chk("salir de una ENTREGA no pide el Pre-Start", timeclock.requisitos_salida("JOB-0051", "G", "Dani", "dani") == [])
_rq = timeclock.requisitos_salida(j2, "G", "Carl", "carl")
chk("…de unas JAULAS, sí (como una obra)", [r["doc"] for r in _rq] == [timeclock.DOC_PRESTART], _rq)
from core import timeclock_ui as TU                                 # noqa: E402
st.session_state.pop("_ps_aviso", None)
TU._armar_aviso_prestart("JOB-0051", "Hoy", "G")
chk("fichar en una entrega no saca el aviso del Pre-Start", "_ps_aviso" not in st.session_state)
TU._armar_aviso_prestart(j2, "Cages", "G")
chk("…en unas jaulas, sí", (st.session_state.get("_ps_aviso") or {}).get("pid") == j2)
PS.is_configured, PS.hecho_hoy, FC.is_configured = _ps
_tc = fuente("core/timeclock.py")
_ci = _tc[_tc.index("def clock_in("):_tc.index("\ndef ", _tc.index("def clock_in(") + 10)]
chk("fichar en un trabajo lo pasa a «In progress» (best-effort: un fallo no impide fichar)",
    "_J.al_fichar(" in _ci and "except Exception" in _ci[_ci.index("_J.al_fichar("):])

# restaurar lo real antes de la pantalla (el guion lo sustituye a su manera)
P.list_projects, P.get_project, P.create_project, P.update_project = _REAL["lp"], _REAL["gp"], _REAL["cp"], _REAL["up"]
J._tipos, R.anadir_trabajo, R.limpiar_proyecto = _REAL["tipos"], _REAL["at"], _REAL["lim"]
clock.today, clock.now = _REAL["today"], _REAL["now"]

# ── (5) la pantalla ───────────────────────────────────────────────────────────
sec("5. La pantalla Projects → Jobs")
from streamlit.testing.v1 import AppTest                            # noqa: E402

GUION = r'''
import json, datetime
import streamlit as st
from core import jobs as J, jobs_ui as JU, projects as P, roster as R, clock as CK, auth, flash
from core import catalogo as CAT, clientes as CL, projects_ui as PU, timeclock_ui as TU
st.session_state.setdefault("auth", {"usuario": "ofi", "nombre": "Ofi", "rol": "administrator", "grupo": "G"})
for _k, _v in (st.session_state.get("_PRE") or {}).items():
    st.session_state.setdefault(_k, _v)
HOY = datetime.date(2026, 12, 2)
CK.today = lambda *a, **k: HOY
CK.now = lambda *a, **k: datetime.datetime(2026, 12, 2, 10, 30)
TIPOS = [] if st.session_state.get("_SIN_TIPOS") else [
    {"ID": "JT-0001", "Group": "G", "Name": "Delivery", "Color": "#e67e22", "Mode": "project", "Certs": "",
     "Checklist": "Load list checked\nDocket signed", "ServiceID": "CAT-1", "PreStart": "NO", "Active": "SI"},
    {"ID": "JT-0002", "Group": "G", "Name": "Cages", "Color": "#9b59b6", "Mode": "standalone",
     "Certs": "Working at Heights", "Checklist": "Measure", "ServiceID": "CAT-1", "PreStart": "SI", "Active": "SI"}]
J._tipos = lambda: [dict(x) for x in TIPOS]
def _j(i, nom, est, tipo="JT-0001", parent="", crew="ana", d1="2026-12-02", hist=None, extra=None, grupo="G"):
    d = {"tipo_id": tipo, "franja": ["13:00", "16:00"], "checklist": ["Load list checked", "Docket signed"],
         "historia": hist or [{"e": "Created", "f": "2026-11-25 09:00", "u": "ofi", "n": ""}]}
    d.update(extra or {})
    return {"ID": i, "Group": grupo, "Name": nom, "Type": "Delivery" if tipo == "JT-0001" else "Cages",
            "Status": est, "ManualStatus": est if est in J.MANUALES else "", "StartDate": d1, "EndDateEst": d1,
            "FieldAssigned": crew, "ParentID": parent, "Client": "" if parent else "Coastal", "Location": "1 George St",
            "JobJSON": json.dumps(d)}
FILAS = st.session_state.get("_FILAS")
if FILAS is None:
    FILAS = {"PRJ-0001": {"ID": "PRJ-0001", "Group": "G", "Name": "Bondi L2", "Type": "Installation",
                          "Status": "In progress", "Location": "1 George St"},
             "JOB-0001": _j("JOB-0001", "Deliver rails", "Scheduled", parent="PRJ-0001"),
             "JOB-0002": _j("JOB-0002", "Install cages", "Done", tipo="JT-0002", d1="2026-11-30",
                            hist=[{"e": "Created", "f": "2026-11-25 09:00", "u": "ofi", "n": ""},
                                  {"e": "Done", "f": "2026-12-01 15:40", "u": "ana", "n": "Cages locked"}],
                            extra={"hecho": {"u": "ana", "f": "2026-12-01 15:40", "nota": "Cages locked", "fotos": []},
                                   "precio": {"origen": "catalogue", "concepto": "Delivery & transport",
                                              "precio": 650}}),
             "JOB-0003": _j("JOB-0003", "Old motor", "To schedule", crew="", d1=""),
             "JOB-0004": _j("JOB-0004", "Scaffold pit", "In progress", parent="PRJ-0001", crew="beto"),
             "JOB-0005": _j("JOB-0005", "Old delivery", "Closed", d1="2026-11-10",
                            extra={"desde": "PRJ-0028"}),
             "JOB-0099": _j("JOB-0099", "Ajeno", "Scheduled", grupo="OTRA")}
    st.session_state["_FILAS"] = FILAS
LLAMADAS = st.session_state.setdefault("_LLAMADAS", [])
def _lp(grupo=None, agrupacion_id=None, incluir_archivados=False, incluir_internos=False, incluir_trabajos=False):
    return [dict(r) for r in FILAS.values() if (grupo is None or r["Group"] == grupo)
            and (incluir_archivados or r["Status"] != "Archived") and (incluir_trabajos or not P.es_trabajo(r))]
P.list_projects = _lp
P.get_project = lambda pid: dict(FILAS.get(str(pid), {}))
def _up(pid, campos):
    LLAMADAS.append(("update", pid, dict(campos)))
    FILAS[pid].update({k: str(v) for k, v in campos.items()})
    return True, "ok"
P.update_project = _up
def _cp(grupo, nombre, **kw):
    LLAMADAS.append(("crear", nombre, kw))
    FILAS["JOB-0010"] = {"ID": "JOB-0010", "Group": grupo, "Name": nombre, "Status": kw.get("estado"),
                         "ManualStatus": "", "JobJSON": kw.get("job_json", ""), "Type": kw.get("tipo", ""),
                         "ParentID": kw.get("parent_id", ""), "FieldAssigned": ";".join(kw.get("campo_asignados") or []),
                         "StartDate": kw.get("fecha_inicio", ""), "EndDateEst": kw.get("fecha_fin_est", ""),
                         "Client": kw.get("cliente", ""), "Location": kw.get("ubicacion", "")}
    return True, "JOB-0010"
P.create_project = _cp
P.project_hours_bulk = lambda g=None: {"JOB-0004": 3.25, "JOB-0002": 32.0}
R.anadir_trabajo = lambda *a, **k: LLAMADAS.append(("tablero",) + a) or {}
R.limpiar_proyecto = lambda *a, **k: LLAMADAS.append(("limpiar",) + a)
J.sembrar = lambda g, quien="": LLAMADAS.append(("sembrar", g)) or 3
CAT.list_items = lambda g, tipo=None, incluir_inactivos=False: [
    {"ID": "CAT-1", "Group": "G", "Type": "service", "Name": "Delivery & transport", "EstHours": "6",
     "HourlyRate": "85", "Active": "SI"}]
CL.list_clientes = lambda g=None, incluir_inactivos=False: [{"ID": "CLI-1", "Name": "Coastal"}]
auth.group_margin_default = lambda g: 20.0
auth.list_users = lambda *a, **k: [{"User": u, "Name": n, "Role": "field", "Group": "G"}
                                   for u, n in (("ana", "Ana Lopez"), ("beto", "Beto Diaz"))]
PU._avisar_asignados = lambda *a, **k: None
PU._archivos_section = lambda pid: st.caption("FILES:" + pid)
TU._fichar = lambda nombre, nom, grupo, usuario, pid: LLAMADAS.append(("fichar", usuario, pid))
flash.mostrar()
if st.session_state.get("_CAMPO"):
    st.session_state["auth"] = {"usuario": "ana", "nombre": "Ana Lopez", "rol": "field", "grupo": "G"}
    JU.tarjetas_campo("ana", "G")
else:
    JU.render("G")
'''


def app(pre=None, run=True):
    a = AppTest.from_string(GUION, default_timeout=90)
    for k, v in (pre or {}).items():
        a.session_state[k] = v
    if run:
        a.run()
    return a


def boton(a, k):
    b = [x for x in a.button if x.key == k]
    return b[0] if b else None


def textos(a):
    """Lo que se lee: el HTML de las piezas del kit va escapado (`&amp;`), se desescapa (si no, «&» no casa nunca)."""
    return html.unescape(" | ".join([m.value for m in a.markdown] + [m.value for m in a.warning] + [m.value for m in a.info]
                      + [m.value for m in a.caption] + [m.value for m in a.success] + [m.value for m in a.error]))


def llamadas(a):
    return a.session_state["_LLAMADAS"] if "_LLAMADAS" in a.session_state else []


a = app()
chk("la lista pinta sin errores", not a.exception, a.exception)
_kp = {b.key: b.label for b in a.button if str(b.key).startswith("cpxkpi_job_")}
chk("cinco cifras que se PULSAN (regla de la app: un indicador lleva a lo suyo)",
    sorted(_kp) == ["cpxkpi_job_closed", "cpxkpi_job_done", "cpxkpi_job_progress", "cpxkpi_job_toschedule",
                    "cpxkpi_job_week"], sorted(_kp))
chk("…con sus cuentas: 1 por programar, 2 esta semana, 1 en curso, 1 por cerrar",
    "To schedule\n\n1" in _kp.get("cpxkpi_job_toschedule", "") and "This week\n\n2" in _kp.get("cpxkpi_job_week", "")
    and "In progress\n\n1" in _kp.get("cpxkpi_job_progress", "") and "Done — to close\n\n1" in _kp.get(
        "cpxkpi_job_done", ""), _kp)
_t = textos(a)
chk("la lista: los de la empresa, agrupados por estado, con «part of» y el cliente",
    all(x in _t for x in ("JOB-0001", "JOB-0002", "JOB-0003", "JOB-0004", "JOB-0005")) and "JOB-0099" not in _t
    and "part of Bondi L2 (PRJ-0001)" in _t and "Coastal · standalone service" in _t, _t[:400])
chk("…sus horas (del fichaje) y las iniciales de la cuadrilla", "3 h 15" in _t and ">AL<" in _t, _t[:600])
boton(a, "cpxkpi_job_done").click().run()
_t = textos(a)
chk("pulsar «Done — to close» deja SOLO esos", "JOB-0002" in _t and "JOB-0001" not in _t and "JOB-0003" not in _t)
boton(a, "cpxkpi_job_done").click().run()
chk("…y pulsarla otra vez, todos", "JOB-0001" in textos(a))

boton(a, "jobs_o_JOB-0002").click().run()
_t = textos(a)
chk("«Open» abre la ficha: la constancia del campo y la línea de tiempo con quién y cuándo",
    "Cages locked" in _t and "01/12/2026 15:40" in _t and "Ana Lopez" in _t, _t[:500])
# ⚠️ CADUCADO por v727 (a propósito): el precio va en la cifra «Price ex GST» del bloque «Money» (un botón que se
# pulsa, E1–E3), con su origen debajo; ya no en un pie de texto
_bp = boton(a, "cpxkpi_jobm_JOB-0002_precio")
chk("…el precio del aislado (del catálogo)", _bp is not None and "$650" in str(_bp.label)
    and "catalogue: Delivery & transport" in html.unescape(str(_bp.label)), _bp.label if _bp else None)
chk("…«Done»: se puede CERRAR, y no programar", boton(a, "jobd_cerrar_JOB-0002") is not None
    and boton(a, "jobd_prog_JOB-0002") is None)
boton(a, "jobd_cerrar_JOB-0002").click().run()
chk("cerrar escribe UNA vez «Closed» y lo dice", a.session_state["_FILAS"]["JOB-0002"]["Status"] == "Closed"
    and "closed" in textos(a), textos(a)[:300])
chk("…y ahora ya no se cierra, se archiva", boton(a, "jobd_cerrar_JOB-0002") is None
    and boton(a, "jobd_archivar_JOB-0002") is not None)
boton(a, "jobd_archivar_JOB-0002").click().run()
chk("archivar desde la ficha: «Archived», y sale «Restore» (lo archivado tiene vuelta, v340)",
    a.session_state["_FILAS"]["JOB-0002"]["Status"] == "Archived" and boton(a, "jobd_restaurar_JOB-0002") is not None)
boton(a, "jobd_restaurar_JOB-0002").click().run()
chk("…«Restore» lo devuelve a «Closed»", a.session_state["_FILAS"]["JOB-0002"]["Status"] == "Closed"
    and a.session_state["_FILAS"]["JOB-0002"]["ManualStatus"] == "", a.session_state["_FILAS"]["JOB-0002"]["Status"])

a = app({"_job_open": "JOB-0003"})
chk("uno «To schedule»: el plan está ABIERTO para programarlo, y no se cierra",
    boton(a, "jobd_prog_JOB-0003") is not None and boton(a, "jobd_cerrar_JOB-0003") is None
    and any(e.label == "Schedule" and e.proto.expanded for e in list(a.expander)), )
a.date_input(key="jobd_d1_JOB-0003").set_value(date(2026, 12, 9))
a.multiselect(key="jobd_crew_JOB-0003").set_value(["beto"])
boton(a, "jobd_prog_JOB-0003").click().run()
_f3 = a.session_state["_FILAS"]["JOB-0003"]
chk("programar desde la ficha: «Scheduled», su día, su gente y al tablero",
    _f3["Status"] == "Scheduled" and _f3["StartDate"] == "2026-12-09" and _f3["FieldAssigned"] == "beto"
    and any(c[0] == "tablero" and c[2] == "JOB-0003" for c in llamadas(a)), (_f3, llamadas(a)[-3:]))

a = app({"_job_open": "PRJ-0028"})
chk("T1 · un enlace viejo a la PRJ convertida abre su trabajo", a.session_state["_job_open"] == "JOB-0005"
    and "Old delivery" in textos(a), a.session_state["_job_open"])
a = app({"_job_open": "JOB-0099"})
chk("⚠️ el trabajo de OTRA empresa no se abre (tenant)", "does not exist or is not yours" in textos(a)
    and "Ajeno" not in textos(a))

a = app({"_job_accion": {"a": "pausar", "jid": "JOB-0099"}})
chk("⚠️ una acción sobre el trabajo de OTRA empresa NO se hace (la puerta de todas las acciones mira la empresa)",
    a.session_state["_FILAS"]["JOB-0099"]["Status"] == "Scheduled" and "not yours" in textos(a)
    and not [c for c in llamadas(a) if c[0] == "update"], textos(a)[:200])
a = app({"_job_accion": {"a": "pausar", "jid": "JOB-0001"}})
chk("…y sobre uno suyo, sí (la sonda sabe verlo)", a.session_state["_FILAS"]["JOB-0001"]["Status"] == "On hold")

a = app({"_job_nuevo": "1"})
chk("el alta pinta sin errores", not a.exception, a.exception)
a.selectbox(key="jobn0_tipo").set_value("JT-0002").run()
_mo = [r for r in a.radio if str(r.key).startswith("jobn0_modo")]
chk("un tipo «standalone» propone «A standalone service»", _mo and _mo[0].value == "standalone",
    [(r.key, r.value) for r in _mo])
_pr = [n for n in a.number_input if str(n.key).startswith("jobn0_pJT-0002_prec_")]
chk("T3 · el precio sale del servicio del catálogo: 6 h × $85 = $510 + 20 % = $612, editable",
    _pr and abs(_pr[0].value - 612.0) < 0.01, [(n.key, n.value) for n in a.number_input])
a.text_input(key="jobn0_tit").set_value("Install 2 cages")
a.selectbox(key="jobn0_cli").set_value("CLI-1")
boton(a, "jobn0_crear").click().run()
_c = [c for c in llamadas(a) if c[0] == "crear"]
_jj = json.loads(_c[0][2]["job_json"]) if _c else {}
chk("crear: un JOB con el cliente, el precio del catálogo y su origen",
    _c and _c[0][1] == "Install 2 cages" and _c[0][2].get("cliente") == "Coastal"
    and _c[0][2].get("prefijo_id") == "JOB-" and _jj.get("precio", {}).get("origen") == "catalogue"
    and abs(_jj["precio"]["precio"] - 612.0) < 0.01 and _jj["precio"].get("catalogo_id") == "CAT-1", (_c, _jj))
chk("…sin día: «To schedule», y abre su ficha", _c and _c[0][2].get("estado") == "To schedule"
    and a.session_state["_job_open"] == "JOB-0010" and "_job_nuevo" not in a.session_state)

a = app({"_job_nuevo": "PRJ-0001"})
_mo = [r for r in a.radio if str(r.key).startswith("jobn0_modo")]
chk("«New job for this project»: parte de ESA obra", _mo and _mo[0].value == "project"
    and a.selectbox(key="jobn0_obra").value == "PRJ-0001")

a = app({"_jobt_open": "1"})
_t = textos(a)
chk("los tipos: los de la empresa, con lo que traen (Pre-Start, precio, checklist)",
    "Delivery" in _t and "Cages" in _t and "Pre-Start: no" in _t and "Pre-Start: yes" in _t
    and "Delivery & transport" in _t and "Load list checked · Docket signed" in _t, _t[:500])
a = app({"_SIN_TIPOS": True})
boton(a, "jobs_sembrar").click().run()
chk("sin tipos: «Add the usual ones» los siembra", any(c[0] == "sembrar" and c[1] == "G" for c in llamadas(a)))

a = app({"_CAMPO": True})
_t = textos(a)
chk("el campo ve SUS trabajos (no el de otro)", "Deliver rails" in _t and "Scaffold pit" not in _t
    and "My jobs" in _t, _t[:300])
chk("…el de hoy con su franja", "today · 13:00–16:00" in _t)
boton(a, "jobc_in_JOB-0001").click().run()
chk("«Clock in to this job» ficha en el TRABAJO (su ID)", ("fichar", "ana", "JOB-0001") in
    [tuple(c) for c in llamadas(a)])
boton(a, "jobc_env_JOB-0001").click().run()
chk("«Done» sin una línea, NO", a.session_state["_FILAS"]["JOB-0001"]["Status"] != "Done"
    and "one line" in textos(a))
a.text_input(key="jobc_nota_JOB-0001").set_value("Delivered, docket signed by Greg")
boton(a, "jobc_env_JOB-0001").click().run()
chk("«Done» con su línea: queda hecho, la oficina lo cierra", a.session_state["_FILAS"]["JOB-0001"]["Status"] == "Done"
    and "Done — the office closes it" in textos(a))

# ── (6) las piezas en su sitio ────────────────────────────────────────────────
sec("6. Las piezas en su sitio")
from core import hojas, home_ui                                     # noqa: E402
chk("`JobTypes` en el lote (su lector va sin cabeceras: fuera, leería vacío para siempre)",
    "JobTypes" in hojas.HOJAS_LECTURA)
_sub_proy = (home_ui._SUBSECCIONES.get("proyectos") or ("", []))[1]
chk("Projects → Jobs existe como sub-pestaña (junto a la cartera, no dentro)",
    bool(_sub_proy) and ("🧰 Trabajos", ":material/handyman: Jobs") in [tuple(x) for x in _sub_proy], _sub_proy)
chk("…tocarla en el menú cierra la ficha, el alta y los tipos",
    set(home_ui._ABIERTO_EN_SUB.get(("proyectos", "🧰 Trabajos"), ())) == {"_job_open", "_job_nuevo", "_jobt_open"})
_hu = fuente("core/home_ui.py")
chk("…y su URL (`&j=`) se escribe y se lee", 'quiero["j"] = str(job)' in _hu
    and 'st.session_state["_job_open"] = str(qp.get("j"))' in _hu)
chk("el buscador abre un trabajo en su ficha", 'res["tipo"] == "trabajo"' in _hu and "_J.list_jobs(" in _hu)
_ru = fuente("core/roster_ui.py")
_defs = {n.name for n in ast.walk(ast.parse(_ru)) if isinstance(n, ast.FunctionDef)}
chk("T2 · el catálogo viejo (TRB) se fue del tablero; «New job here» está", "_catalogo" not in _defs
    and "_nuevo_trabajo_aqui" in _defs and "R.list_trabajos(" not in _ru)
_ic = _ru.find('if _k == "cat":')
chk("…el botón «Jobs» de la barra del tablero lleva a Projects → Jobs",
    _ic > -1 and '_admin_nav_pending"] = ("proyectos", "🧰 Trabajos")' in _ru[_ic:_ic + 200], _ic)
_ie = _ru.find("if P.es_trabajo(_pv):                 # v726 · un trabajo se abre en Projects → Jobs")
chk("…y «→ trabajo» de una celda abre SU ficha", _ie > -1 and 'st.session_state["_job_open"] = _pv' in _ru[_ie:_ie + 200]
    and '("proyectos", "🧰 Trabajos")' in _ru[_ie:_ie + 300], _ie)
_pu = fuente("core/projects_ui.py")
_pp = _pu[_pu.index("def _panel_proyectos("):]
chk("T1 · en la cartera, un enlace a una PRJ convertida (o a un JOB) va a su trabajo ANTES de la ficha",
    -1 < _pp.find("por_alias(") < _pp.find("_detalle_proyecto(str(_open)"), _pp.find("por_alias("))
chk("T5 · la pestaña Costs de la obra enseña sus trabajos", "_JBU.bloque_obra(pid, grupo)" in _pu)
_fp = _pu[_pu.index("def render_field_projects("):]
chk("«My jobs» del campo, ANTES de «no tienes obras» (quien solo tiene trabajos también los ve)",
    -1 < _fp.find("tarjetas_campo(") < _fp.find("You have no projects assigned yet"), _fp.find("tarjetas_campo("))

print("\n=== %d verde · %d rojo ===" % (n_ok, len(fallos)))
if fallos:
    for f in fallos:
        print("  ✗", f)
    sys.exit(1)
