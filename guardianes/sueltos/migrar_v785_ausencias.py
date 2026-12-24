# -*- coding: utf-8 -*-
"""v785 · Adelanta las cabeceras de Absences (trampa 59): `CasualHistory`, `AnnualLeaveDays`, `SickLeaveDays` y `LeftOn` al final
de `Login`; `CompanyDay` al final de `Absences`, en cada libro donde la hoja YA existe; y la hoja `CompanyDays`, en el libro de
cliente1. La versión desplegada (v784) las tolera: lee por cabecera y apunta filas con MENOS valores, y no conoce `CompanyDays`.

    py -3.12 sueltos/migrar_v785_ausencias.py            → EN SECO: libro por libro, lo que falta
    py -3.12 sueltos/migrar_v785_ausencias.py --aplicar  → añade las columnas y la hoja, y lo vuelve a leer

⚠️ Con `--aplicar` ESCRIBE en la hoja real (solo cabeceras). Lo leído, en SOLO LECTURA.
"""
import os
import sys
import tomllib

RAIZ = os.path.join(os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__)))), "survey_app")
os.chdir(RAIZ)
sys.path.insert(0, RAIZ)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

import gspread                                                    # noqa: E402
from google.oauth2.service_account import Credentials            # noqa: E402

from core import ausencias, auth, dias_empresa, tenant, timeclock  # noqa: E402

APLICAR = "--aplicar" in sys.argv
SEC = tomllib.load(open(os.path.join(RAIZ, ".streamlit", "secrets.toml"), "rb"))
MAESTRO = SEC["TIMECLOCK_SHEET_ID"]
gc = gspread.authorize(Credentials.from_service_account_info(
    dict(SEC["gcp_service_account"]), scopes=["https://www.googleapis.com/auth/spreadsheets.readonly"]))
libros = {MAESTRO: None}
for g in gc.open_by_key(MAESTRO).worksheet("Groups").get_all_records():
    if str(g.get("Group", "")).strip() and str(g.get("SheetID", "")).strip():
        libros.setdefault(str(g["SheetID"]).strip(), str(g["Group"]).strip())


def cabecera(sid, hoja):
    try:
        return gc.open_by_key(sid).worksheet(hoja).row_values(1)
    except gspread.WorksheetNotFound:
        return None


pend = []
for hoja, heads in ((auth.LOGIN_SHEET, auth.LOGIN_HEADERS), (ausencias.SHEET, ausencias.HEADERS), (dias_empresa.SHEET, dias_empresa.HEADERS)):
    heads = list(heads)
    for sid, g in libros.items():
        cab, q = cabecera(sid, hoja), "maestro" if g is None else f"libro de {g}"
        crear = cab is None and hoja == dias_empresa.SHEET and g == "cliente1"
        faltan = [h for h in heads if h not in (cab or [])]
        print(f"{hoja:12} {q:20}", "se crea" if crear else "sin esa hoja" if cab is None else f"{len(cab)} columnas · faltan {faltan or 'nada'}")
        if crear or (cab is not None and faltan):
            assert cab is None or cab == heads[:len(cab)], ("la cabecera no es la de siempre", hoja, cab)
            pend.append((hoja, heads, sid, g))

if not APLICAR:
    print(f"\nEN SECO: nada escrito. {len(pend)} hoja(s) por migrar.")
    sys.exit(0)
for hoja, heads, sid, g in pend:
    if g is None:
        assert timeclock.sheet_id_para(hoja) == sid, (hoja, "no va al maestro")
        timeclock.get_sheet(hoja, tuple(heads))
    else:
        with tenant.como_grupo(g):
            assert timeclock.sheet_id_para(hoja) == sid, (hoja, g)
            timeclock.get_sheet(hoja, tuple(heads), g)
    cab = cabecera(sid, hoja)
    print(f"  {hoja} · {g or 'maestro'} →", "OK" if cab == heads else f"MAL: {cab}")
