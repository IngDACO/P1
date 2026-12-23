# -*- coding: utf-8 -*-
"""Batería de roturas de v725 (Planning → Panel, diseño visual 5: las cifras, la barra sin «Free», «Needs attention»
arriba, las herramientas, el nombre en CADA día con barras y día partido, el móvil un día cada vez, Compliance antes
del turno). ⚠️ Verde de BASE primero (v459) y NO en paralelo con la suite (v455)."""
__import__("bateria_segura").proteger(__name__, __file__)
import io
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
SCRW = os.path.dirname(os.path.abspath(__file__))
RAIZ = r"C:\Users\diego\P1\survey_app"
ENV = dict(os.environ, PYTHONIOENCODING="utf-8")
G = "verif_v725"
TOPE_S = 900
RU = "core/roster_ui.py"
OP = "core/operaciones_ui.py"

ROTURAS = [
    # ── las cifras ──
    ("«On a job today» no lleva a la vista Día", RU,
     [('theme.AZUL, {"vista": "🕐 Día"}),', 'theme.AZUL, {"tool": "asignar"}),')]),
    ("«Free today» vuelve a la vista «Free» (que ya no existe)", RU,
     [('theme.VERDE if libres else theme.GRIS_TXT, {"tool": "asignar"}),',
       'theme.VERDE if libres else theme.GRIS_TXT, {"vista": "👀 Disponibilidad"}),')]),
    ("⚠️ choques y obras sin nadie no abren «Needs attention»", RU,
     [('        if _ir.get("tool") == "radar" or _ir.get("atencion"):\n', '        if _ir.get("tool") == "radar":\n')]),
    ("⚠️ a las 3 de la mañana, «0 on a project» (no la hora del turno)", RU,
     [("if _antes and not fich", "if False and not fich")]),
    ("⚠️ un Leave cuenta como «en obra»", RU,
     [('    en_obra = ([u for u in staff if any(a not in R.ESTADOS for a in R.celda_asigs(datos, u["User"], d))]\n',
       '    en_obra = ([u for u in staff if R.celda_asigs(datos, u["User"], d)]\n')]),
    # ── la barra ──
    # (sin «una sesión que estaba en "Free" revienta»: en 1.67 no revienta, Streamlit vuelve solo a la primera —medido
    # con AppTest—, así que quitar la corrección no se puede ver: la batería la dejó escapar en la 1ª tanda)
    ("el rango vuelve a «30 – 04/12»", RU,
     [("f\"{R.fecha_de_dia(lunes, dias[0]).strftime('%d/%m')} – \"", "f\"{R.fecha_de_dia(lunes, dias[0]).strftime('%d')} – \"")]),
    ("«Today» siempre apagado", RU,
     [("disabled=(lunes == _sem_hoy)", "disabled=True")]),
    # ── «Needs attention» ──
    ("la línea no dice DE QUIÉN es el choque", RU,
     [('                           + " · " + _esc(", ".join(_quien)))\n', '                           )\n')]),
    ("⚠️ una sesión con el Radar abierto no lo convierte (herramienta que ya no existe)", RU,
     [('    if st.session_state.get("_panel_tool") == "radar":          # v725 · una sesión de antes\n',
       '    if False:\n')]),
    ("⚠️ abierta y VACÍA, la ficha abierta desde una línea se pierde (no sale en ninguna parte)", RU,
     [('            st.session_state.get("_panel_ficha_en") and _atn):\n',
       '            st.session_state.get("_panel_ficha_en") and st.session_state.get("_pnl_atencion")):\n')]),
    # ── las herramientas ──
    ("la herramienta abierta no se distingue", RU,
     [('type="primary" if _cur == _k else "secondary"', 'type="secondary"')]),
    # ── la semana ──
    ("⚠️ las celdas con el nombre LARGO", RU,
     [('                _trig.append(_corta(it["asig"], tidx) + (f" {_fl}" if _fl else ""))\n',
       '                _trig.append(R.etiqueta_de(it["asig"], tidx) + (f" {_fl}" if _fl else ""))\n')]),
    # v771 · re-anclada (cambió la forma, no lo que se rompe)
    ("sin el nombre completo al pasar el ratón", RU,
     [('width="stretch", help=_todo or None,\n',
       'width="stretch",\n')]),
    ("el día con dos obras, «A · B»", RU,
     [('else " + ".join(_trig)', 'else " · ".join(_trig)')]),
    ("⚠️ la misma obra en días seguidos ya no se une", RU,
     [("                _izq = di > 0 and _prim[di - 1] == asig and _nn[di - 1] == 1\n",
       "                _izq = False\n")]),
    ("el día partido, de un solo color", RU,
     [("            if len(_asigs) > 1:\n", "            if False:\n")]),
    ("⚠️ bajo el nombre, solo la primera obra", RU,
     [("for a in _obras_p[:3])", "for a in _obras_p[:1])")]),
    # ── el móvil ──
    ("el bloque del móvil se ve también en el escritorio", RU,
     [('                "@media (min-width: 641px){.st-key-ros_movil{display:none!important}}"\n', "")]),
    # v771 · re-anclada (cambió la forma, no lo que se rompe)
    ("⚠️ el editor del móvil con las MISMAS claves que el del escritorio", RU,
     [('                                  pref="m")\n',
       '                                  pref="")\n')]),
    ("el móvil abre en el lunes, no en hoy", RU,
     [('        _dm = st.radio(t("Day"), dias, index=_idx_hoy(lunes, dias), horizontal=True, key="cpxseg_rosdia_movil",',
       '        _dm = st.radio(t("Day"), dias, index=0, horizontal=True, key="cpxseg_rosdia_movil",')]),
    ("el móvil enseña solo la primera obra del día", RU,
     [('(" + ".join(_corta(a, tidx) for a in _a) if _a', '(_corta(_a[0], tidx) if _a')]),
    # ── Compliance y el Home ──
    ("⚠️ Compliance vuelve a avisar antes de la hora del turno", RU,
     [('        _antes_turno = es_hoy and clock.now().strftime("%H:%M") < R.TURNO_DEFAULT[0]\n',
       '        _antes_turno = False\n')]),
    ("el Home vuelve a abrir la vista «Free»", OP,
     [('"ir": lambda: _al_tablero(eq)}]', '"ir": lambda: _al_tablero(eq, "👀 Disponibilidad")}]')]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo", RU,
           [("def _corta(asig, tidx) -> str:\n", "# (control) comentario inocuo\ndef _corta(asig, tidx) -> str:\n")])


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
