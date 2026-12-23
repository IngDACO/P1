# -*- coding: utf-8 -*-
"""v756 · el Pending Items Tracker del 07/12 validado el 14/12 (C:\\CopeX\\tracker\\validacion_2026-12-14.md), 6ª tanda:
la gente. «Correcto / Ya puedes continuar con todo y no dejes nada pendiente».

#10   Desmarcar la fila en Users no cerraba la ficha. El toque va ahora a un CALLBACK de `on_select` (corre antes de la
      pasada): sin fila → cierra; volver a la pantalla no cambia la selección y la deja como estaba (v634).
#21   La TERMINACIÓN del correo: «a@b.commom» pasaba sin aviso. Una errata probable de la terminación (o del segundo
      nivel, «.comm.au») se pregunta como la del proveedor.
#22   El nombre de una persona se cambia en su ficha (Access); el usuario no cambia y todo va por él.
#24   «Crew»: sin la palabra «user» en la cuadrilla de la obra.
#16   Avisos de credenciales en DOS niveles: «Important» (vencida o ≤ 30 d) y «Low» (de 31 d a 2 meses), en la
      campana, el Home (Needs you today) y la ficha.
D8    «Users» de Planning → «Workers» (la pantalla lista solo a la gente de campo).
Lo visto al medir v755: (1) las migas 8 px más bajas que su botón; (2) la miga de Users una pasada tarde al abrir la
ficha desde la tabla (→ el callback de #10); (3) el icono de RAIL en Plumb, fijo «del plano» también cuando hay que
teclearlo; (4) en el Cloud el atrás del navegador no llegaba a la app (la ventana de arriba es el envoltorio de
streamlit.app): la trampa escucha también arriba.

Sin red ni escrituras: las pantallas con AppTest y lo sustituido guardado y restaurado (trampa 48); la trampa del
atrás, ejecutada en node contra ventanas falsas.
"""
import ast
import io
import json
import os
import re
import subprocess
import sys
import tempfile
from datetime import date, timedelta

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
from core import auth, credentials as C, home_ui as HU, admin_digest as AD    # noqa: E402
from core import operaciones_ui as OU, necesita_ui as NU                      # noqa: E402

# ─────────────────────────────────────────────────────────────────────────────
print("1. #21 · la terminación del correo")
_casos = {"a@b.commom": "a@b.com", "x@empresa.cmo": "x@empresa.com", "x@empresa.con": "x@empresa.com",
          "x@empresa.cm": "x@empresa.com", "x@empresa.nett": "x@empresa.net", "x@empresa.ogr": "x@empresa.org",
          "x@empresa.comm.au": "x@empresa.com.au", "x@empresa.comau": "x@empresa.com.au",
          "x@b.co.au": "x@b.com.au", "juan@gmail.commom": "juan@gmail.com", "x@hotmai.com": "x@hotmail.com"}
for e, sug in _casos.items():
    r = auth.revisar_email(e)
    chk(f"«{e}» → «Did you mean {sug}?» (se guarda solo confirmando)", r["ok"] and r["sugerencia"] == sug, r)
_buenos = ["x@empresa.com", "x@empresa.com.au", "x@unsw.edu.au", "x@abc.au", "x@empresa.co.nz", "x@empresa.co.uk",
           "x@empresa.co", "x@empresa.cl", "x@empresa.gob.cl", "x@empresa.xyz", "x@empresa.dev", "x@qld.gov.au",
           "x@empresa.construction", "x@empresa.jp", "x@mail.empresa.com.au", "a.b+c@sub.empresa.net"]
_mal = [(e, auth.revisar_email(e)) for e in _buenos if not auth.revisar_email(e)["ok"]
        or auth.revisar_email(e)["sugerencia"]]
chk("…y las terminaciones reales (de país, de segundo nivel, genéricas) pasan sin pregunta", not _mal, _mal)
chk("lo que no es un correo sigue sin serlo («driver 1»)", not auth.revisar_email("driver 1")["ok"])
_ui = fuente("core/auth_ui.py")
chk("la ficha, el alta y la lista usan la MISMA regla (`revisar_email`: una errata = «check email»)",
    _ui.count("auth.revisar_email(") >= 4 and 'return "errata" if _rv["sugerencia"] else "ok"' in _ui)

# ─────────────────────────────────────────────────────────────────────────────
print("\n2. #16 · el nivel de una credencial")
chk("los umbrales: 30 días = Important, 2 meses = Low", C.DIAS_AVISO == 30 and C.DIAS_AVISO_BAJO == 60)
_n = {d: C.nivel(d) for d in (-5, 0, 30, 31, 45, 60, 61, 400, None)}
chk("vencida, hoy y a 30 d → Important; de 31 a 60 → Low; después o sin fecha → nada",
    _n == {-5: "importante", 0: "importante", 30: "importante", 31: "bajo", 45: "bajo", 60: "bajo", 61: "",
           400: "", None: ""}, _n)
chk("…y se LEEN «Important» / «Low»", C.etiqueta_nivel("importante") == "Important"
    and C.etiqueta_nivel("bajo") == "Low" and C.etiqueta_nivel("") == "")
HOY = date(2026, 12, 20)
_orig = (C.clock.today, C.list_group, C.list_for, C.is_configured)
C.clock.today = lambda *a, **k: HOY


def _cr(cid, usr, tipo, dias, numero="123"):
    return {"ID": cid, "User": usr, "Group": "cliente1", "Type": tipo, "Number": numero,
            "ExpiryDate": (HOY + timedelta(days=dias)).isoformat() if dias is not None else ""}


FILAS = [_cr("CR-1", "ana", "White Card", None), _cr("CR-2", "ana", "Forklift (LF)", 10),
         _cr("CR-3", "ana", "First Aid", 45), _cr("CR-4", "bob", "EWP / Boom (WP)", -3),
         _cr("CR-5", "bob", "Working at Heights", 200), _cr("CR-6", "ana", "Driver License", 50, numero="")]
try:
    C.list_group = lambda g: list(FILAS)
    _e30 = C.expiring("cliente1")
    _e60 = C.expiring("cliente1", days=C.DIAS_AVISO_BAJO)
    chk("`expiring` de siempre (30 d): las importantes, cada una con su nivel",
        [x["id"] for x in _e30] == ["CR-4", "CR-2"] and {x["nivel"] for x in _e30} == {"importante"}, _e30)
    chk("…y a 2 meses, también las de nivel bajo", [(x["id"], x["nivel"]) for x in _e60]
        == [("CR-4", "importante"), ("CR-2", "importante"), ("CR-3", "bajo"), ("CR-6", "bajo")], _e60)
    chk("una fila INCOMPLETA no avisa por fecha en la ficha (ya sale «Incomplete»)",
        C.nivel_de(FILAS[5]) == "" and C.nivel_de(FILAS[2]) == "bajo" and C.nivel_de(FILAS[0]) == "")
finally:
    pass
chk("el correo/Telegram de vencimiento sigue a 30 días (el nivel bajo no manda mensajes)",
    "def notify_expiring(grupo, days=DIAS_AVISO, en_fondo=False)" in fuente("core/credentials.py")
    and "_cred.notify_expiring(_g, en_fondo=True)" in fuente("app.py"))
chk("…y lleva a Planning → Workers (decía «→ Users → Credentials»)",
    "Planning → Workers → their record → Credentials" in fuente("core/credentials.py"))

# ─────────────────────────────────────────────────────────────────────────────
print("\n3. #16 · la campana: las importantes primero, luego las de nivel bajo, con la persona por su NOMBRE")
G_CAMP = r'''
import streamlit as st
st.session_state.setdefault("auth", {"usuario": st.session_state.get("_YO", "ana"), "rol": "field", "grupo": "cliente1"})
from core import home_ui as H, credentials as C, admin_digest as AD, inventory as INV
C.is_configured = lambda: True
INV.is_configured = lambda: False
_dias = st.session_state["_DIAS"]
C.expiring = lambda g, days=30: [x for x in st.session_state["_EXP"] if x["dias"] <= days]
AD.nombres_usuarios = lambda: {"ana": "Ana Torres", "bob": "Bob Lee"}
H._rol = lambda: "field"
st.session_state["_OUT"] = [x for x in H._alertas_items("cliente1") if ":material/badge:" in x["texto"]]
'''
_EXP = [{"usuario": "ana", "tipo": "First Aid", "vencimiento": "", "dias": 45, "estado": "vigente", "id": "CR-3",
         "nivel": "bajo"},
        {"usuario": "ana", "tipo": "Forklift (LF)", "vencimiento": "", "dias": 10, "estado": "por_vencer", "id": "CR-2",
         "nivel": "importante"},
        {"usuario": "bob", "tipo": "EWP", "vencimiento": "", "dias": -3, "estado": "vencido", "id": "CR-4",
         "nivel": "importante"}]
_sav = (AD.nombres_usuarios,)
try:
    at = AppTest.from_string(G_CAMP, default_timeout=60)
    at.session_state["_EXP"] = _EXP
    at.session_state["_DIAS"] = 0
    at.run()
    _o = at.session_state["_OUT"] if "_OUT" in at.session_state else []
    _tx = [x["texto"] for x in _o]
    chk("el campo ve SOLO las suyas, la importante primero y la de nivel bajo después",
        not at.exception and len(_tx) == 2 and "Forklift" in _tx[0] and "First Aid" in _tx[1],
        ([e.value for e in at.exception][:1], _tx))
    chk("⚠️ la de 45 días entra (la campana pide 2 meses): con `expiring()` a 30 d no salía",
        any("First Aid" in x for x in _tx), _tx)
    chk("cada una dice su nivel: «Important» en rojo y «Low» en azul",
        len(_tx) == 2 and ":red[**Important**]" in _tx[0] and ":blue[Low]" in _tx[1], _tx)
    chk("la persona por su NOMBRE (salía el login)", len(_tx) == 2 and "Ana Torres" in _tx[0]
        and " ana " not in f" {_tx[0]} ", _tx)
finally:
    AD.nombres_usuarios, = _sav

# ─────────────────────────────────────────────────────────────────────────────
print("\n4. #16 · el Home: «Needs you today» en dos filas, y el resumen del día")
_cv = [{"usuario": "bob", "tipo": "EWP", "vencimiento": "2026-12-17", "dias": -3, "estado": "vencido", "id": "CR-4",
        "nivel": "importante"}]
_cp = [{"usuario": "ana", "tipo": "First Aid", "vencimiento": "2027-02-03", "dias": 45, "estado": "vigente",
        "id": "CR-3", "nivel": "bajo"}]
from core import orders, ausencias, correcciones, invoices, tareas, jobs, whatsapp     # noqa: E402
_P = [(orders, "atrasadas"), (ausencias, "pendientes"), (correcciones, "pendientes"), (invoices, "list_facturas"),
      (tareas, "para_oficina"), (jobs, "list_jobs"), (whatsapp, "esperan"), (whatsapp, "sin_respuesta"),
      (AD, "nombres_usuarios")]
_P_orig = [(m, n, getattr(m, n)) for m, n in _P]
try:
    for m, n in _P:
        setattr(m, n, (lambda *a, **k: {"ana": "Ana Torres", "bob": "Bob Lee"}) if n == "nombres_usuarios"
                else (lambda *a, **k: []))
    _items, _limpio = OU.necesita("cliente1", [], {"cred_venc": _cv, "cred_pronto": _cp, "alarmas": [],
                                                   "vencidos": [], "near_miss": [], "partes_por_revisar": []})
    _s = {x["slug"]: x for x in _items}
    chk("dos filas: las importantes (ámbar) y las de nivel bajo (gris)",
        "credenciales" in _s and "vencen_pronto" in _s and _s["credenciales"]["tono"] == "ambar"
        and _s["vencen_pronto"]["tono"] == "gris", [(x["slug"], x["tono"]) for x in _items])
    chk("…cada una dice su nivel en la frase («… · Important» / «… · Low»)",
        _s.get("credenciales", {}).get("frase", "").endswith("· Important")
        and _s.get("vencen_pronto", {}).get("frase", "") == "1 credential expiring within 2 months · Low",
        (_s.get("credenciales", {}).get("frase"), _s.get("vencen_pronto", {}).get("frase")))
    chk("⚠️ lo de nivel bajo va al FINAL de la lista (lo rojo primero, como siempre)",
        _items and _items[-1]["slug"] == "vencen_pronto", [x["slug"] for x in _items])
    chk("…con su «Renew» desplegable, el mismo que las importantes (y apilado en un panel estrecho)",
        NU.PANELES.get("vencen_pronto") is NU._p_credenciales and "vencen_pronto" in NU._APILA_SLUGS
        and "gris" in OU._TONOS)
    chk("el caso lleva el NOMBRE", _s.get("vencen_pronto", {}).get("casos", [{}])[0].get("nombre") == "Ana Torres")
finally:
    for m, n, f in _P_orig:
        setattr(m, n, f)
chk("el resumen del día: `cred_venc` = Important (cuenta), `cred_pronto` = Low (no cuenta como pendiente)",
    "cred_venc" in AD._PENDING_KEYS and "cred_pronto" not in AD._PENDING_KEYS
    and not AD.has_pending({"cred_pronto": _cp}) and AD.has_pending({"cred_venc": _cv}))
_ds = fuente("core/admin_digest.py")
chk("…y se reparte por el NIVEL, leyendo a 2 meses", "credentials.expiring(grupo, days=credentials.DIAS_AVISO_BAJO)"
    in _ds and '(cred_venc if _c.get("nivel") == credentials.NIVEL_IMPORTANTE else cred_pronto).append(_c)' in _ds)
_d0 = {"grupo": "cliente1", "n_activos": 1, "n_total": 1, "avance_prom": 10, "horas": 3, "vencidos": [],
       "por_vencer": [], "retrasos": [], "alarmas": [], "near_miss": [], "campo_sin_contacto": [], "sin_asignar": [],
       "cred_venc": _cv, "cred_pronto": _cp, "sobre_presupuesto": [], "avisos_sin_canal": [],
       "partes_por_revisar": []}
_sav = AD.nombres_usuarios
try:
    AD.nombres_usuarios = lambda: {"ana": "Ana Torres", "bob": "Bob Lee"}
    _txt = AD.digest_text(_d0)
finally:
    AD.nombres_usuarios = _sav
chk("el texto del asistente dice los dos niveles («important» / «low priority»)",
    "(important)" in _txt and "within 2 months (low priority): Ana Torres · First Aid" in _txt, _txt[-500:])

# ─────────────────────────────────────────────────────────────────────────────
print("\n5. #16 · la ficha: la cifra «Soon», la columna «Alert» y las tarjetas del campo")
G_FICHA = r'''
import streamlit as st
st.session_state.setdefault("auth", {"usuario": "Admin2", "rol": "administrator", "grupo": "cliente1"})
from core import auth_ui as A, credentials as C
from datetime import date
C.is_configured = lambda: True
C.clock.today = lambda *a, **k: date(2026, 12, 20)
C.list_for = lambda u: st.session_state["_FILAS"]
A.render_credenciales("ana", "cliente1", editable=st.session_state.get("_ED", True), key_prefix="t")
'''
try:
    at = AppTest.from_string(G_FICHA, default_timeout=60)
    at.session_state["_FILAS"] = [f for f in FILAS if f["User"] == "ana"]
    at.run()
    _kp = {b.key: b.label for b in at.button if str(b.key).startswith("cpxkpi_cred_")}
    chk("la cifra «Soon» (2 meses · Low) junto a «Expiring» (30 días · Important)",
        not at.exception and "cpxkpi_cred_bajo" in _kp and "Soon" in _kp["cpxkpi_cred_bajo"]
        and "\n\n1\n\n" in _kp["cpxkpi_cred_bajo"] and "Important" in _kp.get("cpxkpi_cred_por_vencer", ""),
        ([e.value for e in at.exception][:1], _kp))
    _df = at.dataframe[0].value if at.dataframe else None
    _al = dict(zip(_df["Tipo"], _df["Alert"])) if _df is not None and "Alert" in _df else {}
    chk("la tabla de la oficina con la columna «Alert»: Important / Low / —",
        _al.get("Forklift (LF)") == "Important" and _al.get("First Aid") == "Low" and _al.get("White Card") == "—"
        and _al.get("Driver License") == "—", _al)
    at.button(key="cpxkpi_cred_bajo").click().run()
    _df = at.dataframe[0].value if at.dataframe else None
    chk("…y la cifra «Soon» filtra las de nivel bajo", _df is not None and list(_df["Tipo"]) == ["First Aid"],
        None if _df is None else list(_df["Tipo"]))
    at = AppTest.from_string(G_FICHA, default_timeout=60)
    at.session_state["_FILAS"] = [f for f in FILAS if f["User"] == "ana"]
    at.session_state["_ED"] = False
    at.run()
    _md = " | ".join(str(m.value) for m in at.markdown)
    chk("las tarjetas del campo: «Expires in 10 days … · Important» y «Valid until … · expires in 45 days · Low»",
        not at.exception and "Expires in 10 days" in _md and ":red[**Important**]" in _md
        and "expires in 45 days" in _md and ":blue[Low]" in _md, _md[:600])
finally:
    C.clock.today, C.list_group, C.list_for, C.is_configured = _orig

# ─────────────────────────────────────────────────────────────────────────────
print("\n6. #22 · el nombre se cambia en la ficha; el usuario no")
G_NOM = r'''
import streamlit as st
st.session_state.setdefault("auth", {"usuario": "Admin2", "rol": "administrator", "grupo": "cliente1"})
from core import auth_ui as A, auth, flash
auth.list_users = lambda grupo=None: st.session_state["_US"]
def _set(u, c, v):
    st.session_state.setdefault("_ESCRITO", []).append((u, c, v))
    return True, "Saved."
auth.set_login_setting = _set
flash.mostrar()
A._nombre_persona(st.session_state["_U"], "cliente1", "fu_ana")
'''
_US = [{"User": "ana", "Name": "Ana Torres", "Group": "cliente1"}, {"User": "ana2", "Name": "Ana María",
                                                                     "Group": "cliente1"}]
at = AppTest.from_string(G_NOM, default_timeout=60)
at.session_state["_US"] = _US
at.session_state["_U"] = _US[0]
at.run()
_ti = [x for x in at.text_input if str(x.key).startswith("fu_ana_nombre")]
_bt = [b for b in at.button if b.key == "fu_ana_savenombre"]
chk("«Name» con el nombre de ahora y «Save name» apagado mientras no cambie",
    not at.exception and _ti and _ti[0].value == "Ana Torres" and _bt and _bt[0].disabled,
    ([e.value for e in at.exception][:1], [x.value for x in _ti], [b.disabled for b in _bt]))
chk("…y su ayuda dice que el usuario se queda", _ti and "username stays ana" in str(_ti[0].help), _ti and _ti[0].help)
_ti[0].set_value("  Ana   María  ").run()
_cap = " | ".join(str(c.value) for c in at.caption)
chk("un nombre que ya lleva otra persona de la empresa: se puede, y se avisa (Payroll ID)",
    "also called Ana María (ana2)" in _cap and "Payroll ID" in _cap, _cap)
at.button(key="fu_ana_savenombre").click().run()
chk("⚠️ guarda la columna Name del USUARIO de siempre, con los espacios recogidos",
    at.session_state["_ESCRITO"] == [("ana", "Name", "Ana María")] if "_ESCRITO" in at.session_state else False,
    at.session_state["_ESCRITO"] if "_ESCRITO" in at.session_state else None)
chk("…y lo dice: «Name saved: … Their username is still ana.»",
    any("Name saved: Ana María. Their username is still ana." in str(x.value) for x in at.success),
    [str(x.value) for x in at.success])
_ast = ast.parse(_ui)
_acc = [n for n in ast.walk(_ast) if isinstance(n, ast.FunctionDef) and n.name == "_ficha_usuario"]
chk("va en la pestaña Access de la ficha (la de la oficina y la del propietario)",
    _acc and "_nombre_persona(u, grupo, k)" in ast.unparse(_acc[0]))
chk("`Name` no es un campo secreto del setter genérico (sí lo son la contraseña y la sesión)",
    "Name" not in auth._CAMPOS_SECRETOS and "Password" in auth._CAMPOS_SECRETOS)

# ─────────────────────────────────────────────────────────────────────────────
print("\n7. #10 · desmarcar la fila cierra la ficha; volver a Users la deja (y la miga va en la misma pasada)")
G_TOQUE = r'''
import streamlit as st
from core import auth_ui as A
for paso in st.session_state.get("_PASOS", []):
    st.session_state["fake_tbl"] = {"selection": {"rows": [], "columns": [], "cells": paso}}
    A._gu_al_tocar("fake_tbl", ("ana", "bob", "carl"))
    st.session_state.setdefault("_TRAZA", []).append((st.session_state.get("_gu_open"),
                                                      st.session_state.pop("_bajar_cpx_gu_ficha", False)))
'''
at = AppTest.from_string(G_TOQUE, default_timeout=60)
at.session_state["_PASOS"] = [[(1, 0)], [(1, 2)], [], [(2, 1)]]
at.run()
_tr = at.session_state["_TRAZA"] if "_TRAZA" in at.session_state else []
chk("tocar a bob abre SU ficha y baja; otra celda de su fila no vuelve a bajar",
    _tr[:2] == [("bob", True), ("bob", False)], _tr)
chk("⚠️ desmarcar (sin celda) la CIERRA (#10)", len(_tr) > 2 and _tr[2] == (None, False), _tr)
chk("tocar otra fila después la abre (y baja)", len(_tr) > 3 and _tr[3] == ("carl", True), _tr)
_t = ast.parse(_ui)
_df = [n for n in ast.walk(_t) if isinstance(n, ast.Call) and ast.unparse(n.func).endswith("dataframe")
       and any(k.arg == "key" and "_clave_gu" in ast.unparse(k.value) for k in n.keywords)]
_os = [ast.unparse(k.value) for n in _df for k in n.keywords if k.arg == "on_select"]
chk("la tabla de Users manda el toque al callback (corre ANTES de la pasada: la miga ya lleva el nombre)",
    _os == ["functools.partial(_gu_al_tocar, _clave_gu, tuple((u['User'] for u in vista)))"], _os)
chk("…con la MISMA clave que la tabla, y la selección se sigue leyendo en la pasada (la ficha abierta con la fila)",
    "key=_clave_gu," in _ui and "_s = _ev.selection" in _ui and 'st.session_state["_gu_open"] = vista[_sr[0]]["User"]'
    in _ui)
chk("volver a Users no pasa por el callback (no cambia la selección): `_gu_open` sigue (v634)",
    "_gu_open" in HU._ABIERTO_EN_SUB.get(("planificacion", "👷 Usuarios"), ()) or
    HU._ABIERTO_EN_SUB.get(("planificacion", "👷 Usuarios")) == "_gu_open")

# ─────────────────────────────────────────────────────────────────────────────
print("\n8. D8 + #24 · «Workers» y «Crew»")
_hu = fuente("core/home_ui.py")
chk("la sub-pestaña de Planning se llama «Workers» (su ID sigue: los enlaces no cambian)",
    '("👷 Usuarios", ":material/badge: Workers")' in _hu)
_pu = fuente("core/projects_ui.py")
chk("la cuadrilla de la obra es «Crew», al crearla y al editarla", _pu.count('t(":material/engineering: Crew")') == 2)
chk("…y la ayuda de «Head installer/s» habla de «Workers», sin «user»",
    _pu.count('t("Workers of this company.")') == 2 and _pu.count('t("No workers yet: add them in Planning → Workers.")')
    == 2)


def _textos_t(src):
    out = []
    for n in ast.walk(ast.parse(src)):
        if isinstance(n, ast.Call) and ast.unparse(n.func) in ("t", "_pl") and n.args:
            for a in n.args[:3]:
                if isinstance(a, ast.Constant) and isinstance(a.value, str):
                    out.append(a.value)
    return out


_todo = []
for rel in ("core/auth_ui.py", "core/projects_ui.py", "core/payroll_ui.py", "core/jobs_ui.py", "core/roster_ui.py",
            "core/route_ui.py", "core/necesita_ui.py", "core/operaciones_ui.py", "core/chat_tools.py",
            "core/home_ui.py"):
    _todo += [(rel, x) for x in _textos_t(fuente(rel))]
chk("(la red ve los textos: «Crew» y «Go to Workers» están entre ellos)",
    any(x == ":material/engineering: Crew" for _r, x in _todo) and any("Go to Workers" in x for _r, x in _todo))
_viejo = [(r, x[:80]) for r, x in _todo if "Planning → Users" in x or re.search(r"(?i)\bfield users? assigned", x)
          or "Create field user" in x or "Set rates in Users" in x or "Go to Users" in x or "field user(s)" in x
          or "Open Users" in x]
chk("ningún texto de la oficina manda a «Planning → Users» ni dice «field user(s)» de la cuadrilla", not _viejo, _viejo)
chk("el asistente conoce la pantalla por su nombre nuevo",
    "- **Planning → Workers (administrator; it used to be called" in fuente("core/chat_agent.py")
    and "Time fixes · Workers)" in fuente("core/chat_agent.py"))

# ─────────────────────────────────────────────────────────────────────────────
print("\n9. Lo visto al medir v755")
_css = HU._css_migas()
chk("(1) las migas: el texto a la altura del botón (sin el margin-bottom:-16px de Streamlit)",
    ".st-key-cpx_crumbs [data-testid='stMarkdownContainer']{margin-bottom:0 !important;}" in _css, _css[-200:])
G_RM = r'''
import streamlit as st
from core import plumb_ui as PL
for plano, pid, pdf in st.session_state["_CASOS"]:
    if pdf is None:
        st.session_state.pop("_plb_rail_mano_pdf", None)
    else:
        st.session_state["_plb_rail_mano_pdf"] = pdf
        st.session_state["plb_pdf_name"] = pdf[0]
    st.session_state.setdefault("_R", []).append(PL._rail_a_mano(plano, pid))
'''
at = AppTest.from_string(G_RM, default_timeout=60)
at.session_state["_CASOS"] = [
    (None, "", None),                                                     # sin plano: «del plano», como los demás
    ({"rail": "T75-3/B", "rail_altura": 16.0}, "PRJ-1", None),            # del catálogo
    ({"rail": "T98-7/Z", "rail_altura": None}, "PRJ-1", None),            # fuera del catálogo
    ({"rail": "T98-7/Z", "rail_altura": 16.0, "rail_mano": {"altura": 16.0}}, "PRJ-1", None),   # puesta a mano (D6)
    ({"params": {"BKS": 1100.0}}, "PRJ-1", None),                         # plano sin riel
    (None, "", ("a.pdf", "", True)),                                      # PDF a mano, riel fuera del catálogo
    (None, "", ("a.pdf", "", False)),                                     # PDF a mano, del catálogo
    ({"rail": "T75-3/B", "rail_altura": 16.0}, "PRJ-2", ("a.pdf", "PRJ-1", True)),   # el PDF era de OTRA obra
]
at.run()
_r = at.session_state["_R"] if "_R" in at.session_state else []
chk("(3) RAIL «a mano» cuando hay que teclearlo: fuera del catálogo, puesto a mano, sin riel o el PDF subido así",
    _r == [False, False, True, True, True, True, False, False], _r)
_pl = fuente("core/plumb_ui.py")
chk("…y la etiqueta lo dice con el icono del lápiz", 't(":material/edit: RAIL (mm)") if _rail_a_mano(_plano, _pid_plb)'
    in _pl and 'st.session_state["_plb_rail_mano_pdf"] = (_hf, _pid_plb, not _ra)' in _pl)
# ⚠️ v761 · al día, a propósito: el PDF subido se reconoce por su CONTENIDO (`plan_store.huella`, A2 de Codex: una
# revisión con el mismo nombre se quedaba con las cotas del viejo), no por `pdf.name`; la marca es la misma

# (4) la trampa del atrás, en node contra ventanas falsas
_tr_src = HU._TRAMPA_ARRIBA
chk("(4) la trampa de arriba va con la de siempre (`_mobile_back_trap`)", "_TRAMPA_ARRIBA)" in _hu
    and "window.top" in _tr_src and "T===P" in _tr_src)
_js = re.sub(r"</?script>", "", _tr_src)
# v757 · al día: tras un atrás/adelante del navegador, la trampa apunta 4 s los `pushState` del envoltorio como
# `replaceState` (para no borrar lo de adelante). Aquí las entradas nuevas llegan DESPUÉS de esos 4 s: el reloj se
# controla (`reloj`) y se adelanta antes de ellas; lo de dentro de los 4 s lo mira verif_v757.
_harn = r'''
var reloj=0; var Date={now:function(){return reloj;}};
function boton(cls){return {cls:cls,disabled:false,offsetParent:{},clicks:0,click:function(){this.clicks++;}};}
var back=boton('back'), fwd=boton('fwd');
var P={document:{querySelectorAll:function(s){return s.indexOf('nav_back_btn')>=0?[back]:(s.indexOf('nav_fwd_btn')>=0?[fwd]:[]);}}};
var oyentes=[];
var T={history:{state:{idx:5},pushState:function(s){this.state=s;},replaceState:function(s){this.state=s;}},
  addEventListener:function(ev,f){if(ev==='popstate')oyentes.push(f);}};
var window={parent:P,top:T};
function pop(idx){T.history.state={idx:idx};oyentes.forEach(function(f){f({state:{idx:idx}});});}
var out={};
(function(){ CODIGO })();
out.instalada=oyentes.length;
T.history.pushState({idx:6},'',null);
pop(5); out.atras1=[back.clicks,fwd.clicks];
pop(6); out.adelante=[back.clicks,fwd.clicks];
reloj=100000;
T.history.pushState({idx:7},'',null); T.history.pushState({idx:8},'',null);
pop(7); out.atras2=[back.clicks,fwd.clicks];
(function(){ CODIGO })();
out.unaVez=oyentes.length;
var Ploc={document:P.document}; window={parent:Ploc,top:Ploc}; var antes=oyentes.length;
(function(){ CODIGO })();
out.local=oyentes.length-antes;
console.log(JSON.stringify(out));
'''.replace("CODIGO", _js)
try:
    with tempfile.NamedTemporaryFile("w", suffix=".js", delete=False, encoding="utf-8") as f:
        f.write(_harn)
        _fj = f.name
    _res = subprocess.run(["node", _fj], capture_output=True, text=True, timeout=60)
    _o = json.loads(_res.stdout.strip().splitlines()[-1]) if _res.stdout.strip() else {}
except Exception as e:
    _o = {"error": repr(e)}
finally:
    try:
        os.unlink(_fj)
    except Exception:
        pass
chk("(4) node: se instala UNA vez en la ventana de arriba", _o.get("instalada") == 1 and _o.get("unaVez") == 1, _o)
chk("⚠️ el atrás del navegador (idx baja) pulsa «←» de la app", _o.get("atras1") == [1, 0], _o)
chk("…el adelante (idx sube) pulsa «→»", _o.get("adelante") == [1, 1], _o)
chk("…y tras nuevas entradas del envoltorio (pushState envuelto) sigue sabiendo la dirección",
    _o.get("atras2") == [2, 1], _o)
chk("…en local (sin envoltorio: arriba = el marco de la app) no se instala", _o.get("local") == 0, _o)

# ─────────────────────────────────────────────────────────────────────────────
print("\n10. Lo visto en la tanda: una batería que deja un fichero en CRLF")
# romper_v459 (`write_text` sin `newline`) dejó survey_ui.py y email_notify.py en CRLF con el contenido igual: la huella
# no cuenta los finales de línea (v625), nadie lo vio, y la tanda acabó con 82 anclas muertas y verif_v753 sin arrancar.
_GUARD = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, _GUARD)
import bateria_segura as _BS                                             # noqa: E402  (un módulo: no es una batería)
_bs_orig = (_BS.APP, _BS.AQUI)
with tempfile.TemporaryDirectory() as _td:
    from pathlib import Path as _P
    _app, _gua = _P(_td, "app"), _P(_td, "gua")
    (_app / "mod").mkdir(parents=True)      # «mod», no «core»: verif_v573 vigila las escrituras en core
    _gua.mkdir()
    (_app / "mod" / "a.py").write_bytes(b"x = 1\ny = 2\n")
    (_app / "mod" / "b.py").write_bytes(b"z = 3\r\n")                  # ya estaba en CRLF: no es cosa de la batería
    (_gua / "romper_x.py").write_bytes(b"w = 4\n")
    (_gua / "_copia.py").write_bytes(b"c = 5\n")                       # las «_» no cuentan (copias de las baterías)
    try:
        _BS.APP, _BS.AQUI = _app, _gua
        _ya = _BS.con_crlf()
        chk("se ven los CRLF del principio", _ya == {str(_app / "mod" / "b.py")}, _ya)
        (_app / "mod" / "a.py").write_bytes(b"x = 1\r\ny = 2\r\n")        # lo que hace `write_text` en Windows
        (_gua / "romper_x.py").write_bytes(b"w = 4\r\n")
        (_gua / "_copia.py").write_bytes(b"c = 5\r\n")
        _vu = _BS.devolver_lf(_ya)
        chk("⚠️ lo que una batería dejó en CRLF vuelve a LF, y se dice cuál", _vu == ["a.py", "romper_x.py"]
            and (_app / "mod" / "a.py").read_bytes() == b"x = 1\ny = 2\n"
            and (_gua / "romper_x.py").read_bytes() == b"w = 4\n", _vu)
        chk("…lo que ya estaba en CRLF, y las copias «_», no se tocan",
            (_app / "mod" / "b.py").read_bytes() == b"z = 3\r\n" and (_gua / "_copia.py").read_bytes() == b"c = 5\r\n")
        chk("…y sin nada que devolver no dice nada", _BS.devolver_lf(_ya) == [])
        _inf = _BS.informe("romper_x.py", {}, {}, 0, ["a.py"])
        chk("la batería suelta lo dice al acabar (y no por eso sale en rojo)",
            _inf == ["romper_x.py dejó en CRLF a.py: vueltos a LF (v756)."] and not any("DEJÓ" in l for l in _inf), _inf)
    finally:
        _BS.APP, _BS.AQUI = _bs_orig
# 22/12/2026 · la tanda ya no trabaja en el proyecto: cada batería, en su copia, que vuelve a ser BYTE A BYTE el patrón
# (también los finales de línea) antes de la siguiente, y lo dice. El fallo de v756 no puede llegar al código.
import copias as _CO                                                     # noqa: E402
with tempfile.TemporaryDirectory() as _td:
    _pt, _cp = _P(_td, "patron"), _P(_td, "c1")
    (_pt / "mod").mkdir(parents=True)             # «mod», no «core» (verif_v573)
    (_pt / "mod" / "a.py").write_bytes(b"x = 1\ny = 2\n")
    _li = _CO.sacar(_pt, _cp)
    (_cp / "mod" / "a.py").write_bytes(b"x = 1\r\ny = 2\r\n")
    _to = _CO.tocados(_pt, _cp, _li)
    _so = _CO.solo_saltos(_pt, _cp, "mod/a.py")
    _CO.restaurar(_pt, _cp, _li, _to)
    _tanda = io.open(os.path.join(_GUARD, "tanda.py"), encoding="utf-8").read()
    chk("⚠️ la tanda lo devuelve a LF tras CADA batería, y lo dice",
        _to == {"mod/a.py": "cambiado"} and _so and (_cp / "mod" / "a.py").read_bytes() == b"x = 1\ny = 2\n"
        and "saltos = [r for r, q in t.items() if q == \"cambiado\" and C.solo_saltos(self.patron, c, r)]" in _tanda
        and "C.restaurar(self.patron, c, self.listas[c], t)" in _tanda, (_to, _so))
_bseg = io.open(os.path.join(_GUARD, "bateria_segura.py"), encoding="utf-8").read()
chk("…y la batería relanzada sola también", "devolver_lf(crlf))" in _bseg and "antes, crlf = huella(), con_crlf()" in _bseg)
_r459 = io.open(os.path.join(_GUARD, "romper_v459.py"), encoding="utf-8").read()
chk("romper_v459 lee y escribe tal cual (`newline=\"\"`)", ".write_text(" not in _r459 and ".read_text(" not in _r459
    and _r459.count('newline=""') >= 3)

print(f"\n=== {N_OK[0] + len(FALLOS)} comprobaciones · {len(FALLOS)} fallos ===")
for f in FALLOS:
    print("  FALLO:", f)
sys.exit(1 if FALLOS else 0)
