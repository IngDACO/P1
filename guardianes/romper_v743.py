# -*- coding: utf-8 -*-
"""Bateria de roturas de v743 (A7 buscar sin acentos, A8 «Show all (n)», A9 céntimos en lo que promete una cifra).
⚠️ Verde de BASE primero (v459) y NO en paralelo con la suite (v455). Con TOPE de tiempo (v522). Cada rotura es una
LISTA de cambios (v526).

⚠️ Las marcadas devuelven lo que vio Codex (13/12): «alamo» sin «Álamo», la 31ª tarea hecha que no se abre, «Invoice
$138» que factura $137.50.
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
G = "verif_v743"
TOPE_S = 420
BU, PU, TU, DL = "core/busqueda.py", "core/projects_ui.py", "core/tareas_ui.py", "core/daily_log_ui.py"
TH, JU, NU = "core/theme.py", "core/jobs_ui.py", "core/necesita_ui.py"


def corre(g=G):
    """True = verde, False = rojo, None = COLGADO (supero el tope)."""
    try:
        r = subprocess.run([sys.executable, os.path.join(SCRW, g + ".py")],
                           cwd=RAIZ, capture_output=True, env=ENV, timeout=TOPE_S)
    except subprocess.TimeoutExpired:
        return None
    return r.returncode == 0


ROTURAS = [
    # ── A7 · la regla ──
    ("⚠️ normalizar deja los acentos («alamo» no encuentra «Álamo», Q07)",
     BU, [('    return "".join(c for c in _s if unicodedata.category(c) != "Mn")', "    return _s")]),
    ("normalizar con `lower` en vez de `casefold` («strasse» no encuentra «Straße»)",
     # v744 · re-anclada: `normalizar` pasa antes por `_TIPOGRAFICA` (el apóstrofo del iPhone). La misma rotura
     BU, [('.translate(_TIPOGRAFICA).casefold())', '.translate(_TIPOGRAFICA).lower())')]),
    ("contiene no recorta lo buscado («  alamo » no encuentra nada)",
     # v782 · RE-ANCLADA (misma rotura): `contiene` parte lo buscado en palabras, y el recorte va en ese `split`
     BU, [("for p in normalizar(q).split())\n", "for p in [normalizar(q)])\n")]),
    ("una búsqueda vacía no encuentra nada",
     BU, [("    return all(p in _donde for p in normalizar(q).split())\n",
           "    return bool(normalizar(q).split()) and all(p in _donde for p in normalizar(q).split())\n")]),
    # ── A7 · los siete ──
    ("⚠️ Contacts vuelve a solo minúsculas",
     "core/clientes_ui.py",
     [('        rows = [r for r in rows if busqueda.contiene(_q, r["disp"], r["ContactName"], r["Phone"], r["Email"])',
       '        rows = [r for r in rows if _q.lower() in " ".join([r["disp"], r["ContactName"], r["Phone"], '
       'r["Email"]]).lower()')]),
    ("Inventory: la caja vuelve a `.strip().lower()`",
     "core/inventory_ui.py", [('placeholder=t("name, serial, brand, location…")).strip()',
                               'placeholder=t("name, serial, brand, location…")).strip().lower()')]),
    ("Files de la obra vuelve a solo minúsculas",
     # v748 · re-anclada: detrás va el nombre de las revisiones anteriores
     PU, [("busqueda.contiene(q, e['nombre'], e['label'], e['resumen'], e['por'], e['por_n'],\n"
           "                                    *e.get(\"antes_nombres\", []))",
           "q.lower() in f\"{e['nombre']} {e['label']} {e['resumen']} {e['por']} {e['por_n']}\".lower()")]),
    ("la cartera de Projects vuelve a solo minúsculas",
     PU, [("if _ql and not busqueda.contiene(_ql, p.get('Name', ''), p.get('Client', ''), _pid):",
           "if _ql and _ql.lower() not in f\"{p.get('Name', '')} {p.get('Client', '')} {_pid}\".lower():")]),
    ("Catalogue vuelve a solo `casefold`",
     "core/catalogo_ui.py",
     [("busqueda.contiene(_q, i.get('Name', ''), i.get('Category', ''), i.get('Description', ''))",
       "_q.strip().casefold() in f\"{i.get('Name','')} {i.get('Category','')} {i.get('Description','')}\".casefold()")]),
    ("Library vuelve a sus siete letras",
     "core/library.py", [("    from core import busqueda\n    return busqueda.normalizar(s)",
                          '    s = str(s or "").lower()\n    for a, b in (("á", "a"), ("é", "e"), ("í", "i"), ("ó", "o"), '
                          '("ú", "u"), ("ñ", "n"), ("ü", "u")):\n        s = s.replace(a, b)\n    return s')]),
    ("el buscador de arriba deja de recortar espacios",
     "core/home_ui.py", [('    return busqueda.normalizar(str(s or "").strip())',
                          '    return busqueda.normalizar(str(s or ""))')]),
    ("`busqueda` importado solo DENTRO de una función (trampa 10)",
     "core/catalogo_ui.py", [("from core import flash\nfrom core import busqueda\n", "from core import flash\n"),
                             ("    if _q.strip():\n        # v743", "    if _q.strip():\n        from core import busqueda\n        # v743")]),
    # ── A8 · To-do ──
    ("⚠️ To-do: «Show all» no enseña ninguna más (la 31ª sigue sin abrirse, RL02)",
     TU, [("            _hv = _h if st.session_state.get(_tk) else _h[:_MAX_HECHAS]\n",
           "            _hv = _h[:_MAX_HECHAS]\n")]),
    ("To-do: sin botón",
     TU, [('            if len(_h) > len(_hv) and st.button(t("Show all ({n})", n=len(_h)),',
           '            if False and st.button(t("Show all ({n})", n=len(_h)),')]),
    ("To-do: el número del botón son las escondidas, no todas («Show all (1)»)",
     TU, [('st.button(t("Show all ({n})", n=len(_h)), key=f"{kp}_td_hechas_todas_{pid}")',
           'st.button(t("Show all ({n})", n=len(_h) - len(_hv)), key=f"{kp}_td_hechas_todas_{pid}")')]),
    ("To-do: el botón no apunta nada en la sesión",
     TU, [("                st.session_state[_tk] = True\n                st.rerun()", "                st.rerun()")]),
    # ── A8 · la misma forma en otros siete sitios ──
    ("⚠️ partes del campo: «Tell the office» solo mira los 10 primeros (el botón de uno de abajo no hace nada)",
     DL, [("    _avisar(pid, grupo, usuario, _vis)\n", "    _avisar(pid, grupo, usuario, _mios[:10])\n")]),
    ("partes del campo: «Read it again» solo mira los 10 primeros",
     DL, [("    _relectura(pid, usuario, _vis)\n", "    _relectura(pid, usuario, _mios[:10])\n")]),
    ("partes del campo: vuelve el pie «…and N older ones.»",
     DL, [('    if len(_mios) > len(_vis) and st.button(t("Show all ({n})", n=len(_mios)), key=f"{key_prefix}_dl_todos_{pid}"):\n'
           '        st.session_state[_tk] = True\n',
           '    if len(_mios) > len(_vis):\n        st.caption(t("…and {n} older ones.", n=len(_mios) - 10))\n'
           '    if False:\n')]),
    ("partes en la oficina: siempre 25",
     DL, [("    _vis = _p if st.session_state.get(_tk) else _p[:25]\n", "    _vis = _p[:25]\n")]),
    ("Profitability → «to invoice»: siempre 12",
     PU, [('_pv = _pend if st.session_state.get("_rent_pdt_todas") else _pend[:12]', "_pv = _pend[:12]")]),
    # v771 · re-anclada (cambió la forma, no lo que se rompe)
    ("Hours → jornadas largas: siempre 10",
     PU, [('for j in (_lg if st.session_state.get("_gh_largas_todas") else _lg[:10]):',
       'for j in _lg[:10]:')]),
    ("los botones de obra de los avisos: siempre 8",
     PU, [("enumerate(items if st.session_state.get(_tk) else items[:8])", "enumerate(items[:8])")]),
    ("Expenses → gastos sin obra: siempre 30",
     PU, [('(_orf if st.session_state.get("_ge_huerf_todas") else _orf[:30])', "_orf[:30]")]),
    ("Locations → Pre-Start del sitio: siempre 10",
     PU, [("(regs if st.session_state.get(_tk) else regs[:10])", "regs[:10]")]),
    # ── A9 ──
    ("⚠️ dinero_justo sin céntimos nunca («Invoice $138» por $137.50)",
     TH, [("    return 0 if abs(v - round(v)) < 0.005 else 2\n", "    return 0\n")]),
    ("dinero_justo con céntimos siempre («$138.00»)",
     TH, [("    return 0 if abs(v - round(v)) < 0.005 else 2\n", "    return 2\n")]),
    ("dinero_justo: `html` al revés (la barra a la vista dentro de HTML)",
     TH, [("    return _importe(valor, dec_justos(valor), simbolo, not html)", "    return _importe(valor, dec_justos(valor), simbolo, html)")]),
    ("⚠️ Jobs: «Invoice {x}» vuelve a redondear",
     JU, [('Invoice {x}", x=T.dinero_justo(_pend)', 'Invoice {x}", x=T.dinero(_pend, 0)')]),
    ("Jobs: «Close and invoice {x}» vuelve a redondear",
     JU, [('Close and invoice {x}", x=T.dinero_justo(F.precio_trabajo(job))',
           'Close and invoice {x}", x=T.dinero(F.precio_trabajo(job), 0)')]),
    ("Jobs: el precio de la ficha vuelve a redondear",
     JU, [('T.dinero_justo(precio) if precio or J.sin_cargo(job) else "—"', 'T.dinero(precio, 0) if precio or J.sin_cargo(job) else "—"')]),
    ("Jobs: la tarifa por persona vuelve a redondear",
     JU, [('T.dinero_justo(x.get("tarifa"), html=True)', 'T.dinero_html(x.get("tarifa"), 0)')]),
    ("el Home: «Close and invoice {x}» vuelve a redondear",
     NU, [('Close and invoice {x}", x=T.dinero_justo(_pr)', 'Close and invoice {x}", x=T.dinero(_pr, 0)')]),
    ("P&L → el contrato por delante: el botón redondea",
     PU, [('f"{T.dinero_justo(_v)}", key=f"pnlcon_{_pid}"', 'f"{T.dinero(_v, 0)}", key=f"pnlcon_{_pid}"')]),
    ("Quotes → vencidas: el botón redondea el total (que la cotización da con céntimos)",
     "core/quotes_ui.py", [("{T.dinero_justo(c.get('Total'))}\",\n                         key=f\"cotvenc_",
                            "{T.dinero(c.get('Total'), 0)}\",\n                         key=f\"cotvenc_")]),
    ("el manual de identidad pierde la pieza",
     "../IDENTIDAD_VISUAL.md", [("| `theme.dinero_justo` | kit |", "| `theme.dinero_entero` | kit |")]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo",
           BU, [('"""¿Está lo buscado en alguno de los textos', '"""(c) ¿Está lo buscado en alguno de los textos')])


def aplica(rel, cambios):
    """Aplica TODOS los cambios o ninguno. Devuelve (ok, bak, p, detalle)."""
    p = os.path.normpath(os.path.join(RAIZ, rel.replace("/", os.sep)))
    bak = io.open(p, encoding="utf-8", newline="").read()
    txt = bak
    for viejo, nuevo in cambios:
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
