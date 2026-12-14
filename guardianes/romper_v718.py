# -*- coding: utf-8 -*-
"""Batería de roturas de v718 (el false car es del ENCARGADO; sin encargado, de todos y con la alerta; «Today» de dos
en dos en el teléfono). ⚠️ Verde de BASE primero (v459) y NO en paralelo con la suite (v455)."""
__import__("bateria_segura").proteger(__name__, __file__)
import io
import os
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
SCRW = os.path.dirname(os.path.abspath(__file__))
RAIZ = r"C:\Users\diego\P1\survey_app"
ENV = dict(os.environ, PYTHONIOENCODING="utf-8")
G = "verif_v718"
TOPE_S = 600
FCF = "core/falsecar.py"
TC = "core/timeclock.py"
CT = "core/chat_tools.py"
FU = "core/falsecar_ui.py"
HU = "core/home_ui.py"
PU = "core/projects_ui.py"
TU = "core/timeclock_ui.py"

ROTURAS = [
    ("⚠️ el checklist se le exige a TODOS (también al ayudante)", FCF,
     [("    return not _enc or not u or u in _enc\n", "    return True\n")]),
    ("⚠️ una obra sin encargado no se lo exige a nadie", FCF,
     [("    return not _enc or not u or u in _enc\n", "    return bool(_enc) and (not u or u in _enc)\n")]),
    ("sin login no se exige (deja de ser estricta)", FCF,
     [("    return not _enc or not u or u in _enc\n", "    return not _enc or u in _enc\n")]),
    ("el login del encargado distingue mayúsculas", FCF,
     [("    _enc = {str(u).strip().lower() for u in encargados(prj)}\n", "    _enc = {str(u) for u in encargados(prj)}\n")]),
    ("⚠️ la salida no mira quién es el encargado", TC,
     [("        if FC.is_configured() and FC.activo(prj, dia) and FC.le_toca(prj, usuario):\n",
       "        if FC.is_configured() and FC.activo(prj, dia):\n")]),
    ("⚠️ la salida mira el NOMBRE, no el login (el encargado sale sin él)", TC,
     [("        if FC.is_configured() and FC.activo(prj, dia) and FC.le_toca(prj, usuario):\n",
       "        if FC.is_configured() and FC.activo(prj, dia) and FC.le_toca(prj, nombre):\n")]),
    ("⚠️ los avisos se lo siguen pidiendo al ayudante", FCF,
     [("    if not activo(prj, clock.today(grupo)) or not le_toca(prj, usuario):\n",
       "    if not activo(prj, clock.today(grupo)):\n")]),
    ("⚠️ un día de solo ayudantes vuelve a ser un día sin registro", FCF,
     [("                and any(le_toca(_per[p][1], u) for u in info[\"usuarios\"])):\n", "                ):\n")]),
    ("el día sin registro exige que TODOS sean encargados", FCF,
     [("                and any(le_toca(_per[p][1], u) for u in info[\"usuarios\"])):\n",
       "                and all(le_toca(_per[p][1], u) for u in info[\"usuarios\"])):\n")]),
    ("la alerta sale también en obras terminadas", FCF,
     [("        if P.es_completada(p) or P.es_cancelada(p) or not tiene(p) or encargados(p):\n",
       "        if P.es_cancelada(p) or not tiene(p) or encargados(p):\n")]),
    ("⚠️ la alerta sale aunque la obra YA tenga encargado", FCF,
     [("        if P.es_completada(p) or P.es_cancelada(p) or not tiene(p) or encargados(p):\n",
       "        if P.es_completada(p) or P.es_cancelada(p) or not tiene(p):\n")]),
    ("el asistente le dice «done» al ayudante (falso)", CT,
     [("    elif FC.activo(prj, clock.today(g)) and not FC.le_toca(prj, u):\n", "    elif False:\n")]),
    ("⚠️ la pantalla le pide firmar al ayudante", FU,
     [("        if _pf and FC.le_toca(prj, usuario):\n", "        if _pf:\n")]),
    ("la pantalla le dice al ayudante que ya está en el registro", FU,
     [("            _tarjeta_hecho(d, pid, firmado=dia == hoy and not _pf)\n",
       "            _tarjeta_hecho(d, pid, firmado=dia == hoy)\n")]),
    ("el nombre del encargado, sin escapar", FU,
     [("x=literal_md(P.head_installers_label(prj, grupo))))\n", "x=P.head_installers_label(prj, grupo)))\n")]),
    ("⚠️ la campana de la oficina sin la alerta", HU,
     [("            for _o in _FC.sin_encargado(grupo):\n", "            for _o in []:\n")]),
    ("el nombre de la obra en la campana, sin escapar", HU,
     [('replace("{p}", _lmd_fc(_o["nombre"])),\n', 'replace("{p}", _o["nombre"]),\n')]),
    ("la alerta lleva a la obra pero no a «Data»", HU,
     [('        st.session_state["_prj_sec_pending"] = "✏️ Datos"\n        st.session_state["_bajar_cpx_prj_sin_enc"] = True\n',
       '        st.session_state["_bajar_cpx_prj_sin_enc"] = True\n')]),
    ("…ni baja a elegir el encargado", HU,
     [('        st.session_state["_bajar_cpx_prj_sin_enc"] = True\n        navegar("proyectos", "📊 Proyectos")\n',
       '        navegar("proyectos", "📊 Proyectos")\n')]),
    ("la ficha avisa también en una obra cerrada", PU,
     [('    if _rol_ok and not (P.es_completada(prj) or P.es_cancelada(prj) or est == "Archived"):\n',
       "    if _rol_ok:\n")]),
    ("«Choose the head installer» no lleva a «Data»", PU,
     [('key=f"prj_enc_{pid}", type="tertiary"):\n            st.session_state["_prj_sec_pending"] = "✏️ Datos"\n',
       'key=f"prj_enc_{pid}", type="tertiary"):\n            st.session_state["_prj_sec_pending"] = "📊 Estado"\n')]),
    ("en Data se baja con «nearest» (el formulario queda bajo el borde)", PU,
     [('_bajar_a("cpx_prj_sin_enc", "_bajar_cpx_prj_sin_enc", bloque="start")',
       '_bajar_a("cpx_prj_sin_enc", "_bajar_cpx_prj_sin_enc")')]),
    ("⚠️ crear una obra con false car sin encargado se BLOQUEA (el usuario dijo que no)", PU,
     [('                              "has to sign the daily false car check, and the bell keeps reminding the office."))\n',
       '                              "has to sign the daily false car check, and the bell keeps reminding the office."))\n'
       '                return\n')]),
    ("al crear, el aviso bajo «Head installer/s» no sale", PU,
     [("            if st.session_state.get(_clave_fc(key)):\n                c1.caption(",
       "            if False:\n                c1.caption(")]),
    ("⚠️ «Today» vuelve a apilarse en el teléfono", TU,
     [("@container (max-width:280px){{.st-key-tc_figs", "@container (max-width:340px){{.st-key-tc_figs")]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo", FCF,
           [("def le_toca(prj, usuario: str = \"\") -> bool:\n",
             "# (control) comentario inocuo\ndef le_toca(prj, usuario: str = \"\") -> bool:\n")])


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
