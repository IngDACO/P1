# -*- coding: utf-8 -*-
"""Bateria de roturas de v746 (lo visto al medir v745: Contacts en el móvil).
⚠️ Verde de BASE primero (v459) y NO en paralelo con la suite (v455). Con TOPE de tiempo (v522). Cada rotura es una
LISTA de cambios (v526).

⚠️ Las marcadas devuelven lo que se midió en producción con v745: las píldoras 3 px fuera de la tarjeta, o un hueco
vacío de ~10 px bajo la tabla o sobre las tarjetas.
"""
__import__("bateria_segura").proteger(__name__, __file__)
import io
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
SCRW = os.path.dirname(os.path.abspath(__file__))
RAIZ = r"C:\Users\diego\P1\survey_app"
ENV = dict(os.environ, PYTHONIOENCODING="utf-8")
G = "verif_v746"
TOPE_S = 420
CU = "core/clientes_ui.py"


def corre(g=G):
    """True = verde, False = rojo, None = COLGADO (supero el tope)."""
    try:
        r = subprocess.run([sys.executable, os.path.join(SCRW, g + ".py")],
                           cwd=RAIZ, capture_output=True, env=ENV, timeout=TOPE_S)
    except subprocess.TimeoutExpired:
        return None
    return r.returncode == 0


ROTURAS = [
    # ── las envolturas ──
    ("⚠️ la envoltura de la tabla vuelve a quedarse en el móvil (hueco sobre las tarjetas)", CU,
     [('f"@container clis (max-width:{_TARJETAS_PX}px){{{_ENVOLTURA}:has(> .st-key-cpx_clis_wide)"',
       'f"@container clis (max-width:{_TARJETAS_PX}px){{{_ENVOLTURA}:has(> .cpx-nada)"')]),
    ("⚠️ la envoltura de las tarjetas vuelve a quedarse en el escritorio (hueco bajo la tabla)", CU,
     [('f"@container clis (min-width:{_TARJETAS_PX + 1}px){{{_ENVOLTURA}:has(> .st-key-cpx_clis_cards)"',
       'f"@container clis (min-width:{_TARJETAS_PX + 1}px){{{_ENVOLTURA}:has(> .cpx-nada)"')]),
    ("la envoltura de la tabla se oculta en la caja ANCHA (el escritorio, sin tabla)", CU,
     [('f"@container clis (max-width:{_TARJETAS_PX}px){{{_ENVOLTURA}:has(> .st-key-cpx_clis_wide)"',
       'f"@container clis (min-width:{_TARJETAS_PX + 1}px){{{_ENVOLTURA}:has(> .st-key-cpx_clis_wide)"')]),
    ("la envoltura, con un umbral propio (un número nuevo, no `_TARJETAS_PX`)", CU,
     [('f"@container clis (min-width:{_TARJETAS_PX + 1}px){{{_ENVOLTURA}:has(> .st-key-cpx_clis_cards)"',
       'f"@container clis (min-width:{_TARJETAS_PX - 40}px){{{_ENVOLTURA}:has(> .st-key-cpx_clis_cards)"')]),
    ("la envoltura con OTRO `data-testid` (no el contrato que usa `theme`)", CU,
     [("_ENVOLTURA = '[data-testid=\"stLayoutWrapper\"]'", "_ENVOLTURA = '[data-testid=\"stVerticalBlockBorderWrapper\"]'")]),
    # ── el bloque del <style> ──
    ("⚠️ el bloque del `<style>` vuelve a dejar su hueco", CU,
     [('\'.st-key-cpx_clis_tabla > [data-testid="stElementContainer"]:has(style){display:none!important}\'',
       '\'.st-key-cpx_clis_tabla > [data-testid="stElementContainer"]:has(.cpx-nada){display:none!important}\'')]),
    ("el bloque del `<style>` se oculta en TODA la app (no solo en la lista)", CU,
     [('\'.st-key-cpx_clis_tabla > [data-testid="stElementContainer"]:has(style){display:none!important}\'',
       '\'[data-testid="stElementContainer"]:has(style){display:none!important}\'')]),
    ("el `<style>` se pinta DENTRO de las tarjetas (deja de ser hijo directo de la caja)", CU,
     [("    st.markdown(_css_contactos(), unsafe_allow_html=True)\n", ""),
      ('    with st.container(key="cpx_clis_cards"):\n',
       '    with st.container(key="cpx_clis_cards"):\n        st.markdown(_css_contactos(), unsafe_allow_html=True)\n')]),
    ("el markdown del `<style>` lleva también texto (ocultarlo lo escondería)", CU,
     [("    st.markdown(_css_contactos(), unsafe_allow_html=True)\n",
       "    st.markdown(_css_contactos() + t(\"Tap a client\"), unsafe_allow_html=True)\n")]),
    # ── el margen de la tarjeta ──
    ("⚠️ las píldoras vuelven a salirse 3 px de la tarjeta (sin anular el margen del markdown)", CU,
     [("        \"{margin-bottom:0!important}\"", "        \"{margin-top:0!important}\"")]),
    ("el margen se anula en TODA la app (no solo en las tarjetas)", CU,
     [("        '[class*=\"st-key-cli_card_\"] [data-testid=\"stMarkdown\"] [data-testid=\"stMarkdownContainer\"]'",
       "        '[data-testid=\"stMarkdown\"] [data-testid=\"stMarkdownContainer\"]'")]),
    ("el selector de la tarjeta alcanza también a «Show all» (`cli_cards_all`)", CU,
     [("        '[class*=\"st-key-cli_card_\"] [data-testid=\"stMarkdown\"] [data-testid=\"stMarkdownContainer\"]'",
       "        '[class*=\"st-key-cli_card\"] [data-testid=\"stMarkdown\"] [data-testid=\"stMarkdownContainer\"]'")]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo",
           CU, [('"""El número para `tel:`', '"""(c) El número para `tel:`')])


def aplica(rel, cambios):
    """Aplica TODOS los cambios o ninguno. Devuelve (ok, bak, p, detalle). Respeta el final de línea del fichero."""
    p = os.path.normpath(os.path.join(RAIZ, rel.replace("/", os.sep)))
    bak = io.open(p, encoding="utf-8", newline="").read()
    txt = bak
    crlf = "\r\n" in bak
    for viejo, nuevo in cambios:
        if crlf:
            viejo, nuevo = viejo.replace("\n", "\r\n"), nuevo.replace("\n", "\r\n")
        if txt.count(viejo) != 1:
            return None, bak, p, "x%d: %s" % (txt.count(viejo), viejo[:50])
        txt = txt.replace(viejo, nuevo, 1)
    io.open(p, "w", encoding="utf-8", newline="").write(txt)
    return True, bak, p, ""


if __name__ == "__main__":
    print("0. Verde de base")
    if not corre():
        print("  MAL    el guardián NO está en verde sin roturas: no se sigue")
        sys.exit(1)
    print("  ok")
    print("")
    print("1. Roturas (cada una debe ponerlo ROJO)")
    cazadas, total, saltadas, colgadas = 0, len(ROTURAS), [], []
    for desc, rel, cambios in ROTURAS:
        ok, bak, p, det = aplica(rel, cambios)
        if ok is None:
            saltadas.append(desc)
            print("  ??       %s  (ancla %s)" % (desc, det))
            continue
        try:
            verde = corre()
        finally:
            io.open(p, "w", encoding="utf-8", newline="").write(bak)
        if verde is None:
            colgadas.append(desc)
            print("  COLGADA  %s" % desc)
            continue
        if not verde:
            cazadas += 1
        print("  %s %s" % ("CAZADA  " if not verde else "ESCAPADA", desc))

    print("")
    print("2. Control (debe seguir VERDE)")
    _d, _r, _c = CONTROL
    _ok, bak, p, det = aplica(_r, _c)
    control_ok = False
    if _ok is None:
        print("  ??      ancla del control %s" % det)
    else:
        try:
            control_ok = corre()
        finally:
            io.open(p, "w", encoding="utf-8", newline="").write(bak)
        print("  %s %s" % ("ok     " if control_ok else "MAL    ", _d))

    print("")
    print("=== %d de %d roturas cazadas ===" % (cazadas, total))
    if saltadas:
        print("⚠️ %d rotura(s) NO se pudieron aplicar: la bateria no las ha probado"
              % len(saltadas))
    if colgadas:
        print("⚠️ %d rotura(s) COLGARON el guardian (tope %d s): no son detecciones"
              % (len(colgadas), TOPE_S))
    sys.exit(0 if cazadas == total and not saltadas and not colgadas and control_ok else 1)
