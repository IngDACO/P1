# -*- coding: utf-8 -*-
"""Las hojas de Google de COPEX, en Excel y en el disco local (regla del usuario del 06/12/2026: «todo lo relacionado
con el proyecto de copex debe tener su copia en el drive y en el disco local»). Lo lanza `copia_copex.ps1`.

Por ID, no por nombre (v728): el libro MAESTRO (`TIMECLOCK_SHEET_ID`) y el de CADA empresa que tiene el suyo
(`Groups.SheetID`). Antes rclone buscaba «COPEX*» y «Fichajes COPEX*» en la raíz del Drive: el libro de un cliente
nuevo con otro nombre, o en otra carpeta, no se habría copiado nunca.

SOLO lectura (scopes `*.readonly`, la cuenta de servicio de la app, que ya tiene acceso a todos). No imprime secretos.
    py -3.12 exportar_hojas.py [C:\\CopeX_copia_drive\\hojas]
"""
import pathlib
import re
import sys
import tomllib

from google.auth.transport.requests import AuthorizedSession
from google.oauth2.service_account import Credentials

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
AQUI = pathlib.Path(__file__).resolve().parent
SECRETOS = AQUI / "survey_app" / ".streamlit" / "secrets.toml"
DESTINO = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else r"C:\CopeX_copia_drive\hojas")
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"
SCOPES = ["https://www.googleapis.com/auth/drive.readonly", "https://www.googleapis.com/auth/spreadsheets.readonly"]


def _limpio(nombre: str) -> str:
    return re.sub(r'[<>:"/\\|?*\x00-\x1f]', "_", nombre).strip(" .") or "sin nombre"


def main() -> int:
    sec = tomllib.loads(SECRETOS.read_text(encoding="utf-8"))
    s = AuthorizedSession(Credentials.from_service_account_info(dict(sec["gcp_service_account"]), scopes=SCOPES))
    maestro = str(sec["TIMECLOCK_SHEET_ID"]).strip()
    # los libros de cada empresa: la columna SheetID de `Groups` (en el maestro)
    r = s.get("https://sheets.googleapis.com/v4/spreadsheets/%s/values/Groups" % maestro, timeout=60)
    r.raise_for_status()
    filas = r.json().get("values", [])
    cab = filas[0] if filas else []
    ids = [maestro]
    if "SheetID" in cab:
        k = cab.index("SheetID")
        for f in filas[1:]:
            sid = (f[k] if len(f) > k else "").strip()
            if sid and sid not in ids:
                ids.append(sid)
    DESTINO.mkdir(parents=True, exist_ok=True)
    nombres, fallos = {}, 0
    for sid in ids:
        try:
            m = s.get("https://www.googleapis.com/drive/v3/files/%s" % sid,
                      params={"fields": "name", "supportsAllDrives": "true"}, timeout=60)
            m.raise_for_status()
            nom = _limpio(m.json().get("name", sid))
            if nom in nombres.values():                  # dos libros con el mismo nombre: el ID los separa
                nom = "%s (%s)" % (nom, sid[:8])
            nombres[sid] = nom
            x = s.get("https://www.googleapis.com/drive/v3/files/%s/export" % sid, params={"mimeType": XLSX},
                      timeout=300)
            x.raise_for_status()
            (DESTINO / (nom + ".xlsx")).write_bytes(x.content)
            print("  %-40s %7.1f KB  (%s)" % (nom, len(x.content) / 1024, "maestro" if sid == maestro else "empresa"))
        except Exception as e:
            fallos += 1
            print("  FALLO al exportar el libro %s…: %s" % (sid[:8], str(e)[:160]))
    print("%d libro(s) exportados a %s%s" % (len(ids) - fallos, DESTINO, ", %d FALLO(S)" % fallos if fallos else ""))
    return 1 if fallos else 0


if __name__ == "__main__":
    sys.exit(main())
