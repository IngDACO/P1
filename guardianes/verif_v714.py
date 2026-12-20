# -*- coding: utf-8 -*-
"""v714 · EL LOGIN CON LA MARCA DE LA APP (diseño visual, parte 3) y el manual de identidad visual.

El usuario vio la maqueta el 30/11/2026 y dijo «sí, me gusta, aplica». Medido antes en producción (v713, sin sesión):
- en el móvil el logo (`static/icon-512.png`, «COPEX ELEVATOR») medía 368 px de alto, el 44 % de la pantalla, y
  «Sign in» acababa en el píxel 747;
- la contraseña llevaba `autocomplete="new-password"`: el gestor de contraseñas del móvil la tomaba por un ALTA;
- Enter no entraba (no había formulario) y nada decía qué hacer con una contraseña olvidada.
Se EJECUTA `render_login` con AppTest (la hoja, sustituida) y se pulsa: entrar, el error, la sesión ocupada, la
primera vez; y lo estático: el formulario, el `autocomplete`, la marca, el móvil.
"""
import ast
import io
import os
import sys

RAIZ = os.path.join("C:" + os.sep, "Users", "diego", "P1", "survey_app")
os.chdir(RAIZ)
sys.path.insert(0, RAIZ)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
FALLOS, N_OK = [], 0


def chk(q, cond, det=""):
    global N_OK
    if cond:
        N_OK += 1
        print("  ok   %s" % q)
    else:
        FALLOS.append(q)
        print("  FALLO %s%s" % (q, ("  -> " + str(det)[:400]) if det != "" else ""))


AU_SRC = io.open(os.path.join(RAIZ, "core", "auth_ui.py"), encoding="utf-8").read()
_t = ast.parse(AU_SRC)
_rl = next(n for n in ast.walk(_t) if isinstance(n, ast.FunctionDef) and n.name == "render_login")
RL = ast.get_source_segment(AU_SRC, _rl)

print("== 1 · Lo estático: el formulario, el autocompletado y la marca ==")
_forms = [n for n in ast.walk(_rl) if isinstance(n, ast.Call) and ast.unparse(n.func) == "st.form"]
chk("⚠️ el usuario y la contraseña van en UN formulario que entra con Enter",
    len(_forms) == 1 and any(k.arg == "enter_to_submit" and getattr(k.value, "value", None) is True
                             for k in _forms[0].keywords), [ast.unparse(f) for f in _forms])
_ti = {}
for n in ast.walk(_rl):
    if isinstance(n, ast.Call) and ast.unparse(n.func) == "st.text_input":
        kw = {k.arg: getattr(k.value, "value", None) for k in n.keywords}
        _ti[kw.get("key")] = kw
chk("⚠️ la contraseña, `autocomplete=\"current-password\"` (Streamlit pone «new-password»: el gestor la tomaba por un alta)",
    _ti.get("login_p", {}).get("autocomplete") == "current-password" and _ti["login_p"].get("type") == "password", _ti)
chk("…y el usuario, `autocomplete=\"username\"`", _ti.get("login_u", {}).get("autocomplete") == "username", _ti)
chk("las claves de siempre (login_u, login_p, login_remember, login_entrar): las leen v619 y la cookie",
    'key="login_remember"' in RL and 'key="login_entrar"' in RL and "value=True, key=\"login_remember\"" in RL)
chk("ya no se pinta el icono de la app como logo", "st.image(" not in RL and "_LOGO" not in AU_SRC)
from core import auth_ui as AU, theme as T                                             # noqa: E402
_marca = AU._marca_login()
chk("la marca: «COPEX», «Lift installation management» y lo que hace la app (cuatro líneas, con icono)",
    ">COPEX<" in _marca and "Lift installation management" in _marca and _marca.count("class='lg-p'") == 4
    and _marca.count("Material Symbols Rounded") == 4, _marca[:300])
_css = AU._login_css()
chk("…y el login la PINTA (a la izquierda; en el móvil, arriba)", "    with c_marca:\n        st.html(_marca_login())\n" in RL)
chk("la marca con el degradado y el subtítulo en el texto de la marca (`theme`, ver IDENTIDAD_VISUAL.md)",
    "background:%s;" % T.DEGRADADO_MARCA in _css
    and ".lg-sub{font-size:%dpx;color:%s;" % (T.FS_BASE, T.SOBRE_MARCA) in _css, _css[:400])
_movil = _css.split("@media (max-width:640px){", 1)[1] if "@media (max-width:640px){" in _css else ""
chk("⚠️ en el móvil, la marca en una banda: sin la lista ni el pie, y el logotipo a 26 px",
    ".lg-props,.lg-foot{display:none}" in _movil and ".lg-logo{font-size:%dpx}" % T.FS_H2 in _movil
    and ".lg-brand{min-height:0" in _movil, _movil[:300])
chk("…y la página empieza arriba (3.4 rem; en el ordenador, al 13 % del alto)",
    "div.block-container{padding-top:3.4rem!important}" in _movil
    and "div.block-container{padding-top:13vh!important;max-width:1000px!important}" in _css)
_llamadas = [f.name for f in ast.walk(_t) if isinstance(f, ast.FunctionDef)
             for n in ast.walk(f) if isinstance(n, ast.Call) and ast.unparse(n.func) == "_login_css"]
chk("el estilo solo en el login (lo llama `render_login` y nadie más) y por `st.html` (no ocupa sitio)",
    "st.html(_login_css())" in RL and _llamadas == ["render_login"], _llamadas)

print("\n== 2 · El login, EJECUTADO ==")
from streamlit.testing.v1 import AppTest                                                # noqa: E402

GUION = r'''
import sys
sys.path.insert(0, r"%s")
import streamlit as st
from core import auth, auth_ui as AU, session_cookie as SC
SC.load = lambda: (None, None)
SC.respondio = lambda: True
auth.is_configured = lambda: True
auth.has_any_user = lambda: not st.session_state.get("_fk_primera", False)
E = st.session_state.setdefault("_E", {"verify": [], "end": [], "start": 0})
def _verify(u, p):
    E["verify"].append((u, p))
    if u == "campo1" and p == "bien":
        return {"ok": True, "usuario": "campo1", "rol": "field", "nombre": "Campo Uno", "grupo": "G"}
    return {"ok": False, "error": "Wrong username or password."}
auth.verify_login = _verify
def _start(u):
    E["start"] += 1
    if st.session_state.get("_fk_ocupada") and not E["end"]:
        return False, auth.SESION_OCUPADA
    return True, "TOKEN"
auth.start_session = _start
auth.end_session = lambda u, tok: E["end"].append(u)
st.session_state["_R"] = AU.render_login()
''' % RAIZ


def nuevo(**kw):
    at = AppTest.from_string(GUION, default_timeout=60)
    for k, v in kw.items():
        at.session_state[k] = v
    return at.run()


def ss(at, k, defecto=None):
    try:
        return at.session_state[k]
    except KeyError:
        return defecto


def entra(at, u, p):
    at.text_input(key="login_u").set_value(u)
    at.text_input(key="login_p").set_value(p)
    at.button(key="login_entrar").click()
    return at.run()


at = nuevo()
chk("se pinta sin excepción", not at.exception, [e.value for e in at.exception][:2])
chk("los campos y «Keep me signed in» MARCADA (v619)", at.text_input(key="login_u") is not None
    and at.checkbox(key="login_remember").value is True)
_exp = [e for e in at.expander if "Forgot your password?" in str(e.label)]
_cap = " ".join(str(c.value) for c in at.caption)
# v756 · al día: la pantalla es «Workers» (D8 del tracker)
chk("«Forgot your password?»: la pone la oficina en su ficha (Planning → Workers → Access)",
    len(_exp) == 1 and "Planning → Workers →" in _cap and "Access" in _cap, (len(_exp), _cap[:200]))
from core import home_ui as _HU                                                         # noqa: E402
chk("el pie dice quién da las cuentas y la versión", "No account yet? Ask your company" in AU_SRC
    and "COPEX {_esc_html(_ver)}" in AU_SRC and _HU._version().startswith("v"))
at = entra(at, "campo1", "bien")
_au = ss(at, "auth") or {}
chk("⚠️ «Sign in» con la contraseña buena: dentro (usuario, rol, token) y recordando la sesión",
    _au.get("usuario") == "campo1" and _au.get("token") == "TOKEN" and ss(at, "_remember_session") is True
    and ss(at, "_E")["verify"] == [("campo1", "bien")], (_au, ss(at, "_E")))
at = entra(nuevo(), "campo1", "mal")
chk("con la mala: «Wrong username or password.» y fuera", not ss(at, "auth")
    and any("Wrong username or password." in str(e.value) for e in at.error), [str(e.value) for e in at.error])
at = nuevo()
at.checkbox(key="login_remember").uncheck()
at = entra(at, "campo1", "bien")
chk("sin marcar «Keep me signed in», no se recuerda (v221)", ss(at, "_remember_session") is False)
at = entra(nuevo(_fk_ocupada=True), "campo1", "bien")
chk("con la sesión abierta en otro sitio: lo dice y ofrece cerrarla", not ss(at, "auth")
    and ss(at, "_blocked_user") == "campo1" and any(b.key == "login_forzar" for b in at.button))
_bf = [b for b in at.button if b.key == "login_forzar"]
if _bf:
    _bf[0].click()
    at.run()
    chk("⚠️ «Close the other session and sign in here» la cierra y entra",
        (ss(at, "auth") or {}).get("usuario") == "campo1" and ss(at, "_E")["end"] == ["campo1"], ss(at, "_E"))
at = nuevo(_fk_primera=True)
chk("la primera vez (sin cuentas): crear el propietario, y sin el formulario de entrar",
    not at.exception and any(x.key == "setup_u" for x in at.text_input)
    and not any(x.key == "login_u" for x in at.text_input), [x.key for x in at.text_input])

print()
print("%d comprobaciones OK" % N_OK)
if FALLOS:
    print("HAY FALLOS: %d" % len(FALLOS))
    sys.exit(1)
print("TODO OK")
