# -*- coding: utf-8 -*-
"""Batería de roturas de v710 (lo validado de los reportes de uso de Codex). ⚠️ Verde de BASE primero (v459) y NO en
paralelo con la suite (v455)."""
__import__("bateria_segura").proteger(__name__, __file__)
import io
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
SCRW = os.path.dirname(os.path.abspath(__file__))
RAIZ = r"C:\Users\diego\P1\survey_app"
ENV = dict(os.environ, PYTHONIOENCODING="utf-8")
G = "verif_v710"
TOPE_S = 300
PU, PD, HO, RU = "core/projects_ui.py", "core/plan_data.py", "core/home_ui.py", "core/roster_ui.py"
OPS = "core/operaciones_ui.py"   # v713 · el Home es «Operations»
CL, CU, EN, SV = "core/claims.py", "core/claims_ui.py", "core/email_notify.py", "core/survey_ui.py"

ROTURAS = [
    ("A1 · un plano sin nada cuenta como «parcial»", PD,
     [('        return "nada"\n    return "parcial" if d.get("faltan") else "completo"',
       '        return "parcial"\n    return "parcial" if d.get("faltan") else "completo"')]),
    ("A1 · las paradas vuelven a `ns or 2`", PU,
     [('            if _pl.get("ns") not in (None, ""):\n', '            if True:\n'),
      ('int(float(_pl.get("ns")))', 'int(float(_pl.get("ns") or 2))')]),
    ("A1 · el encabezado vuelve a «Drawing read» siempre", PU,
     [('            {"exito": st.success, "aviso": st.warning, "error": st.error}[_niv](_txt)',
       '            st.success(t(":material/check_circle: Drawing read — it feeds your **5 technical tools**:"))')]),
    ("A1 · actualizar el plano guarda aunque no se lea nada", PU,
     [('                if _cal != "nada":\n                    # 1) Datos', '                if True:\n                    # 1) Datos')]),
    ("A1 · el aviso de Drive vuelve a `st.info` antes del `st.rerun()`", PU,
     [("                        _sin_drive = True\n", '                        st.info("The PDF could not be filed")\n')]),
    ("A2 · la actividad del día pierde su pedido", PU,
     # v730 · re-anclada: el avance pasa por `_pct` (B2)
     [("""f"{_pct(x['avance'])}% · due today" + _espera(x))""", """f"{_pct(x['avance'])}% · due today")""")]),
    ("A2 · el pedido de la en curso, otra vez solo si va tarde", PU,
     [('''                        + (t(" _(carried over)_") + _dueno(x) if x["tarde"] else "")
                        + _espera(x))''',
       '''                        + (t(" _(carried over)_") + _dueno(x) + _espera(x)
                           if x["tarde"] else ""))''')]),
    ("A2 · el próximo hito sin su nº de Orden", PU,
     [('"faltan": a["inicio"] - hoy, "orden": _or}', '"faltan": a["inicio"] - hoy}')]),
    # v713 · re-ancladas a «Today's crew» del Home «Operations» (`operaciones_ui`); la rotura es la misma
    ("A3 · la persona vuelve a su ficha, no a su día", OPS,
     [('                            _dia_de(eq, p["usuario"])\n',
       '                            _ir("planificacion", "👷 Usuarios", gp_fichasel=p["nombre"])\n')]),
    ("A3 · el día abierto, sin su semana", OPS,
     [('st.session_state["_dia_abierto"] = {"u": usuario, "d": eq["dia"], "wk": eq["lunes"].isoformat()}',
       'st.session_state["_dia_abierto"] = {"u": usuario, "d": eq["dia"], "wk": ""}')]),
    ("A3 · el día abierto sin bloque al que bajar", RU,
     [('            with st.container(key="ros_dia_abierto"):\n                _PU._bajar_a("ros_dia_abierto", "_ros_dia_bajar")\n',
       '            if True:\n')]),
    ("A4 · el pin del Home sin nombre accesible", OPS,                          # v713 · re-anclada
     [('tooltip=_tip, title=p["nombre"],', 'tooltip=_tip,')]),
    ("A5 · certificar con la caché", CL,
     [("    _leer_fresco()                              # v710 · lo que se factura, con la hoja de AHORA\n", "")]),
    ("A5 · la lectura fresca se olvida de las facturas (el depósito)", CL,
     [("        _I._invalidate()\n    except Exception as e:\n        logger.warning(\"claims._leer_fresco",
       "        pass\n    except Exception as e:\n        logger.warning(\"claims._leer_fresco")]),
    ("A5 · «already decided» no refresca", CL,
     [("        # v710 · la pantalla la creía «Proposed»: que deje de creerlo (F-02 de los reportes de uso)\n        _invalidate()\n",
       "        # v710 · la pantalla la creía «Proposed»: que deje de creerlo (F-02 de los reportes de uso)\n")]),
    ("A5 · liberar con la caché", CL,
     [("    _leer_fresco()                              # v710 · lo retenido, con la hoja de AHORA\n", "")]),
    ("A5 · Approve vuelve a repintar solo si salió bien", CU,
     [('''                    ok, msg = CL.decidir_variacion(v.get("ID"), True, _quien, grupo)
                    (flash.exito if ok else flash.error)(msg)
                    st.rerun()''',
       '''                    ok, msg = CL.decidir_variacion(v.get("ID"), True, _quien, grupo)
                    (flash.exito if ok else st.error)(msg)
                    if ok:
                        st.rerun()''')]),
    ("B1 · el aviso del correo desaparece", SV,
     [("        if _EN.configurado():\n", "        if False:\n")]),
    ("B1 · `configurado` con un solo secreto", EN,
     [("        return all(_secrets())", "        return any(_secrets())")]),
    ("B2 · la tarjeta sin el exacto", PU,
     [("""    _tit = f' title="{theme._esc(exacto)}"' if exacto else \"\"""", '    _tit = ""')]),
    ("B2 · la cuenta exacta, sin escapar (LaTeX)", PU,
     # v727 · re-anclada: hay dos frases (con trabajos y sin ellos); ésta es la de sin trabajos
     [('\n                         c=_T.dinero(cp["compras"], 2)', "\n                         c=f\"${cp['compras']:,.2f}\"")]),
    ("B2 · v727 · la cuenta exacta CON trabajos, sin escapar (LaTeX)", PU,
     [('"{tot}.", c=_T.dinero(cp["compras"], 2)', "\"{tot}.\", c=f\"${cp['compras']:,.2f}\"")]),
    ("B2 · la cuenta exacta no sale nunca", PU,
     [("""!= int(f"{cp['total']:.0f}"):""", """== -1:""")]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo", PD,
           [('"""v710 · Cuánto se leyó del plano:', '"""v710 · (control) Cuánto se leyó del plano:')])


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
