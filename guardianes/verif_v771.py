# -*- coding: utf-8 -*-
"""v771 · 3ª de la auditoría del 22/12/2026: cada control es de LO SUYO, no de su puesto en la lista.

INI-01 «Needs you today» con la clave por el ID del caso. PLA-01/02/18 la celda del tablero, por persona y día (y lo que hay en él),
montada al abrirla. PRA-03 PRB-02 las tablas editables, con las filas que la persona VIO y solo lo que cambió. PRA-05/06 la ficha de
la obra escribe solo lo cambiado, y el pin buscado es de esa visita. PRA-17 la fila tocada, de las que se ven. PRB-13 el recibo, de
su obra. HER-01/02 lo medido, con el nombre de su ascensor.

⚠️ `Tablas` (tablas_prueba.py) lleva lo tecleado y lo tocado como el navegador: con AppTest a pelo, ninguna de estas se veía.
Sin red ni escrituras: libros en memoria (mundo_falso.py)."""
import ast
import json
import os
import re
import sys
from datetime import date, timedelta

sys.path[:0] = [r"C:\Users\diego\P1\survey_app", os.path.dirname(os.path.abspath(__file__))]
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = r"C:\Users\diego\P1\survey_app"

import pandas as pd                                                           # noqa: E402
import streamlit as st                                                        # noqa: E402
from streamlit.testing.v1 import AppTest                                      # noqa: E402

from mundo_falso import LA, MUNDO, limpia_caches, monta, soy                  # noqa: E402
from tablas_prueba import Tablas                                              # noqa: E402

fallos, n = [], 0


def chk(q, bien, det=""):
    global n
    n += 1
    print(("  ok   " if bien else "  FALLO ") + q + ("" if bien else "  -> %s" % (str(det)[:700],)))
    if not bien:
        fallos.append(q)


def fuente(rel):
    with open(os.path.join(RAIZ, rel), encoding="utf-8") as f:
        return f.read()


def claves(at, tipo, empieza):
    return [w.key for w in getattr(at, tipo) if str(w.key or "").startswith(empieza)]


def textos(at):
    return " ".join(str(getattr(e, "value", "")) for k in ("markdown", "caption", "warning", "error", "info", "success") for e in getattr(at, k))


_AUTH = {"usuario": "ofia", "rol": "administrator", "grupo": "empA", "nombre": "Ofi A", "token": "t"}

# ═══════════════════ A · el módulo ═══════════════════
print("\n== A · core/edicion.py ==")
from core import edicion as ED                                                # noqa: E402
chk("la clave de dos IDs distintos nunca es la misma, y vale como clase CSS", len({ED.clave("a", x) for x in ("ana b", "ana-b", "ana.b", "ana_b")}) == 4
    and all(re.fullmatch(r"[A-Za-z0-9_-]+", ED.clave("a", x)) for x in ("ana b", "ñ", "a|b", "x:1")))
chk("una clave limpia se queda como está", ED.clave("opsn", "alarmas", "ALR-0001") == "opsn_alarmas_ALR-0001")
chk("la clave de una tabla que se toca cambia con sus filas y con su orden", len({ED.de_filas("t", x) for x in (["1", "2"], ["2", "1"], ["1"])}) == 3
    and ED.de_filas("t", ["1", 2]) == ED.de_filas("t", [1, "2"]))
chk("altas y bajas de una persona sobre lo de ahora", ED.mezclar_lista(["ana", "ben"], ["ana", "dan"], ["ana", "ben", "cat"]) == ["ana", "cat", "dan"]
    and ED.mezclar_lista(["ana"], ["ana"], ["cat"]) == ["cat"], ED.mezclar_lista(["ana", "ben"], ["ana", "dan"], ["ana", "ben", "cat"]))
chk("solo lo cambiado: 1000.0 y «1000» son lo mismo, y una celda vacía es un 0", ED.cambiado(
    {"A": "1000", "B": "", "C": "x", "D": "", "E": "5"}, {"A": 1000.0, "B": 0.0, "C": "y", "D": "z", "E": ""}) == {"C": "y", "D": "z", "E": ""})

_G = '''
import pandas as pd, streamlit as st
from core import edicion
bd = st.session_state["bd"]
tb = edicion.tabla(pd.DataFrame([{"Orden": int(o), "Nom": n, "Peso": p} for o, n, p in bd]), "tt", [n for o, n, p in bd])
st.session_state["cam"], st.session_state["otro"] = tb.cambios(), tb.otro
if st.button("Save", key="sv"):
    d = {n: [o, n, p] for o, n, p in bd}
    for k, c in tb.cambios().items():
        for col, i in (("Orden", 0), ("Peso", 2)):
            if col in c:
                d[k][i] = c[col]
    st.session_state["bd"] = sorted(map(tuple, d.values()))
    tb.soltar()
    st.rerun()
'''
at = AppTest.from_string(_G, default_timeout=120)
at.session_state["bd"] = [(1, "A", 5), (2, "B", 5), (3, "C", 5)]
at.run()
T = Tablas(at)
T.teclea("tt", 0, "Orden", 3).teclea("tt", 2, "Orden", 1)
chk("lo cambiado sale por su ID, y solo eso", at.session_state["cam"] == {"A": {"Orden": 3}, "C": {"Orden": 1}}, at.session_state["cam"])
at.button(key="sv").click().run()
_v = T.ve("tt")
chk("⚠️ PRA-03 · guardado el orden, la tabla enseña lo guardado", list(_v["Nom"]) == ["C", "B", "A"] and list(_v["Orden"]) == [1, 2, 3], _v.values.tolist())
at.button(key="sv").click().run()
chk("⚠️ PRA-03 · …y otro «Save» no lo deshace", [x[1] for x in at.session_state["bd"]] == ["C", "B", "A"], at.session_state["bd"])
at.session_state["bd"] = [(1, "C", 9), (2, "B", 5), (3, "A", 5)]
at.run()
chk("sin nada tecleado, la tabla sigue a lo que guarda otra persona", list(T.ve("tt")["Peso"]) == [9, 5, 5] and not at.session_state["cam"], T.ve("tt").values.tolist())
T.teclea("tt", 1, "Peso", 8)
at.session_state["bd"] = [(1, "A", 5), (2, "C", 9), (3, "B", 5)]
at.run()
chk("⚠️ con algo tecleado y otra persona cambiando el orden, lo tecleado sigue siendo de B (era la fila 2, ahora es la 3)",
    at.session_state["cam"] == {"B": {"Peso": 8}} and at.session_state["otro"] and "Someone changed this table" in textos(at), at.session_state["cam"])
at.button(key="sv").click().run()
chk("…y se guarda en B, sin tocar el orden nuevo", at.session_state["bd"] == [(1, "A", 5), (2, "C", 9), (3, "B", 8)], at.session_state["bd"])
T.teclea("tt", 0, "Peso", None)
chk("una celda vaciada llega como «vacía», no como nan", at.session_state["cam"] == {"A": {"Peso": None}}, at.session_state["cam"])

_G2 = '''
import streamlit as st
from core import edicion
edicion.seguir("cua", st.session_state["bd"], edicion.mezclar_lista)
st.multiselect("Crew", ["ana", "ben", "cat", "dan"], key="cua")
edicion.seguir("cli", st.session_state["cl"], opciones=st.session_state["ops"])
st.selectbox("Client", st.session_state["ops"], key="cli")
'''
at = AppTest.from_string(_G2, default_timeout=120)
at.session_state["bd"], at.session_state["cl"], at.session_state["ops"] = ["ana", "ben"], "Acme", ["Acme", "Beta", "Gamma"]
at.run()
chk("un control que sigue a lo guardado nace con ello (y sin aviso de Streamlit)", at.multiselect(key="cua").value == ["ana", "ben"]
    and at.selectbox(key="cli").value == "Acme" and not at.warning, textos(at))
at.session_state["bd"], at.session_state["cl"] = ["ana", "ben", "cat"], "Beta"
at.run()
chk("sin tocarlo, sigue a lo guardado Y se lo manda al navegador (trampa 31)", at.multiselect(key="cua").value == ["ana", "ben", "cat"]
    and at.selectbox(key="cli").value == "Beta" and at.multiselect(key="cua").proto.set_value and at.selectbox(key="cli").proto.set_value)
at.multiselect(key="cua").set_value(["ana", "cat"]).run()
at.selectbox(key="cli").set_value("Gamma").run()
at.session_state["bd"], at.session_state["cl"] = ["ana", "ben", "cat", "dan"], "Acme"
at.run()
chk("tocado, lo suyo va SOBRE lo de ahora: quitó a Ben y otra persona añadió a Dan", at.multiselect(key="cua").value == ["ana", "cat", "dan"]
    and at.selectbox(key="cli").value == "Gamma", (at.multiselect(key="cua").value, at.selectbox(key="cli").value))
at.session_state["ops"], at.session_state["cl"] = ["Acme", "Beta"], "Beta"
at.run()
chk("lo elegido que ya no existe vuelve a lo GUARDADO (no a la primera de la lista), sin romper", not at.exception
    and at.selectbox(key="cli").value == "Beta", (at.exception, at.selectbox(key="cli").value))

# ═══════════════════ B · «Needs you today» ═══════════════════
print("\n== B · INI-01 · cada caso del Home, por su ID ==")
L = monta()
_GN = '''
import streamlit as st
from core import necesita_ui as NU
_acc = st.session_state.pop(NU.ACCION, None)
if _acc:
    st.session_state.setdefault("hechas", []).append(_acc)
    if st.session_state.get("quita", True):
        st.session_state["casos"] = [c for c in st.session_state["casos"] if str(c.get("ID")) != str(_acc.get("id"))]
        st.rerun()
s = st.session_state["slug"]
NU._panel({"slug": s, "casos": st.session_state["casos"], "abrir": ("Open", "Open all"), "ir": lambda *a: None}, "empA", [], {}, [s])
'''


def panel(slug, casos, **ss_):
    at_ = AppTest.from_string(_GN, default_timeout=120)
    at_.session_state["auth"] = _AUTH
    at_.session_state["slug"], at_.session_state["casos"] = slug, casos
    for k, v in ss_.items():
        at_.session_state[k] = v
    return at_.run()


def hechas(at_):
    return at_.session_state["hechas"] if "hechas" in at_.session_state else []


_AL = [{"ID": f"ALR-{i}", "Message": f"Pre-Start with 1 control(s) marked NO: x{i}", "Type": "problema", "ProjectID": "PRJ-0001",
        "CreatedBy": "ana", "Date": "2026-12-20"} for i in (1, 2, 3)]
at = panel("alarmas", _AL)
chk("cada alarma lleva su ID en la clave", {"opsn_alarmas_ALR-1_ok", "opsn_alarmas_ALR-2_ok"} <= set(claves(at, "button", "opsn_alarmas")),
    claves(at, "button", "opsn"))
at.text_input(key="opsn_alarmas_ALR-1_nota").input("Door adjusted, checked by Vic")
at.button(key="opsn_alarmas_ALR-1_ok").click().run()
_tx = [(x.key, x.value) for x in at.text_input]
chk("⚠️ resuelta la primera, la que sube nace SIN la nota de la otra", [a["id"] for a in hechas(at)] == ["ALR-1"]
    and _tx == [("opsn_alarmas_ALR-2_nota", ""), ("opsn_alarmas_ALR-3_nota", "")], (hechas(at), _tx))

_FC = [{"ID": f"FAC-{i}", "Number": f"002{i}", "ClientName": f"C{i}", "_debe": d, "ExpiryDate": "2026-12-01"} for i, d in ((1, 1000.0), (2, 1500.0))]
at = panel("facturas", _FC)
_m = claves(at, "number_input", "opsn_facturas_FAC-1_m")[0]
at.number_input(key=_m).set_value(400.0)
at.button(key="opsn_facturas_FAC-1_ok").click()
at.session_state["casos"] = _FC[1:]                                          # mientras, otra persona cobró la 0021
at.run()
chk("⚠️ pulsar «Record payment» en una que otra persona ya cobró no apunta NADA en la siguiente", hechas(at) == []
    and [x.value for x in at.number_input] == [1500.0], (hechas(at), [x.value for x in at.number_input]))
at = panel("facturas", _FC[:1])
at.session_state["casos"] = [dict(_FC[0], _debe=600.0)]                       # …o cobró una PARTE
at.run()
_c1 = (not at.exception, [(x.value, x.max) for x in at.number_input])
at.session_state["casos"] = _FC[:1]                                           # …y si luego se quita ese cobro, vuelve a deberse todo
at.run()
chk("si otra persona cobra una parte (o la quita), la caja nace con lo que se debe AHORA", _c1 == (True, [(600.0, 600.0)])
    and [(x.value, x.max) for x in at.number_input] == [(1000.0, 1000.0)], (_c1, [(x.value, x.max) for x in at.number_input]))
_AU = [{"ID": f"AUS-{i}", "Name": u, "User": u, "Type": "vacaciones", "From": "2026-12-28", "To": "2026-12-29", "Days": "2"} for i, u in ((1, "ana"), (2, "bob"))]
at = panel("ausencias", _AU)
at.button(key="opsn_ausencias_AUS-1_si").click()
at.session_state["casos"] = _AU[1:]
at.run()
chk("⚠️ aprobar unas vacaciones que otra persona ya decidió no aprueba las de otro", hechas(at) == [], hechas(at))
from core import necesita_ui as NU                                           # noqa: E402
chk("el parte se reconoce por su ID, no por el de su obra; y un ID repetido no rompe la pantalla",
    NU.claves_de("partes", [{"id": "PRJ-1", "log": "LOG-1"}, {"id": "PRJ-1", "log": "LOG-2"}]) == ["opsn_partes_LOG-1", "opsn_partes_LOG-2"]
    and NU.claves_de("alarmas", [{"ID": "A"}, {"ID": "A"}]) == ["opsn_alarmas_A", "opsn_alarmas_A_2"]
    and len(set(NU.claves_de("x", [{"a": 1}, {"a": 2}]))) == 2)

# ═══════════════════ C · el tablero ═══════════════════
print("\n== C · PLA-01/02/18 · cada celda, de su persona y su día ==")
from core import projects, roster as R, roster_ui as RU                       # noqa: E402
LUN = date(2027, 1, 4)
_WK = LUN.strftime("%Y%m%d")


def tablero(**semana):
    global L
    L = monta()
    soy("ofia")
    L[LA].h["Projects"].append_row([str({"ID": "PRJ-0002", "Group": "empA", "Name": "Tower B", "Status": "In progress", "Type": "Installation",
                                         "FieldAssigned": "ana;bob"}.get(h, "")) for h in projects.PROJECTS_HEADERS])
    L[LA].pon("Roster", R.ROSTER_HEADERS, *[{"ID": f"ROS-{i}", "Group": "empA", "Week": LUN.isoformat(), "User": u, "DataJSON": json.dumps(d)}
                                            for i, (u, d) in enumerate(semana.items(), 1)])
    limpia_caches()


_GT = '''
import streamlit as st
from datetime import date
from core import roster as R, roster_ui as RU, flash
flash.mostrar()
L_ = date(2027, 1, 4)
RU._tablero_editable("empA", L_, st.session_state["staff"], R.get_semana("empA", L_), R.trabajos_idx("empA"), dias=st.session_state["dias"])
'''
_5, _6 = ["lun", "mar", "mie", "jue", "vie"], ["lun", "mar", "mie", "jue", "vie", "sab"]


def panel_t(dias=_5):
    at_ = AppTest.from_string(_GT, default_timeout=120)
    at_.session_state["auth"] = _AUTH
    at_.session_state["staff"] = [{"User": "ana", "Name": "Ana"}, {"User": "bob", "Name": "Bob"}]
    at_.session_state["dias"] = dias
    return at_.run()


def abre(at_, u, d):
    at_.session_state[RU._clave_celda(_WK, at_.session_state["_ros_pop_gen"] if "_ros_pop_gen" in at_.session_state else 0, u, d)] = True
    return at_.run()


def ctl(at_, tipo, pre, u, d):
    return next(w for w in getattr(at_, tipo) if str(w.key or "").startswith(f"{pre}_{ED.clave(_WK, u, d)}"))


def hoja_sem(u):
    limpia_caches()
    return R.get_semana("empA", LUN).get(u, {})


_A, _B = {"items": [{"a": "PRJ-0001", "i": "07:00", "f": "15:30"}], "nota": ""}, {"items": [{"a": "PRJ-0002", "i": "07:00", "f": "15:30"}], "nota": ""}
tablero(ana={"lun": _A}, bob={"lun": _A})
at = panel_t()
chk("⚠️ PLA-18 · con las celdas cerradas no se monta ningún editor", not at.exception and not [w for w in at.multiselect]
    and not [w for w in at.time_input], (at.exception, len(at.multiselect)))
abre(at, "bob", "lun")
chk("al abrir una, su editor y solo el suyo", len(at.multiselect) == 2 and ctl(at, "multiselect", "pvw", "bob", "lun").value == ["lun"]
    and ctl(at, "multiselect", "pva", "bob", "lun").value, [(m.key, m.value) for m in at.multiselect])
abre(at, "ana", "lun")
at.session_state["dias"] = _6                                               # «+ Sat»
abre(at, "ana", "sab")
chk("⚠️ PLA-01 · tras «+ Sat», el sábado de Ana se aplica al SÁBADO", ctl(at, "multiselect", "pvw", "ana", "sab").value == ["sab"],
    [(m.key, m.value) for m in at.multiselect])
_op = ctl(at, "multiselect", "pva", "ana", "sab")
_op.set_value([o for o in _op.options if "Tower B" in o]).run()
ctl(at, "button", "pvs", "ana", "sab").click().run()
_h = hoja_sem("ana")
chk("⚠️ PLA-01 · …y al guardarlo no pisa su lunes", R._norm_cell(_h.get("sab"))["asigs"] == ["PRJ-0002"] and R._norm_cell(_h.get("lun"))["asigs"] == ["PRJ-0001"], _h)

tablero(ana={})
at = panel_t()
abre(at, "ana", "mie")
at.session_state["_ros_pop_gen"] = 1                                         # se cerró y el dato cambia por otro lado («Copy previous week»)
R.guardar_persona("empA", LUN, "ana", {"mie": _A}, solo=["mie"])
at.run()
abre(at, "ana", "mie")
ctl(at, "text_input", "pvn", "ana", "mie").input("take the ute").run()
ctl(at, "button", "pvs", "ana", "mie").click().run()
_h = R._norm_cell(hoja_sem("ana").get("mie"))
chk("⚠️ PLA-02 · añadir una nota no borra la obra puesta después de abrir el Panel", _h["asigs"] == ["PRJ-0001"] and _h["nota"] == "take the ute", _h)

tablero(ana={"mie": _A})
at = panel_t()
abre(at, "ana", "mie")
ctl(at, "text_input", "pvn", "ana", "mie").input("take the ute")
R.guardar_persona("empA", LUN, "ana", {"mie": _B}, solo=["mie"])             # otra persona, mientras se escribía la nota
ctl(at, "button", "pvs", "ana", "mie").click().run()
_h = R._norm_cell(hoja_sem("ana").get("mie"))
chk("⚠️ PLA-02 · si otra persona cambió ese día con el editor abierto, no se escribe encima y se dice", _h["asigs"] == ["PRJ-0002"] and _h["nota"] == ""
    and "This day changed while you had it open" in textos(at) and "Ana" in textos(at), (_h, textos(at)[:600]))
tablero(ana={"mie": _A})
at = panel_t()
abre(at, "ana", "mie")
R.guardar_persona("empA", LUN, "ana", {"mie": dict(_A, nota="gate code 12")}, solo=["mie"])      # la celda se ve igual: su editor sigue abierto
at.run()
chk("⚠️ si solo cambió la nota (la celda no se cierra), el editor nace con la nueva y se dice", ctl(at, "text_input", "pvn", "ana", "mie").value == "gate code 12"
    and "This day changed while you had it open" in textos(at), ctl(at, "text_input", "pvn", "ana", "mie").value)
ctl(at, "button", "pvs", "ana", "mie").click().run()
chk("…y «Save» no la borra", R._norm_cell(hoja_sem("ana").get("mie"))["nota"] == "gate code 12", hoja_sem("ana"))
tablero(ana={"mie": _A})
at = panel_t()
abre(at, "ana", "mie")
ctl(at, "text_input", "pvn", "ana", "mie").input("take the ute")
L[LA].h["Roster"].filas[0][R.ROSTER_HEADERS.index("DataJSON")] = json.dumps({"mie": _B})       # OTRO proceso: la caché de la app no se entera
ctl(at, "button", "pvs", "ana", "mie").click().run()
_h = R._norm_cell(hoja_sem("ana").get("mie"))
chk("⚠️ PLA-02 · cambiado por otro proceso (la pantalla no lo sabe): el motor lo ve, no escribe y se dice", _h["asigs"] == ["PRJ-0002"] and _h["nota"] == ""
    and "This day changed while you had it open" in textos(at), (_h, textos(at)[-300:]))
R.guardar_persona("empA", LUN, "ana", {"mie": _B}, solo=["mie"])
_ok, _m = R.guardar_persona("empA", LUN, "ana", {"mie": _A}, solo=["mie"], visto={"mie": _A})
chk("…y si el cambio solo está en la hoja (otro proceso), el motor lo ve y tampoco escribe", not _ok and _m == R.texto_otro_cambio()
    and R._norm_cell(hoja_sem("ana").get("mie"))["asigs"] == ["PRJ-0002"], (_ok, _m))
R.guardar_persona("empA", LUN, "ana", {"mie": {"items": [{"a": "PRJ-0002"}], "nota": ""}}, solo=["mie"])
_ok, _m = R.guardar_persona("empA", LUN, "ana", {"mie": _A}, solo=["mie"], visto={"mie": {"asigs": ["PRJ-0002"], "nota": ""}})
chk("…pero la misma celda, escrita en el formato viejo, no es otro cambio", _ok and R._norm_cell(hoja_sem("ana").get("mie"))["asigs"] == ["PRJ-0001"], (_ok, _m))
_css = " ".join(str(m.value) for m in panel_t().markdown)
chk("el color de cada celda usa la MISMA clave que su botón", f".st-key-{RU._clave_celda(_WK, 0, 'ana', 'mie')} button" in _css
    and "roscel_" + _WK + "_0_7" not in _css)

# ═══════════════════ D · la ficha de la obra ═══════════════════
print("\n== D · PRA-05/06 · la ficha escribe solo lo que se cambió ==")
from core import alerts, location_ui as LU, notify, projects_ui as PU         # noqa: E402
for _m, _f in ((notify, "notify_assignment"), (notify, "notify_induction"), (alerts, "notify_change")):
    setattr(_m, _f, lambda *a, **k: {})
import streamlit_folium as SF                                                 # noqa: E402
SF.st_folium = lambda *a, **k: {}
_CAND = [{"lat": -33.1, "lon": 151.1, "label": "12 George St, Sydney", "exacto": True}, {"lat": -33.8, "lon": 151.0, "label": "12 George St, Parramatta", "exacto": True}]
LU.geocode_candidates = lambda d, limit=6: list(_CAND)
LU.geocoder_activo = lambda: "google"

_GP = '''
import streamlit as st
from core import flash, projects_ui as PU
flash.mostrar()
if st.session_state.get("_ficha", True):
    st.session_state["_prj_sec_pending"] = "✏️ Datos"
    PU._detalle_proyecto("PRJ-0001", grupo="empA")
else:
    st.caption("otra pantalla")
'''


def obra(**k):
    global L
    soy("ofia")
    L = monta()
    soy("ofia")
    h = L[LA].h["Projects"]
    for c, v in dict({"StartDate": "2026-12-01", "EndDateEst": "2027-02-01", "Budget": "1000", "NS": "5", "FieldAssigned": "ana;bob", "Lat": "-30.0",
                      "Lng": "150.0", "Location": "1 Old St", "StagePlanJSON": ""}, **k).items():
        if c in projects.PROJECTS_HEADERS:
            h.filas[0][projects.PROJECTS_HEADERS.index(c)] = v
    for t_, cab in (("Clients", None), ):
        pass
    limpia_caches()


def fila():
    return L[LA].h["Projects"].dicts()[0]


def ficha():
    at_ = AppTest.from_string(_GP, default_timeout=180)
    at_.session_state["auth"] = _AUTH
    return at_.run()


def pone(c, v):
    """Otra persona escribe en la hoja (y la caché de la app se entera, como cuando es otra sesión del mismo proceso)."""
    L[LA].h["Projects"].filas[0][projects.PROJECTS_HEADERS.index(c)] = v
    limpia_caches()


def guarda(at_):
    b = next(x for x in at_.button if "Save changes" in str(x.label))
    return b.click().run()


def campo(at_, tipo, etiqueta):
    return next(w for w in getattr(at_, tipo) if etiqueta in str(w.label))


_pres = lambda at_: campo(at_, "number_input", "Project budget")              # noqa: E731
_K = "PRJ-0001"
_av = []
alerts.notify_change = lambda *a, **k: _av.append(a) or {}
obra()
at = ficha()
chk("la ficha se abre en Data", not at.exception and at.multiselect(key=f"asig_{_K}").value == ["ana", "bob"], [e.value for e in at.exception])
MUNDO.escrito.clear()
at = guarda(at)
chk("guardar sin haber cambiado nada: se dice, no escribe y no avisa a la cuadrilla", not at.exception and "No changes to save" in textos(at)
    and not MUNDO.escrito and not _av, (MUNDO.escrito, _av, [(a["Field"], a["Before"], a["After"]) if "Field" in a else a for a in L[LA].h["AuditTrail"].dicts()] if "AuditTrail" in L[LA].h else ""))
pone("FieldAssigned", "ana;bob;cat")
pone("Client", "Beta")
pone("ClientID", "")
pone("Name", "Tower B")
_pres(at).set_value(2500.0)
_bor = []
_lp0 = R.limpiar_proyecto
R.limpiar_proyecto = lambda *a, **k: _bor.append((a, k)) or 0
at = guarda(at)
f = fila()
chk("⚠️ PRA-05 · cambiar solo el presupuesto NO saca de la obra a quien otra persona acaba de asignar", not at.exception
    and f["FieldAssigned"] == "ana;bob;cat" and not _bor, (f["FieldAssigned"], _bor, [e.value for e in at.exception]))
chk("⚠️ …ni pone el cliente ni el nombre de antes", (f["Client"], f["Name"]) == ("Beta", "Tower B"), (f["Client"], f["Name"]))
chk("…y el presupuesto se guarda", float(f["Budget"]) == 2500, f["Budget"])
at.multiselect(key=f"asig_{_K}").set_value(["ana", "cat"]).run()
pone("FieldAssigned", "ana;bob;cat;dan")
at = guarda(at)
chk("⚠️ quitar a Bob mientras otra persona añade a Dan: las dos cosas", fila()["FieldAssigned"] == "ana;cat;dan" and len(_bor) == 1, (fila()["FieldAssigned"], _bor))
_up0, _upd = projects.update_project, []
projects.update_project = lambda pid, fields, **k: _upd.append((dict(fields), k)) or _up0(pid, fields, **k)
campo(at, "text_input", "Model").set_value("S5500")
at = guarda(at)
chk("se escribe SOLO la columna que se cambió (eran ~20)", _upd and _upd[-1] == ({"Model": "S5500"}, {}), _upd[-1:])
L[LA].h["Projects"].filas[0][projects.PROJECTS_HEADERS.index("FieldAssigned")] = "ana;cat;dan;eva"      # otro proceso: la caché no lo sabe
_ok, _ = _up0(_K, {}, sobre={"FieldAssigned": projects.altas_bajas(["bob"], ["dan"])})
chk("las altas y bajas van sobre lo que hay en la HOJA, no en la caché", _ok and fila()["FieldAssigned"] == "ana;cat;eva;bob", fila()["FieldAssigned"])
projects.update_project = _up0

obra()
at = ficha()
campo(at, "selectbox", "Manual status").set_value("On hold")
at = guarda(at)
chk("poner en pausa pregunta antes", any(str(b.key) == f"cierre_si_{_K}" for b in at.button) and not fila()["ManualStatus"], [b.key for b in at.button])
pone("FieldAssigned", "ana;bob;cat")
at.run()
_av.clear()
at.button(key=f"cierre_si_{_K}").click().run()
chk("…y se le dice a la de AHORA (también a quien entró después de preguntar)", _av and _av[-1][4] == ["ana", "bob", "cat"], _av)
chk("⚠️ confirmada más tarde, la cuadrilla es la de AHORA", not at.exception and fila()["ManualStatus"] == "On hold" and fila()["FieldAssigned"] == "ana;bob;cat",
    (fila()["ManualStatus"], fila()["FieldAssigned"], [e.value for e in at.exception]))
obra()
at = ficha()
campo(at, "selectbox", "Manual status").set_value("On hold")
at = guarda(at)
pone("ManualStatus", "Cancelled")
at.run()
chk("si mientras tanto otra persona la cancela, la pregunta ya no vale", not any(str(b.key) == f"cierre_si_{_K}" for b in at.button))
R.limpiar_proyecto = _lp0

# PRA-06 · el pin
def busca(at_, elige=None):
    at_.text_input(key=f"edloc_{_K}_q").set_value("12 George St").run()
    at_.button(key=f"edloc_{_K}_btn").click().run()
    if elige is not None:
        at_.selectbox(key=f"edloc_{_K}_candsel").set_value(_CAND[elige]["label"]).run()
    return at_


def sale_y_vuelve(at_):
    at_.session_state["_ficha"] = False
    at_.run()
    at_.session_state["_ficha"] = True
    return at_.run()


_pin = lambda: tuple(fila()[c] for c in ("Lat", "Lng", "Location"))           # noqa: E731
obra()
at = guarda(busca(ficha(), 1))
chk("buscar una dirección y elegir la segunda guarda SU pin y lo escrito", _pin() == ("-33.8", "151.0", "12 George St"), (_pin(), [e.value for e in at.exception]))
at = sale_y_vuelve(at)
_pres(at).set_value(3000.0)
at = guarda(at)
chk("⚠️ PRA-06 · al volver, el pin no salta solo al primer resultado", _pin() == ("-33.8", "151.0", "12 George St") and float(fila()["Budget"]) == 3000, _pin())
obra()
at = sale_y_vuelve(busca(ficha(), 0))
_pres(at).set_value(3000.0)
at = guarda(at)
chk("⚠️ PRA-06 · una búsqueda abandonada no se guarda sola", _pin() == ("-30.0", "150.0", "1 Old St") and float(fila()["Budget"]) == 3000, _pin())
at.run()
for c, v in (("Lat", "-35.0"), ("Lng", "149.0"), ("Location", "9 New St")):
    pone(c, v)
_pres(at).set_value(3500.0)
at = guarda(at)
chk("⚠️ PRA-06 · si otra persona corrige el pin, guardar otra cosa no pone el de antes", _pin() == ("-35.0", "149.0", "9 New St"), _pin())
at = busca(at, 0)
pone("Lat", "-36.0")
at.run()
chk("…y si estaba moviéndolo, se le dice que ya es otro", "Someone else changed this location" in textos(at)
    and at.text_input(key=f"edloc_{_K}_q").value == "9 New St" and at.text_input(key=f"edloc_{_K}_q").proto.set_value, textos(at)[:300])

SF.st_folium = lambda *a, **k: {"last_clicked": {"lat": -31.0, "lng": 152.0}}                    # el mapa devuelve el último clic SIEMPRE
at = AppTest.from_string("""import streamlit as st
from core import location_ui as LU
st.session_state["r"] = LU.location_picker("m", *st.session_state["g"])""", default_timeout=120)
at.session_state["g"] = (-30.0, 150.0, "1 Old St")
at.run()
_r1 = at.session_state["r"]
at.session_state["g"] = (-36.0, 148.0, "9 New St")                            # otra persona lo corrige con el mapa puesto
at.run()
chk("⚠️ el último clic del mapa no vuelve a mover el pin que otra persona corrigió (trampa 34)", _r1 == (-31.0, 152.0) and at.session_state["r"] == (-36.0, 148.0),
    (_r1, at.session_state["r"]))
SF.st_folium = lambda *a, **k: {}

# ═══════════════════ E · las tablas ═══════════════════
print("\n== E · PRA-03 PRB-02 PRA-17 PRB-13 · cada edición, de su fila ==")


def guion(cuerpo, **ss_):
    at_ = AppTest.from_string("import streamlit as st\nfrom core import flash, projects as P, projects_ui as PU\nflash.mostrar()\n" + cuerpo, default_timeout=180)
    at_.session_state["auth"] = _AUTH
    for k, v in ss_.items():
        at_.session_state[k] = v
    return at_.run()


def con_actividades(*acts):
    obra()
    L[LA].pon("Activities", projects.ACTIVITIES_HEADERS, *[dict({"ProjectID": _K, "DurationDays": "3", "Weight": "1", "Progress": "0"}, Order=str(i), Name=n_, **k)
                                                          for i, (n_, k) in enumerate(acts, 1)])
    limpia_caches()


def acts():
    return {a["Name"]: a for a in L[LA].h["Activities"].dicts() if a["ProjectID"] == _K}


# el cronograma, en la ficha entera
con_actividades(("A", {}), ("B", {"Predecessors": "1"}), ("C", {"Owner": "ana"}))
at = ficha()
T = Tablas(at)
chk("la tabla del cronograma se pinta", not at.exception and list(T.ve(f"acted_{_K}")["Actividad"]) == ["A", "B", "C"], [e.value for e in at.exception])
T.teclea(f"acted_{_K}", 0, "Orden", 3, corre=False).teclea(f"acted_{_K}", 2, "Orden", 1)
at.button(key=f"savetbl_{_K}").click().run()
_o = {k: a["Order"] for k, a in acts().items()}
chk("⚠️ PRA-03 · tras guardar el orden, la tabla enseña el guardado", _o == {"A": "3", "B": "2", "C": "1"} and list(T.ve(f"acted_{_K}")["Actividad"]) == ["C", "B", "A"],
    (_o, T.ve(f"acted_{_K}").values.tolist()))
chk("…con la dependencia de B siguiendo a A en su número nuevo, y el responsable en C", acts()["B"]["Predecessors"] == "3" and acts()["C"]["Owner"] == "ana",
    (acts()["B"]["Predecessors"], acts()["C"]["Owner"]))
_av.clear()
at.button(key=f"savetbl_{_K}").click().run()
chk("⚠️ PRA-03 · …y otro «Save» no lo deshace (ni avisa otra vez a la cuadrilla)", {k: a["Order"] for k, a in acts().items()} == _o and not _av
    and "No changes to save" in textos(at), ({k: a["Order"] for k, a in acts().items()}, _av))
T.teclea(f"acted_{_K}", 1, "Peso", 4)
for a in L[LA].h["Activities"].filas:                                         # otra persona renombra B mientras tanto
    if a[projects.ACTIVITIES_HEADERS.index("Name")] == "B":
        a[projects.ACTIVITIES_HEADERS.index("Name")] = "B2"
limpia_caches()
at.button(key=f"savetbl_{_K}").click().run()
chk("⚠️ si esa fila ya no es la misma actividad, no se escribe nada y se dice", acts()["B2"]["Weight"] == "1" and "Someone reordered or renamed" in textos(at)
    and list(T.ve(f"acted_{_K}")["Actividad"]) == ["C", "B2", "A"], (acts(), textos(at)[:300]))
T.teclea(f"acted_{_K}", 0, "Días", None)
at.button(key=f"savetbl_{_K}").click().run()
chk("vaciar los días se dice y no guarda «nan» ni revienta (PRA-13)", not at.exception and "cannot be empty" in textos(at) and acts()["C"]["DurationDays"] == "3",
    ([e.value for e in at.exception], textos(at)[:200]))

# el avance del campo (obra sin plan de etapas)
con_actividades(("Rails", {}), ("Doors", {}))
at = guion(f'PU._field_activities("{_K}")')
T = Tablas(at)
T.teclea(f"fldacts_{_K}", 0, "Avance %", 50)
at.button(key=f"fldsave_{_K}").click().run()
projects.save_field_progress(_K, [{"orden": "1", "avance": 80}])              # la oficina lo sube
at.run()
T.teclea(f"fldacts_{_K}", 1, "Avance %", 10)
at.button(key=f"fldsave_{_K}").click().run()
_p = [float(acts()[k]["Progress"]) for k in ("Rails", "Doors")]
chk("⚠️ PRB-02 · apuntar 10 % en la 2 no devuelve la 1 al 50 % (la oficina la había subido a 80)", _p == [80, 10], _p)
T.teclea(f"fldacts_{_K}", 0, "Nota", "gate open")
projects.save_field_progress(_K, [{"orden": "1", "avance": 90}])
at.button(key=f"fldsave_{_K}").click().run()
chk("…y una nota sola no toca el avance de ahora", float(acts()["Rails"]["Progress"]) == 90 and acts()["Rails"]["Note"] == "gate open", acts()["Rails"])
T.teclea(f"fldacts_{_K}", 1, "Avance %", 70)
projects.save_activities(_K, [{"orden0": "1", "Order": 2}, {"orden0": "2", "Order": 1}])           # la oficina los cambia de orden
at.button(key=f"fldsave_{_K}").click().run()
chk("⚠️ si la oficina cambió el orden mientras tanto, el 70 % de Doors no cae en Rails: se dice y no se escribe",
    [float(acts()[k]["Progress"]) for k in ("Rails", "Doors")] == [90, 10] and "Someone reordered or renamed" in textos(at),
    ([acts()[k]["Progress"] for k in ("Rails", "Doors")], textos(at)[:200]))

# la ganancia por hora
obra(HourlyProfitJSON="{}")
_IT = [{"usuario": "ana", "horas": 10, "tarifa": 40}, {"usuario": "ben", "horas": 5, "tarifa": 40}]
at = guion(f"""from core import theme
PU._por_oficio = lambda *a, **k: None
PU._editor_ganancia_hora("{_K}", st.session_state["items"], P.ganancia_hora("{_K}"), theme)""", items=_IT)
T = Tablas(at)
T.teclea(f"gh_ed_{_K}", 0, "Ganancia/h", 10.0)
at.button(key=f"gh_save_{_K}").click().run()
_gh = lambda: json.loads(fila()["HourlyProfitJSON"])                          # noqa: E731
_g1 = _gh()
at.session_state["items"] = [dict(_IT[1], horas=50), _IT[0]]                  # Ben pasa delante
at.run()
T.teclea(f"gh_ed_{_K}", 0, "Ganancia/h", 7.0)
at.button(key=f"gh_save_{_K}").click().run()
chk("⚠️ PRB-02 · el $10/h de Ana sigue siendo de Ana cuando Ben pasa a la primera fila", _g1 == {"ana": 10.0} and _gh() == {"ana": 10.0, "ben": 7.0}, (_g1, _gh()))
T.teclea(f"gh_ed_{_K}", 1, "Ganancia/h", 9.0)                                 # con algo tecleado y sin guardar
at.button(key=f"gh_undo_{_K}").click().run()
chk("⚠️ «Clear» deja la tabla vacía de verdad (otro «Save» reponía los 10)", _gh() == {} and not any(T.ve(f"gh_ed_{_K}")["Ganancia/h"]), T.ve(f"gh_ed_{_K}").values.tolist())
projects.set_ganancia_hora(_K, {"ana": 10})
_ok, _ = projects.cambiar_ganancia_hora(_K, {"ben": 5, "ana": 0})
chk("solo las personas tocadas, sobre lo guardado; 0 la quita", _ok and _gh() == {"ben": 5.0}, _gh())

# los ascensores de una agrupación
obra(GroupingID="AGR-0001", WeightInGrouping="1")
_h = L[LA].h["Projects"]
for i, g in ((2, "AGR-0001"), (3, "AGR-0001"), (4, "")):
    _h.append_row([str({"ID": f"PRJ-000{i}", "Group": "empA", "Name": f"Lift {i}", "Status": "In progress", "Type": "Installation", "GroupingID": g,
                        "WeightInGrouping": "1" if g else ""}.get(h, "")) for h in projects.PROJECTS_HEADERS])
L[LA].pon("Groupings", projects.GROUPINGS_HEADERS, {"ID": "AGR-0001", "Group": "empA", "Name": "Torre A"}, {"ID": "AGR-0002", "Group": "empA", "Name": "Torre B"})
limpia_caches()
at = guion('PU._panel_agrupaciones("empA")', _admin_open_agr="AGR-0001")
T = Tablas(at)
_ids = [str(x) for x in at.session_state[ED._TABLA + "agmem_AGR-0001"]["ids"]] if not at.exception else []
projects.update_project("PRJ-0003", {"GroupingID": "AGR-0002"})               # la oficina 2 lo pasa a la Torre B… con la tabla de la 1 editada
T.teclea("agmem_AGR-0001", _ids.index("PRJ-0002") if _ids else 0, "Weight", 2.5)
at.button(key="agmemsave_AGR-0001").click().run()
_gr = {r["ID"]: (r["GroupingID"], r["WeightInGrouping"]) for r in _h.dicts()}
chk("⚠️ PRB-02/AGL04 · cambiar un peso no trae de vuelta el ascensor que otra persona se llevó", not at.exception and _gr["PRJ-0003"][0] == "AGR-0002"
    and float(_gr["PRJ-0002"][1]) == 2.5, ([e.value for e in at.exception], _gr))

# PRA-17 · la fila tocada
_PR = [{"ID": f"PRJ-000{i}", "Name": n_, "Status": "In progress", "Type": "Installation", "Group": "empA"} for i, n_ in ((1, "Ryde 1"), (2, "Hurstville"), (3, "Ryde 2"))]
at = guion("""PU._cartera_lista([p for p in st.session_state["prs"] if st.session_state["q"] in p["Name"].lower()], {}, {}, {}, {}, {}, grupo="empA")""", prs=_PR, q="")
T = Tablas(at)
T.toca("cart_tbl", 1, "Project")
chk("tocar una obra enseña SUS acciones", "**Hurstville**" in textos(at) and any(b.key == "cartlist_open" for b in at.button), textos(at)[-300:])
at.session_state["q"] = "ryde"
at.run()
chk("⚠️ PRA-17 · al buscar «ryde», las acciones no pasan a otra obra", "**Ryde 2**" not in textos(at) and not any(b.key == "cartlist_open" for b in at.button), textos(at)[-300:])

# PRB-13 · el recibo
obra()
at = guion("""PU.render_expenses(st.session_state["pid"], "empA", key_prefix="fld")""", pid=_K)
campo(at, "number_input", "Total value of the receipt").set_value(240.0)
campo(at, "text_input", "Supplier").set_value("Blackwoods")
next(b for b in at.button if "Save receipt" in str(b.label)).click().run()
chk("sin foto no se guarda y lo escrito sigue ahí", "Add the photo or PDF" in textos(at) and campo(at, "number_input", "Total value").value == 240)
at.session_state["pid"] = "PRJ-0002"
at.run()
chk("⚠️ PRB-13 · en otra obra, el recibo nace vacío", campo(at, "number_input", "Total value").value == 0 and campo(at, "text_input", "Supplier").value == "",
    (campo(at, "number_input", "Total value").value, campo(at, "text_input", "Supplier").value))

# ═══════════════════ F · lo medido en cada ascensor ═══════════════════
print("\n== F · HER-01/02 · lo medido, con el nombre de su ascensor ==")
from core import ascensores as ASC, belting, rail_cut                         # noqa: E402
chk("sin nombres del plano, como siempre: Lift 1, Lift 2…", [ASC.rotulo([], i) for i in range(3)] == ["Lift 1", "Lift 2", "Lift 3"])
chk("⚠️ HER-02 · un plano que nombra solo «Lift 2»: el otro es «Lift 1», no otro «Lift 2»", [ASC.rotulo(["Lift 2"], i) for i in range(4)]
    == ["Lift 2", "Lift 1", "Lift 3", "Lift 4"], [ASC.rotulo(["Lift 2"], i) for i in range(4)])
_todos = [([ASC.rotulo(ns, i) for i in range(12)], ns) for ns in (["Lift 1B.1", "Lift 1B.2"], ["LIFT 3"], ["Lift 4"], ["Lift 2", "Lift 3"], ["Lift 02"], ["Goods lift"],
                                                                 ["Lift 12", "Lift 1"])]
chk("…y nunca se repite un número, sea cual sea el que nombre el plano", all(len({re.sub(r"\D*0*(\d+)$", r"\1", x) if re.fullmatch(r"(?i)lift 0*\d+", x) else x
    for x in r}) == 12 for r, _ in _todos), [r for r, ns in _todos][:3])
chk("un DUPLEX sigue igual: los demás, por su puesto (v753)", ASC.rotulo(["Lift 1B.1", "Lift 1B.2"], 2) == "Lift 3")
chk("los dibujos usan la misma regla", belting._nombre_lift(["Lift 2"], 2) == "Lift 1" and ">Lift 1" in rail_cut._rotulo_ascensor(["Lift 2"], 1, 200))
chk("un nombre repetido se empareja UNA vez: el segundo con el segundo", ASC.por_ascensor(["L", "L"], [1, 2], ["L", "L", "M"]) == ([1, 2, 0.0], False)
    and ASC.por_ascensor(["Lift 2"], [1990.0], ["Lift 2", "Lift 2"]) == ([1990.0, 0.0], False), ASC.por_ascensor(["L", "L"], [1, 2], ["L", "L", "M"]))

_GH = '''
import streamlit as st
from core import plan_ui, tool_save_ui, %(m)s as M
_s = plan_ui.selector_proyecto
plan_ui.selector_proyecto = lambda *a, **k: ({"ID": "PRJ-1", "Name": "Obra"}, dict(st.session_state["plano"]))
_r = M.render_guardar
M.render_guardar = lambda *a, **k: st.session_state.__setitem__("guarda", dict(k))
try:
    M.%(f)s()
finally:
    plan_ui.selector_proyecto, M.render_guardar = _s, _r
'''


def herr(m, f, lifts, **ss_):
    at_ = AppTest.from_string(_GH % {"m": m, "f": f}, default_timeout=180)
    at_.session_state["auth"] = _AUTH
    at_.session_state["plano"] = {"lifts": lifts}
    for k, v in ss_.items():
        at_.session_state[k] = v
    return at_.run()


def planos(at_, lifts, **ss_):
    at_.session_state["plano"] = {"lifts": lifts}
    for k, v in ss_.items():
        at_.session_state[k] = v
    return at_.run()


_1A, _1B = "Lift 1A", "Lift 1B"
at = herr("rail_cut_ui", "render_rail_cut_tab", [_1A, _1B], rc_lfkk=1000.0, rc_lfgk=900.0)
T = Tablas(at)
at.number_input(key="rc_n5000").set_value(4).run()
T.teclea("rc_L_editor", 0, "L (mm)", 19500.0).teclea("rc_L_editor", 1, "L (mm)", 18200.0)
at.button(key="rc_calc1").click().run()
_c1 = {_n: (e["CutRC"]) for _n, e in zip([_1A, _1B], at.session_state["rc_res"]["res"]["elevadores"])} if "rc_res" in at.session_state else {}
planos(at, [_1B, _1A])
_l = dict(zip(at.session_state["rc_L_df"]["Elevador"], at.session_state["rc_L_df"]["L (mm)"]))
chk("⚠️ HER-01 · Rails: otro plano con los ascensores en otro orden: cada L sigue con el suyo", _l == {_1A: 19500.0, _1B: 18200.0} and not at.exception, (_l, _c1))
_VIEJO = "You changed data since the last calculation"
chk("⚠️ …y el resultado de antes se da por viejo (con sus nombres)", _VIEJO in textos(at), textos(at)[-300:])
at.button(key="rc_calc1").click().run()
_c2 = {_n: (e["CutRC"]) for _n, e in zip([_1B, _1A], at.session_state["rc_res"]["res"]["elevadores"])}
chk("⚠️ …y el corte de cada uno es el mismo de antes", _c1 and _c1 == _c2, (_c1, _c2))
planos(at, ["X1", "X2"])
at.button(key="rc_calc1").click().run()
chk("si ningún nombre casa, se quedan en su sitio y se PIDE confirmar antes de calcular", list(at.session_state["rc_L_df"]["L (mm)"]) == [18200.0, 19500.0]
    and "could not be matched by name" in textos(at) and "rc_res" not in at.session_state, textos(at)[-400:])
at.button(key="rc_L_ok").click().run()
at.button(key="rc_calc1").click().run()
chk("…confirmado, calcula", "rc_res" in at.session_state and "could not be matched" not in textos(at), textos(at)[-300:])

at = herr("rail_cut_ui", "render_rail_cut_tab", [_1A, _1B], rc_lfkk=1000.0, rc_lfgk=900.0, rc_caso="Case 2 — last installed (the top one)")
T = Tablas(at)
for _i in range(4):
    T.teclea("rc_in_editor", _i, "Elevador 1", str(100 + _i), corre=False).teclea("rc_in_editor", _i, "Elevador 2", str(200 + _i), corre=False)
at.run()
planos(at, [_1B, _1A])
_d = at.session_state["rc_in_df"]
chk("⚠️ HER-01 · Rails caso 2: las cuatro medidas van con su ascensor", list(map(str, _d["Elevador 1"])) == ["200", "201", "202", "203"]
    and list(map(str, _d["Elevador 2"])) == ["100", "101", "102", "103"], _d.to_dict())
at.number_input(key="rc_n").set_value(3).run()
chk("uno más: vacío, y los demás con lo suyo", list(map(str, at.session_state["rc_in_df"]["Elevador 1"])) == ["200", "201", "202", "203"]
    and list(at.session_state["rc_in_df"]["Elevador 3"]) == [""] * 4, at.session_state["rc_in_df"].to_dict())

at = herr("belting_ui", "render_belting_tab", [_1A, _1B], belt_hq=14045.0, belt_hgp=85.0)
at.number_input(key="belt_hgpr_0").set_value(120.0).run()
at.number_input(key="belt_hgpr_1").set_value(70.0).run()
planos(at, [_1B, _1A])
_hg = [(n_.label, n_.value) for n_ in at.number_input if n_.label.startswith("HGPR")]
chk("⚠️ HER-01 · Belting: el HGPR de 1A sigue siendo de 1A, y se le manda al navegador", _hg == [("HGPR · Lift 1B", 70.0), ("HGPR · Lift 1A", 120.0)]
    and at.number_input(key="belt_hgpr_0").proto.set_value, _hg)
planos(at, ["X1", "X2"])
at.button(key="belt_calc").click().run()
chk("Belting: si no casan, no calcula hasta confirmar", "_belt_res" not in at.session_state and "confirm that each value is on its lift" in textos(at), textos(at)[-300:])
at = herr("belting_ui", "render_belting_tab", [_1A, _1B], belt_caso="Case II")
at.segmented_control(key="belt_pos_0").set_value("Above").run() if hasattr(at, "segmented_control") else None
at.number_input(key="belt_dcs_0").set_value(35.0).run()
planos(at, [_1B, _1A])
chk("Belting caso II: la posición del sill y su distancia, también", (at.session_state["belt_pos_1"], at.session_state["belt_dcs_1"], at.session_state["belt_dcs_0"])
    == ("Above", 35.0, 0.0), [(k, at.session_state[k]) for k in ("belt_pos_0", "belt_pos_1", "belt_dcs_0", "belt_dcs_1")])

at = herr("plumb_ui", "render_plumb_tab", ["Lift 2"], plb_bks=1500.0, plb_rail=62.0, plb_tksw=900.0, plb_lt=300.0, plb_bs=1990.0, plb_sf1=100.0, plb_sf2=100.0)
T = Tablas(at)
T.teclea("plb_bsr_editor", 0, "BSR (mm)", 1990.0)
at.number_input(key="plb_n").set_value(2).run()
_b = at.session_state["plb_bsr_df"]
chk("⚠️ HER-02 · Plumb: el segundo ascensor nace SIN medir (nacía con el BSR del primero)", list(_b["Elevador"]) == ["Lift 2", "Lift 1"]
    and list(_b["BSR (mm)"]) == [1990.0, 0.0], _b.to_dict())
at.button(key="plb_calc").click().run()
chk("⚠️ …así que no calcula: pide el BSR de «Lift 1»", "plb_res_multi" not in at.session_state and "the BSR measured on Lift 1" in textos(at), textos(at)[-300:])
T.teclea("plb_bsr_editor", 1, "BSR (mm)", 2010.0)
at.number_input(key="plb_n").set_value(3).run()
_b = at.session_state["plb_bsr_df"]
chk("⚠️ pasar de 2 a 3 no pierde ninguno (el del primero se perdía)", list(_b["BSR (mm)"]) == [1990.0, 2010.0, 0.0] and list(_b["Elevador"]) == ["Lift 2", "Lift 1", "Lift 3"], _b.to_dict())
at.number_input(key="plb_n").set_value(2).run()
at.button(key="plb_calc").click().run()
chk("el resultado los nombra igual que la tabla", "Lift 1 (2 of 2)" in " ".join([textos(at)] + [str(x.value) for x in at.subheader]
    + [str(e.label) for e in list(at.expander) + list(at.status) + list(at.tabs)] + [str(x.options) for x in list(at.radio) + list(at.selectbox)]), textos(at)[-400:])

# el mismo número con OTRO nombre: el resultado (y su PDF) es del ascensor de antes
for _m, _f, _ss, _cal, _ed, _ok_ in (
        ("rail_cut_ui", "render_rail_cut_tab", {"rc_lfkk": 1000.0, "rc_lfgk": 900.0, "rc_n5000": 4}, "rc_calc1", ("rc_L_editor", "L (mm)", 19500.0), "rc_L_ok"),
        ("belting_ui", "render_belting_tab", {"belt_hq": 14045.0, "belt_hgp": 85.0, "belt_hgpr_0": 120.0}, "belt_calc", None, "belt_nom_ok"),
        ("plumb_ui", "render_plumb_tab", dict(plb_bks=1500.0, plb_rail=62.0, plb_tksw=900.0, plb_lt=300.0, plb_bs=1990.0, plb_sf1=100.0, plb_sf2=100.0), "plb_calc",
         ("plb_bsr_editor", "BSR (mm)", 1990.0), "plb_bsr_ok")):
    at = herr(_m, _f, [_1A], **_ss)
    if _ed:
        Tablas(at).teclea(_ed[0], 0, _ed[1], _ed[2])
    at.button(key=_cal).click().run()
    _a = _VIEJO in textos(at)
    planos(at, [_1B])
    at.button(key=_ok_).click().run()
    chk(f"{_m}: con otro ascensor y el mismo número, lo de abajo es del cálculo anterior", not at.exception and not _a and _VIEJO in textos(at), (_a, textos(at)[-300:]))

# ═══════════════════ G · lo demás que se guarda por fila ═══════════════════
print("\n== G · contabilidad, WhatsApp, horas y nómina ==")
from core import contable, contable_ui, payroll, payroll_ui, timeclock, whatsapp, whatsapp_ui      # noqa: E402,F401
_gc = {}
contable.guardar_claves = lambda g, c: _gc.update(c) or (True, "ok")
_perf = next(iter(contable.PERFILES))
at = guion("""from core import contable_ui as CU
CU._editor_cuentas("empA", st.session_state["perf"], {"cuentas": {st.session_state["perf"]: dict(st.session_state["ct"])}})""", perf=_perf, ct={contable.VENTAS: "200"})
T = Tablas(at)
T.teclea(f"cont_cuentas_{_perf}", 1, "Cuenta", "310")
at.session_state["ct"] = {contable.VENTAS: "205"}                             # el contable cambió la de ventas mientras tanto
at.button(key=f"cont_save_{_perf}").click().run()
_cc = _gc.get("cuentas", {}).get(_perf, {})
chk("una cuenta tecleada no devuelve la de ventas a la de antes", not at.exception and _cc.get(contable.VENTAS) == "205" and _cc.get(contable.CATEGORIAS[0]) == "310",
    ([e.value for e in at.exception], _cc))

obra()
L[LA].pon("WhatsAppChats", whatsapp.HEADERS_CHATS, *[{"Chat": c, "Kind": "group", "Active": "YES"} for c in ("Alpha", "Beta")])
L[LA].pon("WhatsAppPeople", whatsapp.HEADERS_PERSONAS, {"Phone": "61400", "Name": "Joe", "Role": "crew", "Note": "x"})
limpia_caches()
at = guion("""from core import whatsapp_ui as WU
WU._chats("empA")
WU._personas("empA")""")
T = Tablas(at)
T.teclea("wa_chats_ed", 1, "Job", _K)
L[LA].h["WhatsAppChats"].filas.insert(0, [str({"Chat": "Zeta", "Kind": "person", "Person": "ana", "Active": "YES"}.get(h, "")) for h in whatsapp.HEADERS_CHATS])
limpia_caches()                                                              # el puente añadió un chat, y sale el primero
at.button(key="wa_chats_save").click().run()
_ch = {c["Chat"]: (c["ProjectID"], c["Kind"], c["Person"]) for c in L[LA].h["WhatsAppChats"].dicts() if c["Chat"]}
chk("⚠️ WhatsApp · la obra elegida para Beta se guarda en Beta aunque el puente añada un chat delante", not at.exception
    and _ch == {"Zeta": ("", "person", "ana"), "Alpha": ("", "group", ""), "Beta": (_K, "group", "")}, ([e.value for e in at.exception], _ch))
T.teclea("wa_people_ed", 0, "Role", "builder")
at.button(key="wa_people_save").click().run()
_p = L[LA].h["WhatsAppPeople"].dicts()[0]
chk("de una persona se cambia solo lo tocado", (_p["Role"], _p["Name"], _p["Note"], _p["Phone"]) == ("builder", "Joe", "x", "61400"), _p)

_PEND = [{"nid": f"NOM-{i}", "nombre": u, "desde": "2026-12-01", "hasta": "2026-12-07", "dif": 2.0, "en_colilla": 38.0, "ahora": 40.0, "pagada": False}
         for i, u in ((1, "Ana"), (2, "Bob"))]
payroll.horas_sin_pagar = lambda g: list(st.session_state["pend"])
at = guion("""from core import payroll_ui as PY
PY.horas_sin_pagar_section("empA", "x")""", pend=_PEND)
_ks = claves(at, "button", "x_saldar")
at.button(key=_ks[0]).click()
at.session_state["pend"] = _PEND[1:]                                          # otra persona ya saldó la de Ana
at.run()
chk("⚠️ nómina · «Add +2 h» de una colilla ya saldada no se lo suma a la siguiente", len(set(_ks)) == 2 and "_nom_accion" not in at.session_state
    and claves(at, "button", "x_saldar") == _ks[1:], (_ks, claves(at, "button", "x_saldar")))

_LG = [{"cuenta": u, "usuario": u, "nombre": u, "entrada": f"2026-12-0{i} 07:00:00", "salida": f"2026-12-0{i + 2} 09:00:00", "horas": 50.0} for i, u in ((1, "ana"), (4, "bob"))]
timeclock.jornadas_largas = lambda g: list(st.session_state["lg"])
_fn = next(x for x in dir(PU) if "jornadas_largas" in x)
at = guion(f'PU.{_fn}("empA")', lg=_LG)
_k0 = claves(at, "button", "gh_fix_")
at.button(key=_k0[0]).click().run()
_h1 = [x.key for x in at.time_input]
at.session_state["lg"] = _LG[1:]
at.run()
at.button(key=claves(at, "button", "gh_fix_")[0]).click().run()
_h2 = [x.key for x in at.time_input]
chk("⚠️ horas · la hora puesta para una jornada olvidada es de ESA jornada", _h1 and _h2 and _h1 != _h2, (_h1, _h2))

# ═══════════════════ H · las redes ═══════════════════
print("\n== H · toda la app: ninguna tabla ni control por su puesto sin su razón ==")
_PY = [os.path.join("core", f) for f in sorted(os.listdir(os.path.join(RAIZ, "core"))) if f.endswith(".py")] + ["app.py"]
_ARB = {f.replace(os.sep, "/"): ast.parse(fuente(f)) for f in _PY}


def _attr(c):
    return c.func.attr if isinstance(c.func, ast.Attribute) else (c.func.id if isinstance(c.func, ast.Name) else "")


# 1 · los `data_editor` a pelo: cada uno con su razón
EDITORES = {("core/edicion.py", "tabla"): "es la pieza común",
            ("core/buffer_cut_ui.py", "render_buffer_cut_tab"): "los buffers son «1, 2, 3»: no tienen otro nombre",
            ("core/plumb_ui.py", "render_plumb_tab"): "lo medido va por el nombre del ascensor (`bsr_por_ascensor`), con tabla nueva al cambiar",
            ("core/rail_cut_ui.py", "render_rail_cut_tab"): "ídem (`ascensores.por_ascensor`)",
            ("core/invoices_ui.py", None): "filas dinámicas: Streamlit la reconoce por sus datos enteros, y es un borrador de esta persona",
            ("core/payroll_ui.py", None): "filas dinámicas: ídem, y al guardar cambian los datos",
            ("core/quotes_ui.py", "_editor_lineas"): "las líneas viven en la sesión de quien la edita, con generación propia",
            ("core/survey_ui.py", None): "la matriz del Survey es de la sesión (`estado_vivo`); el cronograma del alta, también"}


def _funcs(arb):
    return [f for f in ast.walk(arb) if isinstance(f, (ast.FunctionDef, ast.AsyncFunctionDef))]


def _dentro(arb, nodo):
    """La función más interna que contiene el nodo."""
    fs = [f for f in _funcs(arb) if any(x is nodo for x in ast.walk(f))]
    return min(fs, key=lambda f: len(list(ast.walk(f)))).name if fs else None


_sin, _vistos = [], 0
for f, arb in _ARB.items():
    for c in ast.walk(arb):
        if isinstance(c, ast.Call) and _attr(c) == "data_editor":
            _vistos += 1
            if (f, _dentro(arb, c)) not in EDITORES and (f, None) not in EDITORES:
                _sin.append((f, c.lineno))
chk("todo `st.data_editor` pasa por `edicion.tabla` o tiene su razón (la red ve los 9)", _vistos >= 9 and not _sin, (_vistos, _sin))
_tb = sum(1 for arb in _ARB.values() for c in ast.walk(arb) if isinstance(c, ast.Call) and ast.unparse(c.func) == "edicion.tabla")
chk("…y las ocho tablas que se guardan usan la pieza común", _tb == 8, _tb)

# 2 · las tablas que se TOCAN llevan sus filas en la clave
TOCADAS = {("core/inventory_ui.py", "_reportes"): "la fila se resuelve en el callback, con las filas de la pasada que la pintó",
           # v785
           ("core/ausencias_equipo_ui.py", "calendario"): "es una gráfica: lo que devuelve es el ID de la ausencia tocada, no su puesto"}
_mal, _n = [], 0
for f, arb in _ARB.items():
    for c in ast.walk(arb):
        ks = {k.arg: k.value for k in c.keywords} if isinstance(c, ast.Call) else {}
        if "on_select" not in ks:
            continue
        _n += 1
        fn = _dentro(arb, c)
        if (f, fn) in TOCADAS:
            continue
        k = ks.get("key")
        txt = ast.unparse(k) if k is not None else ""
        if isinstance(k, ast.Name):
            txt = " ".join(ast.unparse(a.value) for d in _funcs(arb) if d.name == fn for a in ast.walk(d) if isinstance(a, ast.Assign)
                           and any(isinstance(x, ast.Name) and x.id == k.id for x in a.targets))
        if "edicion.de_filas(" not in txt:
            _mal.append((f, c.lineno, txt[:60]))
chk("toda tabla con `on_select` lleva en la clave las filas que se ven (la red ve las 20)", _n >= 20 and not _mal, (_n, _mal))

# 3 · un control con la clave hecha del puesto en una lista
PUESTO = {  # solo ABREN algo (nada tecleado, nada escrito), o la lista es fija
    "core/auth_ui.py": ("_gp_",), "core/clientes_ui.py": ("cli_card_",), "core/home_ui.py": ("navsub_", "busq_"),
    "core/operaciones_ui.py": ("opsp_", "opsw_", "opsx_"), "core/roster_ui.py": ("vdop_", "radar_", "rosrow_"),
    "core/route_ui.py": ("rt_", "rd_prj_"), "core/projects_ui.py": ("ria_", "pnlrate_", "{pref}_{_i}_{_pid}"),
    # lo medido por ascensor: `plan_ui.por_nombre` lo lleva con su nombre
    "core/belting_ui.py": ("belt_hgpr_", "belt_pos_", "belt_dcs_", "cpx_belt2_lift_"),
    # el puesto y además lo que dice; el desplegable no guarda nada
    "core/jobs_ui.py": ("jobd_ck_", "jobc_ck_"), "core/daily_log_ui.py": ("%s_exp_%d",)}


def _por_puesto(arb):
    out = []

    def anda(nodo, idx):
        for h in ast.iter_child_nodes(nodo):
            nuevos = set(idx)
            if isinstance(h, ast.For) and isinstance(h.iter, ast.Call) and _attr(h.iter) in ("enumerate", "range"):
                t_ = h.target.elts[0] if _attr(h.iter) == "enumerate" and isinstance(h.target, ast.Tuple) else h.target
                if isinstance(t_, ast.Name):
                    nuevos.add(t_.id)
            if isinstance(h, ast.Call):
                for kw in h.keywords:
                    if kw.arg == "key" and {x.id for x in ast.walk(kw.value) if isinstance(x, ast.Name)} & idx:
                        out.append((h.lineno, ast.unparse(kw.value)))
            anda(h, nuevos)
    anda(arb, set())
    return out


chk("la red ve el caso malo", len(_por_puesto(ast.parse("for i, c in enumerate(x):\n    st.button('a', key=f'b_{i}')"))) == 1)
_malos = [(f, ln, k) for f, arb in _ARB.items() for ln, k in _por_puesto(arb) if not any(p in k for p in PUESTO.get(f, ()))]
chk("ningún control NUEVO con la clave hecha de su puesto en la lista", not _malos, _malos)
_rs = fuente("core/roster_ui.py")
chk("en el tablero no queda ninguna clave por posición de la celda", not re.search(r"\bidx\b", "\n".join(x.split("#")[0] for x in _rs.splitlines()))
    and "on_change=\"rerun\"" in _rs)

# ═══════════════════ lo elegido en un desplegable ═══════════════════
print("\n== lo de OTRO registro: al elegir otra empresa, otro riel u otro fichaje ==")
_prop = {"usuario": "duena", "rol": "owner", "grupo": "", "nombre": "Dueña", "token": "t"}
L = monta()
_g = L["MAESTRO"].h["Groups"]
for _c, _a, _b in (("ABN", "11111111111", "22222222222"), ("LegalName", "Alfa Pty", "Beta Pty"), ("BankBSB", "062-000", "063-111"), ("BankAccountNumber", "11112222", "33334444"),
                   ("TimeZone", "Australia/Perth", "Pacific/Auckland"), ("DefaultMargin", "11", "22"), ("DefaultTax", "10", "15"), ("DefaultSuper", "12", "9"),
                   ("DefaultWithholding", "20", "30"), ("PaymentTermsDays", "7", "30"), ("ContactEmail", "a@alfa.test", "b@beta.test")):
    if _c not in _g.cab:
        _g.cab.append(_c)
    for _f in _g.filas:
        while len(_f) < len(_g.cab):
            _f.append("")
        _f[_g.cab.index(_c)] = _a if _f[_g.cab.index("Group")] == "empA" else _b
limpia_caches()
soy("duena", "owner", "")
at = AppTest.from_string("import streamlit as st\nfrom core import auth_ui as U, flash\nflash.mostrar()\nU._owner_grupos()", default_timeout=120)
at.session_state["auth"] = _prop
at.run()


def _val(pref):
    return next((w.value for k_ in ("text_input", "number_input", "selectbox") for w in getattr(at, k_) if str(w.key).startswith(pref)), None)


_ve = {}
for _e in ("empA", "empB"):
    for _s in ("gsheet_sel", "tz_g_sel", "mg_g_sel", "tx_g_sel", "nomcfg_g_sel", "fisc_g_sel"):
        at.selectbox(key=_s).set_value(_e)
    at.run()
    _ve[_e] = {p_: _val(p_) for p_ in ("gsheet_val", "tz_z_sel", "mg_val", "tx_val", "nom_supdef", "nom_retdef", "fisc_legal", "fisc_abn", "fisc_plazo", "fisc_mail", "fisc_bsb", "fisc_cuenta")}
chk("⚠️ el libro de Google de cada empresa es EL SUYO al elegirla (guardar le ponía a la segunda el libro de la primera)",
    not at.exception and _ve["empA"]["gsheet_val"] == "LIBRO-A" and _ve["empB"]["gsheet_val"] == "LIBRO-B", ([e.value for e in at.exception], _ve))
chk("⚠️ su ABN, su nombre legal y SU cuenta del banco (iban a las facturas de la otra)", [_ve["empB"][x] for x in ("fisc_legal", "fisc_abn", "fisc_mail", "fisc_bsb", "fisc_cuenta", "fisc_plazo")]
    == ["Beta Pty", "22222222222", "b@beta.test", "063-111", "33334444", 30], _ve["empB"])
chk("⚠️ y su hora, su margen, su impuesto y su nómina", [_ve["empB"][x] for x in ("tz_z_sel", "mg_val", "tx_val", "nom_supdef", "nom_retdef")] == ["Pacific/Auckland", 22.0, 15.0, 9.0, 30.0], _ve["empB"])
_n0 = [list(f) for f in _g.filas]
at.button(key="fisc_save").click().run()
chk("guardar sin tocar nada no cambia nada de la segunda", "Nothing changed" in textos(at) and _g.filas == _n0, textos(at)[:300])

chk("⚠️ ACC-06 · la pantalla enseña lo GUARDADO de cada empresa (salía vacío: «no ABN», 0 % de impuesto)", _ve["empA"]["fisc_abn"] == "11111111111" and _ve["empA"]["tx_val"] == 10.0
    and "has no ABN" not in textos(at), _ve["empA"])
next(w for w in at.number_input if str(w.key).startswith("nom_supdef")).set_value(9.5).run()
at.button(key="nomcfg_save").click().run()
_fb = next(f for f in _g.filas if f[_g.cab.index("Group")] == "empB")
chk("⚠️ ACC-06 · corregir el super no le pone la retención a 0", _fb[_g.cab.index("DefaultSuper")] == "9.5" and _fb[_g.cab.index("DefaultWithholding")] == "30", _fb)
chk("la lista de empresas no enseña lo del banco", list(at.dataframe[0].value.columns) == ["Group", "Description", "Active", "TimeZone"], list(at.dataframe[0].value.columns))

from core import rails, route_ui, timeclock, timeclock_ui                     # noqa: E402,F401
L["MAESTRO"].pon(rails.RIELES_SHEET, rails.RIELES_HEADERS, *[dict(zip(rails.RIELES_HEADERS, x)) for x in (("T75-3/B", "10", "62"), ("T127-1/B", "16", "88.9"))])
limpia_caches()
at = AppTest.from_string("import streamlit as st\nfrom core import auth_ui as U\nU._owner_rieles()", default_timeout=120)
at.session_state["auth"] = _prop
at.run()
_sel = at.selectbox(key="riel_sel")
_vr = {}
for _r in list(_sel.options):
    at.selectbox(key="riel_sel").set_value(_r).run()
    _vr[_r] = (_val("riel_el"), _val("riel_ea"))
chk("⚠️ las medidas del riel elegido son las suyas (guardar le ponía a uno la altura del otro: es el RAIL de las herramientas)",
    not at.exception and _vr == {"T75-3/B": (62.0, 10.0), "T127-1/B": (88.9, 16.0)}, ([e.value for e in at.exception], _vr))

soy("ana", "field")
from datetime import datetime                                                 # noqa: E402
from core import clock                                                        # noqa: E402
_h = clock.today("empA").strftime("%Y-%m-%d")
_ses = [{"entrada": f"{_h} 07:10:00", "salida": f"{_h} 07:20:00", "proyecto": "Uno"}, {"entrada": f"{_h} 08:15:00", "salida": f"{_h} 09:45:00", "proyecto": "Dos"}]
_o_ses, timeclock_ui._sesiones_de_hoy = timeclock_ui._sesiones_de_hoy, lambda *a: [dict(x) for x in _ses]
at = AppTest.from_string("import streamlit as st\nfrom core import timeclock_ui as U\nU._corregir_horas('Ana', 'empA', 'ana', {})", default_timeout=120)
at.session_state["auth"] = {"usuario": "ana", "rol": "field", "grupo": "empA", "nombre": "Ana", "token": "t"}
at.run()
_ops = [o for o in at.selectbox(key="cor_sel").options if "·" in str(o)]
_hr = []
for _o in _ops:
    at.selectbox(key="cor_sel").set_value(_o).run()
    _hr.append(str(next(x.value for x in at.time_input if str(x.key).startswith("cor_new_t")))[:5])
at.radio(key="cpxseg_cor_campo").set_value(at.radio(key="cpxseg_cor_campo").options[1] if False else timeclock_ui.correcciones.CAMPO_OUT).run()
_hr.append(str(next(x.value for x in at.time_input if str(x.key).startswith("cor_new_t")))[:5])
timeclock_ui._sesiones_de_hoy = _o_ses
chk("⚠️ «Fix the time»: la hora propuesta es la de ESE fichaje y de ese campo", not at.exception and _hr == ["07:10", "08:15", "09:45"], ([e.value for e in at.exception], _hr, _ops))

# la red: un control con clave FIJA cuyo valor de partida sale de un dato
FIJA_OK = {"core/buffer_cut_ui.py", "core/plumb_ui.py", "core/rail_cut_ui.py"}          # su propio valor en la sesión
FIJA_CLAVE = {"cont_p_d", "cont_p_h", "fac_cli", "fac_fecha", "fac_venc", "fac_imp", "cot_new_cli", "lib_zoom", "nom_sup", "nom_ret", "cpxseg_diavista", "cpxseg_cumpl_dia",
              "cpxseg_rosdia_movil", "ai_dias", "ai_ini", "ai_fin", "cor_in_t", "cpxseg_xero_estado"}  # hoy, o lo de la empresa de la sesión: no hay otro registro que elegir
_CTL = {"text_input", "text_area", "number_input", "selectbox", "multiselect", "date_input", "time_input", "checkbox", "toggle", "radio", "slider", "select_slider", "pills", "segmented_control"}


def _fijas(arb):
    out = []
    for c in ast.walk(arb):
        if isinstance(c, ast.Call) and _attr(c) in _CTL:
            ks = {k.arg: k.value for k in c.keywords}
            v = next((ks[x] for x in ("value", "default", "index") if x in ks), None)
            if isinstance(ks.get("key"), ast.Constant) and v is not None and not isinstance(v, ast.Constant):
                out.append((c.lineno, ks["key"].value))
    return out


chk("la red ve el caso malo", len(_fijas(ast.parse("st.text_input('a', value=g.get('ABN'), key='abn')"))) == 1)
_malf = [(f, ln, k) for f, arb in _ARB.items() if f not in FIJA_OK for ln, k in _fijas(arb) if k not in FIJA_CLAVE]
chk("⚠️ ningún control con clave fija nace de un registro que se elige", not _malf, _malf)

print()
if fallos:
    print("FALLOS: " + " · ".join(fallos) + "  (%d comprobaciones)" % n)
    sys.exit(1)
print("TODO OK  (%d comprobaciones)" % n)
