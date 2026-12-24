# -*- coding: utf-8 -*-
"""Bateria de roturas de v551. ⚠️ Verde de BASE primero (v459) y NO en paralelo con la
suite (v455). Con TOPE de tiempo (v522). Cada rotura es una LISTA de cambios (v526).

Las marcadas ⚠️ devuelven lo visto en el recorrido del Panel en producción.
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
G = "verif_v551"
RU = "core/roster_ui.py"
HU = "core/home_ui.py"
TH = "core/theme.py"
TOPE_S = 420


def corre(g=G):
    """True = verde, False = rojo, None = COLGADO (supero el tope)."""
    try:
        r = subprocess.run([sys.executable, os.path.join(SCRW, g + ".py")],
                           cwd=RAIZ, capture_output=True, env=ENV, timeout=TOPE_S)
    except subprocess.TimeoutExpired:
        return None
    return r.returncode == 0


ROTURAS = [
    # v725 · re-anclada: «Copy previous week» vive en «⋯» de la barra (4 espacios más)
    # v732 · re-anclada: vuelve a la vista, en la barra (4 espacios menos)
    ("⚠️ «Copy previous week» vuelve a pisar sin preguntar",
     RU, [('            st.session_state["_ros_copiar"] = lunes.isoformat()\n            st.rerun()',
           '            R.copiar_semana(grupo, lunes - timedelta(days=7), lunes)\n            st.rerun()')]),
    ("una semana con SOLO notas no sale en el aviso de copiar",
     RU, [('        return any(R._norm_cell((sem or {}).get(d, {}))["items"]\n'
           '                   or str(R._norm_cell((sem or {}).get(d, {}))["nota"]).strip()\n',
           '        return any(R._norm_cell((sem or {}).get(d, {}))["items"]\n')]),
    # v771 · re-anclada (cambió la forma, no lo que se rompe)
    ("⚠️ «Select all» vuelve al editor de la celda",
     # v725 · re-anclada: el editor es `_editor_celda` (12 espacios menos y `{pref}` en la clave)
     RU, [('key=f"pva{pref}_{_k}",\n                          select_all=False)',
       'key=f"pva{pref}_{_k}")')]),
    # v771 · re-anclada (cambió la forma, no lo que se rompe)
    ("⚠️ el popover de la celda sin generación (se queda abierto)",
     # v725 · re-anclada: el popover lleva además el nombre completo en `help`
     RU, [('_pop = col.popover(et or _v["txt"], key=_clave_celda(_wk, _gp, usuario, d),',
       '_pop = col.popover(et or _v["txt"], key=_clave_celda(_wk, 0, usuario, d),')]),
    # v771 · re-anclada (cambió la forma, no lo que se rompe)
    ("el CSS del color de la celda sin generación (la celda pierde su color)",
     RU, [('key = _clave_celda(_wk, _gp, u["User"], d)',
       'key = _clave_celda(_wk, 0, u["User"], d)')]),
    ("«View the day» no sube la generación",
     # v725 · re-anclada: en `_editor_celda`, 12 espacios menos
     RU, [('"wk": lunes.isoformat()}\n'
           '        st.session_state["_ros_pop_gen"] = _gp + 1     # v551 · se cierra\n',
           '"wk": lunes.isoformat()}\n')]),
    ("«Save» no sube la generación",
     # v725 · re-anclada: en `_editor_celda`, 12 espacios menos
     # v742 · re-anclada: la llamada ahora MIRA su resultado (la forma vieja ya no existe). La misma rotura
     RU, [('p=_pv))\n'
           '            st.session_state["_ros_pop_gen"] = _gp + 1     # v551 · se cierra\n',
           'p=_pv))\n')]),
    ("⚠️ las tarjetas KPI vuelven a ser pasivas (el clic no lleva a ningún sitio)",
     RU, [('            st.session_state["_pnl_ir"] = accion\n', '            pass\n')]),
    # v725 · re-anclada: el Radar es «Needs attention» (`{"atencion": True}`), en una línea
    ("«Shift clashes» lleva a Compliance en vez de al Radar",
     RU, [('else t("overlapping time slots"), theme.ROJO if choques else theme.GRIS_TXT, {"atencion": True}),',
           'else t("overlapping time slots"), theme.ROJO if choques else theme.GRIS_TXT, {"tool": "cumpl"}),')]),
    # v725 · re-anclada: sin la vista «Free» (D1), «Free today» lleva a Assign
    ("«Free today» no lleva a Assign",
     RU, [('theme.VERDE if libres else theme.GRIS_TXT, {"tool": "asignar"}),',
           'theme.VERDE if libres else theme.GRIS_TXT, {"tool": "cumpl"}),')]),
    ("⚠️ las líneas del Radar no abren la ficha",
     RU, [('                    st.session_state["_panel_ficha"] = _u\n',
           '                    pass\n')]),
    ("el Radar vuelve al español (« y »)",
     RU, [('_lbls = " and ".join(', '_lbls = " y ".join(')]),
    ("⚠️ Compliance vuelve a decir «not clocked in yet» de un día pasado",
     RU, [('                    elif fecha < hoy:\n', '                    elif False:\n')]),
    ("⚠️ «Free» y «Assign» vuelven a abrir en el lunes",
     RU, [('    return dias.index(_hk) if _hk in dias else 0\n', '    return 0\n')]),
    # v726 · re-anclada: el catálogo del tablero se RETIRÓ (T2); activar o no vive en los TIPOS de trabajo
    ("los tipos de trabajo vuelven al español («Activo»)",
     "core/jobs_ui.py", [('t("Active (offered in new jobs)")', '"Activo (se ofrece)"')]),
    # v755 · re-anclada: la pantalla la arma `_pantalla` (sección, sub-pestaña y lo abierto); la misma rotura
    ("⚠️ «←» vuelve a apilar solo la sección",
     HU, [('    s, u = _donde(st.session_state.get("_admin_sec", "") if cur is None else cur)\n',
           '    s, u = (st.session_state.get("_admin_sec", "") if cur is None else cur), None\n')]),
    ("`_donde` sin normalizar (primera visita = falso cambio, Atrás que no hace nada)",
     HU, [('    return (cur, sub if sub in _ids else (_ids[0] if _ids else None))',
           '    return (cur, sub)')]),
    # v755 · re-anclada: «←» y «→» vuelven por `_ir_a_pantalla`; la misma rotura
    ("«←» ignora la sub-pestaña al volver",
     HU, [('    st.session_state["_nav_back"] = True       # que _track_history no lo re-apile\n    navegar(sec, sub)',
           '    st.session_state["_nav_back"] = True       # que _track_history no lo re-apile\n    navegar(sec)')]),
    # v755 · re-anclada: la sesión vieja la lee `_antes` (contra la pantalla de AHORA); la misma rotura
    ("una sesión de antes de v551 apila un falso cambio al desplegar",
     HU, [('        prev = (prev, ahora[1] if prev == ahora[0] else None)',
           '        prev = (prev, None)')]),
    ("⚠️ el selector segmentado pierde el resaltado (`data-selected`)",
     TH, [('[class*="st-key-cpxseg_"] [data-testid="stRadioOption"][data-selected="true"] {{\n'
           '  background: #e8eef6 !important;',
           '[class*="st-key-cpxseg_"] [data-testid="stRadioOption"][data-selected="false"] {{\n'
           '  background: #e8eef6 !important;')]),
    ("⚠️ vuelven las bolitas del selector segmentado",
     TH, [(':not([data-testid]) {{\n  display: none !important;',
           ':not([data-testid]) {{\n  display: flex !important;')]),
]

# v725 · re-anclado: ese comentario se fue con la fila de herramientas de antes
CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo",
           RU, [("    # ⚠️ v551 · Copiar PIDE CONFIRMACIÓN (decisión del usuario).",
                 "    # ⚠️ v551 · Copiar PIDE CONFIRMACIÓN (decisión del usuario). (control)")])


def aplica(rel, cambios):
    """Aplica TODOS los cambios o ninguno. Devuelve (ok, bak, p, detalle)."""
    p = os.path.join(RAIZ, rel.replace("/", os.sep))
    bak = io.open(p, encoding="utf-8").read()
    txt = bak
    for viejo, nuevo in cambios:
        if txt.count(viejo) != 1:
            return None, bak, p, "x%d: %s" % (txt.count(viejo), viejo[:50])
        txt = txt.replace(viejo, nuevo, 1)
    io.open(p, "w", encoding="utf-8", newline="").write(txt)
    return True, bak, p, ""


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
