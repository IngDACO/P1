# -*- coding: utf-8 -*-
"""Bateria de roturas de v753 (el tracker validado el 14/12, 3ª tanda: lo visto al medir v752, los ascensores del
plano, el glosario de las siglas y «dónde se mide»).
⚠️ Verde de BASE primero (v459) y NO en paralelo con la suite (v455). Con TOPE de tiempo (v522). Cada rotura es una
LISTA de cambios (v526).

⚠️ Las marcadas son las que harían daño de verdad: una celda vacía que calcula con «nan», el número de ascensores del
plano que no llega, un campo con una sigla sin su (?) o con el de otra, o un dibujo de «dónde se mide» con la cuenta mal.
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
G = "verif_v753"
TOPE_S = 900
NUM = "core/num.py"
PLU = "core/plumb_ui.py"
BU = "core/buffer_cut_ui.py"
PLA = "core/plan_ui.py"
SCH = "extractors/schindler.py"
PD = "core/plan_data.py"
TXS = "core/texto_svg.py"
GL = "core/glosario.py"
SU = "core/survey_ui.py"
CA = "core/chat_agent.py"
TP = "core/tool_pdf.py"
DSM = "core/donde_se_mide.py"
RU = "core/rail_cut_ui.py"
BE = "core/belting_ui.py"


def corre(g=G):
    """True = verde, False = rojo, None = COLGADO (supero el tope)."""
    try:
        r = subprocess.run([sys.executable, os.path.join(SCRW, g + ".py")],
                           cwd=RAIZ, capture_output=True, env=ENV, timeout=TOPE_S)
    except subprocess.TimeoutExpired:
        return None
    return r.returncode == 0


ROTURAS = [
    # ── lo visto al medir v752 ──
    # v762 · re-anclada: `num()` ya filtra el NaN y el infinito (A5 de Codex), así que la guarda de `medida` era DOBLE
    # y quitar solo la suya no cambiaba nada (trampa 55). La rotura la deja pasar por su propio camino; la misma rotura
    ("⚠️ `medida` deja pasar el NaN (una celda vacía calcula con «nan»)", NUM,
     [('    f = num(v, 0.0)\n    return f if f == f and f not in (float("inf"), float("-inf")) else 0.0',
       "    f = v if isinstance(v, float) else num(v, 0.0)\n    return f")]),
    ("⚠️ Plumb vuelve a leer el BSR con `float(x or 0)`", PLU,
     [('    bsr_list = [medida(x) for x in bsr_edit["BSR (mm)"].tolist()]',
       '    bsr_list = [float(x or 0) for x in bsr_edit["BSR (mm)"].tolist()]')]),
    ("el hidráulico vuelve a decir «Result — cuts»", BU,
     [('t("Result — shims (mm)") if _rhyd else t("Result — cuts (mm)")', 't("Result — cuts (mm)")')]),
    ("con una sola cota, «enter them by hand»", PLA,
     [('                          "them by hand.") if len(_faltan) > 1 else',
       '                          "them by hand.") if len(_faltan) > 0 else')]),
    # ── #36/#40 los ascensores del plano ──
    ("la lectura repite un ascensor (texto posicional y plano)", SCH,
     [("                        if v not in nombres:", "                        if True:")]),
    ("la forma de TABLA (un DUPLEX) no se lee", SCH,
     [("                        while k < len(lineas) and _LIFT_FILA_RE.match(lineas[k]):",
       "                        while False:")]),
    ("`extraer_todo` tira lo leído", PD,
     [('out["lifts"] = [str(x) for x in (r or [])]', 'out["lifts"] = []')]),
    ("⚠️ el número de ascensores del plano no llega a «How many lifts»", PLA,
     # v754 · re-anclada (la misma rotura): `ascensores_pdf` repite esas dos líneas; la de la obra termina en `= pid`
     [("        if not reabierto:\n            st.session_state[clave_n] = len(nombres)\n"
       "        st.session_state[marca] = pid",
       "        if not reabierto:\n            pass\n        st.session_state[marca] = pid")]),
    ("⚠️ sin nombres, la tabla dice «Lift 1» en vez de 1 (y lo guardado cambia)", PLA,
     [("    return nombre_ascensor(nombres, i, tr) if nombres else i + 1",
       "    return nombre_ascensor(nombres, i, tr)")]),
    ("Plumb no pasa los nombres a su tabla", PLU,
     [("    _filas_n = [plan_ui.nombre_ascensor(_lifts, i) for i in range(n)]",
       "    _filas_n = [plan_ui.nombre_ascensor([], i) for i in range(n)]")]),
    ("Belting rotula los HGPR sin el nombre", BE,
     [('number_input(t("HGPR · {l}", l=plan_ui.nombre_ascensor(_lifts, i))',
       'number_input(t("HGPR · {l}", l=plan_ui.nombre_ascensor([], i))')]),
    ("`ajustado` no baja la letra (un nombre largo se corta o choca)", TXS,
     [("        fs -= 0.5", "        break")]),
    # ── #34/#37/#39/#44 el glosario ──
    ("⚠️ un campo de Plumb sin su (?) del glosario", PLU,
     [('key="plb_tksw",\n                           help=glosario.ayuda("TKSW"))', 'key="plb_tksw")')]),
    ("⚠️ un campo de Plumb con el (?) de OTRA sigla", PLU,
     [('help=glosario.ayuda("TKSW"))', 'help=glosario.ayuda("TSW"))')]),
    ("los campos de obra del Survey vuelven a su descripción a mano", SU,
     [("                    help  = glosario.ayuda(p) or t(desc),", "                    help  = t(desc),")]),
    ("«Stops (NS)» sin su (?)", SU,
     [('key="ns",\n                         help=glosario.ayuda("NS"))', 'key="ns")')]),
    ("el (?) pierde lo que dice el plano", GL,
     [("    if leyenda:\n        pie += ", "    if False:\n        pie += ")]),
    ("⚠️ la guía del asistente se queda sin el glosario (el hueco sin rellenar)", CA,
     [('SYSTEM_PROMPT = SYSTEM_PROMPT.replace("{GLOSARIO_SIGLAS}", glosario.para_el_asistente())',
       "SYSTEM_PROMPT = SYSTEM_PROMPT")]),
    # ── los PDF ──
    ("el PDF sin la tabla «Abbreviations»", TP,
     [("    _abr = glosario.para_el_pdf(siglas or [])", "    _abr = []")]),
    ("el PDF de Buffers sin sus siglas", BU,
     [('        notas=_notas,\n        siglas=(["HGP", "HGPR"] if BC.es_contrapeso(res) else ["HKP", "HKPR"]))',
       "        notas=_notas)")]),
    ("una sigla del PDF de Rails que no está en el glosario", RU,
     [('SIGLAS_PDF_1 = ["LFKK", "LFGK", "A", "L", "RC", "RCW", "CutRC", "CutRCW"]',
       'SIGLAS_PDF_1 = ["LFKK", "LFGK", "A", "L", "RC", "RCW", "CutRC", "CutRCW", "XYZ"]')]),
    # ── #29 dónde se mide ──
    ("⚠️ «sticks out» con FS en vez de FS − TSW", DSM,
     [('v=_n(f - s)) if hay', "v=_n(f)) if hay")]),
    ("la cota de FS se cruza con su línea cuando FS es corta", DSM,
     [("_texto(396, min(101.0, YR + fpx / 2 + 4),", "_texto(396, 101.0,")]),
    ("la nota pierde el signo del BSR más estrecho", DSM,
     [('c=f"−{_n(-dif)}") if dif < 0 else', "c=_n(dif)) if dif < 0 else")]),
    ("⚠️ un rótulo del dibujo sin escapar (el nombre de la obra)", DSM,
     [("    esc = texto_svg.cabe(s, 440, tam, negrita)", "    esc = s")]),
    ("el Survey no pinta «Where is it measured?»", SU,
     [('            donde_se_mide_ui.render(str(st.session_state.get("_sv_prj_id", "") or ""))',
       "            pass")]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo",
           GL, [("# Dónde se toma el valor que se teclea", "# (c) Dónde se toma el valor que se teclea")])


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
