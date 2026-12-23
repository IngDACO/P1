# -*- coding: utf-8 -*-
"""Bateria de roturas de v758 (el tracker validado el 14/12, 8ª tanda: la BARRA de dinero de la obra (#58, maqueta D11),
sin GST y dicho (M2), sin total a costo (M3), la columna «Invoiced» de la cartera; y lo visto al medir v757: `_por_oficio`
con «Group» y el historial del MARCO de la app en el Cloud).
⚠️ Verde de BASE primero (v459) y NO en paralelo con la suite (v455). Con TOPE de tiempo (v522). Cada rotura es una
LISTA de cambios (v526).

⚠️ Las marcadas son las que harían daño de verdad: una obra a costo con un «total» que no existe, lo facturado por
delante del trabajo contado como «listo para facturar», una regla de lo ganado distinta de la de `por_certificar`, las
facturas de OTRA obra bajo esta, «Not invoiced» que no lleva a facturar, la cabecera sin la barra, la oferta de oficios
que no sale y un adelante del navegador que se pierde.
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
G = "verif_v758"
TOPE_S = 900
IN = "core/invoices.py"
PU = "core/projects_ui.py"
HU = "core/home_ui.py"


def corre(g=G):
    """True = verde, False = rojo, None = COLGADO (supero el tope)."""
    try:
        r = subprocess.run([sys.executable, os.path.join(SCRW, g + ".py")],
                           cwd=RAIZ, capture_output=True, env=ENV, timeout=TOPE_S)
    except subprocess.TimeoutExpired:
        return None
    return r.returncode == 0


ROTURAS = [
    # ── la regla: lo ganado, el total, el caso ──
    ("⚠️ M3 · una obra a costo vuelve a tener un total", IN,
     [('    return m == "cotizado" or (m == "trabajo" and not rev.get("sin_precio"))', '    return bool(m)')]),
    ("un trabajo SIN precio tiene total", IN,
     [('    return m == "cotizado" or (m == "trabajo" and not rev.get("sin_precio"))',
       '    return m == "cotizado" or m == "trabajo"')]),
    ("⚠️ lo facturado por DELANTE del trabajo cuenta como «listo para facturar»", IN,
     [('    certificable = round(min(pendiente - retenido, max(0.0, ganado - facturado - retenido)), 2)',
       '    certificable = round(pendiente - retenido, 2)')]),
    ("⚠️ la barra lleva su propia regla de lo ganado (diverge de por_certificar)", IN,
     [('    ganado = round(min(ingreso, max(0.0, ganado_de(rev, p, avance))), 2)',
       '    ganado = round(ingreso * avance / 100.0, 2)')]),
    ("⚠️ por_certificar vuelve a su copia de la regla", IN,
     [('        ganado = ganado_de(rev, p, avance)', '        ganado = round(_num(rev["ingreso"]) * avance / 100.0, 2)')]),
    ("la barra pasa del 100 % con lo facturado de más", IN,
     [('        return round(100.0 * min(max(v, 0.0), ingreso) / ingreso, 1) if ingreso > 0 else 0.0',
       '        return round(100.0 * max(v, 0.0) / ingreso, 1) if ingreso > 0 else 0.0')]),
    ("un trabajo sin precio divide por cero", IN,
     [('        return round(100.0 * min(max(v, 0.0), ingreso) / ingreso, 1) if ingreso > 0 else 0.0',
       '        return round(100.0 * min(max(v, 0.0), ingreso) / ingreso, 1)')]),
    ("una cancelada tiene barra", IN,
     [('    if modelo in ("trabajo_obra", "cancelada"):\n        return {}',
       '    if modelo in ("trabajo_obra",):\n        return {}')]),
    ("«Fully invoiced» no sale nunca", IN,
     # v759 · re-anclada: «entera» va ahora DETRÁS del adelantado a costo (un `elif`); la misma rotura
     [('    elif pendiente <= 0.005 and facturado > 0.005:\n        caso = "entera"', '    elif False:\n        caso = "entera"')]),
    ("⚠️ las facturas de la obra incluyen las de OTRAS obras", IN,
     [('            if any(str(ln.get("proyecto_id", "")).strip() == str(pid) for ln in lineas_de(f))]',
       '            if lineas_de(f)]')]),
    # ── la barra en la cabecera ──
    ("⚠️ la cabecera de la obra no pinta la barra", PU,
     [('        _barra_dinero(pid, grupo, prj, _pend_cab)\n', '        pass\n')]),
    ("M2 · la barra no dice «ex GST»", PU,
     [('        _tot = t("Contract {x} ex GST", x=', '        _tot = t("Contract {x}", x=')]),
    ("⚠️ M3 · a costo se pinta como un contrato", PU,
     [('    _cerrado = b["cerrado"]', '    _cerrado = True')]),
    ("la marca de lo hecho desaparece", PU,
     [("                  f'border-left:2px solid #1f2937;\"></i>')", "                  f'\"></i>')")]),
    ("el chip dice otro caso", PU,
     [('    _c, _bg, _fg = _chips[b["caso"]]', '    _c, _bg, _fg = _chips["nada"]')]),
    ("«Invoiced» no abre las facturas de la obra", PU,
     [('        st.session_state[f"_prj_facs_{pid}"] = not _abierto', '        st.session_state[f"_prj_facs_{pid}"] = False')]),
    ("«Invoiced» va encendida sin facturas", PU,
     [('                 width="stretch", disabled=not _facs,', '                 width="stretch", disabled=False,')]),
    ("⚠️ «Not invoiced» no lleva a facturar", PU,
     [('        _ir_a_facturar(pid, grupo)\n        st.rerun()\n    if k3.button(', '        pass\n        st.rerun()\n    if k3.button(')]),
    ("«Not invoiced» se pulsa sin nada que facturar", PU,
     [('                 key=f"cpxkpi_money_pend_{pid}", width="stretch", disabled=not pendiente > 0,',
       '                 key=f"cpxkpi_money_pend_{pid}", width="stretch", disabled=False,')]),
    ("«Work done» lleva a Costs", PU,
     # v759 · re-anclada: `_pp` se lee ahora arriba (con las cuatro cifras), detrás va el botón de Budget; la misma rotura
     [('        st.session_state["_prj_sec_pending"] = "📊 Estado"\n        st.rerun()\n    if k4.button(',
       '        st.session_state["_prj_sec_pending"] = "💰 Costos"\n        st.rerun()\n    if k4.button(')]),
    ("sin presupuesto, «Budget (cost)» no lleva a Data", PU,
     [('"💰 Costos" if _pp > 0 else "✏️ Datos"', '"💰 Costos"')]),
    ("abrir una factura de la tabla no la abre en Finance", PU,
     [('            _IU.abrir(_fsel.get("ID", "")) ', '            pass ')]),
    # ── la cartera ──
    ("⚠️ la columna «Invoiced» sale vacía (no se le pasa lo facturado)", PU,
     [('grupo=grupo, puede_facturar=True, facturados=_facd)', 'grupo=grupo, puede_facturar=True)')]),
    ("«Invoiced» dice 0 % con algo facturado", PU,
     [('    return max(0, min(100, _pct_tabla(100.0 * f / (f + p))))', '    return round(100.0 * f / (f + p))')]),
    ("M2 · «Not invoiced» de la lista no dice ex GST", PU,
     [('t("Not invoiced · ex GST"), format="$%,.0f", width=150,', 't("Not invoiced"), format="$%,.0f", width=150,')]),
    ("M2 · el total de abajo no dice «(ex GST)»", PU,
     [(':material/receipt: **{x}** not invoiced (ex GST) in {n} of the projects shown.',
       ':material/receipt: **{x}** not invoiced in {n} of the projects shown.')]),
    # ── lo visto al medir v757 ──
    ("⚠️ `_por_oficio` vuelve a leer «Grupo» (en producción no ofrece nada)", PU,
     [('        _g = str((P.get_project(pid) or {}).get("Group", ""))', '        _g = str((P.get_project(pid) or {}).get("Grupo", ""))')]),
    ("⚠️ el marco vuelve a apuntar entradas en el Cloud (sin adelante)", HU,
     [('"HP.pushState=function(s,ti,u){return oRepl.call(this,s,ti,u);};}"', '"HP.pushState=HP.pushState;}"')]),
    ("la trampa de v205 apunta con el pushState parcheado (al principio deja de sujetar la app)", HU,
     [('"P.addEventListener(\'popstate\',function(){oPush.call(HP,{c:1},\'\');"',
       '"P.addEventListener(\'popstate\',function(){HP.pushState({c:1},\'\');"')]),
    ("en local el marco también reemplaza", HU,
     [('"var T=window.top;if(T&&T!==P){var oRepl=HP.replaceState;"', '"var T=window.top;if(true){var oRepl=HP.replaceState;"')]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo",
           IN, [('def facturas_de_proyecto(grupo: str, pid: str) -> list:',
                 'def facturas_de_proyecto(grupo: str, pid: str) -> list:  # control')])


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
