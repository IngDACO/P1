# -*- coding: utf-8 -*-
"""v544 · LA PANTALLA HOME DEL ADMIN, PROBADA ACCIÓN POR ACCIÓN EN PRODUCCIÓN.

Lo que salió al recorrerla con la cuenta admin (08/10/2026), y lo que aquí se protege
EJECUTANDO las pantallas reales con AppTest:

1. Las tarjetas KPI no se leían: Streamlit 1.64 pinta la etiqueta de un botón EN COLUMNAS
   en una sola línea (`nowrap` + elipsis, los <p> en línea). Se leía «AC…», «PR…», «HO…».
2. El MISMO pin del mapa no se podía volver a abrir: pin → «Back to the list» → mismo pin =
   nada. `st_folium` devuelve el último clic en cada pasada y el filtro de repetidos lo
   descartaba para siempre.
3. La tarjeta «Hours · 4 h» suma todo el histórico y Horas abría en «Today»: «No time
   entries in the period».
4. La campana decía «No alerts for now» con el resumen marcando 4 urgentes (decisión del
   usuario: que entren). Y cada alerta lleva a donde se resuelve.
5. Textos: «6 paradas», «alarma(s)», «13 pendings», «18.0 d», fechas ISO y logins.
"""
import io
import os
import sys

RAIZ = os.path.join("C:" + os.sep, "Users", "diego", "P1", "survey_app")
AQUI = os.path.dirname(os.path.abspath(__file__))
os.chdir(RAIZ)
sys.path.insert(0, RAIZ)
sys.path.insert(0, AQUI)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")

fallos, n_ok = [], 0


def ok(q):
    global n_ok
    n_ok += 1
    print("  ok   %s" % q)


def fallo(q, det=""):
    fallos.append(q)
    print("  FALLO %s%s" % (q, ("  -> " + str(det)) if det != "" else ""))


def chk(q, cond, det=""):
    (ok(q) if cond else fallo(q, det))


def sec(x):
    print("\n%s" % x)


def _fuente(f):
    return io.open(os.path.join(RAIZ, f), encoding="utf-8").read()


from streamlit.testing.v1 import AppTest                          # noqa: E402


def corre(at):
    at.run()
    if at.exception:
        raise SystemExit("EXCEPCION: %s" % [e.value for e in at.exception][:2])
    return at


def ss(at, k, defecto=None):
    try:
        return at.session_state[k]
    except KeyError:
        return defecto


ADMIN = '{"rol": "administrator", "usuario": "adm", "nombre": "Adm", "grupo": "g"}'

# ─────────────────────────────────────────────────────────────────────────────
sec("1. Las tarjetas KPI vuelven a tener 3 líneas")
from core import theme                                            # noqa: E402
_css = theme._CSS
_i_kpi = _css.find('[class*="st-key-cpxkpi_"] button p {')
_i_mc = _css.find('[class*="st-key-cpxkpi_"] button [data-testid="stMarkdownContainer"] {')
_i_p = _css.find('[class*="st-key-cpxkpi_"] button [data-testid="stMarkdownContainer"] p {')
chk("se encontraron las reglas de la tarjeta (no es un paso en vacío)",
    min(_i_kpi, _i_mc, _i_p) > 0, (_i_kpi, _i_mc, _i_p))
_r_mc = _css[_i_mc:_css.find("}", _i_mc)]
_r_p = _css[_i_p:_css.find("}", _i_p)]
chk("⚠️ el contenedor del markdown vuelve a partir líneas (white-space:normal)",
    "white-space: normal !important" in _r_mc, _r_mc)
chk("⚠️ cada línea es un BLOQUE (los <p> salían inline, uno detrás de otro)",
    "display: block !important" in _r_p, _r_p)
chk("...acotado a las tarjetas `cpxkpi_` (no a todos los botones de la app)",
    _r_mc.startswith('[class*="st-key-cpxkpi_"]') and _r_p.startswith('[class*="st-key-cpxkpi_"]'))
chk("la elipsis por línea sigue (una línea que no cabe se recorta, no salta)",
    _css.count("text-overflow: ellipsis") >= 2)

# ─────────────────────────────────────────────────────────────────────────────
sec("2. El mapa del Home: el MISMO pin se puede volver a abrir")
# ⚠️ v713 · el mapa del Home es el de «Operations» (`operaciones_ui._mapa` / `_clic_pin`): la regla (generación en la
# clave, olvidar el último pin cuando vuelve sin clic) la ejecuta verif_v713 §4 y la rompe romper_v713. El resumen de obra
# del Home («Back to the list», «See the full project») se fue: el pin abre la obra. Se afirma que la regla sigue ahí.
_ho_src = _fuente("core/operaciones_ui.py")
chk("el mapa del Home lleva generación en la clave y olvida el último pin sin clic (v713: «Operations»)",
    "key=f\"ops_map_{st.session_state.get('_ops_map_gen', 0)}\"" in _ho_src
    and 'if not clk:\n        st.session_state.pop("_ops_map_click", None)' in _ho_src)

sec("3. «Hours» del Home abre Horas en el periodo que cuenta")
# ⚠️ v713 · la tarjeta «Hours» (todo el histórico, v544) se fue con el Home viejo: la cifra del Home «Operations» es
# «Hours, last 7 days» y pide «Week» (verif_v713). Lo que se protege aquí sigue: Horas abre en el periodo que le piden.
GUION_HORAS = r"""
import sys
sys.path.insert(0, r"%s")
import streamlit as st
from core import projects_ui as PU, timeclock
st.session_state["auth"] = %s
PU.P.is_configured = lambda: True
timeclock.is_configured = lambda: True
timeclock.group_hours = lambda g, days=None: {}
PU.render_group_hours("g")
""" % (RAIZ, ADMIN)
for _per, _que in (("Todo", "«All»"), ("Week", "«Last 7 days» (la cifra del Home de v713)")):
    at = AppTest.from_string(GUION_HORAS, default_timeout=120)
    at.session_state["_gh_per_pending"] = _per
    corre(at)
    chk("⚠️ Horas abre en %s cuando se lo piden" % _que, at.radio(key="cpxseg_gh_per").value == _per,
        at.radio(key="cpxseg_gh_per").value)
    chk("...la marca se consume (no se queda pegada)", ss(at, "_gh_per_pending") is None)
at = corre(AppTest.from_string(GUION_HORAS, default_timeout=120))
chk("entrar a Horas por el menú sigue abriendo en «Today»", at.radio(key="cpxseg_gh_per").value == "Hoy",
    at.radio(key="cpxseg_gh_per").value)

sec("4. La campana: entran los urgentes del resumen y cada alerta lleva a su sitio")
GUION_CAMPANA = r'''
import sys
sys.path.insert(0, r"%s")
import streamlit as st
from core import home_ui as H, admin_digest as AD, credentials as C, inventory as INV, auth
st.session_state["auth"] = st.session_state.get("_fk_auth") or %s
AD.group_digest = lambda g: {
    "retrasos": [{"id": "PRJ-1", "nombre": "Uno", "dias": 31},
                 {"id": "PRJ-2", "nombre": "Dos", "dias": 18}],
    "vencidos": [{"id": "PRJ-1", "nombre": "Uno", "fin": "2026-10-02", "dias": -6}],
    "alarmas": [{"id": "PRJ-3", "nombre": "Tres", "n": 2}]}
C.is_configured = lambda: True
# v756 · al día: la campana lee a 2 meses (`days=`) y cada una trae su nivel (#16 del tracker)
C.expiring = lambda g, days=30: [{"tipo": "White Card", "usuario": "campo1", "dias": -3, "nivel": "importante"}]
INV.is_configured = lambda: True
INV.alertas = lambda g: [{"tipo": "mantenimiento", "activo": "Taladro", "dias": 4}]
auth.list_users = lambda *a, **k: [{"User": "campo1", "Name": "Campo Uno"}]
H._campana("g")
st.session_state["_fk_textos"] = H._alertas("g")
''' % (RAIZ, ADMIN)


def campana(auth=None):
    at = AppTest.from_string(GUION_CAMPANA, default_timeout=120)
    if auth:
        at.session_state["_fk_auth"] = auth
    return corre(at)


def bell(at):
    return [b for b in at.button if str(b.key or "").startswith("bell_")]


def toca(at, trozo):
    b = next(b for b in bell(at) if trozo in b.label)
    b.click()
    return corre(at)


at = campana()
_lbl = [b.label for b in bell(at)]
chk("⚠️ al admin le entran los 4 urgentes del resumen (3 motivos + el vencido)",
    sum(1 for x in _lbl if "behind schedule" in x or "overdue since" in x
        or "open alarm" in x) == 4, _lbl)
chk("...con los días ENTEROS y la fecha como en Proyectos (dd/mm/aaaa)",
    any("31 d behind schedule" in x for x in _lbl)
    and any("overdue since 02/10/2026" in x for x in _lbl), _lbl)
chk("...y el plural de las alarmas", any("2 open alarms" in x for x in _lbl), _lbl)
chk("credencial e inventario siguen", any("White Card" in x for x in _lbl)
    and any("Taladro" in x for x in _lbl), _lbl)
chk("⚠️ NADA pasivo: las 6 alertas del admin son botones", len(_lbl) == 6, len(_lbl))
_tx = ss(at, "_fk_textos") or []
chk("`_alertas` sigue dando TEXTOS (lo que leen los guardianes de v297/v298/v443)",
    len(_tx) == 6 and all(isinstance(x, str) for x in _tx), _tx[:2])
toca(at, "overdue since")
chk("tocar una obra la abre en Proyectos",
    ss(at, "_admin_open_proj") == "PRJ-1"
    and ss(at, "_admin_nav_pending") == ("proyectos", "📊 Proyectos"),
    (ss(at, "_admin_open_proj"), ss(at, "_admin_nav_pending")))
at = campana()
toca(at, "White Card")
chk("tocar una credencial abre la ficha de ESA persona (con su nombre)",
    ss(at, "gp_fichasel") == "Campo Uno (campo1)"
    and ss(at, "_admin_nav_pending") == ("planificacion", "👷 Usuarios"),
    (ss(at, "gp_fichasel"), ss(at, "_admin_nav_pending")))
at = campana()
toca(at, "Taladro")
chk("tocar un activo lleva a Inventario", ss(at, "_admin_nav_pending") == ("inventario", None),
    ss(at, "_admin_nav_pending"))

at = campana({"rol": "field", "usuario": "campo1", "nombre": "Campo Uno", "grupo": "g"})
_lbl = [b.label for b in bell(at)]
chk("al CAMPO no le entran los urgentes de gestión (solo lo suyo, v297)",
    len(_lbl) == 1 and "White Card" in _lbl[0], _lbl)
toca(at, "White Card")
chk("...y su credencial le lleva a «My credentials»",
    ss(at, "_admin_nav_pending") == ("autogestion", "🎫 Credenciales"),
    ss(at, "_admin_nav_pending"))

# ─────────────────────────────────────────────────────────────────────────────
sec("5. Textos del Home en inglés y como en el resto de la app")
# ⚠️ v713 · el resumen de obra del Home (paradas, alarmas, fechas, cuadrilla) y la lista de obras se fueron con el Home
# viejo: la fila de la tabla y el pin abren la obra, y «18d behind» lo vigila verif_v713. Los textos del resumen del día
# siguen, ahora en `operaciones_ui.indicadores` (el detalle, en el `help` de cada píldora).
from core import operaciones_ui as HO, auth as _AU                                  # noqa: E402
_lu = _AU.list_users
_AU.list_users = lambda *a, **k: [{"User": "u1", "Name": "Uno Nombre"}, {"User": "u2", "Name": ""}]
try:
    _d = {"retrasos": [{"id": "1", "nombre": "A", "dias": 31}, {"id": "2", "nombre": "B", "dias": 18},
                       {"id": "3", "nombre": "C", "dias": 10}],
          "vencidos": [{"id": "1", "nombre": "A", "fin": "2026-10-02", "dias": -6}],
          "por_vencer": [], "sin_asignar": [], "cred_venc": [], "alarmas": [],
          "campo_sin_contacto": ["u1", "u2"],
          "near_miss": [{"proyecto": "C", "fecha": "2026-10-05", "desc": ""}],
          "sobre_presupuesto": []}
    _det = {x["slug"]: x["detalle"]() for x in HO.indicadores("g", _d) if x["n"]}
finally:
    _AU.list_users = _lu
_ho_src = _fuente("core/operaciones_ui.py")
chk("⚠️ «N pending», no «N pendings»", ":red[**{u} urgent**] · {n} pending\"" in _ho_src
    and ":orange[{n} pending]\"" in _ho_src and "pendings" not in _ho_src)
chk("vencidos con fecha dd/mm/aaaa", "A (02/10/2026)" in _det.get("vencidos", ""), _det)
chk("near miss con fecha dd/mm/aaaa", "C (05/10/2026)" in _det.get("near", ""), _det)
chk("⚠️ «No contact» con NOMBRES (salía «appretince», el login)", "Uno Nombre, u2" in _det.get("sincont", ""), _det)

print("\n" + "=" * 70)
print("%d comprobaciones — %s" % (n_ok + len(fallos),
                                 "TODO OK" if not fallos else "%d FALLOS" % len(fallos)))
sys.exit(1 if fallos else 0)
