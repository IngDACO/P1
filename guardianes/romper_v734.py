# -*- coding: utf-8 -*-
"""Batería de roturas de v734 (el bloque del aviso SIEMPRE, con su ranura alterna y su animación que vuelve a empezar;
el panel de «Needs you today» apilado por su ancho; el paginador con iconos).
⚠️ Verde de BASE primero (v459) y NO en paralelo con la suite (v455)."""
__import__("bateria_segura").proteger(__name__, __file__)
import io
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
SCRW = os.path.dirname(os.path.abspath(__file__))
RAIZ = r"C:\Users\diego\P1\survey_app"
ENV = dict(os.environ, PYTHONIOENCODING="utf-8")
G = "verif_v734"
TOPE_S = 300
FL = "core/flash.py"
TH = "core/theme.py"
NU = "core/necesita_ui.py"

ROTURAS = [
    # ── el bloque del aviso ──
    ("⚠️ el bloque vuelve a existir SOLO con aviso (la página salta)", FL,
     [("    with st.container(key=BLOQUE):\n        if cola:\n", "    if cola:\n        with st.container(key=BLOQUE):\n")]),
    ("un aviso nuevo NO cambia de ranura (el segundo sale ya desvanecido)", FL,
     [("        st.session_state[_PAR] = not st.session_state.get(_PAR, False)\n", "        pass\n")]),
    ("la repetición de v560 también cambia de ranura (el aviso parpadea)", FL,
     [("    with st.container(key=BLOQUE):\n",
       "    st.session_state[_PAR] = not st.session_state.get(_PAR, False)\n    with st.container(key=BLOQUE):\n")]),
    ("los avisos, fuera de su ranura", FL,
     [('            with st.container(key=BLOQUE + ("_b" if st.session_state.get(_PAR) else "_a")):\n',
       "            if True:\n")]),
    # ── su estilo ──
    ("el bloque vacío se ve", TH,
     [('.st-key-cpx_flash:not(:has([data-testid="stAlert"])) {{ display: none !important; }}\n', "")]),
    ("la ranura `_b` no cambia el nombre de la animación", TH,
     [(".st-key-cpx_flash:has(.st-key-cpx_flash_b) {{ animation-name: cpxFlashFueraB; }}\n", "")]),
    ("la animación `_b` no es igual que la otra", TH,
     [("@keyframes cpxFlashFueraB {{ 0%, 82% {{", "@keyframes cpxFlashFueraB {{ 0%, 50% {{")]),
    ("con «reducir movimiento», la `_b` no gana", TH,
     [("  .st-key-cpx_flash:has(.st-key-cpx_flash_b) {{ animation-name: cpxFlashFueraB !important; }}\n", "")]),
    # ── el panel ──
    ("el panel deja de ser contenedor", NU, [(";container:opsn/inline-size}}", "}}")]),
    ("⚠️ el primer escalón a 400 (a 1280 se apilaría todo)", NU, [("_APILA_PX = 360\n", "_APILA_PX = 400\n")]),
    ("el segundo escalón a 300 (las facturas se apilarían en el móvil)", NU,
     [("_APILA_TODO_PX = 270\n", "_APILA_TODO_PX = 300\n")]),
    ("⚠️ la credencial deja de apilarse (su fecha, a 123 px)", NU,
     [('_APILA_SLUGS = ("alarmas", "credenciales", ', '_APILA_SLUGS = ("alarmas", ')]),
    ("las casillas cuentan como campo", NU,
     [("""_CON_CAMPO = ':has(input:not([type="checkbox"]):not([type="radio"]))'""", """_CON_CAMPO = ':has(input)'""")]),
    ("las columnas apiladas no ocupan todo el ancho", NU,
     [('_COL_ENTERA = "{flex:1 1 100%!important;width:100%!important;min-width:100%!important}"',
       '_COL_ENTERA = "{flex:1 1 50%!important}"')]),
    # ── el paginador ──
    ("‹ vuelve a ser un carácter de 14 px", NU,
     [('p1.button(":material/chevron_left:",', 'p1.button("‹",')]),
    ("los iconos del paginador, sin su tamaño", NU,
     [('[class*="st-key-opsn_pg_"] button [role="img"]{{font-size:{T.FS_H3}px!important;',
       '[class*="st-key-opsn_pg_"] button [role="img"]{{')]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo", NU,
           [("def _txt(x) -> str:\n", "# (control) comentario inocuo\ndef _txt(x) -> str:\n")])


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
