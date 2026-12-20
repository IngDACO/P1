# -*- coding: utf-8 -*-
"""Bateria de roturas de v755 (el tracker validado el 14/12, 5ª tanda: la navegación — «←» vuelve a lo abierto (#42),
«→» (#2/D12), las migas (#5) — y RAIL del código del riel en Plumb con el PDF subido a mano).
⚠️ Verde de BASE primero (v459) y NO en paralelo con la suite (v455). Con TOPE de tiempo (v522). Cada rotura es una
LISTA de cambios (v526).

⚠️ Las marcadas son las que harían daño de verdad: un «←» que rebota o vuelve a otra cosa, un «→» que lleva a una
pantalla vieja tras navegar, una ficha de Users que se reabre sola, una miga que enseña el login o el dato de OTRA
empresa, y un RAIL del plano anterior (o 0 sin avisar) en Plumb.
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
G = "verif_v755"
TOPE_S = 900
HU = "core/home_ui.py"
AU = "core/auth_ui.py"
APP = "app.py"
PLA = "core/plan_ui.py"
PLU = "core/plumb_ui.py"


def corre(g=G):
    """True = verde, False = rojo, None = COLGADO (supero el tope)."""
    try:
        r = subprocess.run([sys.executable, os.path.join(SCRW, g + ".py")],
                           cwd=RAIZ, capture_output=True, env=ENV, timeout=TOPE_S)
    except subprocess.TimeoutExpired:
        return None
    return r.returncode == 0


ROTURAS = [
    # ── #42 el historial con lo abierto ──
    ("⚠️ la pasada de un salto se re-apila (el «←» rebota)", HU,
     [('    if prev is not None and prev != ahora and not salto:\n',
       '    if prev is not None and prev != ahora:\n')]),
    ("la marca del salto no se gasta (se come la navegación siguiente)", HU,
     [('    salto = st.session_state.pop("_nav_back", False)',
       '    salto = st.session_state.get("_nav_back", False)')]),
    ("⚠️ la pantalla no guarda lo abierto («←» vuelve a la lista, no a la obra)", HU,
     [('    return (s, u, _abiertos())\n',
       '    return (s, u, ())\n')]),
    ("la foto de Library entra en el historial (su «←» es otro, v629)", HU,
     [('_RE_ABIERTO.match(k) and k not in _FUERA_DEL_HISTORIAL and v),',
       '_RE_ABIERTO.match(k) and v),')]),
    ("⚠️ volver no cierra lo que la pantalla de antes no tenía abierto", HU,
     [('        if k not in nuevos:\n            _cerrar(k)\n',
       '        if k not in nuevos:\n            pass\n')]),
    ("⚠️ cerrar la ficha de Users no suelta su tabla (la vuelve a abrir)", HU,
     [('    if st.session_state.pop(clave, None):\n        _soltar_si_hace_falta(clave)\n',
       '    st.session_state.pop(clave, None)\n')]),
    ("soltar la tabla no cambia su generación (el navegador conserva la selección, trampa 31)", HU,
     [('    st.session_state["_gen_" + prefijo] = int(st.session_state.get("_gen_" + prefijo, 0) or 0) + 1\n',
       '')]),
    ("⚠️ una sesión de antes de v755 apila un falso cambio al desplegar", HU,
     [('ahora[2] if tuple(prev) == tuple(ahora[:2]) else ()', '()')]),
    ("el historial sin su tope de 20", HU,
     [('            hist.append(_compacta(prev))\n        del hist[:-20]\n',
       '            hist.append(_compacta(prev))\n        del hist[:-200]\n')]),
    ("⚠️ un salto no marca la pasada (el «←» se re-apila)", HU,
     [('    st.session_state["_nav_back"] = True       # que _track_history no lo re-apile\n    navegar(sec, sub)',
       '    navegar(sec, sub)')]),
    ("«←» no salta las entradas iguales a donde estás (un clic que no hace nada)", HU,
     [('    while hist and _completa(hist[-1]) == ahora:     # una entrada igual a donde estás: un «←» que no haría nada\n'
       '        hist.pop()\n',
       '')]),
    ("⚠️ app.py ya no apunta la pantalla al final de la pasada", APP,
     [('_home.anotar_pantalla()\n', 'pass\n')]),
    ("las fichas de Users ya no son «lo abierto» de su sub-pestaña", HU,
     [('                   ("planificacion", "👷 Usuarios"): "_gu_open",\n', '')]),
    ("el menú cierra la ficha de Users sin soltar su tabla", HU,
     [('                                _soltar_si_hace_falta(_ab)     # v755 · Users: su tabla conserva la selección\n',
       '')]),
    ("⚠️ la tabla de Users sin la generación en su clave", AU,
     # v756 · re-anclada: la clave va en `_clave_gu` (la usa también el callback de #10); la misma rotura
     [('_clave_gu = f"gu_tbl_{_filtro or \'todos\'}" + (f"_{_gen_gu}" if _gen_gu else "")',
       '_clave_gu = f"gu_tbl_{_filtro or \'todos\'}"')]),
    # ── #2/D12 «→» ──
    ("⚠️ «←» no guarda la pantalla para «→»", HU,
     [('        fwd.append(_compacta(ahora))\n', '')]),
    ("«→» no devuelve al historial lo que dejó", HU,
     [('        if not hist or _completa(hist[-1]) != ahora:\n            hist.append(_compacta(ahora))\n'
       '        del hist[:-20]\n        _ir_a_pantalla(_e)',
       '        del hist[:-20]\n        _ir_a_pantalla(_e)')]),
    ("⚠️ ir a una pantalla NUEVA no vacía el «→» (llevaría a una vieja)", HU,
     [('        del hist[:-20]\n        st.session_state.pop("_nav_fwd", None)\n',
       '        del hist[:-20]\n')]),
    ("⚠️ «→» se ofrece en la pasada de una pantalla nueva", HU,
     [('    return bool(st.session_state.get("_nav_fwd")) and not _cambia_ahora()',
       '    return bool(st.session_state.get("_nav_fwd"))')]),
    ("«→» desaparece en la pasada de un «←» (cuenta el salto como pantalla nueva)", HU,
     [('    if st.session_state.get("_nav_back"):\n        return False\n    ahora = _pantalla()\n',
       '    ahora = _pantalla()\n')]),
    ("la primera navegación deja «←» apagado hasta el clic siguiente", HU,
     [('    if _cambia_ahora():         # v755 · la pantalla de antes se apunta al final de ESTA pasada\n'
       '        return True\n',
       '')]),
    ("no hay botón «→»", HU,
     [('        if puede_adelante() and _fl.button("→"', '        if False and _fl.button("→"')]),
    ("con «→», la columna de las flechas no se ensancha en el escritorio", HU,
     [('        # v755 · con «→» al lado, la columna de las flechas es de dos botones (44 + 8 + 44)\n'
       '        ".st-key-cpxtop [data-testid=\'stColumn\']:nth-child(1):has(.st-key-nav_fwd_btn){flex:0 0 96px !important;"\n'
       '        "min-width:96px !important;}"\n',
       '        # v755 · con «→» al lado, la columna de las flechas es de dos botones (44 + 8 + 44)\n')]),
    # ── #5 las migas ──
    ("⚠️ la miga de una persona enseña su LOGIN", HU,
     [('            return str(u.get("Name") or "").strip() if u and tenant.puede_ver(u.get("Group")) else ""',
       '            return v if u and tenant.puede_ver(u.get("Group")) else ""')]),
    ("⚠️ la miga nombra a una persona de OTRA empresa", HU,
     [('            return str(u.get("Name") or "").strip() if u and tenant.puede_ver(u.get("Group")) else ""',
       '            return str(u.get("Name") or "").strip() if u else ""')]),
    ("⚠️ la miga da el número de una factura de OTRA empresa", HU,
     [('            return t("No. {n}", n=n) if f and n and tenant.puede_ver(f.get("Group")) else ""',
       '            return t("No. {n}", n=n) if f and n else ""')]),
    ("la sección cierra solo lo de su primera sub-pestaña", HU,
     [('on_click=_cerrar_y_ir, args=(seccion, primera, True))', 'on_click=_cerrar_y_ir, args=(seccion, primera, False))')]),
    ("la miga no lleva a ningún sitio (cierra y se queda)", HU,
     [('        _cerrar(k)\n    st.session_state["_admin_nav_pending"] = (seccion, sub)\n', '        _cerrar(k)\n')]),
    ("«Projects › Projects» (la sub-pestaña se repite)", HU,
     [('        if _sin_icono(disp) != _sin_icono(titulo):\n', '        if True:\n')]),
    ("con algo abierto, la sub-pestaña es texto (no se puede cerrar)", HU,
     [('            if _ab:\n                st.button(disp, key="crumb_sub"', '            if False:\n                st.button(disp, key="crumb_sub"')]),
    ("el nombre de la miga sin escapar (un «*» de la hoja pone negrita)", HU,
     [('            st.markdown(literal_md(_nombre), width="content")', '            st.markdown(_nombre, width="content")')]),
    # ── Plumb: RAIL del código del riel con el PDF subido a mano ──
    ("⚠️ un riel del catálogo no pone RAIL", PLU,
     [('                st.session_state["plb_rail"] = float(_ra)\n', '                pass\n')]),
    ("⚠️ un riel FUERA del catálogo deja el RAIL del plano de antes", PLU,
     [('                st.session_state["plb_rail"] = 0.0       # la del plano de antes no es la de este riel\n',
       '                pass\n')]),
    ("el riel fuera del catálogo no se avisa", PLU,
     [('            if _rc and not _ra:\n', '            if False:\n')]),
    ("el aviso vuelve a decir «RAIL comes from the rail code»", PLU,
     [('"LengthTemplate; the BSR is measured per lift."', '"LengthTemplate; RAIL comes from the rail code; the BSR is measured per lift."')]),
    ("el riel no se busca en el catálogo", PLA,
     [('        info = rails.get_rail(code) if rails.is_configured() else None\n', '        info = None\n')]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo",
           HU, [('_SOLTAR_AL_CERRAR = {"_gu_open": "gu_tbl"}', '_SOLTAR_AL_CERRAR = {"_gu_open": "gu_tbl"}  # control')])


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
