# -*- coding: utf-8 -*-
"""Batería de roturas de v631. ⚠️ Verde de BASE primero (v459) y NO en paralelo con la suite (v455)."""
__import__("bateria_segura").proteger(__name__, __file__)
import io
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
SCRW = os.path.dirname(os.path.abspath(__file__))
RAIZ = r"C:\Users\diego\P1\survey_app"
ENV = dict(os.environ, PYTHONIOENCODING="utf-8")
G = "verif_v631"
TOPE_S = 120
C = "core/chat_agent.py"
T = "core/timeclock_ui.py"
R = "core/rail_cut.py"
A = "core/prestart_pdf.py"

ROTURAS = [
    # ── Las siglas en la guía ──
    # v753 · re-anclada: la sigla se define en el glosario (`core/glosario.py`, #34), que copia la guía; la misma rotura
    ("⚠️ RZ y RO pasan a ser de contrapeso", "core/glosario.py",
     [('    "RZ": ("Car rail (Case 2)", "From the top of the second-to-last car rail to the FFL of the top landing, "',
       '    "RZ": ("Counterweight rail (Case 2)", "From the top of the second-to-last counterweight rail to the FFL of the top landing, "'),
      ('    "RO": ("Car rail (Case 2)", "From the top of the second-to-last car rail to the FFL of the top landing, "',
       '    "RO": ("Counterweight rail (Case 2)", "From the top of the second-to-last counterweight rail to the FFL of the top landing, "')]),
    # v753 · re-anclada: la línea va entera en una (antes partida en dos); la misma rotura
    ("⚠️ LFKK vuelve a ser «el del primer riel»", C,
     [("Rails usa LFKK para los rieles de cabina y LFGK para los de contrapeso, en Case 1 y en Case 2.",
       "Rails usa LFKK para el primer riel y LFGK para el último.")]),
    # v753 · re-anclada: LFKK ya tiene definición, la nota del plano, en el glosario (#34); la rotura le pone otra, inventada
    ("⚠️ le ponen una definición sin el plano (LFKK, «la longitud del riel de cabina»)", "core/glosario.py",
     [('    "LFKK": ("Top landing to the end of the last car rail", "Used for the car rails, in Case 1 and Case 2.",\n'
       '             "drawing", "LFKK = DISTANCE FROM TOP LANDING TO END LAST CAR GUIDE RAIL"),',
       '    "LFKK": ("Length of the car rail", "Used for the car rails, in Case 1 and Case 2.",\n'
       '             "drawing", ""),')]),
    # v753 · re-anclada: lo que no tiene se dice ahora «Si una sigla no está aquí, di que no te consta»; la misma rotura
    ("⚠️ deja de decir que no tiene la definición", C,
     [("letras). Si una sigla no está aquí, di que no te consta. ", "letras). ")]),
    # v753 · re-anclada: la línea va entera en una; la misma rotura
    ("⚠️ ya no descarta lo del primer riel", C,
     [("\n  ⚠️ Ninguna es «la del primer riel» ni «la del último»: Case 1 y Case 2 usan las dos.", "")]),
    # v753 · re-anclada: la frase de parar, con el glosario delante; la misma rotura
    ("⚠️ el bloque deja de mandar parar", C,
     [("responde con esto y para: no añadas nada que no diga (ni otra forma de medirlas, ni qué significan sus\nletras). ",
       "responde con esto. ")]),
    ("⚠️ vuelve la línea vieja de Rails", C,
     [("- **Rails:** el corte de riel de cada elevador, con LFKK y LFGK del plano. **Case 1:** el corte va",
       "- **Rails:** lee LFKK (primer riel) y LFGK (último riel) del plano. **Case 1:** el corte va")]),
    ("«qué representa cada parámetro» vuelve a invitar a inventar", C,
     [("qué es TKSW, etc.), si está definido en esta guía\n", "qué es TKSW, etc.)\n")]),
    # ── ⚠️ Lo importante: cambia la APP y la guía se queda atrás ──
    ("⚠️ cambia el texto de RZ/RO en su pantalla", "core/rail_cut_ui.py",
     [("RZ, RO = car rails · RF, RB = counterweight rails", "RZ, RO = counterweight rails · RF, RB = car rails")]),
    ("⚠️ cambia HGP en Belting", "core/belting_ui.py",
     [("HGP — design striker↔buffer (mm)", "HGP — design distance (mm)")]),
    ("⚠️ cambia HKP en Buffers", "core/buffer_cut_ui.py",
     [("HKP (mm) — car striker ↔ buffer serving the 1st level", "HKP (mm) — car plate ↔ buffer serving the 1st level")]),
    ("⚠️ el plano aporta una sigla que el bloque no explica", "core/plan_data.py",
     [("""("HQ", _v("hq")), ("HGP", _v("hgp")),""", """("HQ", _v("hq")), ("HGP", _v("hgp")), ("HXY", _v("hq")),""")]),   # v738 · re-anclada
    # ── El motor deja de hacer lo que dice la guía ──
    ("⚠️ Case 1: LFKK pasa al contrapeso", R,
     [("        rc  = L + float(lfkk)\n", "        rc  = L + float(lfgk)\n")]),
    ("⚠️ Case 2: RZ pasa a usar LFGK", R,
     [("""            "CutRZ": float(lfkk) + sign * rz,\n""", """            "CutRZ": float(lfgk) + sign * rz,\n""")]),
    # ── La baja ──
    ("⚠️ la guía vuelve a callarse que el atajo no registra", C,
     [("no registra nada y solo lo lleva a My\n  absences, donde sigue por el paso 2.\n", "y registra la baja.\n")]),
    ("⚠️ el botón pasa a registrar y la guía no lo sabe", T,
     [("""            navegar("autogestion", "🌴 Ausencias")\n""", """            navegar("autogestion", "🌴 Ausencias")\n            ausencias.registrar_baja(usuario, grupo)\n""")]),
    ("⚠️ el botón lleva a otra pantalla", T,
     [("""            navegar("autogestion", "🌴 Ausencias")\n""", """            navegar("autogestion", "💰 Colillas")\n""")]),
    # ── «Switch project» ──
    # ⚠️ v717 · re-anclada: el selector va en la fila [3, 1] de la caja del reloj
    ("⚠️ el selector vuelve a media columna", T,
     [("""    c1, c2 = st.columns([3, 1], vertical_alignment="bottom")\n    with c1:\n        _nuevo = ui.elegir(""",
       """    c1, c2 = st.columns(2, vertical_alignment="bottom")\n    with c1:\n        _nuevo = ui.elegir(""")]),
    # ⚠️ v717 · RETIRADA con su razón: «Leave the site» va A PROPÓSITO en media fila, al lado de «Close the workday»
    # (la maqueta aprobada); lo que protegía (que no se estreche) lo hace el reloj a todo el ancho bajo 720 px:
    ("⚠️ el reloj ya no baja a todo el ancho con poco sitio", T,
     [("""@container (max-width:720px){{.st-key-tc_main>""", """@container (max-width:72px){{.st-key-tc_main>""")]),
    # ── El anexo ──
    ("⚠️ vuelve «Proyecto»", A,
     [("""Paragraph(f"<b>{d('Project')}</b><br/>" +""", """Paragraph("<b>Proyecto</b><br/>" +""")]),
    ("⚠️ vuelve la fecha ISO", A,
     [("""_esc(dmy(info.get("fecha", "")))""", """_esc(info.get("fecha", ""))""")]),
    ("«Location» deja de pasar por d()", A,
     [("""Paragraph(f"<b>{d('Location')}</b><br/>" +""", """Paragraph("<b>Location</b><br/>" +""")]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo", C,
           [("# máximo de mensajes guardados en memoria (evita tokens infinitos)", "# (control) máximo de mensajes guardados en memoria")])


def corre():
    try:
        r = subprocess.run([sys.executable, os.path.join(SCRW, G + ".py")], cwd=RAIZ,
                           capture_output=True, env=ENV, timeout=TOPE_S)
        return r.returncode == 0
    except subprocess.TimeoutExpired:
        return None


def aplica(rel, cambios):
    p = os.path.join(RAIZ, rel.replace("/", os.sep))
    bak = io.open(p, encoding="utf-8", newline="").read()
    txt = bak.replace("\r\n", "\n")
    for a, b in cambios:
        if txt.count(a) != 1:
            return False, bak, p, "ancla x%d: %s" % (txt.count(a), a[:60])
        txt = txt.replace(a, b)
    io.open(p, "w", encoding="utf-8", newline="").write(txt)
    return True, bak, p, ""


if __name__ == "__main__":
    if corre() is not True:
        print("⚠️ el guardian YA esta rojo: la tanda saldria «cazada» sin probar nada")
        sys.exit(1)
    cazadas, malas = 0, []
    for desc, rel, cambios in ROTURAS:
        ok, bak, p, msg = aplica(rel, cambios)
        if not ok:
            print("  ESCAPA %s (%s)" % (desc, msg))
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
