# -*- coding: utf-8 -*-
"""v727 · El DINERO de los trabajos contra la hoja REAL de cliente1 (método v344: un test con datos que yo invento no
prueba nada). Lo de la pantalla (cotización → trabajo, «Close and invoice», la factura) se midió en producción; aquí,
lo que esa medición no pisó:

  A) E1 · un aislado SIN precio: hecho → el precio que se teclea al cerrar (`J.editar` + `J.cerrar`, como la acción
     diferida «cerrar_facturar») → por facturar = su precio; un recibo suyo entra en su coste y sale de su ganancia.
  B) T5 · un trabajo DENTRO de una obra: su recibo va al coste de la obra (`costo_trabajos`, `project_revenue`) y NO
     a su avance; el trabajo no vale nada por su cuenta (`trabajo_obra`).

Limpieza: los recibos se borran, B se cancela y se archiva, y A (cerrado y sin facturar: si no, saldría en «Work to
bill») se BORRA. Se lanza con cwd=survey_app, SIN el arnés (escribe a propósito). jobs.py no avisa a nadie.
"""
import sys
import warnings

warnings.filterwarnings("ignore")
sys.path.insert(0, ".")
from core import tenant                                          # noqa: E402
from core import expenses as E                                   # noqa: E402
from core import finance as F                                    # noqa: E402
from core import invoices as INV                                 # noqa: E402
from core import jobs as J                                       # noqa: E402
from core import projects as P                                   # noqa: E402

G, QUIEN = "cliente1", "ejercicio-v727"
mal = []


def chk(desc, cond, det=""):
    print(("  ok    " if cond else "  FALLO ") + desc + ("" if cond else "   ↳ %s" % (det,)))
    if not cond:
        mal.append(desc)


def fresco():
    for m in (P, E, INV, J):
        for f in ("_invalidate", "_inval"):
            if hasattr(m, f):
                try:
                    getattr(m, f)()
                except Exception:
                    pass
    try:
        import streamlit as st
        st.cache_data.clear()
    except Exception:
        pass


def _recibo_de(jid):
    fresco()
    return [r for r in E._records() if str(r.get("ProjectID", "")) == jid] if hasattr(E, "_records") else []


with tenant.como_grupo(G):
    tipos = {str(tp.get("Name")): str(tp.get("ID")) for tp in J.list_tipos(G)}
    print("tipos:", tipos)

    print("\nA) E1 · un aislado sin precio")
    ok, ja = J.crear(G, tipos["Repair"], "C9 — Test repair with no price (v727)", cliente="ZZ test", creado_por=QUIEN)
    chk("se crea, aislado y sin precio", ok and F.precio_trabajo(J.get(ja)) == 0 and J.es_aislado(J.get(ja)), ja)
    fresco()
    chk("sin precio, por facturar = 0 (no sale a $0 en ningún sitio: E1)",
        INV.pendiente_de_facturar(ja, G, J.get(ja)) == 0, INV.pendiente_de_facturar(ja, G, J.get(ja)))
    ok, m = J.marcar_hecho(ja, QUIEN, "Done (v727 exercise, test)")
    chk("hecho con su línea", ok and J.estado(J.get(ja)) == J.HECHO, m)
    # la acción diferida «cerrar_facturar» con el precio tecleado (jobs_ui, E1)
    _pr0 = dict(J.datos(J.get(ja)).get("precio") or {})
    _pr0.update({"origen": _pr0.get("origen") or "typed", "precio": 300.0})
    ok, m = J.editar(ja, QUIEN, precio=_pr0)
    chk("el precio tecleado se guarda", ok and F.precio_trabajo(J.get(ja)) == 300.0, (m, J.datos(J.get(ja)).get("precio")))
    ok, m = J.cerrar(ja, QUIEN)
    chk("se cierra", ok and J.estado(J.get(ja)) == J.CERRADO, m)
    fresco()
    _pend = INV.pendiente_de_facturar(ja, G, J.get(ja))
    chk("por facturar = su precio (300)", _pend == 300.0, _pend)
    chk("…y está en la lista de lo ganado sin facturar (Summary, Home)",
        round(float(INV.pendiente_por_proyecto(G, incluir_trabajos=True).get(ja, 0)), 2) == 300.0,
        INV.pendiente_por_proyecto(G, incluir_trabajos=True).get(ja))
    ok, m = E.add(ja, G, 25, categoria="Materials", proveedor="ZZ test", descripcion="v727 exercise", creado_por=QUIEN)
    chk("un recibo al trabajo", ok, m)
    fresco()
    _c = E.costo_trabajo(ja, G)
    chk("…entra en su coste (25)", _c["compras"] == 25.0 and _c["total"] == 25.0, _c)
    _rv = F.project_revenue(ja, G, J.get(ja))
    chk("…y sale de su ganancia: 300 − 25 = 275 (cerrado: lo gastado)",
        _rv["ingreso"] == 300.0 and _rv["ganancia"] == 275.0 and _rv["modelo"] == "trabajo", _rv)
    for r in _recibo_de(ja):
        E.delete(str(r.get("ID")))
    fresco()
    chk("el recibo se borra", E.costo_trabajo(ja, G)["total"] == 0, E.costo_trabajo(ja, G))

    print("\nB) T5 · un trabajo dentro de una obra")
    obra = next((p for p in P.list_projects(grupo=G) if str(p.get("Name", "")).startswith("QA V725 A")), None)
    chk("la obra de prueba (QA V725 A) está", bool(obra), "")
    if obra:
        pid = str(obra["ID"])
        fresco()
        _antes = F.project_revenue(pid, G, P.get_project(pid))
        _av0 = str(P.get_project(pid).get("Progress"))
        _t0 = E.costo_trabajos(pid, G)["total"]
        ok, jb = J.crear(G, tipos["Scaffolding"], "C9 — Test scaffolding on a project (v727)", parent_id=pid,
                         creado_por=QUIEN)
        chk("se crea dentro de la obra", ok and str(J.get(jb).get("ParentID")) == pid, jb)
        ok, m = E.add(jb, G, 40, categoria="Materials", proveedor="ZZ test", descripcion="v727 exercise", creado_por=QUIEN)
        chk("un recibo al trabajo", ok, m)
        fresco()
        _t1 = E.costo_trabajos(pid, G)
        chk("…va al coste de la OBRA (costo_trabajos +40)", round(_t1["total"] - _t0, 2) == 40.0
            and any(i["id"] == jb for i in _t1["items"]), (_t0, _t1))
        _desp = F.project_revenue(pid, G, P.get_project(pid))
        chk("…y a su costo en Profitability (+40)", round(_desp["costo"] - _antes["costo"], 2) == 40.0,
            (_antes["costo"], _desp["costo"]))
        chk("…sin tocar su avance", str(P.get_project(pid).get("Progress")) == _av0, (_av0, P.get_project(pid).get("Progress")))
        _rb = F.project_revenue(jb, G, J.get(jb))
        chk("el trabajo no vale nada por su cuenta (trabajo_obra)", _rb["modelo"] == "trabajo_obra" and _rb["ingreso"] == 0, _rb)
        chk("…ni sale por facturar", INV.pendiente_de_facturar(jb, G, J.get(jb)) == 0, INV.pendiente_de_facturar(jb, G, J.get(jb)))
        for r in _recibo_de(jb):
            E.delete(str(r.get("ID")))
        fresco()
        chk("el recibo se borra y la obra vuelve a su coste", E.costo_trabajos(pid, G)["total"] == _t0,
            E.costo_trabajos(pid, G)["total"])
        ok1, m1 = J.cancelar(jb, QUIEN, "v727 exercise")
        ok2, m2 = J.archivar(jb, QUIEN)
        chk("B se cancela y se archiva", ok1 and ok2, (m1, m2))

    print("\nLimpieza")
    ok, m = P.delete_project(ja)
    fresco()
    chk("A (cerrado y sin facturar) se borra: no queda en «Work to bill»", ok and not J.get(ja)
        and ja not in INV.pendiente_por_proyecto(G, incluir_trabajos=True), m)

print("\n=== %s ===" % ("TODO OK" if not mal else "%d FALLO(S): %s" % (len(mal), mal)))
