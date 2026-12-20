# -*- coding: utf-8 -*-
"""Migración de v757 · D7 (el oficio por persona): `SellRate` al final de `Catalogue` y `Trade` al final de `Login`.

Trampa 59: una columna nueva en `HEADERS` pone la suite en rojo, porque abrir la hoja la MIGRA (escribe). Se adelanta
aquí, con el `get_sheet` de la app, en cada libro donde la hoja YA existe (no crea ninguna), antes de la tanda.
La versión desplegada la tolera: las dos hojas se leen por cabecera (`get_all_records`); el alta de un artículo
(`catalogo.crear`) y la de una persona (`auth.add_user`) apuntan la fila por posición con MENOS valores (la columna
nueva queda vacía = sin precio de venta / sin oficio), y el resto se escribe por cabecera (`_COL`, `update_cell`).

    py -3.12 sueltos/migrar_v757_oficio.py            → EN SECO: libro por libro, las dos cabeceras
    py -3.12 sueltos/migrar_v757_oficio.py --aplicar  → añade las columnas donde faltan y lo vuelve a leer

⚠️ Con `--aplicar` ESCRIBE en la hoja real (solo la cabecera). Lo leído, en SOLO LECTURA.
"""
import os
import sys

RAIZ = r"C:\Users\diego\P1\survey_app"
os.chdir(RAIZ)
sys.path.insert(0, RAIZ)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import streamlit as st                                            # noqa: E402
st.session_state["auth"] = {"usuario": "migracion-v757", "nombre": "Trade migration v757",
                            "rol": "owner", "grupo": ""}
import gspread                                                    # noqa: E402
import tomllib                                                    # noqa: E402
from google.oauth2.service_account import Credentials            # noqa: E402

from core import auth, catalogo as CAT                            # noqa: E402
from core import tenant, timeclock                                # noqa: E402

APLICAR = "--aplicar" in sys.argv
SEC = tomllib.load(open(os.path.join(RAIZ, ".streamlit", "secrets.toml"), "rb"))
MAESTRO = SEC["TIMECLOCK_SHEET_ID"]
gc = gspread.authorize(Credentials.from_service_account_info(
    dict(SEC["gcp_service_account"]), scopes=["https://www.googleapis.com/auth/spreadsheets.readonly"]))
_m = gc.open_by_key(MAESTRO)
grupos = [(str(g.get("Group", "")).strip(), str(g.get("SheetID", "")).strip() or MAESTRO)
          for g in _m.worksheet("Groups").get_all_records() if str(g.get("Group", "")).strip()]
libros = {MAESTRO: None}
for g, sid in grupos:
    if sid != MAESTRO and sid not in libros:
        libros[sid] = g

HOJAS = [(CAT.SHEET, list(CAT.HEADERS)), (auth.LOGIN_SHEET, list(auth.LOGIN_HEADERS))]


def cabecera(sid, hoja):
    try:
        return gc.open_by_key(sid).worksheet(hoja).row_values(1)
    except gspread.WorksheetNotFound:
        return None


pend = []
for hoja, heads in HOJAS:
    print("%s · HEADERS de la app: %s" % (hoja, heads))
    for sid, g in libros.items():
        cab = cabecera(sid, hoja)
        _q = "maestro" if g is None else "libro de %s" % g
        if cab is None:
            print("  %-22s sin hoja %s (no se crea)" % (_q, hoja))
            continue
        faltan = [h for h in heads if h not in cab]
        print("  %-22s %d columnas · faltan %s" % (_q, len(cab), faltan or "nada"))
        if faltan:
            assert cab == heads[:len(cab)], ("la cabecera no es la de siempre", hoja, cab)
            pend.append((hoja, heads, sid, g))

if not APLICAR:
    print("\nEN SECO: nada escrito. %d hoja(s) por migrar." % len(pend))
    sys.exit(0)

for hoja, heads, sid, g in pend:
    if g is None:
        timeclock.get_sheet(hoja, tuple(heads))
    else:
        with tenant.como_grupo(g):
            assert timeclock.sheet_id_para(hoja) == sid, (g, timeclock.sheet_id_para(hoja), sid)
            timeclock.get_sheet(hoja, tuple(heads), g)
    cab = cabecera(sid, hoja)
    print("  %s · %s → %s" % (hoja, "maestro" if g is None else g, "OK" if cab == heads else "MAL: %s" % cab))
