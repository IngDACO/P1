# -*- coding: utf-8 -*-
"""v733 · Material de PRUEBA en cliente1 para ejercitar «Needs you today» EN PRODUCCIÓN (método v344), y su limpieza.

  py -3.12 ../guardianes/sueltos/ejercitar_necesita_v733_real.py crear      → un pedido ATRASADO (para «Chase» → New date) y una alarma de campo (para «Resolve»)
  py -3.12 ../guardianes/sueltos/ejercitar_necesita_v733_real.py mirar OID AID [CID]  → lo que quedó en la hoja (solo lectura)
  py -3.12 ../guardianes/sueltos/ejercitar_necesita_v733_real.py limpiar OID → cancela el pedido de prueba

Se lanza con cwd=survey_app, SIN el arnés (escribe a propósito). `create_alert` NO avisa a nadie (`report_problem` sí).
"""
import sys
import warnings

warnings.filterwarnings("ignore")
sys.path.insert(0, ".")
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from core import tenant                                          # noqa: E402
from core import alerts as AL                                    # noqa: E402
from core import orders as O                                     # noqa: E402
from core import projects as P                                   # noqa: E402

G, QUIEN = "cliente1", "ejercicio-v733"
PID = "PRJ-0038"


def fresco():
    for m in (P, O, AL):
        try:
            m._invalidate()
        except Exception:
            pass
    try:
        import streamlit as st
        st.cache_data.clear()
    except Exception:
        pass


modo = sys.argv[1] if len(sys.argv) > 1 else ""
with tenant.como_grupo(G):
    if modo == "crear":
        prj = P.get_project(PID) or {}
        assert str(prj.get("Group", "")) == G, prj.get("Group")
        print("obra:", PID, prj.get("Name"), "·", prj.get("Status"))
        ok, msg = O.crear(PID, G, "Test supplier (v733)", 10, "Test order (v733) — set the supplier's new date",
                          fecha_esperada="2026-12-03", nota="v733 test", creado_por=QUIEN)
        print("pedido:", ok, msg)
        fresco()
        _at = [o for o in O.atrasadas(G) if "v733" in str(o.get("Description", ""))]
        print("  atrasado (sale en Needs you today):", [(o["ID"], o.get("ExpectedDate"), o.get("dias")) for o in _at])
        ok, aid = AL.create_alert(PID, G, "campo", "problema", "Test alarm (v733) — resolve it from the Home", QUIEN)
        print("alarma:", ok, aid)
        fresco()
        _al = [a for a in AL._alarmas_visibles() if str(a.get("ID")) == str(aid)]
        print("  visible:", [(a["ID"], a.get("Group"), a.get("Status"), a.get("Type")) for a in _al])
    elif modo == "mirar":
        fresco()
        oid, aid = sys.argv[2], sys.argv[3]
        o = next((r for r in O.list_group(G) if str(r.get("ID")) == oid), None)
        print("pedido:", {k: (o or {}).get(k) for k in ("ID", "Status", "ExpectedDate", "Note")})
        a = next((r for r in AL._alarmas_visibles() if str(r.get("ID")) == aid), None)
        print("alarma:", {k: (a or {}).get(k) for k in ("ID", "Status", "ResolvedBy", "ResolvedDate", "Resolution")})
    elif modo == "limpiar":
        oid = sys.argv[2]
        print("cancelar", oid, O.cancelar(oid))
        fresco()
        o = next((r for r in O.list_group(G) if str(r.get("ID")) == oid), None)
        print("pedido:", {k: (o or {}).get(k) for k in ("ID", "Status", "ExpectedDate", "Note")})
    else:
        print(__doc__)
