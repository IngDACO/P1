# -*- coding: utf-8 -*-
"""v744 · Material de PRUEBA en cliente1 para medir EN PRODUCCIÓN la pregunta de «Reject» (B7), y su limpieza.

  py -3.12 ../guardianes/sueltos/ejercitar_rechazo_v744_real.py crear        → una solicitud de vacaciones PENDIENTE de un
                                                                               usuario de campo de prueba (no avisa a nadie)
  py -3.12 ../guardianes/sueltos/ejercitar_rechazo_v744_real.py mirar AID    → su estado en la hoja (solo lectura)
  py -3.12 ../guardianes/sueltos/ejercitar_rechazo_v744_real.py limpiar AID  → la cancela como oficina (no avisa a nadie)

Se lanza con cwd=survey_app, SIN el arnés (escribe a propósito). `solicitar` y `cancelar` del motor no avisan: el aviso
a la persona lo manda la PANTALLA al decidir, y en la medición solo se pulsa «Reject» y «Back».
"""
import sys
import warnings

warnings.filterwarnings("ignore")
sys.path.insert(0, ".")
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from core import tenant                                          # noqa: E402
from core import ausencias as AU                                 # noqa: E402
from core import auth                                            # noqa: E402

G, QUIEN = "cliente1", "ejercicio-v744"
DESDE, HASTA = "2027-01-11", "2027-01-12"


def fresco():
    try:
        AU._invalidate()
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
        _campo = [u for u in auth.list_users()
                  if str(u.get("Group", u.get("Grupo", ""))) == G
                  and str(u.get("Role", u.get("Rol", ""))) in ("campo", "field")
                  and str(u.get("Active", u.get("Activo", "SI"))).upper() in ("SI", "YES", "TRUE", "1")]
        assert _campo, "no hay usuarios de campo en cliente1"
        u = _campo[0]
        usr = str(u.get("User", u.get("Usuario", "")))
        nom = str(u.get("Name", u.get("Nombre", usr)))
        print("persona:", usr, "·", nom)
        ok, res = AU.solicitar(G, usr, nom, AU.VACACIONES, DESDE, HASTA, motivo="Test request (v744) — do not approve")
        print("solicitud:", ok, res)
        fresco()
        print("  pendientes:", [(r["ID"], r.get("User"), r.get("From"), r.get("To")) for r in AU.pendientes(G)])
    elif modo == "mirar":
        fresco()
        r = AU.get(sys.argv[2]) or {}
        print({k: r.get(k) for k in ("ID", "User", "From", "To", "Status", "ResolvedBy", "Note")})
    elif modo == "limpiar":
        print(AU.cancelar(sys.argv[2], QUIEN, gestor=True))
        fresco()
        r = AU.get(sys.argv[2]) or {}
        print({k: r.get(k) for k in ("ID", "Status", "ResolvedBy")})
    else:
        print(__doc__)
