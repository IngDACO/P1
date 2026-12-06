# -*- coding: utf-8 -*-
"""v726 · Los TRABAJOS contra la hoja REAL de cliente1 (método v344: un test con datos que yo invento no prueba nada).

Dos trabajos de prueba «C8 — …», que acaban ARCHIVADOS y sin nada en el tablero:
  A) con día y cuadrilla → Scheduled + tablero; reprogramado → el tablero se mueve; lo ve el campo (`de_persona`);
     Done con su línea → Closed → Archived → «Restore» → Closed; se le quita el tablero y se archiva.
  B) sin día → To schedule → Cancelled → «Restore» → To schedule → Cancelled → Archived.
jobs.py no avisa a nadie (ni correo ni Telegram). Se lanza con cwd=survey_app, SIN el arnés (escribe a propósito).
"""
import sys
import warnings
from datetime import timedelta

warnings.filterwarnings("ignore")
sys.path.insert(0, ".")
from core import clock, tenant                                   # noqa: E402
from core import jobs as J                                       # noqa: E402
from core import projects as P                                   # noqa: E402
from core import roster as R                                     # noqa: E402

G, QUIEN, CREW = "cliente1", "ejercicio-v726", "driver 1"
mal = []


def chk(desc, cond, det=""):
    print(("  ok    " if cond else "  FALLO ") + desc + ("" if cond else "   ↳ %s" % (det,)))
    if not cond:
        mal.append(desc)


def celdas(jid, usuario, dia):
    """¿Está el trabajo en el tablero de `usuario` ese día? (lectura fresca)"""
    R._invalidate()
    lunes = dia - timedelta(days=dia.weekday())
    sem = R.get_semana(G, lunes) or {}
    # ⚠️ el tablero guarda el día por su NOMBRE («lun»…«dom», `R.DIAS_TODOS` en el orden de weekday()), no por la
    # fecha: con `dia.isoformat()` esta sonda no veía nada y la primera pasada dio dos FALLOS en falso (trampa 12)
    cel = R._norm_cell((sem.get(usuario) or {}).get(R.DIAS_TODOS[dia.weekday()], {}))
    return [it for it in cel["items"] if it["asig"] == jid]


def todo_el_tablero(jid):
    """Cuántas asignaciones al trabajo quedan en el tablero de la empresa, todas las semanas (lectura fresca)."""
    R._invalidate()
    return sum(str(r.get("DataJSON", "")).count('"%s"' % jid) for r in R._roster_records()
               if str(r.get("Group", "")) == G)


with tenant.como_grupo(G):
    hoy = clock.today(G)
    d1 = hoy + timedelta(days=1)
    d2 = hoy + timedelta(days=2)
    tipos = {str(tp.get("Name")): str(tp.get("ID")) for tp in J.list_tipos(G)}
    print("tipos:", tipos, "· hoy", hoy)
    chk("los tipos sembrados están (Delivery, Cages, Scaffolding, Repair)",
        {"Delivery", "Cages", "Scaffolding", "Repair"} <= set(tipos), tipos)

    chk("la sonda del tablero VE lo conocido: JOB-0002 (la reparación convertida) con sus 9 días",
        todo_el_tablero("JOB-0002") == 9, todo_el_tablero("JOB-0002"))
    # La 1ª pasada (con la sonda ciega) dejó JOB-0004 archivado: su limpieza se comprueba ahora de verdad
    chk("lo del ejercicio anterior (JOB-0004) no quedó en el tablero", todo_el_tablero("JOB-0004") == 0,
        todo_el_tablero("JOB-0004"))

    print("\nA) con día y cuadrilla")
    ok, ja = J.crear(G, tipos["Delivery"], "C8 — Test delivery (v726)", cliente="ZZ test", desde=d1, hasta=d1,
                     h_ini="07:00", h_fin="11:00", crew=[CREW], precio={"origen": "typed", "horas": 4, "precio": 500.0},
                     creado_por=QUIEN)
    chk("crear con día y cuadrilla", ok and str(ja).startswith("JOB-"), ja)
    P._invalidate()
    j = J.get(ja)
    chk("nace «Scheduled» con su franja y su precio", J.estado(j) == J.PROGRAMADO and J.franja(j) == ("07:00", "11:00")
        and float(J.datos(j).get("precio", {}).get("precio") or 0) == 500, (J.estado(j), J.franja(j), J.datos(j)))
    it = celdas(ja, CREW, d1)
    chk("en el tablero de %s el %s, con su franja" % (CREW, d1), len(it) == 1 and (it[0]["ini"], it[0]["fin"])
        == ("07:00", "11:00"), it)
    chk("el campo lo ve en sus trabajos (`de_persona`)", ja in [str(x.get("ID")) for x in J.de_persona(G, CREW, hoy)])
    chk("una entrega no pide Pre-Start (su tipo)", not J.necesita_prestart(j))
    chk("no sale en la cartera de obras (T5)", ja not in [str(p.get("ID")) for p in P.list_projects(G)])

    ok, m = J.programar(ja, QUIEN, d2, d2, "08:00", "12:00", [CREW])
    chk("reprogramar al día siguiente", ok, m)
    chk("…el tablero se mueve: fuera del %s, en el %s con la franja nueva" % (d1, d2),
        not celdas(ja, CREW, d1) and [(x["ini"], x["fin"]) for x in celdas(ja, CREW, d2)] == [("08:00", "12:00")],
        (celdas(ja, CREW, d1), celdas(ja, CREW, d2)))

    ok, m = J.marcar_hecho(ja, CREW, "")
    chk("Done SIN su línea, no", not ok, m)
    ok, m = J.marcar_hecho(ja, CREW, "Delivered and docket signed (ejercicio v726)")
    P._invalidate()
    chk("Done con su línea", ok and J.estado(J.get(ja)) == J.HECHO, (m, J.estado(J.get(ja))))
    ok, m = J.archivar(ja, QUIEN)
    chk("archivar uno Done (sin cerrar), no", not ok, m)
    ok, m = J.cerrar(ja, QUIEN)
    P._invalidate()
    chk("cerrar (la oficina)", ok and J.estado(J.get(ja)) == J.CERRADO, (m, J.estado(J.get(ja))))
    ok, m = J.archivar(ja, QUIEN)
    P._invalidate()
    chk("archivar: sale de la lista normal y está en la de archivados", ok
        and ja not in [str(x["ID"]) for x in J.list_jobs(G)] and ja in [str(x["ID"]) for x in J.list_jobs(G, True)], m)
    ok, m = J.restaurar(ja, QUIEN)
    P._invalidate()
    chk("«Restore» lo devuelve a «Closed»", ok and J.estado(J.get(ja)) == J.CERRADO
        and str(J.get(ja).get("ManualStatus", "")) == "", (m, J.estado(J.get(ja))))
    ev = [h.get("e") for h in J.datos(J.get(ja)).get("historia", [])]
    chk("la historia lo cuenta todo, en orden", ev[:1] == ["Created"] and ev[-4:] == ["Done", "Closed", "Archived",
                                                                                         "Closed"], ev)
    R.limpiar_proyecto(G, ja, desde=hoy)
    chk("se le quita el tablero (limpieza del ejercicio)", not celdas(ja, CREW, d2) and todo_el_tablero(ja) == 0,
        (celdas(ja, CREW, d2), todo_el_tablero(ja)))
    ok, m = J.archivar(ja, QUIEN)
    chk("y queda archivado", ok, m)

    print("\nB) sin día: To schedule → cancelar → restaurar")
    ok, jb = J.crear(G, tipos["Cages"], "C8 — Test cages (v726)", cliente="ZZ test", creado_por=QUIEN)
    P._invalidate()
    chk("crear sin día → «To schedule»", ok and J.estado(J.get(jb)) == J.POR_PROGRAMAR, (jb, J.estado(J.get(jb))))
    chk("unas jaulas piden Pre-Start (su tipo)", J.necesita_prestart(J.get(jb)))
    ok, m = J.cancelar(jb, QUIEN, "ejercicio v726")
    P._invalidate()
    chk("cancelar", ok and J.estado(J.get(jb)) == J.CANCELADO, m)
    ok, m = J.restaurar(jb, QUIEN)
    P._invalidate()
    chk("«Restore» de uno cancelado → «To schedule»", ok and J.estado(J.get(jb)) == J.POR_PROGRAMAR
        and str(J.get(jb).get("ManualStatus", "")) == "", (m, J.estado(J.get(jb))))
    ok, m = J.cancelar(jb, QUIEN, "ejercicio v726")
    ok2, m2 = J.archivar(jb, QUIEN)
    P._invalidate()
    chk("…cancelado otra vez y archivado", ok and ok2 and J.estado(J.get(jb)) == J.ARCHIVADO, (m, m2))

print("\n=== %s ===" % ("TODO OK" if not mal else "%d FALLO(S): %s" % (len(mal), mal)))
sys.exit(1 if mal else 0)
