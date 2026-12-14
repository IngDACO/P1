# -*- coding: utf-8 -*-
"""Batería de roturas de v714 (el login con la marca de la app). ⚠️ Verde de BASE primero (v459) y NO en paralelo con
la suite (v455)."""
__import__("bateria_segura").proteger(__name__, __file__)
import io
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
SCRW = os.path.dirname(os.path.abspath(__file__))
RAIZ = r"C:\Users\diego\P1\survey_app"
ENV = dict(os.environ, PYTHONIOENCODING="utf-8")
G = "verif_v714"
TOPE_S = 300
AU = "core/auth_ui.py"

ROTURAS = [
    ("⚠️ Enter vuelve a no entrar", AU,
     [('with st.form("login_form", border=False, enter_to_submit=True):',
       'with st.form("login_form", border=False, enter_to_submit=False):')]),
    ("⚠️ la contraseña vuelve a «new-password» (el gestor la toma por un alta)", AU,
     [('key="login_p", autocomplete="current-password")', 'key="login_p")')]),
    ("el usuario sin autocompletado", AU,
     [('key="login_u", autocomplete="username",', 'key="login_u",')]),
    ("«Keep me signed in» vuelve a nacer sin marcar", AU,
     [('value=True, key="login_remember",', 'value=False, key="login_remember",')]),
    ("⚠️ «Sign in» lee la contraseña de otro sitio (no entra nadie)", AU,
     [('auth.verify_login(st.session_state.get("login_u", ""), st.session_state.get("login_p", ""))',
       'auth.verify_login(st.session_state.get("login_u", ""), "")')]),
    ("no se apunta si recordar la sesión", AU,
     [('            st.session_state["_remember_session"] = bool(\n'
       '                st.session_state.get("login_remember", False))\n', '')]),
    ("⚠️ «Close the other session» ya no la cierra", AU,
     [("                auth.end_session(res[\"usuario\"], None)   # cerrar la otra sesión\n", "                pass\n")]),
    ("la primera vez enseña también el formulario de entrar", AU,
     [("                    else:\n                        st.error(msg)\n            return False\n",
       "                    else:\n                        st.error(msg)\n")]),
    ("sin «Forgot your password?»", AU,
     [('st.expander(t("Forgot your password?"), key="exp_login_olvido")', 'st.container(key="exp_login_olvido")')]),
    ("el pie sin la versión", AU,
     [('f"<br>COPEX {_esc_html(_ver)}</div>")', 'f"</div>")')]),
    ("⚠️ vuelve el icono de la app como logo (sin la marca)", AU,
     [("    with c_marca:\n        st.html(_marca_login())\n", "    with c_marca:\n        st.write('')\n")]),
    ("la marca sin lo que hace la app", AU,
     [('            f"<div class=\'lg-props\'>{_ps}</div>"', '            f"<div class=\'lg-props\'></div>"')]),
    ("⚠️ en el móvil vuelve la lista entera (la marca no es una banda)", AU,
     [("  .lg-props,.lg-foot{{display:none}}\n", "")]),
    ("el texto de la marca vuelve a #b0c8e8 (3.2:1)", AU,
     [(".lg-sub{{font-size:{T.FS_BASE}px;color:{T.SOBRE_MARCA};", ".lg-sub{{font-size:{T.FS_BASE}px;color:#b0c8e8;")]),
    ("el estilo del login sale por `st.markdown` (ocupa un hueco)", AU,
     [("    st.html(_login_css())\n", "    st.markdown(_login_css(), unsafe_allow_html=True)\n")]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo", AU,
           [("def _marca_login() -> str:\n", "# (control) comentario inocuo\ndef _marca_login() -> str:\n")])


def corre():
    try:
        r = subprocess.run([sys.executable, os.path.join(SCRW, G + ".py")], cwd=RAIZ,
                           capture_output=True, env=ENV, timeout=TOPE_S)
    except subprocess.TimeoutExpired:
        return None
    return r.returncode == 0


def aplica(rel, cambios):
    p = os.path.join(RAIZ, rel.replace("/", os.sep))
    bak = io.open(p, encoding="utf-8", newline="").read()
    txt = bak.replace("\r\n", "\n")
    for viejo, nuevo in cambios:
        if txt.count(viejo) != 1:
            return None, bak, p, "x%d: %s" % (txt.count(viejo), viejo[:50])
        txt = txt.replace(viejo, nuevo, 1)
    io.open(p, "w", encoding="utf-8", newline="").write(txt)
    return True, bak, p, ""


if __name__ == "__main__":
    if corre() is not True:
        print("⚠️ el guardian YA esta rojo: la tanda saldria «cazada» sin probar nada")
        sys.exit(1)
    print("0. Verde de base: ok")
    cazadas, malas = 0, []
    for desc, rel, cambios in ROTURAS:
        ok, bak, p, msg = aplica(rel, cambios)
        if ok is None:
            print("  ?? ancla %s: %s" % (desc, msg))
            malas.append(desc)
            continue
        try:
            r = corre()
        finally:
            io.open(p, "w", encoding="utf-8", newline="").write(bak)
        if r is False:
            cazadas += 1
            print("  ok    cazada: %s" % desc)
        else:
            print("  ESCAPA %s (%s)" % (desc, "COLGADA" if r is None else "verde"))
            malas.append(desc)
    desc, rel, cambios = CONTROL
    ok, bak, p, msg = aplica(rel, cambios)
    try:
        r = corre() if ok else None
    finally:
        io.open(p, "w", encoding="utf-8", newline="").write(bak)
    print("  %s %s" % ("ok   " if r is True else "ESCAPA", desc))
    if r is not True:
        malas.append(desc)
    if corre() is not True:
        print("⚠️ el guardian NO vuelve a verde tras restaurar")
        malas.append("restaurar")
    print("=== %d de %d roturas cazadas ===" % (cazadas, len(ROTURAS)))
    sys.exit(1 if malas else 0)
