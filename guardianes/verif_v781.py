# -*- coding: utf-8 -*-
"""v781 · 13ª y última de la auditoría del 22/12/2026: el Home, la navegación, el inventario y el código sin uso.

INI-04 el buscador no tapa la navegación. INI-05 un equipo no puede estar «Available» y en manos de alguien. INI-06 una compra de hace más de
diez años. INI-08/09/10 las cifras del Home llevan a lo que cuentan. INI-12 el buscador del propietario. INI-13 el menú cierra la ficha. INI-14/16
la lista y la foto del inventario. PRA-18 y las funciones que nadie llama. Sin red ni escrituras: libros en memoria (mundo_falso.py)."""
import ast
import json
import os
import re
import sys
from collections import Counter
from datetime import date, timedelta

sys.path[:0] = [r"C:\Users\diego\P1\survey_app", os.path.dirname(os.path.abspath(__file__))]
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
RAIZ = r"C:\Users\diego\P1\survey_app"

from streamlit.testing.v1 import AppTest                                      # noqa: E402

from mundo_falso import LA, limpia_caches, monta, soy                          # noqa: E402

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


def textos(at):
    return " ".join([str(e.value) for e in at.exception]
                    + [str(getattr(e, "value", "")) for k in ("markdown", "caption", "warning", "error", "info", "success") for e in getattr(at, k)])


from core import admin_digest, clock, drive_store as DS, home_ui as HO, inventory as INV, inventory_ui as IU, library as LIB, operaciones_ui as OP, projects as P   # noqa: E402

_AUTH = {"usuario": "ofia", "rol": "administrator", "grupo": "empA", "nombre": "Ofi A", "token": "t"}
L = {}
monta()
HOY = clock.today("empA")


def mundo(*proys):
    global L
    L = monta()
    soy("ofia")
    for p in proys:
        L[LA].h["Projects"].filas.append([str(dict({"Group": "empA", "Status": "In progress", "Type": "Installation", "FieldAssigned": "ana", "Client": "C"}, **p).get(h, ""))
                                          for h in P.PROJECTS_HEADERS])
    limpia_caches()


# ═══════════════════ A · la navegación ═══════════════════
print("\n== A · INI-04/12/13 · el buscador y el menú ==")
_GN = '''
import streamlit as st
from core import home_ui as H, library as LIB, projects as P
LIB.list_items = lambda *a, **k: [{"ID": "LIB-1", "Title": "Tower crane manual", "Section": "Rails"}]
_b = H.buscar
sec = None
with st.sidebar:
    sec = H.sidebar_menu("empA") if st.session_state.get("con_grupo") else H.sidebar_menu()
H.render_topbar("empA")
if not H._pantalla_busqueda(st.session_state.get("topbar_search", ""), st.session_state["auth"]["grupo"]):
    st.markdown("PANTALLA %s %s" % (st.session_state.get("_admin_sec") or sec, st.session_state.get("_inv_open") or st.session_state.get("_cli_open") or "lista"))
'''


def nav(**ss):
    a = AppTest.from_string(_GN, default_timeout=120)
    a.session_state["auth"] = dict(_AUTH, **ss.pop("auth", {}))
    for k, v in ss.items():
        a.session_state[k] = v
    return a.run()


mundo(dict(ID="PRJ-0002", Name="Tower A"))
at = nav()
at.text_input(key="topbar_search").set_value("tower").run()
_an = textos(at)
next(b for b in at.button if b.key == "navsec_inventario").click().run()
chk("⚠️ INI-04 · con algo en el buscador, tocar «Inventory» lleva a Inventory (seguían los resultados)", "result(s) for «tower»" in _an and "PANTALLA inventario" in textos(at) and at.text_input(key="topbar_search").value == "", (_an[:200], textos(at)[:200]))
at = nav(_inv_open="ACT-0007", admin_nav=next(l for k, l in HO._SECCIONES if k == "inventario"))
_an = textos(at)
next(b for b in at.button if b.key == "navsec_inventario").click().run()
chk("⚠️ INI-13 · tocar «Inventory» con una ficha abierta vuelve a la lista", "inventario ACT-0007" in _an and "PANTALLA inventario lista" in textos(at), (_an[:200], textos(at)[:200]))
at = nav(_cli_open="CLI-1", admin_nav=next(l for k, l in HO._SECCIONES if k == "contactos"))
next(b for b in at.button if b.key == "navsec_contactos").click().run()
chk("…y «Contacts», igual", "PANTALLA contactos lista" in textos(at), textos(at)[:200])
at = nav(auth={"rol": "owner", "grupo": "", "usuario": "dueno"})
_ph = at.text_input(key="topbar_search").placeholder
at.text_input(key="topbar_search").set_value("tower").run()
_r1 = textos(at)
at.text_input(key="topbar_search").set_value("dueno").run()          # otra cuenta de propietario: era lo único que salía, y no llevaba a nada
chk("⚠️ INI-12 · al propietario se le busca en la biblioteca, y se le dice (contestaba «No matches in projects, people…», que era falso)", "library" in _ph and "1 result(s)" in _r1 and "No matches in the library" in textos(at)
    and "No matches in projects" not in textos(at), (_ph, _r1[:200], textos(at)[:300]))
import streamlit as st                                                        # noqa: E402
_li = LIB.list_items
LIB.list_items = lambda *a, **k: [{"ID": "LIB-1", "Title": "Tower crane manual", "Section": "Rails"}]
_b = {x["tipo"] for x in HO.buscar("tower", "empA")}
LIB.list_items = _li
chk("…la oficina, en todo, como siempre", _b == {"proyecto", "biblioteca"}, _b)

# ═══════════════════ B · las cifras del Home ═══════════════════
print("\n== B · INI-08/09/10 · las cifras llevan a lo que cuentan ==")
from core import projects_ui as PU                                             # noqa: E402
_ia, _dest = PU._ir_a, []
PU._ir_a = lambda s, u=None: _dest.append((s, u))
st.session_state.update({"_cart_solo": {"motivo": "Overdue", "ids": ["PRJ-0001"]}, "_fac_open": "FAC-9", "_cot_open": "COT-9", "_admin_open_proj": "PRJ-9"})
OP._ir("proyectos", "📊 Proyectos")
chk("⚠️ INI-08 · «View all projects» empieza limpia (seguía el filtro de «Overdue»)", st.session_state.get("_cart_pending") == {} and "_admin_open_proj" not in st.session_state)
st.session_state.pop("_cart_pending", None)
OP._ir("finanzas", "🧾 Facturas")
chk("⚠️ …y «Overdue invoices», la lista, no la factura que quedó abierta", "_fac_open" not in st.session_state and "_cart_pending" not in st.session_state and st.session_state.get("_cot_open") == "COT-9")
OP._ir("proyectos", "🧰 Trabajos", _job_open="JOB-1")
chk("…lo que pide el destino se queda", st.session_state.get("_job_open") == "JOB-1")
_d = {"vencidos": [], "por_vencer": [], "sin_asignar": [], "alarmas": [], "near_miss": [{"id": "PRJ-0002"}, {"id": "PRJ-0002"}, {"id": "PRJ-0003"}]}
st.session_state.pop("_cart_pending", None)
OP.ir_indicador("near", _d, "Near miss")
chk("⚠️ INI-09 · «Near miss» lleva a SUS obras (caía en la cartera entera)", (st.session_state.get("_cart_pending") or {}).get("solo") == {"motivo": "Near miss", "ids": ["PRJ-0002", "PRJ-0003"]}, st.session_state.get("_cart_pending"))
PU._ir_a = _ia

mundo(dict(ID="PRJ-0002", Name="Archivada", Status="Archived", ManualStatus="Archived"))
_GC = '''
import streamlit as st
from core import projects_ui as PU
PU._panel_proyectos("empA")
'''


def cartera(**ss):
    limpia_caches()
    a = AppTest.from_string(_GC, default_timeout=120)
    a.session_state["auth"] = dict(_AUTH)
    for k, v in ss.items():
        a.session_state[k] = v
    return a.run()


at = cartera(_cart_pending={"solo": {"motivo": "Alarms", "ids": ["PRJ-0002"]}})
_t = textos(at) + " ".join(str(x.value.to_dict()) for x in at.dataframe)
chk("⚠️ INI-09 · la alarma de seguridad de una obra ARCHIVADA: la cartera la enseña (decía «0 of 12»)", not at.exception and "Archivada" in _t and "Torre de A" not in _t, _t[:500])
_t = textos(cartera()) + " ".join(str(x.value.to_dict()) for x in cartera().dataframe)
chk("…y sin pedirla, sigue oculta", "Archivada" not in _t and "Torre de A" in _t, _t[:300])

_op, _ab = fuente("core/operaciones_ui.py"), OP._abrir_obra
_abre = []
OP._abrir_obra = lambda p: _abre.append(p)
_base = {"vencidos": [], "por_vencer": [], "sin_asignar": [], "alarmas": [], "cred_venc": [], "cred_por_vencer": [], "campo_sin_contacto": [], "sobre_presupuesto": [], "partes_por_revisar": []}
_nm = [dict(id=i, proyecto="Darling Park", fecha=HOY.isoformat(), desc="x", ps="PS-" + i, autor="ana", drive_id="", archivo="", alarma="") for i in ("PRJ-0001", "PRJ-0002")]
_filas = [{"pid": x, "nombre": "Darling Park", "sig": {}} for x in ("PRJ-0001", "PRJ-0002")]
try:
    _x = OP.necesita("empA", _filas, dict(_base, near_miss=_nm))[0]
    [i() for i in next(y for y in _x if y["slug"] == "near_miss")["irs"]]
finally:
    OP._abrir_obra = _ab
chk("⚠️ INI-10 · con dos obras del mismo nombre, cada near miss abre la SUYA", _abre == ["PRJ-0001", "PRJ-0002"] and "por_nombre" not in _op, _abre)

# ═══════════════════ C · el inventario ═══════════════════
print("\n== C · INI-05/06/14/16 · el inventario ==")


def activo(**k):
    ok, i = INV.create_activo(grupo="empA", nombre=k.pop("nombre", "Drill"), categoria="Tools", ubicacion_tipo="warehouse", ubicacion_ref="Shelf A", creado_por="ofia")
    assert ok, i
    limpia_caches()
    return i


def de(i):
    limpia_caches()
    a = INV.get_activo(i)
    return tuple(str(a.get(k, "") or "") for k in ("Status", "LocationType", "LocationRef", "AssignedTo", "ReturnDate"))


_man = (HOY + timedelta(days=5)).isoformat()
mundo()
a1 = activo()
_ok = [INV.salida(a1, "empA", usuario="ana", hacia_tipo="user", hacia_ref="ana", fecha_devolucion=_man)[0]]
limpia_caches()
_ok.append(INV.traslado(a1, "empA", INV.REPARACION, "Taller")[0])
_rep = de(a1)
_ok.append(INV.traslado(a1, "empA", "warehouse", "Shelf A")[0])
chk("⚠️ INI-05 · prestado → reparación → almacén: vuelve disponible y SIN nadie a cargo (a Ana le salía atrasado para siempre)", all(_ok) and _rep[:4] == ("maintenance", INV.REPARACION, "Taller", "ana")
    and de(a1) == ("available", "warehouse", "Shelf A", "", "") and not INV.de_la_persona("empA", "ana"), (_ok, _rep, de(a1)))
INV.salida(a1, "empA", usuario="ana", hacia_tipo="user", hacia_ref="ana", fecha_devolucion=_man)
limpia_caches()
INV.traslado(a1, "empA", INV.REPARACION, "Taller")
limpia_caches()
INV.traslado(a1, "empA", "user", "ana")
chk("…y de reparación otra vez a su persona: EN USO, con su fecha de vuelta", de(a1) == ("in use", "user", "ana", "ana", _man), de(a1))
_e = INV.update_activo(a1, {"Status": "maintenance"})
_r = INV.update_activo(a1, {"Status": "available", "LocationType": "user", "LocationRef": "ana"})
_r2 = INV.update_activo(a1, {"Status": "available", "LocationType": "warehouse", "LocationRef": "Shelf B"})
chk("⚠️ …editar su estado a «Available» estando en manos de alguien no se puede; devolviéndolo al almacén, sí (y lo suelta)", not _r[0] and "Check in" in _r[1] and _r2[0] and de(a1) == ("available", "warehouse", "Shelf B", "", ""), (_r, _r2, de(a1)))
_t1, _t2 = INV.traslado(a1, "empA", "user", "bob"), INV.traslado(a1, "empA", "project", "PRJ-0001")
chk("⚠️ …algo disponible no se «traslada» a una persona ni a una obra: es una salida", not _t1[0] and not _t2[0] and "Check out" in _t1[1] and de(a1)[0] == "available", (_t1, _t2))
i = INV.ACTIVOS_HEADERS.index
_fi = L[LA].h[INV.ACTIVOS_SHEET].filas[0]
_fi[i("LocationType")], _fi[i("LocationRef")], _fi[i("AssignedTo")] = "user", "bob", ""
limpia_caches()
_v = INV.por_devolver(INV.get_activo(a1))
_r = INV.entrada(a1, "empA", "Shelf A")
chk("⚠️ …y lo que ya había quedado así se puede DEVOLVER («There is nothing to return»)", _v and _r[0] and de(a1) == ("available", "warehouse", "Shelf A", "", "") and not INV.entrada(a1, "empA", "Shelf A")[0], (_r, de(a1)))

_fi = L[LA].h[INV.ACTIVOS_SHEET].filas[0]
_fi[i("AssignedTo")] = "ana"
_r = INV.entrada(a1, "empA", "Shelf A") if not limpia_caches() else None
chk("…también si está en el almacén pero sigue a nombre de alguien", _r[0] and de(a1)[3] == "", (_r, de(a1)))

_GI = '''
import streamlit as st
from core import inventory_ui as IU, flash
flash.mostrar()
IU.render_inventario("empA")
'''


def inv(**ss):
    limpia_caches()
    a = AppTest.from_string(_GI, default_timeout=120)
    a.session_state["auth"] = dict(_AUTH)
    for k, v in ss.items():
        a.session_state[k] = v
    return a.run()


at = inv(_inv_nuevo=True)
_fc = next(d for d in at.date_input if "Purchase" in d.label)
_fr = next(d for d in at.date_input if "maintenance" in d.label)
chk("⚠️ INI-06 · la compra de una máquina de 2013 se puede elegir (Streamlit paraba en hace 10 años), y una futura no", str(_fc.min) == "1980-01-01" and str(_fc.max) == str(clock.today()) and str(_fr.max) > str(clock.today()), (_fc.min, _fc.max, _fr.max))
_fi[i("PurchaseDate")] = "1975-03-02"
at = inv(_inv_open=a1)
chk("…y una fecha guardada fuera de esos años no rompe la ficha", not at.exception, textos(at)[:300])
_up = IU._subir_foto
DS.is_available = lambda: False


class _Arch:
    name, type = "a.jpg", "image/jpeg"

    def getvalue(self):
        return b"x"


chk("⚠️ INI-16 · sin permiso de Drive la foto vuelve vacía, y el alta lo dice (callaba)", _up(_Arch()) == "" and re.search(r"foto_id = _subir_foto\(_foto\)\n\s+_sin_foto = not foto_id", fuente("core/inventory_ui.py")) is not None)

mundo()
a1, a2, a3 = activo(nombre="Drill"), activo(nombre="Welder"), activo(nombre="Hoist")
INV.dar_de_baja(a2, "empA", "lost", "ofia")
limpia_caches()
INV.salida(a3, "empA", usuario="ana", hacia_tipo="other", hacia_ref="Depot")
at = inv(inv_ver_baja=True)
_n0 = "(3 assets)" in textos(at)
next(b for b in at.button if b.key == "cpxkpi_inv_n").click().run()
chk("⚠️ INI-14 · tocar «Assets 2» enseña 2, aunque estuviera marcado ver los de baja", _n0 and "(2 assets)" in textos(at), textos(at)[:600])
st.session_state.clear()
IU._filtrar(ubicacion="other")
_u = st.session_state["inv_ubicf"]
at = inv(inv_ubicf="other")
chk("⚠️ …y «Other» filtra los de otro sitio (enseñaba la lista entera)", _u == "other" and not at.exception and "(1 asset" in textos(at) and "UBIC_TIPOS else" not in fuente("core/inventory_ui.py"), textos(at)[:600])
at = inv(_inv_open=a1)
_ops = next(s for s in at.selectbox if s.label.startswith("New location")).options
at3 = inv(_inv_open=a3)
_ops3 = next(s for s in at3.selectbox if s.label.startswith("New location")).options
chk("…el traslado de algo disponible no ofrece obra ni persona, y dice por dónde", len(_ops) == 2 and len(_ops3) == 4 and "use «Check out»" in textos(at) and "use «Check out»" not in textos(at3), (_ops, _ops3))

# ═══════════════════ D · el alta y el código sin uso ═══════════════════
print("\n== D · PRA-18 · el alta de una obra y lo que nadie llama ==")
_pu = fuente("core/projects_ui.py")
chk("PRA-18 · fuera la fecha de fin a mano y la actividad «Execution» del alta", "f_fin_manual" not in _pu and "_es_inst" not in _pu and '"Execution"' not in _pu)
_GA = '''
import streamlit as st
from core import projects_ui as PU, projects as P, flash, notify
notify.notify_user = lambda *a, **k: {"email": False, "telegram": False}
P.create_project = lambda **k: st.session_state.__setitem__("creada", {x: k[x] for x in ("tipo", "fecha_fin_est", "stage_plan")} | {"n": len(k["activities"])}) or (False, "hasta aquí")
flash.mostrar()
PU._nuevo_proyecto_form("empA", key="adm")
'''
limpia_caches()
at = AppTest.from_string(_GA, default_timeout=120)
at.session_state["auth"] = dict(_AUTH)
at.run()
for r in [x for x in list(at.radio) + list(at.get("button_group")) + list(at.selectbox) if "alse car" in str(getattr(x, "label", ""))]:
    r.set_value(next(o for o in r.options if str(o).lower().startswith("no"))).run()          # «Answer this first: False car?»
at.text_input(key="np_nom_adm").set_value("Obra nueva")
next(b for b in at.button if "Create project" in b.label).click().run()
_c = at.session_state["creada"] if "creada" in at.session_state else {}
chk("⚠️ …y el alta sigue creando la obra con su cronograma, su fecha y su plan de etapas", _c.get("n", 0) > 10 and _c.get("fecha_fin_est", "") > HOY.isoformat() and json.loads(_c.get("stage_plan") or "{}"), (_c, textos(at)[:400]))

from core import clientes as CLI                                              # noqa: E402
_GD = '''
import streamlit as st
from core import flash, projects_ui as PU, location_ui as LU, alerts
import streamlit_folium as SF
SF.st_folium = lambda *a, **k: {}
LU.geocode_candidates = lambda d, limit=6: []
alerts.notify_change = lambda *a, **k: {}
flash.mostrar()
st.session_state["_prj_sec_pending"] = "✏️ Datos"
PU._detalle_proyecto("PRJ-0001", grupo="empA")
'''
mundo()
L[LA].pon(CLI.CLIENTES_SHEET, CLI.CLIENTES_HEADERS, {"ID": "CLI-7", "Group": "empA", "Name": "Acme Old", "Active": "NO"}, {"ID": "CLI-8", "Group": "empA", "Name": "Beta Lifts", "Active": "SI"})
_fp = L[LA].h["Projects"].filas[0]
for _c, _x in (("Client", "Acme Old"), ("ClientID", "CLI-7"), ("StartDate", "2026-12-01"), ("EndDateEst", "2027-02-01"), ("NS", "5")):
    _fp[P.PROJECTS_HEADERS.index(_c)] = _x


def cli():
    d = L[LA].h["Projects"].dicts()[0]
    return d["Client"], d["ClientID"], d["Budget"]


limpia_caches()
at = AppTest.from_string(_GD, default_timeout=120)
at.session_state["auth"] = dict(_AUTH)
at.run()
next(w for w in at.number_input if "Project budget" in w.label).set_value(2500.0)
next(b for b in at.button if "Save changes" in b.label).click().run()
_c1 = cli()
at.text_input(key="ed_clinew_PRJ-0001").set_value("beta lifts").run()
next(b for b in at.button if "Save changes" in b.label).click().run()
chk("⚠️ PRA-14 · guardar el presupuesto de una obra cuyo cliente está ARCHIVADO no le quita su ficha", _c1[:2] == ("Acme Old", "CLI-7") and float(_c1[2]) == 2500, (_c1, textos(at)[:300]))
chk("…y escribir el nombre de un cliente que ya existe lo enlaza a su ficha", cli()[1] == "CLI-8", cli())

# Lo que ninguna pantalla ni módulo llama. Las que se quedan, con su razón.
SE_QUEDAN = {"sin_facturar": "resume `certificable`: lo miran cuatro guardianes", "_alertas": "los textos de la campana, para los guardianes", "render_user_bar": "la usan otros guiones",
             "necesita": "lo que «Needs you today» calcula, para siete guardianes", "acierto": "mide el agente del parte contra el corpus", "migrar_catalogo": "el paso de las obras cuando cambia el catálogo (v609)",
             "peso_catalogo": "la cuenta de un peso, para verif_v512", "cuantos_terminos": "el tamaño del vocabulario, para verif_v517", "propuesta": "la nómina entera a Xero, para los guardianes",
             "leer_textos": "el extractor sin los dibujos", "extract_from_pdf": "la entrada de un PDF suelto (los ensayos con planos reales)"}
_usos, _alias, _defs = Counter(), {}, []
for d, _ds, fs in os.walk(RAIZ):
    for f in fs:
        if f.endswith(".py"):
            _a = ast.parse(fuente(os.path.relpath(os.path.join(d, f), RAIZ)))
            for x in ast.walk(_a):
                if isinstance(x, ast.Name):
                    _usos[x.id] += 1
                elif isinstance(x, ast.Attribute):
                    _usos[x.attr] += 1
                elif isinstance(x, ast.Constant) and isinstance(x.value, str) and x.value.isidentifier():
                    _usos[x.value] += 1
                elif isinstance(x, ast.ImportFrom):
                    for y in x.names:
                        if y.asname:
                            _alias.setdefault(y.name, set()).add(y.asname)
            _defs += [(os.path.basename(f), x.name) for x in _a.body if isinstance(x, (ast.FunctionDef, ast.ClassDef))]
_sin = [(f, x) for f, x in _defs if not _usos[x] and not any(_usos[y] for y in _alias.get(x, ())) and x not in SE_QUEDAN]
chk("⚠️ ninguna función sin uso (%d miradas): las que se quedan, con su razón" % len(_defs), not _sin and len(_defs) > 1500, _sin)
chk("…y esa lista está viva (una que ya se usa o ya no existe, sobra)", all(x in {y for _f, y in _defs} and not _usos[x] for x in SE_QUEDAN), [x for x in SE_QUEDAN if x not in {y for _f, y in _defs} or _usos[x]])

print("\n=== %d comprobaciones, %d fallos ===" % (n, len(fallos)))
for f in fallos:
    print("  · " + f)
sys.exit(1 if fallos else 0)
