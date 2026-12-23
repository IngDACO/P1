# -*- coding: utf-8 -*-
"""Batería de roturas de v713 (el Home de la oficina es «Operations»). ⚠️ Verde de BASE primero (v459) y NO en paralelo
con la suite (v455). Cada rotura es una regla del Home: las nuevas y las que venían del Home de v303-v712."""
__import__("bateria_segura").proteger(__name__, __file__)
import io
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
SCRW = os.path.dirname(os.path.abspath(__file__))
RAIZ = r"C:\Users\diego\P1\survey_app"
ENV = dict(os.environ, PYTHONIOENCODING="utf-8")
G = "verif_v713"
TOPE_S = 420
HO, HU = "core/operaciones_ui.py", "core/home_ui.py"

ROTURAS = [
    ("⚠️ Home vuelve a pintar otra cosa (no llama a «Operations»)", HU,
     [("    from core import operaciones_ui\n    operaciones_ui.render(grupo)\n",
       "    from core import operaciones_ui\n    st.write(grupo)\n")]),
    ("⚠️ v647 · la lectura de la IA, ANTES de lo demás", HO,
     [("    lectura = _resumen(grupo, d)\n",
       "    lectura = _resumen(grupo, d)\n    if lectura is not None:\n        with lectura:\n"
       "            PU.lectura_ia(grupo)\n        lectura = None\n")]),
    ("el desplegable de la lectura, sin clave (trampa 35)", HO,
     [(', width="stretch", key="ops_lectura")', ', width="stretch")')]),
    ("⚠️ v667 · una obra en pausa vuelve a contar como activa", HO,
     [("        proys = [p for p in P.list_projects(grupo) if P.es_activa(p)]\n",
       "        proys = [p for p in P.list_projects(grupo)]\n")]),
    ("v544 · vuelve «18.0d behind»", HO,
     [('"retraso": int(round(delays.get(pid, 0) or 0))', '"retraso": delays.get(pid, 0) or 0')]),
    ("v544 · vuelve «pendings»", HO,
     [(':red[**{u} urgent**] · {n} pending"', ':red[**{u} urgent**] · {n} pendings"')]),
    ("v697 · adelantada y atrasada dicen lo mismo", HO,
     [('        return VERDE_TX, f"+{f[\'adelanto\']}", t("{n}d ahead", n=f["adelanto"])\n',
       '        return VERDE_TX, f"+{f[\'adelanto\']}", t("{n}d behind", n=f["adelanto"])\n')]),
    ("⚠️ v558 · «Behind» abre la cartera SIN filtrar", HO,
     [('        _ir("proyectos", "📊 Proyectos", _cart_pending={"filtro": "🔴 Retraso"})\n',
       '        _ir("proyectos", "📊 Proyectos")\n')]),
    ("v558 · «Overdue» abre la cartera sin ESAS obras", HO,
     [('_cart_pending={"solo": {"motivo": etq, "ids": list(dict.fromkeys(str(x.get("id", "")) for x in _lst))}})',
       '_cart_pending={"solo": {"motivo": etq, "ids": []}})')]),
    ("v561 · la credencial del resumen, con el login (sin el nombre)", HO,
     [("for c, _n in zip(_c, PU._nombres_de([c[\"usuario\"] for c in _c], grupo)))",
       "for c, _n in zip(_c, [c[\"usuario\"] for c in _c]))")]),
    ("⚠️ v544 · «Hours, last 7 days» abre Hours en otro periodo", HO,
     [('_gh_per_pending="Week")', '_gh_per_pending="Todo")')]),
    ("«Hours, last 7 days» cuenta 8 días (v577)", HO,
     [("TC.group_hours(grupo, days=6)", "TC.group_hours(grupo, days=7)")]),
    ("una fila de la tabla abre otra cosa que su obra", HO,
     [('    st.session_state["_prjsel_pending"] = str(pid)\n    PU._ir_a("proyectos", "📊 Proyectos")\n',
       '    PU._ir_a("proyectos", "📊 Proyectos")\n')]),
    ("⚠️ v544 · el mapa sin generación en la clave (el MISMO pin no se reabre)", HO,
     [("key=f\"ops_map_{st.session_state.get('_ops_map_gen', 0)}\"", 'key="ops_map"')]),
    ("un mapa sin clic NO olvida el último pin (volver al Home)", HO,
     [('    if not clk:\n        st.session_state.pop("_ops_map_click", None)\n        return\n',
       '    if not clk:\n        return\n')]),
    ("dos obras del mismo edificio, dos pines que se pisan", HO,
     [("abs(s[0][\"plat\"] - p[\"plat\"]) < 0.005 and abs(s[0][\"plng\"] - p[\"plng\"]) < 0.005",
       "abs(s[0][\"plat\"] - p[\"plat\"]) < 0.00001 and abs(s[0][\"plng\"] - p[\"plng\"]) < 0.00001")]),
    ("v710 · el pin sin nombre accesible", HO,
     [('tooltip=_tip, title=p["nombre"],', "tooltip=_tip,")]),
    ("v422 · el nombre de la obra de hoy, sin las internas", HO,
     # v726 · re-anclada: la llamada pide ahora también los trabajos y va en dos líneas
     [("P.list_projects(grupo, incluir_archivados=True, incluir_internos=True,\n",
       "P.list_projects(grupo, incluir_archivados=True,\n")]),
    ("⚠️ v710 · la persona ya no baja hasta su día", HO,
     [('    st.session_state["_ros_dia_bajar"] = True\n', "")]),
    ("la persona abre el día de OTRA semana", HO,
     [('"d": eq["dia"], "wk": eq["lunes"].isoformat()}', '"d": eq["dia"], "wk": ""}')]),
    ("«Behind and nobody» ya no planifica la obra (v666)", HO,
     [("on_click=PU._planificar_obra, args=(f[\"pid\"],))", ")")]),
    ("«Behind and nobody» cuenta también las que tienen gente", HO,
     [('if f["retraso"] and f["pid"] not in con_gente]', 'if f["retraso"]]')]),
    ("el doble turno no se dice", HO,
     [('                "doble": doble, "doble_aviso"', '                "doble": "", "doble_aviso"')]),
    ("la credencial vencida no se dice en la persona", HO,
     [('"aviso": f"{c[\'tipo\']} {plazo(c[\'dias\'])}" if c else ""', '"aviso": ""')]),
    # v740 · re-anclada: la regla salió de `crew._persona` a `estado_hoy` (la comparte Day route); la misma rotura
    ("quien fichó en la obra sale como «not clocked in»", HO,
     [('    if u in en_obra and str(en_obra[u].get("proyecto_id", "")) == str(pid):\n',
       '    if False:\n')]),
    ("⚠️ v711 · vuelve «Today is sun»", HO,
     [('the Board when it is needed.", d=t(DIAS[eq["hoy"].weekday()])))',
       'the Board when it is needed.", d=DIAS[eq["hoy"].weekday()][:3].lower()))')]),
    ("⚠️ v309 · el dinero sin escapar (dos $ = LaTeX)", HO,
     [('        out.append({"slug": "vencido", "valor": T.dinero(vv, 0),',
       '        out.append({"slug": "vencido", "valor": f"${vv:,.0f}",')]),
    ("«Next 7 days» se calla lo que debe acabar", HO,
     [("            elif 0 < pct < 100 and ff and hoy <= ff <= lim:\n", "            elif False:\n")]),
    # v733 · re-anclada: el verbo de las alarmas es «Resolve» y va en la línea de su frase; la misma rotura
    ("«Needs you today» pone lo ámbar antes que lo rojo", HO,
     [('field alarms open"), t("Resolve"), "rojo",\n          [(t("{j} · {n} open", j=a["nombre"], n=a["n"])',
       'field alarms open"), t("Resolve"), "ambar",\n          [(t("{j} · {n} open", j=a["nombre"], n=a["n"])'),
      ("    return out, limpio, sin_ver\n", "    return sorted(out, key=lambda x: x[\"tono\"] != \"ambar\"), limpio, sin_ver\n")]),
    ("v584 · la fecha del near miss vuelve a ISO", HO,
     [("{corto(x['proyecto'])} · {dmy(x['fecha'])}", "{corto(x['proyecto'])} · {str(x['fecha'])[:10]}")]),
    ("quien fichó hoy y ya cerró sale como «not clocked in»", HO,
     [('str(r.get("Clock In", "")).startswith(hoy_s)}', 'str(r.get("Clock In", "")).startswith("x")}')]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo", HO,
           [("def _pl(n, uno, varios) -> str:\n", "# (control) comentario inocuo\ndef _pl(n, uno, varios) -> str:\n")])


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
