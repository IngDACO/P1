# -*- coding: utf-8 -*-
"""Bateria de roturas de v745 (D3 de la validación de Codex del 13/12, y B4: Contacts en el móvil).
⚠️ Verde de BASE primero (v459) y NO en paralelo con la suite (v455). Con TOPE de tiempo (v522). Cada rotura es una
LISTA de cambios (v526).

⚠️ Las marcadas devuelven lo que vio Codex (Q08): en el móvil la tabla con el teléfono y el correo fuera de la vista, y
en la ficha Call · Email · Map debajo del formulario.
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
G = "verif_v745"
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
    # ── la lista ──
    ("⚠️ las tarjetas no se pintan (en el móvil, la tabla sola otra vez: Q08)",
     CU, [("            _selt = _tarjetas_clientes(rows)\n", "            _selt = None\n")]),
    ("tocar una tarjeta no abre la ficha",
     CU, [("            if _sel is None:\n                _sel = _selt\n", "")]),
    ("⚠️ la tabla se oculta a cualquier ancho (nunca se ve)",
     CU, [('f"@container clis (max-width:{_TARJETAS_PX}px){{.st-key-cpx_clis_wide',
           'f"@container clis (min-width:0px){{.st-key-cpx_clis_wide')]),
    ("por la PANTALLA (`@media`) y no por la caja (con el menú abierto, a 768 la caja mide 394)",
     CU, [('f"@container clis (max-width:{_TARJETAS_PX}px){{.st-key-cpx_clis_wide',
           'f"@media (max-width:{_TARJETAS_PX}px){{.st-key-cpx_clis_wide')]),
    ("las tarjetas no se ocultan hasta 1040 px (tabla y tarjetas a la vez)",
     # v746 · re-anclada: «(min-width:{_TARJETAS_PX + 1}px)» sale ahora DOS veces (la regla de la envoltura de las
     # tarjetas, v746); el ancla es la regla del BLOQUE de las tarjetas. La misma rotura.
     CU, [("(min-width:{_TARJETAS_PX + 1}px){{.st-key-cpx_clis_cards", "(min-width:{_TARJETAS_PX + 400}px){{.st-key-cpx_clis_cards")]),
    ("la tabla fuera de su contenedor (el CSS no la oculta)",
     CU, [('    with st.container(key="cpx_clis_wide"):', '    with st.container(key="cpx_clis_ancha"):')]),
    ("el nombre de la tarjeta, por debajo de 36 px de toque",
     CU, [("_ALTO_TOQUE = 36 ", "_ALTO_TOQUE = 20 ")]),
    ("⚠️ no se cortan en 15",
     CU, [("rows if _todas else rows[:_MAX_TARJETAS]", "rows")]),
    ("sin «Show all»",
     CU, [("        if not _todas and len(rows) > _MAX_TARJETAS:\n", "        if False:\n")]),
    ("el nombre sin `literal_md` (un «*» en cursiva)",
     CU, [('maps.literal_md(r["disp"]) + "  ›"', 'r["disp"] + "  ›"')]),
    ("la persona de contacto sin escapar",
     CU, [("{_h.escape(_con)}'", "{_con}'")]),
    ("⚠️ el avance de 0,5 % dice «0%» (v730)",
     CU, [('p=_pct(r["av"])', "p=f\"{r['av']:.0f}\"")]),
    ("«<1» sin escapar en HTML",
     CU, [('_h.escape(t("{p}% done", p=_pct(r["av"])))', 't("{p}% done", p=_pct(r["av"]))')]),
    ("sin ficha dice «No contact person saved»",
     CU, [('t("No contact person saved") if r["ficha"]', 't("No contact person saved") if True')]),
    ("la archivada no lo dice",
     CU, [('                if r.get("archivado"):\n', "                if False:\n")]),
    ("sin las alertas abiertas",
     CU, [('                if r["al"]:\n', "                if False:\n")]),
    ("las filas sin la dirección (sin «Map» en las tarjetas)",
     CU, [('"Email": f.get("Email", ""), "Address": f.get("Address", ""), "total"',
           '"Email": f.get("Email", ""), "total"')]),
    # ── Call · Email · Map ──
    ("⚠️ Call con el teléfono tal cual (espacios dentro de `tel:`)",
     CU, [('href="tel:{_n}"', 'href="tel:{tel}"')]),
    ("Call sin el «+» internacional",
     CU, [('    return (("+" if tel.startswith("+") else "") + d) if d else ""', '    return d')]),
    ("⚠️ el email como TEXTO del enlace (el markdown lo re-enlaza: un enlace VACÍO, v603)",
     CU, [("f'{_h.escape(t(\"Email\"))}</a>'", "f'{_h.escape(_m)}</a>'")]),
    ("un email no válido («driver 1») da «Email»",
     CU, [("    if _m and C.email_valido(_m):\n", "    if _m:\n")]),
    ("Map sin escapar el atributo",
     CU, [('href="{_h.escape(_u, quote=True)}" target', 'href="{_u}" target')]),
    ("«Map» sin `t()`",
     CU, [('_h.escape(t("Map"))', '_h.escape("Map")')]),
    ("los iconos como `:material/…:` (dentro de HTML, texto)",
     CU, [('_T.icono("call", size=_i)', '":material/call:"')]),
    ("Call deja de ir primero (pasa al final de la fila)",
     CU, [("""    return f'<div class="cpx-acts {clase}">' + "".join(a) + "</div>\"""",
           """    return f'<div class="cpx-acts {clase}">' + "".join(a[1:] + a[:1]) + "</div>\"""")]),
    # ── la ficha ──
    ("⚠️ la ficha sin Call · Email · Map bajo el nombre",
     CU, [("    _acciones_ficha(f)          # v745", "    pass          # v745")]),
    ("⚠️ la ficha: las acciones otra vez abajo, tras el formulario",
     CU, [("    _acciones_ficha(f)          # v745 · D3 (y B4): Call · Email · Map bajo el nombre (estaban bajo el formulario)\n", ""),
          ("    # Resumen\n    with der:\n", "    _acciones_ficha(f)\n    # Resumen\n    with der:\n")]),
    ("la ficha sin su estilo (tres enlaces sueltos)",
     CU, [("        st.markdown(_css_contactos() + _a, unsafe_allow_html=True)",
           "        st.markdown(_a, unsafe_allow_html=True)")]),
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
    _base = corre()
    if not _base:
        print("   ⚠️ el guardian YA esta %s: la tanda saldria «cazada» sin probar nada"
              % ("COLGADO" if _base is None else "rojo"))
        sys.exit(1)
    print("   verde")

    print("")
    print("1. Roturas (cada una debe ponerse ROJA)")
    cazadas = total = 0
    saltadas, colgadas = [], []
    for desc, rel, cambios in ROTURAS:
        _ok, bak, p, det = aplica(rel, cambios)
        if _ok is None:
            print("  ??      ancla %s en %s -> %s" % (det, rel, desc))
            saltadas.append(desc)
            continue
        total += 1
        try:
            verde = corre()
        finally:
            io.open(p, "w", encoding="utf-8", newline="").write(bak)   # ⚠️ SIEMPRE
        if verde is None:
            colgadas.append(desc)
            print("  COLGADA  %s" % desc)
            continue
        cazadas += (not verde)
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
