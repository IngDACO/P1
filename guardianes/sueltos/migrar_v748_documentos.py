# -*- coding: utf-8 -*-
"""Migración de v748 · D2 (Files con revisiones): las columnas nuevas `DocID` y `Rev` al final de la hoja `Documents`.

Trampa 59: una columna nueva en `HEADERS` pone la suite en rojo, porque abrir la hoja la MIGRA (escribe). Se adelanta
aquí, con el `get_sheet` de la app, en cada libro donde la hoja YA existe (no crea ninguna), antes de la tanda.
La versión desplegada la tolera: lee por cabecera, apunta la fila de 7 posiciones (las 2 nuevas quedan vacías = un
documento él solo, revisión A) y borra por cabecera (`get_all_records`); nadie escribe Documents por posición.

    py -3.12 sueltos/migrar_v748_documentos.py            → EN SECO: libro por libro, la cabecera de Documents
    py -3.12 sueltos/migrar_v748_documentos.py --aplicar  → añade las dos columnas donde faltan y lo vuelve a leer

⚠️ Con `--aplicar` ESCRIBE en la hoja real (solo la cabecera de Documents). Lo leído, en SOLO LECTURA.
"""
import os
import sys

RAIZ = r"C:\Users\diego\P1\survey_app"
os.chdir(RAIZ)
sys.path.insert(0, RAIZ)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import streamlit as st                                            # noqa: E402
st.session_state["auth"] = {"usuario": "migracion-v748", "nombre": "Documents migration v748",
                            "rol": "owner", "grupo": ""}
import gspread                                                    # noqa: E402
import tomllib                                                    # noqa: E402
from google.oauth2.service_account import Credentials            # noqa: E402

from core import projects as P                                   # noqa: E402
from core import tenant, timeclock                                # noqa: E402

APLICAR = "--aplicar" in sys.argv
SEC = tomllib.load(open(os.path.join(RAIZ, ".streamlit", "secrets.toml"), "rb"))
MAESTRO = SEC["TIMECLOCK_SHEET_ID"]
gc = gspread.authorize(Credentials.from_service_account_info(
    dict(SEC["gcp_service_account"]), scopes=["https://www.googleapis.com/auth/spreadsheets.readonly"]))
_m = gc.open_by_key(MAESTRO)
grupos = [(str(g.get("Group", "")).strip(), str(g.get("SheetID", "")).strip() or MAESTRO)
          for g in _m.worksheet("Groups").get_all_records() if str(g.get("Group", "")).strip()]
# un libro, una vez: el maestro (sin grupo) y cada libro propio con el primer grupo que lo usa
libros = {MAESTRO: None}
for g, sid in grupos:
    if sid != MAESTRO and sid not in libros:
        libros[sid] = g


def cabecera(sid):
    try:
        return gc.open_by_key(sid).worksheet(P.DOCUMENTS_SHEET).row_values(1)
    except gspread.WorksheetNotFound:
        return None


print("HEADERS de la app:", P.DOCUMENTS_HEADERS)
pend = []
for sid, g in libros.items():
    cab = cabecera(sid)
    _q = "maestro" if g is None else "libro de %s" % g
    if cab is None:
        print("  %-22s sin hoja Documents (no se crea)" % _q)
        continue
    faltan = [h for h in P.DOCUMENTS_HEADERS if h not in cab]
    print("  %-22s %d columnas · faltan %s" % (_q, len(cab), faltan or "nada"))
    if faltan:
        assert cab == P.DOCUMENTS_HEADERS[:len(cab)], ("la cabecera no es la de siempre", cab)
        pend.append((sid, g))

if not APLICAR:
    print("\nEN SECO: nada escrito. %d libro(s) por migrar." % len(pend))
    sys.exit(0)

for sid, g in pend:
    if g is None:
        timeclock.get_sheet(P.DOCUMENTS_SHEET, tuple(P.DOCUMENTS_HEADERS))
    else:
        with tenant.como_grupo(g):
            assert timeclock.sheet_id_para(P.DOCUMENTS_SHEET) == sid, (g, timeclock.sheet_id_para(P.DOCUMENTS_SHEET), sid)
            # ⚠️ el grupo EXPLÍCITO: `get_sheet` va en caché por (hoja, cabecera, grupo) y, con el del maestro ya
            # abierto, sin él devolvía el handle del MAESTRO aunque el ámbito fuera el de este grupo
            timeclock.get_sheet(P.DOCUMENTS_SHEET, tuple(P.DOCUMENTS_HEADERS), g)
    cab = cabecera(sid)
    print("  %s → %s" % ("maestro" if g is None else g, "OK" if cab == P.DOCUMENTS_HEADERS else "MAL: %s" % cab))
