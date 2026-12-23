# -*- coding: utf-8 -*-
"""Batería de roturas de v771 (3ª de la auditoría del 22/12/2026: cada control es de lo suyo, no de su puesto en la lista).
⚠️ Verde de BASE primero (v459). Cada rotura es una LISTA de cambios (v526).

⚠️ Las marcadas son las que harían daño de verdad: una alarma resuelta con la nota de otra, un cobro en la factura de otro cliente, el
lunes borrado al planificar el sábado, alguien fuera de su obra sin que nadie lo quitara, la L de un ascensor en el corte de otro.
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
G = "verif_v771"
TOPE_S = 900
ED, NU, RO, RU, PJ = "core/edicion.py", "core/necesita_ui.py", "core/roster.py", "core/roster_ui.py", "core/projects.py"
PU, LU, AS, PL, RC = "core/projects_ui.py", "core/location_ui.py", "core/ascensores.py", "core/plan_ui.py", "core/rail_cut_ui.py"
BE, PB, WA, WU, CO = "core/belting_ui.py", "core/plumb_ui.py", "core/whatsapp.py", "core/whatsapp_ui.py", "core/contable_ui.py"
PY, QU, BL = "core/payroll_ui.py", "core/quotes_ui.py", "core/belting.py"
AUU, TCU, AUT = "core/auth_ui.py", "core/timeclock_ui.py", "core/auth.py"
_RED = os.environ.get("COPEX_RED", "")
INTENTOS = []        # lo que el arnés paró en la ÚLTIMA pasada («host MÉTODO»), para decir QUÉ rotura abre el camino


def _tam_red():
    try:
        return os.path.getsize(_RED) if _RED else 0
    except OSError:
        return 0


def _intentos(desde):
    if not _RED:
        return []
    try:
        with open(_RED, "rb") as f:
            f.seek(desde)
            texto = f.read().decode("utf-8", "replace")
    except OSError:
        return []
    return [l.strip() for l in texto.splitlines() if l.rstrip().endswith("BLOQUEADA")]


def corre(g=G):
    """True = verde, False = rojo, None = COLGADO (supero el tope). En `INTENTOS`, lo que el arnés paró en ella."""
    desde = _tam_red()
    try:
        r = subprocess.run([sys.executable, os.path.join(SCRW, g + ".py")],
                           cwd=RAIZ, capture_output=True, env=ENV, timeout=TOPE_S)
    except subprocess.TimeoutExpired:
        INTENTOS[:] = _intentos(desde)
        return None
    INTENTOS[:] = _intentos(desde)
    return r.returncode == 0


def di_intentos():
    if INTENTOS:
        print("           ↳ el arnés paró %d intento(s) de escribir: %s" % (len(INTENTOS), "; ".join(sorted(set(INTENTOS)))))


ROTURAS = [
    ('dos IDs distintos con la misma clave («ana b» y «ana-b»)', ED,
     [('return limpio if limpio == x else f"{limpio}-{huella(x)[:4]}"',
       'return limpio')]),
    ('⚠️ la tabla que se toca, sin sus filas en la clave', ED,
     [('    return f"{base}_{huella([str(i) for i in ids])}"',
       '    return str(base)')]),
    ('⚠️ lo tecleado se queda con las filas de AHORA (cae en otra)', ED,
     [('if "firma" not in e or (otro and not _con_ediciones(k)):',
       'if True:')]),
    ('la tabla no sigue a lo que guarda otra persona', ED,
     [('if "firma" not in e or (otro and not _con_ediciones(k)):',
       'if "firma" not in e:')]),
    ('⚠️ PRA-03 · tras guardar, lo tecleado sigue encima', ED,
     [('.get("gen", 0)) + 1}',
       '.get("gen", 0))}')]),
    ('una celda vaciada llega como nan', ED,
     [('c[col] = None if _nada(b) else (',
       'c[col] = b if _nada(b) else (')]),
    ('no se dice que la tabla cambió por otro lado', ED,
     [('    if otro:\n',
       '    if False:\n')]),
    ('⚠️ altas y bajas: la lista de la persona pisa la de ahora', ED,
     [('    out = [str(x) for x in ahora or [] if str(x) in s or str(x) not in a]\n',
       '    out = list(s)\n')]),
    ('⚠️ sin tocarlo, el control se queda con lo de cuando se abrió', ED,
     [('        if _mismo(suyo, ss[b]):\n            ss[clave_] = _copia(ahora)\n        elif mezclar:',
       '        if _mismo(suyo, ss[b]):\n            pass\n        elif mezclar:')]),
    ('tocado, lo guardado por otro lo borra', ED,
     [('        if _mismo(suyo, ss[b]):\n',
       '        if True:\n')]),
    ('lo elegido que ya no existe revienta la pantalla', ED,
     [('    if opciones is not None:\n',
       '    if False:\n')]),
    ('«1000» y 1000.0 cuentan como un cambio', ED,
     [('        if a == b or ((_n(a) or not a) and _n(b) and num(a) == num(b)):',
       '        if a == b:')]),
    ('⚠️ INI-01 · el caso vuelve a ir por su puesto', NU,
     [('        k = edicion.clave("opsn", slug, _id)\n',
       '        k = f"opsn_{slug}_{len(out)}"\n')]),
    ('INI-01 · el parte, por su obra (dos partes de una obra, la misma clave)', NU,
     [('_ID_CASO = ("ID", "ItemID", "log", "ps", "id", "pid")',
       '_ID_CASO = ("ID", "ItemID", "id", "log", "ps", "pid")')]),
    ('un ID repetido tumba el panel', NU,
     [('        out.append(k if veces[k] == 1 else f"{k}_{veces[k]}")',
       '        out.append(k)')]),
    ('la caja del cobro se queda con la deuda de antes', NU,
     [('key=f"{k}_m{round(c[\'_debe\'] * 100)}")',
       'key=f"{k}_m")')]),
    ('⚠️ PLA-01 · el editor no distingue el día (el sábado escribe en el lunes)', RU,
     [('    _q = edicion.clave(_wk, usuario, d)\n',
       '    _q = edicion.clave(_wk, dias.index(d) if len(dias) == 5 else 0)\n')]),
    ('PLA-01 · dos personas con la misma celda', RU,
     [('    return f"roscel_{wk}_{gp}_{edicion.clave(usuario, dia)}"',
       '    return f"roscel_{wk}_{gp}_{edicion.clave(dia)}"')]),
    ('⚠️ PLA-02 · el editor abierto se queda con lo de antes', RU,
     [('    _k = f"{_q}_{_h}"\n',
       '    _k = _q\n')]),
    ('⚠️ PLA-02 · el motor no mira si el día ya es otro', RO,
     [('                raise OtroCambio()\n',
       '                pass\n')]),
    ('PLA-02 · la pantalla no le dice al motor lo que enseñaba', RU,
     [('visto={visto: _cruda(datos, usuario, visto)} if visto else None,',
       'visto=None,')]),
    ('PLA-02 · no se dice que el día cambió', RU,
     [('    if _av and _av[1] == _wk and time.monotonic() - _av[0] < 10:\n',
       '    if False:\n')]),
    ('⚠️ PLA-18 · se montan los editores de todas las celdas', RU,
     [('            if _pop.open:\n                with _pop:\n                    _editor_celda(grupo, lunes, dias, datos, tidx, usuario, nom, d,',
       '            if True:\n                with _pop:\n                    _editor_celda(grupo, lunes, dias, datos, tidx, usuario, nom, d,')]),
    ('PLA-18 · …y los del móvil', RU,
     [('            if _pop.open:\n                with _pop:\n                    _editor_celda(grupo, lunes, dias, datos, tidx, usuario, nom, _dm,',
       '            if True:\n                with _pop:\n                    _editor_celda(grupo, lunes, dias, datos, tidx, usuario, nom, _dm,')]),
    ('⚠️ PRA-05 · la cuadrilla no se mezcla con la de ahora', PU,
     [('edicion.seguir(f"asig_{pid}", _actuales, edicion.mezclar_lista)',
       'edicion.seguir(f"asig_{pid}", _actuales)')]),
    ('⚠️ PRA-05 · las altas y bajas, sobre la caché y no sobre la hoja', PJ,
     [('            _fila = pws.row_values(row)',
       '            _fila = [str(_antes.get(h, "")) for h in PROJECTS_HEADERS]')]),
    ('⚠️ PRA-05 · «Save changes» escribe las ~20 columnas', PU,
     [('                    _campos = edicion.cambiado(\n',
       '                    _campos = (lambda _a, _b: _b)(\n')]),
    ('⚠️ guardar otra cosa borra el enlace a un cliente archivado', PU,
     [('_ecli_id = _cur_cid if cliente == _cur_txt else next(',
       '_ecli_id = next(')]),
    ('sin nada cambiado, avisa a la cuadrilla', PU,
     [('    if not campos and not _sobre:',
       '    if False:')]),
    ('la pregunta de pausar sigue valiendo aunque otra persona la cancele', PU,
     [('    if _cierre_pend and _cierre_pend.get("est0"',
       '    if False and _cierre_pend.get("est0"')]),
    ('⚠️ al confirmar tarde, se avisa a la cuadrilla de antes', PU,
     [('    actuales = [x.strip() for x in str(prj.get("FieldAssigned", "")).split(";") if x.strip()]\n    asignados = [x for x in actuales if',
       '    actuales = list(ctx["actuales"])\n    asignados = [x for x in actuales if')]),
    ('⚠️ PRA-06 · la búsqueda abandonada se guarda sola', LU,
     [('    if not entra and ss.get(f"{key}_base") == base:\n',
       '    if ss.get(f"{key}_base") == base:\n')]),
    ('⚠️ PRA-06 · el pin de antes pisa el que otra persona corrigió', LU,
     [('    if not entra and ss.get(f"{key}_base") == base:\n',
       '    if not entra:\n')]),
    ('⚠️ el último clic del mapa se vuelve a aplicar', LU,
     [('(("lastclick",) if entra else ())',
       '("lastclick",)')]),
    ('no se dice que el pin ya es otro', LU,
     [('    if pisado:\n',
       '    if False:\n')]),
    ('⚠️ el cronograma no se suelta al guardar', PU,
     [('                    if ok or msg == P.texto_cambio():\n                        _tb.soltar()',
       '                    if False:\n                        _tb.soltar()')]),
    ('⚠️ el cronograma se guarda sobre OTRA actividad', PJ,
     [('        if _otra_lista(recs, pid, [(e.get("orden0"), e["Name0"])',
       '        if False and _otra_lista(recs, pid, [(e.get("orden0"), e["Name0"])')]),
    ('⚠️ el avance del campo cae en OTRA actividad', PJ,
     [('        if _otra_lista(recs, pid, [(c.get("orden"), c["nombre"])',
       '        if False and _otra_lista(recs, pid, [(c.get("orden"), c["nombre"])')]),
    ('PRA-13 · vaciar los días revienta o guarda «nan»', PU,
     [('and (_v is None or not str(_v).strip()):\n',
       'and False:\n')]),
    ('⚠️ PRB-02 · el avance ya guardado vuelve con el siguiente', PU,
     [('            if ok:\n                _tb.soltar()\n                if _msg_vac:',
       '            if ok:\n                if _msg_vac:')]),
    ('una nota devuelve el avance de antes', PU,
     [('                _x["avance"] = next(',
       '                next(')]),
    ('⚠️ PRB-02 · «Clear» deja los $10 en la tabla', PU,
     [('            _tb.soltar()                 # v771 · la hoja quedaba vacía',
       '            pass                 # v771 · la hoja quedaba vacía')]),
    ('⚠️ guardar la ganancia de uno borra la de los demás', PJ,
     [('{**ganancia_hora(pid, {"HourlyProfitJSON": hay}), **{str(k)',
       '{**{str(k)')]),
    ('⚠️ PRB-02 · la ganancia, por el puesto en la tabla', PU,
     [('f"gh_ed_{pid}", [str(x.get("usuario", "")) for x in _items]',
       'f"gh_ed_{pid}", [str(i.get("usuario", "")) for i in sorted(_items, key=lambda i: str(i.get("usuario", "")))]')]),
    ('⚠️ AGL04 · el ascensor que otra persona se llevó, vuelve', PU,
     [('grupo, antes=_visto)',
       'grupo, antes=_act)')]),
    ('⚠️ PRB-13 · el recibo a medias pasa a la obra siguiente', PU,
     [('        _sf = f"_{pid}" + (f"_{_rg}" if _rg else "")\n',
       '        _sf = f"_{_rg}" if _rg else ""\n')]),
    ('⚠️ PRA-17 · la fila elegida de la cartera es un número', PU,
     [('_clave_t = edicion.de_filas("cart_tbl", [p.get("ID", "") for p in proys])',
       '_clave_t = "cart_tbl"')]),
    ('⚠️ HER-02 · dos ascensores con el mismo nombre', AS,
     [('        while n in usados:\n',
       '        while False:\n')]),
    ('⚠️ HER-02 · un nombre repetido da lo medido DOS veces', AS,
     [('[de[x].pop(0) if de.get(x) else vacio for x in nombres]',
       '[de[x][0] if de.get(x) else vacio for x in nombres]')]),
    ('los dibujos, con su regla de antes', BL,
     [('ascensores.rotulo(nombres, n - 1, _d) if n > 0',
       'str((list(nombres) + ["Lift %d" % n] * n)[n - 1]) if n > 0')]),
    ('⚠️ HER-01 · Rails: la L se queda en la fila', RC,
     [('[str(x) for x in base["Elevador"]] if base is not None and "Elevador" in base else [], _prev, _filas_n)',
       '[], _prev, _filas_n)')]),
    ('⚠️ HER-01 · Rails caso 2: las cuatro, en la columna de antes', RC,
     [('                _nom_in, _prev, _filas_n,',
       '                [], _prev, _filas_n,')]),
    ('⚠️ HER-01 · Belting: el HGPR se queda en su casilla', PL,
     [('    ss, pide = st.session_state, False\n',
       '    return\n    ss, pide = st.session_state, False\n')]),
    ('HER-01 · Belting caso II: solo se mueve el HGPR', BE,
     [('("hgpr_", "pos_", "dcs_")',
       '("hgpr_",)')]),
    ('⚠️ Rails calcula sin confirmar de quién es cada L', RC,
     [('            if _pide:\n                _faltan.append(t("confirm that each value is on its lift (above the table)"))\n            _sin_l',
       '            _sin_l')]),
    ('Belting calcula sin confirmar', BE,
     [('        if _pide:\n            _faltan.append(',
       '        if False:\n            _faltan.append(')]),
    ('Rails · el resultado de OTRO ascensor pasa por bueno', RC,
     [('            _vig = _e.get("firma") == _ahora and list(_e.get("nombres") or []) == list(_lifts)      # v771 · y los mismos ascensores\n            if not _vig:\n                _aviso_viejo()\n            _lk, _lg = _e.get("lfkk", lfkk), _e.get("lfgk", lfgk)\n            _cifras([("a"',
       '            _vig = _e.get("firma") == _ahora\n            if not _vig:\n                _aviso_viejo()\n            _lk, _lg = _e.get("lfkk", lfkk), _e.get("lfgk", lfgk)\n            _cifras([("a"')]),
    ('Belting · el resultado de OTRO ascensor', BE,
     [('    _vig = est.get("firma") == _ahora and _nom == list(_lifts)',
       '    _vig = est.get("firma") == _ahora')]),
    ('Plumb · el resultado de OTRO ascensor', PB,
     [('    _vigente = data.get("firma") == _ahora and _nom_calc == list(_lifts)',
       '    _vigente = data.get("firma") == _ahora')]),
    ('Plumb · el resultado llama al segundo como antes', PB,
     [('        if _nom_calc:                    # v771',
       '        if i - 1 < len(_nom_calc):                    # v771')]),
    ('⚠️ WhatsApp · la obra elegida, por la fila del chat', WU,
     [('"wa_chats_ed", [f["Chat"] for f in datos]',
       '"wa_chats_ed", sorted((f["Chat"] for f in datos), reverse=True)')]),
    ('⚠️ WhatsApp · guardar un chat borra lo que no se tocó', WA,
     [('{**dict(zip(cab, idx.get(k) or [])), **fila,',
       '{**fila,')]),
    ('contabilidad · una cuenta tecleada devuelve las otras a las de antes', CO,
     [('{**{f["_k"]: str(f["Cuenta"] or "").strip() for f in filas},\n                                 **{k',
       '{**{k_: str(r_["Cuenta"] or "").strip() for k_, r_, _ in _tb.por_fila()},\n                                 **{k')]),
    ('⚠️ nómina · saldar una suma las horas a la siguiente', PY,
     [('key=edicion.clave(pref, "saldar", x["nid"], x["desde"])',
       'key=f"{pref}_saldar_{_p.index(x)}"')]),
    ('⚠️ horas · la hora puesta pasa a la jornada siguiente', PU,
     [('            i = edicion.clave(_id) ',
       '            i = _lg.index(j) ')]),
    ('la red: una tabla que se toca sin sus filas', QU,
     [('key=edicion.de_filas(f"cot_tbl_{_gen}", [c.get("ID", "") for c in _lista]),',
       'key=f"cot_tbl_{_gen}",')]),
    ('la red: un control nuevo con la clave por su puesto', PY,
     [('    for x in _p[:10]:\n        c1, c2 = st.columns([4, 2])\n',
       '    for i, x in enumerate(_p[:10]):\n        c1, c2 = st.columns([4, 2])\n        st.checkbox("x", key=f"{pref}_ck_{i}")\n')]),
    ('⚠️ «Save link» le pone a una empresa el libro de otra', AUU,
     [('key=edicion.clave("gsheet_val", _gl),',
       'key="gsheet_val",')]),
    ('⚠️ la cuenta del banco de una empresa, en la identidad de otra', AUU,
     [('key=edicion.clave("fisc_cuenta", gfsel)',
       'key="fisc_cuenta"')]),
    ('⚠️ el ABN de una empresa, en otra', AUU,
     [('key=edicion.clave("fisc_abn", gfsel)',
       'key="fisc_abn"')]),
    ('la zona horaria de la anterior', AUU,
     [('key=edicion.clave("tz_z_sel", gzsel)',
       'key="tz_z_sel"')]),
    ('la retención de la anterior', AUU,
     [('key=edicion.clave("nom_retdef", gnsel)',
       'key="nom_retdef"')]),
    ('⚠️ la altura de un riel, en otro', AUU,
     [('key=edicion.clave("riel_el", sel)',
       'key="riel_el"')]),
    ('«Fix the time» propone la hora de otro fichaje', TCU,
     [('key="cor_new_t_" + edicion.huella(_r.get("entrada"), _r.get("proyecto"), _cual, _act))',
       'key="cor_new_t")')]),
    ('«Fix the time» no distingue la entrada de la salida', TCU,
     [('_r.get("proyecto"), _cual, _act)',
       '_r.get("proyecto"))')]),
    ('⚠️ ACC-06 · los ajustes de la empresa salen vacíos', AUT,
     [('out.append({**{h: str(r.get(h, "") or "").strip() for h in GROUPS_HEADERS},',
       'out.append({')]),
    ('⚠️ ACC-06 · corregir el super pone la retención a 0', AUU,
     [('_ret, _f_n(_g.get("DefaultWithholding"), 0.0)))\n                             if abs(float(v) - a) > 1e-9]',
       '0.0, 0.0))]')]),
    ('ACC-06 · la lista de empresas enseña lo del banco', AUU,
     [('pd.DataFrame([{c: g.get(c, "") for c in auth.GRUPO_A_LA_VISTA} for g in grupos])',
       'pd.DataFrame(grupos)')]),
    ('la red: un control con clave fija de otro registro', AUU,
     [('key=edicion.clave("mg_val", gmsel),',
       'key="mg_val",')]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo",
           ED, [('# ── Controles sueltos ─', '# ── Controles sueltos (control) ─')])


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
    _base = corre()
    di_intentos()
    if not _base:
        print("  ⚠️ el guardián NO está en verde sin roturas: la batería no prueba nada")
        sys.exit(1)
    print("  ok")
    print("")
    print("1. Roturas (deben poner ROJO al guardián)")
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
        di_intentos()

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
        di_intentos()

    print("")
    print("=== %d de %d roturas cazadas ===" % (cazadas, total))
    if saltadas:
        print("⚠️ %d rotura(s) NO se pudieron aplicar: la bateria no las ha probado" % len(saltadas))
    if colgadas:
        print("⚠️ %d rotura(s) COLGADAS (superaron %d s)" % (len(colgadas), TOPE_S))
    sys.exit(0 if (cazadas == total and control_ok and not saltadas and not colgadas) else 1)
