# -*- coding: utf-8 -*-
"""Bateria de roturas de v744 (B1, B2, B3, B5, B6 y B7 de la validación de Codex del 13/12, y lo visto al medir v743).
⚠️ Verde de BASE primero (v459) y NO en paralelo con la suite (v455). Con TOPE de tiempo (v522). Cada rotura es una
LISTA de cambios (v526).

⚠️ Las marcadas devuelven lo que vio Codex: reabrir una tarea sin rastro (R07), la solicitud recién enviada debajo de
otra (S04), «Reject» de un toque (S05–S08), «Clients» bajo el menú «Contacts» (Q01), las etiquetas pegadas con la
categoría vieja y nadie que diga quién ve cada archivo. Y lo visto al medir v743: «o’brien» sin «O'Brien» y «$0.00».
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
G = "verif_v744"
TOPE_S = 420
TA, TU, CT = "core/tareas.py", "core/tareas_ui.py", "core/chat_tools.py"
AU, NU, CL = "core/ausencias_ui.py", "core/necesita_ui.py", "core/clientes_ui.py"
IU, AL, PU = "core/inventory_ui.py", "core/asset_label_pdf.py", "core/projects_ui.py"
BU, JU = "core/busqueda.py", "core/jobs_ui.py"


def corre(g=G):
    """True = verde, False = rojo, None = COLGADO (supero el tope)."""
    try:
        r = subprocess.run([sys.executable, os.path.join(SCRW, g + ".py")],
                           cwd=RAIZ, capture_output=True, env=ENV, timeout=TOPE_S)
    except subprocess.TimeoutExpired:
        return None
    return r.returncode == 0


ROTURAS = [
    # ── B1 · reabrir deja rastro ──
    ("⚠️ reabrir no deja nada en el hilo de la tarea (R07)",
     TA, [("    if not hecho:\n        # ⚠️ v744 · B1 (R07 de Codex)", "    if False:\n        # ⚠️ v744 · B1 (R07 de Codex)")]),
    ("el comentario, de quien la HIZO y no de quien la reabre",
     # v767 · re-anclada: la nota de reabrir pasa `unico=False` (AA08); la misma rotura
     TA, [('comentar(tid, pid, r.get("Group"), texto_reabierta(r), quien, unico=False)',
           'comentar(tid, pid, r.get("Group"), texto_reabierta(r), r.get("DoneBy"), unico=False)')]),
    ("⚠️ si el comentario falla, se calla",
     TA, [("        if not okc:\n            return True, t(\"Reopened, but",
           "        if False:\n            return True, t(\"Reopened, but")]),
    ("si el comentario falla, dice que NO se reabrió (y sí se reabrió)",
     TA, [('            return True, t("Reopened, but the note', '            return False, t("Reopened, but the note')]),
    ("el comentario con el login, no el nombre",
     TA, [("        _n = auth.etiqueta_usuarios(auth.list_users()).get(_por, _por)\n", "        _n = _por\n")]),
    ("el comentario sin cuándo la había hecho",
     TA, [('(" on " + _f) if _f else ""', '""')]),
    ("la pantalla no avisa si se reabrió sin su nota",
     TU, [("            elif r:\n                flash.aviso(r)", "            elif False:\n                flash.aviso(r)")]),
    ("el asistente no devuelve la advertencia",
     CT, [(', **({"warning": str(r)} if r else {})}', "}")]),
    # ── B2 · la recién enviada, la primera ──
    ("⚠️ la recién enviada no sube (S04: debajo de una cancelada del 16/12)",
     AU, [('        mias = sorted(mias, key=lambda r: str(r.get("ID")) != _rec)', "        mias = mias")]),
    ("sin «Just sent»",
     AU, [('            st.markdown(_T.chip(t("Just sent"), _T.AZUL), unsafe_allow_html=True)', "            pass")]),
    ("⚠️ la tarjeta sin su ID",
     AU, [('        st.markdown(f"`{aid}` · " + _linea(r))', "        st.markdown(_linea(r))")]),
    ("la marca no se olvida al venir de otra pantalla",
     AU, [('    if _ant is not None and _ant[0] != _H._donde(st.session_state.get("_admin_sec", "")):',
           "    if False:")]),
    ("al enviar no se apunta cuál es",
     AU, [('                st.session_state["_aus_recien"] = str(res)', "                pass")]),
    ("al enviar no se quita el filtro que la taparía",
     AU, [('                st.session_state.pop("_aus_mia_filtro", None)       # …y que se vea', "                pass")]),
    ("la bandeja de la oficina sin el ID",
     # v785 · re-anclada: una línea por solicitud, el ID en la segunda
     AU, [('pie = [(" · ".join(x for x in (aid, str(r.get("Reason", "")).strip()) if x), "")]',
           'pie = [(str(r.get("Reason", "")).strip(), "")]')]),
    # ── B7 · rechazar con confirmación ──
    ("⚠️ Absences: «Reject» vuelve a ser un toque (S05–S08)",
     AU, [('            ss["_aus_rechazar"] = aid\n',                 # v785 · re-anclada
           '            ss["_aus_accion"] = {"aid": aid, "aprobar": False, "nota": nota}\n')]),
    ("Absences: Approve no quita una pregunta de rechazo a medias",
     AU, [('            ss.pop("_aus_rechazar", None)\n            ss["_aus_accion"] = {"aid": aid, "aprobar": True',      # v785 · re-anclada
           '            ss["_aus_accion"] = {"aid": aid, "aprobar": True')]),
    ("⚠️ el Home: «Reject» vuelve a ser un toque",
     NU, [('            st.session_state["_nec_rechazar"] = _aid\n            st.rerun()',
           '            _pedir(a="ausencia", id=_aid, aprobar=False, nota=nota)')]),
    ("el Home: «Yes, reject» aprueba",
     NU, [("id=_aid, aprobar=False, nota=nota)", "id=_aid, aprobar=True, nota=nota)")]),
    ("el Home: «Back» no vuelve",
     NU, [('    if b.button(t("Back"), key=f"{k}_noatras", width="stretch"):\n        st.session_state.pop("_nec_rechazar", None)',
           '    if b.button(t("Back"), key=f"{k}_noatras", width="stretch"):\n        pass')]),
    ("la pregunta no dice la nota que va a leer",
     AU, [('    _n = str(nota or "").strip()\n', '    _n = ""\n')]),
    ("la pregunta sin escapar el texto de la persona",
     AU, [('t("They will see your note: «{n}».", n=literal_md(_n))', 't("They will see your note: «{n}».", n=_n)')]),
    # ── B3 ──
    ("⚠️ Contacts vuelve a decir «Clients» (Q01)",
     CL, [('t("## :material/contacts: Contacts")', 't("## :material/contacts: Clients")')]),
    # ── B5 · las etiquetas nuevas ──
    # v768 · A17 (AHL02): re-anclada: las etiquetas son de TODOS los movidos (`_todos`: los del corte y los de ahora); la misma rotura
    ("⚠️ al retirar una categoría no se apuntan los activos movidos",
     IU, [('                    st.session_state["_inv_cat_etiq"] = {"ids": _todos, "cat": _dest}',
           '                    pass')]),
    ("el aviso se pinta tras el `return` de «sin categorías propias»",
     IU, [('        if st.session_state.get("_inv_cat_etiq"):\n            _etiquetas_nuevas(grupo, st.session_state["_inv_cat_etiq"])\n',
           ""),
          ('        _quitar = st.selectbox(t("Remove one of your categories")',
           '        if st.session_state.get("_inv_cat_etiq"):\n            _etiquetas_nuevas(grupo, st.session_state["_inv_cat_etiq"])\n'
           '        _quitar = st.selectbox(t("Remove one of your categories")')]),
    ("las de BAJA también cuentan",
     IU, [('            if a and str(a.get("Active", "SI")).upper() not in ("NO", "FALSE", "0")]', "            if a]")]),
    ("el PDF se rehace en cada pasada",
     IU, [('        if "pdf" not in et:\n', "        if True:\n")]),
    ("«Done» no quita el aviso",
     IU, [('        if c2.button(t("Done"), key="inv_cat_etiq_fuera", type="tertiary"):\n            st.session_state.pop("_inv_cat_etiq", None)',
           '        if c2.button(t("Done"), key="inv_cat_etiq_fuera", type="tertiary"):\n            pass')]),
    ("⚠️ el PDF solo lleva la PRIMERA etiqueta",
     AL, [("        _t.append(_tarjeta(activo, qr_png, grupo_nombre))", "        _t = _t or [_tarjeta(activo, qr_png, grupo_nombre)]")]),
    ("la etiqueta de uno pierde la empresa (al partirla en piezas)",
     AL, [("    if grupo_nombre:\n        lineas.append(Spacer(1, 4))", "    if False:\n        lineas.append(Spacer(1, 4))")]),
    # ── B6 · quién ve cada archivo ──
    ("⚠️ todo «Visible to field»",
     PU, [('    return t("Visible to field") if str(tipo) in _CAMPO_VER else t("Office only")',
           '    return t("Visible to field")')]),
    ("al subir no se dice quién lo verá",
     PU, [('            st.caption((":material/visibility: " if tipo in _CAMPO_VER else ":material/lock: ") + _quien_ve(tipo))',
           "            pass")]),
    ("la lista sin «Who sees it»",
     PU, [('            **({} if es_campo else {"Who sees it": _quien_ve(e["tipo"])}),\n', "")]),
    # ── visto al medir v743 ──
    ("⚠️ el apóstrofo tipográfico vuelve a no casar («o’brien» sin «O'Brien»)",
     BU, [(".translate(_TIPOGRAFICA)", "")]),
    ("sin los guiones largos",
     BU, [(r'"\u2013": "-", "\u2014": "-", ', "")]),
    ("sin el espacio que no parte",
     BU, [(r'    "\u00a0": " ", ', "    ")]),
    ("⚠️ Jobs: «Purchases» vuelve a «$0.00»",
     JU, [('T.section(t("Purchases"), T.dinero_justo(c["compras"])', 'T.section(t("Purchases"), T.dinero(c["compras"], 2)')]),
    ("Jobs: el coste por persona vuelve a dos decimales fijos",
     JU, [('T.dinero_justo(x.get("costo"), html=True))', 'T.dinero_html(x.get("costo"), 2))')]),
    ("Jobs: «It cost … so far» vuelve a dos decimales fijos",
     JU, [("c=T.dinero_justo(_c)))", "c=T.dinero(_c, 2)))")]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo",
           TA, [('"""v744 · B1 · El comentario al reabrir:', '"""(c) v744 · B1 · El comentario al reabrir:')])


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
