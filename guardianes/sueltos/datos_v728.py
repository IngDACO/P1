# -*- coding: utf-8 -*-
"""v728 · Dos arreglos de DATOS en cliente1, vistos al medir v727 (con el «arreglalo» del usuario del 07/12):

  H5) JOB-0003 (convertido en v726 desde PRJ-0033) guardó el precio de su cotización SIN el coste cotizado: su
      ganancia salía al 100 % e inflaba «Jobs' profit». El coste se calcula de SU cotización (COT-0005) con la misma
      cuenta que `quotes.aceptar_y_crear_trabajo` (`Q.totales(...)["costo"]`), no se teclea.
  H2) Los trabajos de PRUEBA de los ejercicios de v726 (JOB-0004…0007, «C8 — Test …») y v727 (JOB-0010, «C9 — Test …»),
      archivados: dos de ellos (cerrados sin facturar) sumaban $1,000 de mentira en «Work to bill». Se BORRAN; antes,
      cada uno tiene que ser de prueba (nombre «C8 — Test» / «C9 — Test», cliente de prueba o anexo de QA, archivado).

Copia de las filas antes de tocar nada en C:\\CopeX\\migraciones\\v728. Se lanza con cwd=survey_app, SIN el arnés
(escribe a propósito). Ni jobs.py ni delete_project avisan a nadie.
"""
import json
import pathlib
import sys
import warnings

warnings.filterwarnings("ignore")
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
sys.path.insert(0, ".")
from core import tenant                                          # noqa: E402
from core import finance as F                                    # noqa: E402
from core import invoices as INV                                 # noqa: E402
from core import jobs as J                                       # noqa: E402
from core import projects as P                                   # noqa: E402
from core import quotes as Q                                     # noqa: E402

G, QUIEN = "cliente1", "datos-v728"
PRUEBAS = ("JOB-0004", "JOB-0005", "JOB-0006", "JOB-0007", "JOB-0010")
COPIA = pathlib.Path(r"C:\CopeX\migraciones\v728")
mal = []


def chk(desc, cond, det=""):
    print(("  ok    " if cond else "  FALLO ") + desc + ("" if cond else "   ↳ %s" % (det,)))
    if not cond:
        mal.append(desc)


def fresco():
    for m in (P, INV, J, Q):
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


with tenant.como_grupo(G):
    COPIA.mkdir(parents=True, exist_ok=True)
    _filas = {jid: J.get(jid) for jid in ("JOB-0003",) + PRUEBAS}
    (COPIA / "filas_antes.json").write_text(json.dumps(_filas, ensure_ascii=False, indent=1, default=str),
                                            encoding="utf-8")
    print("copia:", COPIA / "filas_antes.json")

    print("\nH5) JOB-0003: el coste de su cotización")
    j3 = J.get("JOB-0003")
    pr = dict(J.datos(j3).get("precio") or {})
    c = Q.get_cotizacion(pr.get("cotizacion", ""))
    chk("la cotización es la suya y apunta al trabajo", c and str(c.get("ProjectID")) == "JOB-0003", (pr, c and c.get("ID")))
    _tot = Q.totales(Q.lineas_de(c), F._num(c.get("TaxPct")))
    chk("su precio guardado es el subtotal de la cotización", round(F._num(pr.get("precio")), 2)
        == round(F._num(_tot["subtotal"]), 2), (pr.get("precio"), _tot["subtotal"]))
    if "costo" in pr:
        print("  (ya tenía coste: no se toca)", pr.get("costo"))
    else:
        nuevo = {**pr, "costo": round(F._num(_tot["costo"]), 2)}
        ok, m = J.editar("JOB-0003", QUIEN, precio=nuevo)
        chk("se guarda el coste cotizado", ok, m)
    fresco()
    pr2 = J.datos(J.get("JOB-0003")).get("precio") or {}
    chk("…y SOBREVIVE a la normalización (leído de vuelta): coste = %s" % _tot["costo"],
        round(F._num(pr2.get("costo")), 2) == round(F._num(_tot["costo"]), 2)
        and round(F._num(pr2.get("precio")), 2) == round(F._num(_tot["subtotal"]), 2)
        and pr2.get("cotizacion") == "COT-0005" and F._num(pr2.get("horas")) == F._num(pr.get("horas")), pr2)
    rv = F.project_revenue("JOB-0003", G, J.get("JOB-0003"))
    chk("su ganancia es precio − coste cotizado (%s)" % round(_tot["subtotal"] - _tot["costo"], 2),
        rv["ganancia"] == round(F._num(_tot["subtotal"]) - F._num(_tot["costo"]), 2), rv)

    print("\nH2) Los trabajos de prueba")
    for jid in PRUEBAS:
        j = J.get(jid)
        if not j:
            print("  (%s ya no está)" % jid)
            continue
        _nom = str(j.get("Name", ""))
        _es_prueba = (_nom.startswith("C8 — Test") or _nom.startswith("C9 — Test")) and J.estado(j) == J.ARCHIVADO \
            and (str(j.get("Client", "")) == "ZZ test" or str(j.get("ParentID", "")) == "PRJ-0052")
        chk("%s es de prueba (%s · %s)" % (jid, _nom, J.estado(j)), _es_prueba, j)
        if not _es_prueba:
            continue
        ok, m = P.delete_project(jid)
        chk("%s se borra" % jid, ok, m)
    fresco()
    _pend = INV.pendiente_por_proyecto(G, incluir_trabajos=True)
    chk("ninguno queda en «Work to bill»", not any(jid in _pend for jid in PRUEBAS), {k: _pend.get(k) for k in PRUEBAS})
    chk("ninguno queda en la hoja", not any(J.get(jid) for jid in PRUEBAS), [jid for jid in PRUEBAS if J.get(jid)])

print("\n=== %s ===" % ("TODO OK" if not mal else "%d FALLO(S): %s" % (len(mal), mal)))
