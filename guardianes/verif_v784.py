# -*- coding: utf-8 -*-
"""v784 · El resumen de la mañana desde el PC de la oficina, con GitHub de respaldo (24/12/2026).

Del 15 al 23/12/2026 el trabajo de GitHub no cayó en la franja de 7 a 11 cinco mañanas de nueve, y nadie recibió nada.

1. `resumen_manana.ps1`: una pasada lanza el MISMO script y deja una línea en el registro, con su código de salida.
2. `resumen_manana.ps1 -Instalar`: la tarea de Windows, con todas sus pasadas dentro de la franja del envío.
3. Como lo lanzan dos, se vuelve a mirar `LastSent` justo antes de mandar: preparar el texto tarda.
4. Accounting: lo que no se ha enviado es a la organización CONECTADA, no «a Xero».

Sin red ni escrituras: la tarea no se crea (`-Ensayo`) y el script de la pasada es uno de juguete.
"""
import datetime as dt
import os
import re
import shutil
import subprocess
import sys
import tempfile

RAIZ = r"C:\Users\diego\P1\survey_app"
sys.path.insert(0, RAIZ)
os.chdir(RAIZ)
REPO = os.path.dirname(RAIZ)
FALLOS, N_OK = [], [0]


def chk(nombre, cond, detalle=""):
    print(("  OK    " if cond else "  FALLO ") + nombre + ("" if cond else f"\n          → {detalle!r}"[:900]))
    if cond:
        N_OK[0] += 1
    else:
        FALLOS.append(nombre)


from streamlit.testing.v1 import AppTest                                       # noqa: E402
from core import clock, notify, resumen_dia as RD, resumen_envio as RE         # noqa: E402

TMP = tempfile.mkdtemp(prefix="verif_v784_")
PS1 = os.path.join(TMP, "resumen_manana.ps1")
LOG = os.path.join(TMP, "registro", "resumen.log")
shutil.copy(os.path.join(REPO, "resumen_manana.ps1"), PS1)
os.mkdir(os.path.join(TMP, "survey_app"))


def powershell(*orden):
    return subprocess.run(["powershell", "-NoProfile", "-ExecutionPolicy", "Bypass", *orden], capture_output=True, text=True,
                          encoding="utf-8", errors="replace", stdin=subprocess.DEVNULL, timeout=120)


print("\n1. Una pasada")


def pasada(script):
    with open(os.path.join(TMP, "survey_app", "resumen_manana.py"), "w", encoding="utf-8") as f:
        f.write(script)
    r = powershell("-File", PS1, "-Carpeta", os.path.dirname(LOG))
    with open(LOG, encoding="utf-8-sig") as f:
        return r.returncode, f.read().splitlines()


_c, _l = pasada("print('empresas 1 | enviados 1')\n")
chk("lanza el script de la app, que está junto a él, y apunta lo que dice con su hora",
    _c == 0 and len(_l) == 1 and re.fullmatch(r"\d{4}-\d\d-\d\d \d\d:\d\d \| empresas 1 \| enviados 1 \| salida 0", _l[0]), (_c, _l))
_c, _l = pasada("import sys\nprint('No se pudo enviar: X')\nprint('otra', file=sys.stderr)\nsys.exit(1)\n")
chk("⚠️ si falla, la tarea lo dice (sale con su código) y el registro lo guarda en UNA línea, detrás de la anterior",
    _c == 1 and len(_l) == 2 and "No se pudo enviar: X" in _l[1] and "otra" in _l[1] and _l[1].endswith("| salida 1"), (_c, _l))
_c, _l = pasada("import sys\nprint('leído: %r' % sys.stdin.read())\n")
chk("no se queda esperando un teclado que no hay", _c == 0 and "''" in _l[-1], (_c, _l[-1:]))

print("\n2. La tarea")
# ⚠️ NUNCA se toca el Programador de tareas: `-Ensayo` lo dice y sale antes. Sin ese freno en su sitio, NO se lanza (una rotura
# rehacía la tarea de verdad); y por si acaso, la orden que la crea lleva un alias, que manda sobre el comando.
with open(PS1, encoding="utf-8") as f:
    _fte = re.sub(r"(?m)^\s*#.*$", "", f.read())
_freno = re.search(r"if \(\$Ensayo\) \{[^}]*?\n        exit 0\n    \}\n", re.sub(r"\$\([^\n]*?\)\"", '"', _fte))
_seguro = bool(_freno) and _fte.count("Register-ScheduledTask") == 1 and _fte.index("if ($Ensayo)") < _fte.index("Register-ScheduledTask") \
    and _fte.count("$Ensayo") == 2
chk("⚠️ el ensayo sale ANTES de crear la tarea (si no, este guardián no lo lanza)", _seguro)
_o = powershell("-Command", "function No-Se-Crea { 'CREADA=si' }; Set-Alias -Name Register-ScheduledTask -Value No-Se-Crea -Option AllScope; "
                            "& '%s' -Instalar -Ensayo -Carpeta '%s'" % (PS1, os.path.dirname(LOG))) if _seguro else None
T = dict(x.split("=", 1) for x in _o.stdout.splitlines() if "=" in x) if _o else {}
chk("la tarea es de cada día, y el ensayo no la crea", T.get("DIAS") == "1" and "CREADA" not in T, (T, _o.stderr[-400:] if _o else ""))
chk("⚠️ …y se llama como la buscan las demás", '-TaskName "COPEX resumen" -TaskPath "\\COPEX\\" -Trigger $cuando -Settings $como -Principal $quien -Action $que' in _fte)


def minutos(iso):
    m = re.fullmatch(r"PT(?:(\d+)H)?(?:(\d+)M)?", iso or "")
    return int(m.group(1) or 0) * 60 + int(m.group(2) or 0) if m else 0


_m = re.fullmatch(r"\d{4}-\d\d-\d\dT(\d\d):(\d\d):00", T.get("INICIO", ""))
chk("⚠️ la hora de inicio, SIN huso: con él, al cambiar la hora pasaba a las 6", bool(_m), T.get("INICIO"))
_ini, _paso, _dura = (int(_m.group(1)) * 60 + int(_m.group(2)) if _m else 0), minutos(T.get("CADA")), minutos(T.get("DURA"))
_horas = [dt.datetime(2026, 12, 24) + dt.timedelta(minutes=_ini + k) for k in range(0, _dura + 1, _paso or 9999)]
chk("⚠️ TODAS sus pasadas caen en la franja del envío, desde el primer cuarto de hora hasta el último",
    len(_horas) == 16 and all(RE.toca(h) for h in _horas) and _horas[0].hour == RE.HORA_DESDE and _horas[0].minute < 15
    and not RE.toca(_horas[-1] + dt.timedelta(minutes=_paso)), [h.strftime("%H:%M") for h in _horas])
chk("no a las en punto: a esa hora lo intenta GitHub", _ini % 15 != 0, _ini)
chk("si el PC estaba apagado, en cuanto se enciende; también con batería", T.get("ALVOLVER") == "True" and T.get("BATERIA") == "False", T)
chk("dos pasadas a la vez no, y una colgada se corta antes de la siguiente", T.get("DOS") == "IgnoreNew" and 0 < minutos(T.get("TOPE")) < _paso, T)
_vbs = os.path.join(os.path.dirname(LOG), "oculto.vbs")
_v = [x for x in open(_vbs, encoding="ascii").read().splitlines() if x.strip()] if os.path.exists(_vbs) else []
chk("⚠️ el lanzador (sin ventana) es UNA orden, llama a este script y devuelve su código",
    len(_v) == 2 and _v[0].startswith("'") and _v[1].startswith('WScript.Quit CreateObject("WScript.Shell").Run("powershell.exe ')
    and ('-File ""%s"""' % PS1).lower() in _v[1].lower() and _v[1].endswith(", 0, True)"), _v)
chk("…y es lo que lanza la tarea", T.get("LANZA", "").startswith("wscript.exe ") and "oculto.vbs" in T.get("LANZA", ""), T.get("LANZA"))

print("\n3. Lo lanzan dos: una vez al día")
_REAL = {(m, n): getattr(m, n) for m, n in ((RE, "_ws"), (RE, "_admins_activos"), (RE, "_invalidate"), (RD, "del_dia"), (RD, "como_texto"),
                                            (notify, "notify_user"), (clock, "now"), (RE.time, "sleep"))}
from core import hojas                                                         # noqa: E402
_REAL[(hojas, "registros")] = hojas.registros
HOY = dt.datetime(2026, 12, 24, 7, 2)
FILAS, MANDADOS, LOTES = [], [], []


class Hoja:
    """`col_values` da la columna ENTERA, con su cabecera, y corta las vacías del final: como gspread."""

    def __init__(self, fallo=None):
        self.fallo = fallo

    def col_values(self, n):
        if self.fallo:
            raise self.fallo
        v = [RE.HEADERS[n - 1]] + [str(f.get(RE.HEADERS[n - 1], "")) for f in FILAS]
        while v and not v[-1]:
            v.pop()
        return v

    def batch_update(self, lote, **k):
        LOTES.append([(c["range"], c["values"][0][0]) for c in lote])


def envia(filas, entretanto=None, fallo=None):
    """`entretanto`: lo que el OTRO apunta mientras este prepara el texto."""
    FILAS[:] = [dict(f) for f in filas]
    MANDADOS.clear()
    LOTES.clear()
    lote = [dict(f) for f in filas]                    # lo que leyó al empezar
    hojas.registros = lambda *a, **k: [dict(f) for f in lote]
    RE._ws = lambda: Hoja(fallo)
    RE._admins_activos = lambda g: {"ana", "luis", "eva"}
    RE._invalidate = lambda: None
    RE.time.sleep = lambda s: None
    clock.now = lambda *a: HOY

    def _prepara(g, u, idi):
        for i, v in (entretanto or {}).items():
            FILAS[i]["LastSent"] = v
        return {"titular": "x", "puntos": [], "hora": "07:02"}, ""
    RD.del_dia, RD.como_texto = _prepara, lambda r: ["x"]
    notify.notify_user = lambda u, *a, **k: MANDADOS.append(u) or {"email": True, "telegram": False}
    return RE.enviar_empresa("G")


def fila(u, idi="en", ult=""):
    return {"User": u, "Group": "G", "Language": idi, "Active": "YES", "Since": "", "LastSent": ult, "Updated": ""}


_c = envia([fila("Ana", ult="2026-12-23 07:02"), fila("Luis")])
chk("lo de cada mañana: a los dos, y apuntado", sorted(MANDADOS) == ["Ana", "Luis"] and _c["enviados"] == 2 and _c["ya_hoy"] == 0
    and LOTES == [[("F2", "2026-12-24 07:02"), ("F3", "2026-12-24 07:02")]], (MANDADOS, _c, LOTES))
_c = envia([fila("Ana", ult="2026-12-23 07:02"), fila("Luis")], entretanto={0: "2026-12-24 07:01"})
chk("⚠️ si el otro lo mandó mientras este preparaba el texto, a esa persona NO se le manda otra vez",
    MANDADOS == ["Luis"] and _c["enviados"] == 1 and _c["ya_hoy"] == 1 and LOTES == [[("F3", "2026-12-24 07:02")]], (MANDADOS, _c, LOTES))
_c = envia([fila("Ana"), fila("Luis")], entretanto={0: "2026-12-24 07:01", 1: "24/12/2026 07:01"})
chk("…a nadie, si ya lo tienen todos (y no se escribe nada)", MANDADOS == [] and _c["enviados"] == 0 and _c["ya_hoy"] == 2 and LOTES == [], (MANDADOS, _c, LOTES))
_c = envia([fila("Ana", "es"), fila("Luis"), fila("Eva", "es")], entretanto={2: "2026-12-24 07:01"})
chk("⚠️ con dos idiomas, cada fila es la suya", sorted(MANDADOS) == ["Ana", "Luis"] and _c["ya_hoy"] == 1, (MANDADOS, _c))
_c = envia([fila("Ana")], fallo=RuntimeError("429"))
chk("⚠️ si no se puede releer, se manda igual (dos es mejor que ninguno)", MANDADOS == ["Ana"] and _c["enviados"] == 1, (MANDADOS, _c))
for (_mod, _n), _f in _REAL.items():
    setattr(_mod, _n, _f)

print("\n4. Accounting: a la organización conectada")
GUION = r'''
import sys
sys.path.insert(0, r"C:\Users\diego\P1\survey_app")
import importlib
import streamlit as st
from core import xero_ui, xero as X, contable, invoices
importlib.reload(xero_ui)
st.session_state["auth"] = {"rol": "administrator", "usuario": "adm", "grupo": "G"}
X.configuracion = lambda: {"ok": True, "faltan": [], "problemas": [], "redirect": ""}
X.estado = lambda g: {"conectada": True, "estado": "connected", "tenant": "Demo", "desde": "x", "por": "adm", "tenant_id": "HOY"}
X.estado_envio = lambda g: "DRAFT"
contable.mapa = lambda g: {"cuentas": {"xero": {contable.VENTAS: "200"}}}
xero_ui._pendientes = lambda g, d, h: {"pendientes": [], "enviables": 0}
invoices.list_facturas = lambda g: [{"ID": "FAC-1", "Group": "G", "XeroInvoiceID": "X1", "XeroTenantID": st.session_state["_TEN"]}]
xero_ui.render_conexion("G")
'''


def pantalla(tenant):
    at = AppTest.from_string(GUION, default_timeout=60)
    at.session_state["_TEN"] = tenant
    at.run()
    return " ".join(str(c.value) for c in at.caption), [b.key for b in at.button], [str(e.value) for e in at.exception]


_t, _b, _e = pantalla("AYER")
chk("⚠️ con facturas enviadas a OTRA organización, lo dice de la conectada (decía «to Xero yet», y no era verdad)",
    not _e and "No invoice has been sent to this Xero organisation yet" in _t and "xero_traer_cobros" not in _b, (_t[-400:], _e))
_t, _b, _e = pantalla("HOY")
chk("…y con una en ella, el botón de traer los cobros", not _e and "No invoice has been sent" not in _t and "xero_traer_cobros" in _b, (_t[-300:], _b, _e))

shutil.rmtree(TMP, ignore_errors=True)
print("\n=== %d comprobaciones · %d fallos ===" % (N_OK[0] + len(FALLOS), len(FALLOS)))
print("TODO OK" if not FALLOS else "FALLOS: %s" % FALLOS)
sys.exit(1 if FALLOS else 0)
