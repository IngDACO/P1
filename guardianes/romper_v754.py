# -*- coding: utf-8 -*-
"""Bateria de roturas de v754 (el tracker validado el 14/12, 4ª tanda: quitar el PDF en «New project» suelta lo leído,
«All 17 dimensions read» con el riel fuera del catálogo, su altura escrita a mano por obra, la campana y Rails del
propietario, y los ascensores de un PDF subido a mano).
⚠️ Verde de BASE primero (v459) y NO en paralelo con la suite (v455). Con TOPE de tiempo (v522). Cada rotura es una
LISTA de cambios (v526).

⚠️ Las marcadas son las que harían daño de verdad: una obra creada con lo leído de un plano que se quitó, lo tecleado por
la persona pisado al quitarlo, una altura de riel que no se guarda en la obra o que se pierde al subir otro plano, y el
aviso al propietario que no sale o no se va.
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
G = "verif_v754"
TOPE_S = 900
PD = "core/plan_data.py"
PU = "core/projects_ui.py"
HU = "core/home_ui.py"
AU = "core/auth_ui.py"
PLA = "core/plan_ui.py"
PLU = "core/plumb_ui.py"
BE = "core/belting_ui.py"
RU = "core/rail_cut_ui.py"


def corre(g=G):
    """True = verde, False = rojo, None = COLGADO (supero el tope)."""
    try:
        r = subprocess.run([sys.executable, os.path.join(SCRW, g + ".py")],
                           cwd=RAIZ, capture_output=True, env=ENV, timeout=TOPE_S)
    except subprocess.TimeoutExpired:
        return None
    return r.returncode == 0


ROTURAS = [
    # ── #8 quitar el PDF en «New project» ──
    ("⚠️ quitar el PDF ya no suelta lo leído (la obra se crearía con un plano que no está)", PU,
     [('            for _k in (_kd, f"{_kd}_bytes", f"{_kd}_id", f"{_kd}_puso"):\n'
       '                st.session_state.pop(_k, None)\n'
       '            if "ns" in _puso',
       '            for _k in (f"{_kd}_id", f"{_kd}_puso"):\n'
       '                st.session_state.pop(_k, None)\n'
       '            if "ns" in _puso')]),
    # ⚠️ 1ª tanda: «las paradas se BORRAN en vez de asignarse» ESCAPÓ y no era una rotura: tras el `st.rerun()`, el
    # `setdefault(np_ns, 2)` del formulario vuelve a ASIGNAR el 2 (el navegador lo recibe igual). Mutación equivalente,
    # retirada. El modelo va DENTRO del formulario, sin `setdefault`: ahí borrar sí deja el viejo en el navegador.
    ("⚠️ el modelo se BORRA en vez de asignarse (el navegador se queda con el del plano, trampa 31)", PU,
     [('                st.session_state[f"np_mod_{key}"] = ""\n',
       '                st.session_state.pop(f"np_mod_{key}", None)\n')]),
    ("⚠️ quitar el PDF pisa las paradas que la persona cambió", PU,
     [('            if "ns" in _puso and st.session_state.get(f"np_ns_{key}") == _puso["ns"]:',
       '            if "ns" in _puso:')]),
    ("el modelo del plano se queda al quitar el PDF", PU,
     [('                st.session_state[f"np_mod_{key}"] = ""\n', '                pass\n')]),
    ("lo que puso el plano no se apunta", PU,
     [('            st.session_state[f"{_kd}_puso"] = _puso\n', '')]),
    # ── #9 el aviso ──
    ("⚠️ con 17 de 17 vuelve «partly read (17 of 17)»", PD,
     [('        if n >= tot:\n', '        if False:\n')]),
    ("el aviso parcial deja de decir qué riel falta", PD,
     [('        if _riel:\n            _txt += " " + t("Rail **{r}** is not in the rail catalogue: type',
       '        if False:\n            _txt += " " + t("Rail **{r}** is not in the rail catalogue: type')]),
    # ── D6 la altura del riel, por obra ──
    ("⚠️ poner la altura no quita la falta del riel (la obra sigue «partly read»)", PD,
     [('    d["faltan"] = [f for f in (d.get("faltan") or []) if not str(f).startswith(_FALTA_RIEL)]\n', '')]),
    ("la altura escrita a mano no dice quién ni cuándo (ni la campana la encuentra)", PD,
     [('    d["rail_mano"] = {"altura": a, "por": str(quien or ""),',
       '    d["_rail_mano"] = {"altura": a, "por": str(quien or ""),')]),
    ("`riel_sin_catalogo` no ve nunca el riel", PD,
     [('    if d.get("rail") and d.get("rail_altura") in (None, "", 0, 0.0):\n        return str(d["rail"]).strip()',
       '    if False:\n        return str(d["rail"]).strip()')]),
    ("⚠️ otro plano con OTRO riel hereda la altura escrita a mano del anterior", PD,
     [('    if m and r and r == str((viejo or {}).get("rail") or "").strip():', '    if m and r:')]),
    ("⚠️ subir otro plano a la obra pierde la altura escrita a mano", PU,
     [('                res = plan_data.conservar_altura_riel(res, plan_data.del_proyecto(pid))\n', '')]),
    ("una altura 0 se acepta como RAIL", PU,
     [('            if medida(v) <= 0:\n', '            if False:\n')]),
    ("Files → Drawing data no ofrece escribir la altura", PU,
     [('    _nuevo = _altura_riel_a_mano(datos, pid)\n', '    _nuevo = None\n')]),
    ("«New project» no ofrece escribir la altura", PU,
     [('                _nuevo = _altura_riel_a_mano(_plano, f"np_{key}")\n', '                _nuevo = None\n')]),
    ("la lista de herramientas no dice «typed by hand»", PD,
     [('    _mano = " (" + t("typed by hand") + ")" if (ralt and datos.get("rail_mano")) else ""',
       '    _mano = ""')]),
    # ── el propietario ──
    ("⚠️ el aviso al propietario no se va al añadir el riel al catálogo", PD,
     [('            if rails.get_rail(code):\n                continue\n', '            pass\n')]),
    ("⚠️ la campana del propietario no lleva a ningún sitio", HU,
     [('                            "destino": ("riel", r["rail"], r["altura"])})', '                            "destino": None})')]),
    ("tocar la campana no lleva el riel a «Add rail»", HU,
     [('        st.session_state["_riel_pedido"] = (str(destino[1]), destino[2])\n', '')]),
    ("«Add rail» no trae la altura pedida", AU,
     [('            st.session_state[f"fr_alt_{_g}"] = float(_pedido[1] or 0)', '            pass')]),
    ("«Add rail» no se abre al pedir un riel (clave fija: conserva el cerrado)", AU,
     [('key=f"exp_own_addrail_{_exp_add}_{_abrir}"', 'key=f"exp_own_addrail_{not data}"')]),
    ("tras añadirlo, «Add rail» sigue forzado abierto", AU,
     [('                        st.session_state.pop("_riel_abrir", None)      # v754', '                        pass  # v754')]),
    # ── visto al medir v753: los ascensores del PDF a mano ──
    ("⚠️ un PDF subido a mano no nombra los ascensores", PLA,
     [('    if nombres_obra or pdf is None:\n        return list(nombres_obra or [])',
       '    if True:\n        return list(nombres_obra or [])')]),
    ("los del PDF a mano pisan a los de la obra", PLA,
     [('    if nombres_obra or pdf is None:\n        return list(nombres_obra or [])',
       '    if pdf is None:\n        return list(nombres_obra or [])')]),
    ("Belting no los toma del PDF a mano", BE,
     [('        _lifts = plan_ui.ascensores_pdf(pdf, "belt_ns", _lifts, reabierto=bool(_reab))', '        pass')]),
    # ── visto de paso ──
    ("el desplegable de las cotas vuelve sin `t()`", PU,
     [('        with st.expander(t("See the {n} drawing parameters", n=len(par))):',
       '        with st.expander(f"See all {len(par)} drawing parameters"):')]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo",
           PD, [('_FALTA_RIEL = "RAIL ("', '_FALTA_RIEL = "RAIL ("  # control')])


def aplica(rel, cambios):
    p = os.path.join(RAIZ, rel)
    bak = io.open(p, encoding="utf-8", newline="").read()
    txt = bak
    crlf = "\r\n" in txt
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
