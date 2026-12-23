# -*- coding: utf-8 -*-
"""v755 · el Pending Items Tracker del 07/12 validado el 14/12 (C:\\CopeX\\tracker\\validacion_2026-12-14.md), 5ª tanda:
la navegación. «Correcto / Ya puedes continuar con todo y no dejes nada pendiente».

#42   «←» no volvía EXACTO: el historial guardaba la sección y la sub-pestaña, no lo abierto (la obra, la ficha). Ahora la
      pantalla es (sección, sub-pestaña[, lo abierto]) — las claves `_…_open…`/`_…_nuevo/a` de `_RE_ABIERTO`, menos la
      foto de Library, que tiene su «←» propio (v629) — y volver la reabre. Se apunta al FINAL de cada pasada completa
      (`anotar_pantalla`): una pantalla que redirige a medias (un enlace viejo PRJ → JOB) no entra, y una ficha que la
      pantalla abre en la misma pasada (la tabla de Users, sin relanzar) sí.
#2/D12 «→» junto a «←», pequeño y solo cuando hay algo hacia adelante; ir a una pantalla nueva lo vacía, como el navegador.
#5    Las migas: la sección se pulsa (lleva a su primera sub-pestaña y cierra lo abierto en ella), la sub-pestaña también
      cuando hay algo abierto (lo cierra), y lo abierto va al final con el nombre que le da la app — mirando ANTES la
      empresa (`get_factura` y compañía buscan en toda la hoja, v351).

Sin red ni escrituras: el historial con un `st` falso (como verif_v551) y las pantallas con AppTest.
"""
import io
import os
import re
import sys

RAIZ = r"C:\Users\diego\P1\survey_app"
sys.path.insert(0, RAIZ)
os.chdir(RAIZ)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
FALLOS = []
N_OK = [0]


def chk(nombre, cond, detalle=""):
    print(("  OK    " if cond else "  FALLO ") + nombre + ("" if cond else f"\n          → {detalle!r}"[:900]))
    if cond:
        N_OK[0] += 1
    else:
        FALLOS.append(nombre)


def fuente(rel):
    return io.open(os.path.join(RAIZ, rel), encoding="utf-8", newline="").read()


from streamlit.testing.v1 import AppTest                                      # noqa: E402
from core import home_ui as HU                                               # noqa: E402

PROY = ("proyectos", "📊 Proyectos")
USR = ("planificacion", "👷 Usuarios")


class _Rerun(Exception):
    pass


class _StFalso:
    def __init__(self):
        self.session_state = {"auth": {"rol": "administrator"}}

    def rerun(self):
        raise _Rerun()


# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
print("\n1. El historial con lo abierto (#42) y hacia adelante (#2), pasada a pasada")
_st_orig = HU.st
try:
    F = _StFalso()
    HU.st = F
    SS = F.session_state
    _SKP, _SKU = HU._subkey()["proyectos"], HU._subkey()["planificacion"]

    def pasada(sec, sub=None, completa=True, en_la_pasada=None):
        """Una pasada de la shell: el menú pone la sección, la pantalla cambia lo que cambie sin relanzar y, si llega al
        final, `anotar_pantalla` (app.py) la apunta."""
        if sub is not None:
            SS[HU._subkey()[sec]] = sub
        SS["_admin_sec"] = sec
        if en_la_pasada:
            en_la_pasada()
        if completa:
            HU.anotar_pantalla()

    def boton(fn):
        """«←» o «→»: aplica el salto que deja `navegar` (lo que hace `_aplicar_nav_pending` en la pasada siguiente)."""
        try:
            fn()
        except _Rerun:
            pass
        p = SS.pop("_admin_nav_pending", None)
        if p:
            SS["_admin_sec"] = p[0]
            if p[1]:
                SS[HU._subkey()[p[0]]] = p[1]
        return p

    pasada("home")
    pasada(*PROY)
    chk("Home → Projects: se apila Home", SS.get("_nav_hist") == [("home", None)], SS.get("_nav_hist"))
    pasada(*PROY, en_la_pasada=lambda: SS.__setitem__("_admin_open_proj", "PRJ-0045"))
    chk("⚠️ abrir una obra (la pantalla lo hace en la pasada, sin relanzar) apila la LISTA",
        SS.get("_nav_hist") == [("home", None), PROY], SS.get("_nav_hist"))
    pasada(*USR)
    _con_obra = PROY + ((("_admin_open_proj", "PRJ-0045"),),)
    chk("⚠️ ir a Users apila Projects CON la obra abierta", SS.get("_nav_hist")[-1] == _con_obra, SS.get("_nav_hist"))
    chk("«←» y «→»: atrás sí, adelante no", HU.puede_atras() and not HU.puede_adelante())
    SS["_admin_open_proj"] = "PRJ-0045"          # sigue puesta (el menú no la quita al salir de Projects)
    p = boton(HU.ir_atras)
    chk("⚠️ «←» desde Users vuelve a Projects y la obra sigue ABIERTA", p == PROY
        and SS.get("_admin_open_proj") == "PRJ-0045", (p, SS.get("_admin_open_proj")))
    pasada(*PROY)
    chk("...la pasada del salto no re-apila", SS.get("_nav_hist") == [("home", None), PROY], SS.get("_nav_hist"))
    chk("...y ahora hay «→» (Users)", HU.puede_adelante() and SS.get("_nav_fwd")[-1][:2] == USR, SS.get("_nav_fwd"))
    p = boton(HU.ir_atras)
    chk("⚠️ otro «←» vuelve a la LISTA: la obra se CIERRA", p == PROY and "_admin_open_proj" not in SS,
        (p, SS.get("_admin_open_proj")))
    pasada(*PROY)
    p = boton(HU.ir_adelante)
    chk("⚠️ «→» vuelve a abrir la obra", p == PROY and SS.get("_admin_open_proj") == "PRJ-0045",
        (p, SS.get("_admin_open_proj")))
    pasada(*PROY)
    p = boton(HU.ir_adelante)
    chk("otro «→» vuelve a Users", p == USR, p)
    pasada(*USR)
    chk("...y ya no hay más adelante", not HU.puede_adelante(), SS.get("_nav_fwd"))
    chk("...y cada «→» devolvió al historial lo que el «←» le quitó (Projects con la obra, al final)",
        SS.get("_nav_hist") == [("home", None), PROY, _con_obra], SS.get("_nav_hist"))
    boton(HU.ir_atras)
    pasada(*PROY)
    chk("tras «←» hay «→»", HU.puede_adelante())
    pasada("finanzas", "🧾 Facturas")
    chk("⚠️ ir a una pantalla NUEVA vacía el «→» (como el navegador)", not HU.puede_adelante(), SS.get("_nav_fwd"))

    # Un salto que redirige con st.rerun: su pantalla no llega al final y no entra en el historial
    SS.clear()
    SS.update({"auth": {"rol": "administrator"}})
    pasada("home")
    pasada(*PROY, completa=False, en_la_pasada=lambda: SS.__setitem__("_admin_open_proj", "PRJ-0028"))
    SS.pop("_admin_open_proj")
    SS["_job_open"] = "JOB-0003"
    pasada("proyectos", "🧰 Trabajos")
    chk("⚠️ una pantalla que redirige a medias (PRJ viejo → su JOB) no entra: «←» va al Home",
        [tuple(x)[:2] for x in SS.get("_nav_hist")] == [("home", None)], SS.get("_nav_hist"))

    # Lo que la pantalla abre en la pasada de un salto no se apila
    SS.clear()
    SS.update({"auth": {"rol": "administrator"}})
    pasada("home")
    pasada(*USR)
    boton(HU.ir_atras)
    pasada("home", en_la_pasada=lambda: SS.__setitem__("_cot_nueva", True))
    chk("la pasada de un salto no apila nada, aunque la pantalla cambie en ella",
        SS.get("_nav_hist") in ([], None), SS.get("_nav_hist"))
    chk("...y la marca del salto se gasta ahí (no se come la navegación siguiente)", "_nav_back" not in SS)
    SS.pop("_cot_nueva", None)
    pasada(*PROY)
    chk("...la siguiente navegación se apila como siempre", bool(SS.get("_nav_hist")), SS.get("_nav_hist"))

    # Users: la ficha la abre una tabla cuya selección se queda (v634) → volver suelta la tabla
    SS.clear()
    SS.update({"auth": {"rol": "administrator"}})
    pasada(*USR)
    pasada(*USR, en_la_pasada=lambda: SS.update({"_gu_open": "ana", "gu_tbl_todos": {"selection": [0]}}))
    p = boton(HU.ir_atras)
    chk("⚠️ «←» desde la ficha de Users cierra la ficha Y suelta la tabla (si no, la vuelve a abrir)",
        p == USR and "_gu_open" not in SS and "gu_tbl_todos" not in SS, (p, sorted(k for k in SS if "gu" in k)))

    # La foto de Library no entra (tiene su «←», v629) y la página no se repite
    SS.clear()
    SS.update({"auth": {"rol": "administrator"}})
    pasada("home")
    pasada("biblioteca")
    pasada("biblioteca", en_la_pasada=lambda: SS.__setitem__("_lib_open", "foto-1"))
    chk("abrir una foto de Library no es otra pantalla del historial (su «←» la cierra, v629)",
        SS.get("_nav_hist") == [("home", None)], SS.get("_nav_hist"))
    SS.pop("_lib_open")
    SS["_nav_hist"].append(("biblioteca", None))       # una entrada igual a donde estás
    p = boton(HU.ir_atras)
    chk("«←» salta las entradas iguales a donde estás (un «←» que no hace nada)", p == ("home", None), p)

    # Sesiones de antes de v755: entradas sin lo abierto, y la marca de sección suelta de antes de v551
    SS.clear()
    SS.update({"auth": {"rol": "administrator"}, "_nav_cur": ("proyectos", "📊 Proyectos"),
               "_nav_hist": [("home", None)], _SKP: "📊 Proyectos", "_admin_open_proj": "PRJ-0045"})
    pasada(*PROY)
    chk("una sesión de antes de v755 no apila un falso cambio al desplegar (con una obra abierta)",
        SS.get("_nav_hist") == [("home", None)], SS.get("_nav_hist"))
    SS["_nav_hist"] = [("home", None)] * 25
    pasada(*USR)
    chk("el historial sigue con su tope de 20", len(SS.get("_nav_hist")) == 20, len(SS.get("_nav_hist")))
finally:
    HU.st = _st_orig

chk("app.py apunta la pantalla al FINAL de la pasada, tras el contenido",
    fuente("app.py").index("_home.anotar_pantalla()") > fuente("app.py").index("_home.render_admin_content(")
    and fuente("app.py").index("_home.anotar_pantalla()") < fuente("app.py").index("_botones.fin_de_pasada()"))
chk("las fichas de Users, Invoices y Payroll también se cierran desde el menú y las migas",
    HU._ABIERTO_EN_SUB.get(USR) == "_gu_open"
    and HU._ABIERTO_EN_SUB.get(("finanzas", "🧾 Facturas")) == ("_fac_open", "_fac_nueva")
    and HU._ABIERTO_EN_SUB.get(("finanzas", "👥 Nóminas")) == "_nom_open")
chk("el menú ya no apunta la pantalla (solo al final de la pasada)",
    "_track_history(_cur)" not in fuente("core/home_ui.py") and "def anotar_pantalla" in fuente("core/home_ui.py"))

# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
print("\n2. «←» y «→» en la barra (AppTest)")
G_TOP = r'''
import streamlit as st
st.session_state.setdefault("auth", {"usuario": "Admin2", "rol": "administrator", "grupo": "cliente1"})
from core import home_ui as H
H._campana = lambda g: None
H._banda_prestart = lambda: True
H.render_topbar("cliente1")
'''


def top(estado):
    at = AppTest.from_string(G_TOP, default_timeout=60)
    for k, v in estado.items():
        at.session_state[k] = v
    at.run()
    return at


at = top({})
_b = {b.key: b for b in at.button}
chk("sin historial: «←» desactivado y SIN «→»", not at.exception and _b["nav_back_btn"].disabled
    and "nav_fwd_btn" not in _b, ([e.value for e in at.exception][:1], list(_b)))
at = top({"_nav_hist": [("home", None)], "_nav_cur": PROY, "_nav_ok": PROY,
          "_nav_fwd": [("finanzas", "🧾 Facturas")], "_admin_sec": "proyectos"})
_b = {b.key: b for b in at.button}
chk("⚠️ con algo hacia adelante: «→» al lado de «←», los dos activos", "nav_fwd_btn" in _b
    and not _b["nav_back_btn"].disabled and _b["nav_fwd_btn"].label == "→", list(_b))
at.button(key="nav_fwd_btn").click().run()
chk("pulsar «→» deja el salto a la pantalla siguiente",
    at.session_state["_admin_nav_pending"] == ("finanzas", "🧾 Facturas")
    if "_admin_nav_pending" in at.session_state else False)
at = top({"_nav_cur": ("home", None, ()), "_admin_sec": "proyectos"})
_b = {b.key: b for b in at.button}
chk("⚠️ la PRIMERA navegación (Home → Projects, historial vacío): «←» ya activo (se apunta al final de la pasada)",
    "nav_back_btn" in _b and not _b["nav_back_btn"].disabled, list(_b))
at = top({"_nav_cur": ("home", None, ()), "_admin_sec": "proyectos", "_nav_fwd": [("finanzas", "🧾 Facturas")]})
chk("⚠️ con una pantalla NUEVA en curso, no hay «→» (esa pasada lo vacía)",
    "nav_fwd_btn" not in {b.key for b in at.button}, [b.key for b in at.button])
at = top({"_nav_cur": ("finanzas", "🧾 Facturas", ()), "_admin_sec": "proyectos", "_nav_back": True,
          "_nav_hist": [("home", None)], "_nav_fwd": [("finanzas", "🧾 Facturas")]})
chk("⚠️ en la pasada de un «←» (la pantalla cambia, pero es un salto), «→» SÍ está",
    "nav_fwd_btn" in {b.key for b in at.button}, [b.key for b in at.button])

# El menú: tocar la sub-pestaña en la que estás cierra lo abierto (v563), y en Users también suelta su tabla
G_MENU = r'''
import streamlit as st
st.session_state.setdefault("auth", {"usuario": "Admin2", "rol": "administrator", "grupo": "cliente1"})
from core import home_ui as H
H._estado_a_url = lambda cur: None
st.session_state["_SEC"] = H.sidebar_menu()
'''
at = AppTest.from_string(G_MENU, default_timeout=60)
for _k, _v in {"admin_nav": ":material/calendar_month: Planning", "_admin_sec": "planificacion",
               "_admin_expanded": "planificacion", "adm_plan_sub": "👷 Usuarios", "_gu_open": "ana",
               "gu_tbl_todos": {"selection": {"rows": [0]}}}.items():
    at.session_state[_k] = _v
at.run()
# v756 · al día: la sub-pestaña se llama «Workers» (D8 del tracker); su ID sigue «👷 Usuarios»
_usr = [b for b in at.button if b.key and b.key.startswith("navsub_planificacion_") and "Workers" in str(b.label)]
chk("el menú pinta «Workers» (la sonda ve el botón)", not at.exception and len(_usr) == 1,
    ([e.value for e in at.exception][:1], [b.key for b in at.button][:20]))
if _usr:
    _usr[0].click().run()
    chk("⚠️ tocar «Users» estando en la ficha la cierra Y suelta la tabla (otra generación en su clave)",
        "_gu_open" not in at.session_state and not [k for k in at.session_state if str(k).startswith("gu_tbl_todos_") and not str(k).startswith("gu_tbl_todos_1_")]
        and at.session_state["_gen_gu_tbl"] == 1 if "_gen_gu_tbl" in at.session_state else False,
        sorted(k for k in at.session_state if "gu" in str(k)))
_au = fuente("core/auth_ui.py")
chk("la tabla de Users lleva la generación en su clave, y soltarla la sube (lo que llega al navegador, trampa 31)",
    '_gen_gu = int(st.session_state.get("_gen_gu_tbl", 0) or 0)' in _au
    # v756 · la clave va en `_clave_gu` (la usa también el callback de #10) y la tabla la recibe de ahí
    # v771 · + las personas que se ven (`edicion.de_filas`)
    and '_clave_gu = edicion.de_filas(f"gu_tbl_{_filtro or \'todos\'}" + (f"_{_gen_gu}" if _gen_gu else ""),' in _au
    and 'key=_clave_gu,' in _au
    and 'home_ui.soltar_tabla("gu_tbl")' in _au)
_css = fuente("core/home_ui.py")
chk("con «→», la columna de las flechas se ensancha (en el escritorio y en el móvil)",
    _css.count(":nth-child(1):has(.st-key-nav_fwd_btn)") == 2)

# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
print("\n3. Las migas (#5, AppTest)")
G_MIG = r'''
import streamlit as st
st.session_state.setdefault("auth", {"usuario": "Admin2", "rol": "administrator", "grupo": "cliente1"})
from core import home_ui as H, auth, invoices
auth.get_user = lambda u: st.session_state.get("_USR", {})
invoices.get_factura = lambda f: st.session_state.get("_FAC", {})
st.session_state["_SUB"] = H._sub_header(st.session_state.get("_SEC", "planificacion"))
'''


def migas(estado):
    at = AppTest.from_string(G_MIG, default_timeout=60)
    for k, v in estado.items():
        at.session_state[k] = v
    at.run()
    return at


def textos(at):
    return [str(m.value) for m in at.markdown]


at = migas({"adm_plan_sub": "👷 Usuarios"})
_b = {b.key: b for b in at.button}
# v756 · al día: «Workers» (D8 del tracker)
chk("sin nada abierto: «Planning» se pulsa; «Workers» es texto", not at.exception and "crumb_sec" in _b
    and "Planning" in _b["crumb_sec"].label and "crumb_sub" not in _b and any("Workers" in x for x in textos(at)),
    ([e.value for e in at.exception][:1], list(_b), textos(at)))
at.button(key="crumb_sec").click().run()
chk("⚠️ «Planning» lleva a su PRIMERA sub-pestaña", at.session_state["_admin_nav_pending"] == ("planificacion",
                                                                                          "🎛 Panel"))
at = migas({"adm_plan_sub": "👷 Usuarios", "_gu_open": "ana", "gu_tbl_todos": {"x": 1},
            "_USR": {"User": "ana", "Name": "Ana Torres", "Group": "cliente1"}})
_b = {b.key: b for b in at.button}
chk("⚠️ con una ficha abierta: «Planning › Users › Ana Torres», con el NOMBRE (nunca el login)",
    "crumb_sub" in _b and any("Ana Torres" in x for x in textos(at)) and not any(x.strip() == "ana" for x in textos(at)),
    (list(_b), textos(at)))
at.button(key="crumb_sub").click().run()
chk("⚠️ «Users» cierra la ficha (y suelta la tabla) y se queda en Users",
    "_gu_open" not in at.session_state and not [k for k in at.session_state if str(k).startswith("gu_tbl_todos_") and not str(k).startswith("gu_tbl_todos_1_")]
    and at.session_state["_admin_nav_pending"] == USR)
at = migas({"adm_plan_sub": "👷 Usuarios", "_gu_open": "ana",
            "_USR": {"User": "ana", "Name": "Ana Torres", "Group": "otra"}})
chk("⚠️ una persona de OTRA empresa no se nombra", not any("Ana Torres" in x for x in textos(at)), textos(at))
at = migas({"adm_plan_sub": "👷 Usuarios", "_gu_open": "ana",
            "_USR": {"User": "ana", "Name": "Ana *Torres*", "Group": "cliente1"}})
chk("el nombre es un DATO: va escapado (un «*» de la hoja no pone negrita)",
    any("\\*Torres\\*" in x for x in textos(at)), textos(at))
at = migas({"_SEC": "proyectos", "adm_proy_sub": "📊 Proyectos", "_admin_open_proj": "PRJ-0045"})
_b = {b.key: b for b in at.button}
chk("⚠️ una obra abierta: «Projects › PRJ-0045» (la sub-pestaña se llama igual: no se repite)",
    "crumb_sub" not in _b and any("PRJ" in x and "0045" in x for x in textos(at)), (list(_b), textos(at)))
at.button(key="crumb_sec").click().run()
chk("⚠️ el nombre de la sección cierra la obra", "_admin_open_proj" not in at.session_state
    and at.session_state["_admin_nav_pending"] == PROY)
at = migas({"_SEC": "proyectos", "adm_proy_sub": "🧰 Trabajos", "_job_open": "JOB-0003",
            "_admin_open_proj": "PRJ-0045"})
_b = {b.key: b for b in at.button}
chk("en Jobs con un trabajo abierto: «Projects › Jobs › JOB-0003», «Jobs» se pulsa",
    "crumb_sub" in _b and any("JOB" in x and "0003" in x for x in textos(at)), (list(_b), textos(at)))
at.button(key="crumb_sec").click().run()
chk("⚠️ «Projects» (la sección) cierra lo abierto en TODAS sus sub-pestañas y va a la primera",
    "_job_open" not in at.session_state and "_admin_open_proj" not in at.session_state
    and at.session_state["_admin_nav_pending"] == PROY)
at = migas({"_SEC": "finanzas", "adm_fin_sub": "🧾 Facturas", "_fac_open": "FAC-0009",
            "_FAC": {"ID": "FAC-0009", "Number": "0016", "Group": "cliente1"}})
chk("una factura abierta: «… › No. 0016» (su número, no el ID interno)",
    any("0016" in x for x in textos(at)) and not any("FAC-0009" in x for x in textos(at)), textos(at))
at = migas({"_SEC": "finanzas", "adm_fin_sub": "🧾 Facturas", "_fac_open": "FAC-0009",
            "_FAC": {"ID": "FAC-0009", "Number": "0016", "Group": "otra"}})
chk("⚠️ ...y la de OTRA empresa no da su número", not any("0016" in x for x in textos(at)), textos(at))
at = migas({"_SEC": "finanzas", "adm_fin_sub": "🧾 Facturas", "_fac_nueva": True})
chk("un alta nueva: «… › New»", any(x.strip() == "New" for x in textos(at)), textos(at))

_sh = fuente("core/home_ui.py")
_m = re.search(r"def _sub_header\(.*?\n(?=def )", _sh, re.S)
chk("la cabecera ya no es el «## sección · sub» de texto", _m and 'st.markdown(f"## {titulo}' not in _m.group(0))
chk("las migas van en el `<style>` de la barra (un bloque de estilo propio sería otro hueco)",
    "+ _css_migas() +" in _sh and ".st-key-cpx_crumbs" in _sh)

# ══════════════════════════════════════════════════════════════════════════════════════════════════════════════════
print("\n4. Plumb con el PDF subido A MANO: RAIL del código del riel (lo visto al medir v754)")
from reportlab.pdfgen import canvas as _cv                                    # noqa: E402
from reportlab.lib.pagesizes import A3, landscape                             # noqa: E402


def _pdf(lineas):
    b = io.BytesIO()
    c = _cv.Canvas(b, pagesize=landscape(A3))
    y = 780
    for x in lineas:
        c.drawString(60, y, x)
        y -= 45
    c.save()
    return b.getvalue()


PDF_CAT = _pdf(["CAR GUIDE RAIL T75-3/B", "BKS=1100", "TKSW=965"])
PDF_FUERA = _pdf(["CAR GUIDE RAIL T98-7/Z", "BKS=1100", "TKSW=965"])
PDF_SIN = _pdf(["BKS=1100", "TKSW=965"])
from extractors import schindler as _S                                        # noqa: E402
chk("los PDF de prueba: el extractor ve el riel (la sonda ve lo que debe)",
    _S.extract_car_guide_rail(io.BytesIO(PDF_CAT)) == "T75-3/B"
    and _S.extract_car_guide_rail(io.BytesIO(PDF_FUERA)) == "T98-7/Z"
    and not _S.extract_car_guide_rail(io.BytesIO(PDF_SIN)))

G_PLB = r"""
import streamlit as st
st.session_state.setdefault("auth", {"usuario": "Admin2", "nombre": "Bobo", "rol": "administrator", "grupo": "cliente1"})
from core import projects as P, plan_data, incrustar, toolruns, tool_save_ui, estado_vivo, rails, flash
P.is_configured = lambda: True
P.list_projects = lambda *a, **k: []
P.list_projects_for_field = lambda *a, **k: []
plan_data.del_proyecto = lambda pid: {}
incrustar.dibujo = lambda html, *a, **k: None
incrustar.script = lambda html, *a, **k: None
toolruns.is_configured = lambda: False
tool_save_ui.render_guardar = lambda **kw: None
rails.is_configured = lambda: True
rails.get_rail = lambda c: {"referencia": c, "ancho": 9.0, "altura": 16.0} if c == "T75-3/B" else None
estado_vivo.pasada()
flash.mostrar()
from core.plumb_ui import render_plumb_tab
render_plumb_tab()
"""
from core import rails as _RA                                                 # noqa: E402
_rails_orig = (_RA.is_configured, _RA.get_rail)          # trampa 48: lo sustituido sigue en el proceso


def plomada(pdf, rail_antes=0.0):
    at = AppTest.from_string(G_PLB, default_timeout=120)
    at.session_state["_plano_nombre"] = "C1_TEST_rail.pdf"
    at.session_state["_plano_bytes"] = pdf
    at.session_state["plb_rail"] = rail_antes
    at.run()
    return at


def avisos_plb(at):
    return " | ".join(str(x.value) for x in list(at.success) + list(at.warning) + list(at.info))


try:
    at = plomada(PDF_CAT)
    chk("⚠️ riel en el catálogo: RAIL 16 del catálogo y el aviso lo dice («RAIL (T75-3/B)»)", not at.exception
        and at.number_input(key="plb_rail").value == 16.0 and "RAIL (T75-3/B)" in avisos_plb(at)
        and "RAIL comes from the rail code" not in avisos_plb(at),
        ([e.value for e in at.exception][:1], at.number_input(key="plb_rail").value, avisos_plb(at)))
    at = plomada(PDF_FUERA, rail_antes=22.0)
    chk("⚠️ riel FUERA del catálogo: RAIL vacío (no el del plano de antes) y «… not in the rail catalogue: type RAIL»",
        not at.exception and at.number_input(key="plb_rail").value == 0.0
        and "not in the rail catalogue" in avisos_plb(at) and "T98" in avisos_plb(at),
        (at.number_input(key="plb_rail").value, avisos_plb(at)))
    at = plomada(PDF_SIN, rail_antes=22.0)
    chk("sin riel en el plano: RAIL se queda como estaba y se dice que va a mano",
        not at.exception and at.number_input(key="plb_rail").value == 22.0
        and "does not give the car guide rail" in avisos_plb(at),
        (at.number_input(key="plb_rail").value, avisos_plb(at)))
finally:
    _RA.is_configured, _RA.get_rail = _rails_orig

print(f"\n=== {N_OK[0] + len(FALLOS)} comprobaciones · {len(FALLOS)} fallos ===")
for f in FALLOS:
    print("  FALLO:", f)
sys.exit(1 if FALLOS else 0)
