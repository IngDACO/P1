# -*- coding: utf-8 -*-
"""Bateria de roturas de v761 (informes de Codex del 21/12, A1 + A2 + A3 + A8 + D6: lo preparado con su huella, el
archivo subido reconocido por su contenido, lo que el plano nuevo no trae y venía del anterior a 0, el BSR por
ascensor, el Survey —Excel, guardar con el cálculo viejo, el filtro de plantas, el título con su dibujo, el radio
negativo— y el RAIL de otro plano).
⚠️ Verde de BASE primero (v459) y NO en paralelo con la suite (v455). Con TOPE de tiempo (v522). Cada rotura es una
LISTA de cambios (v526).

⚠️ Las marcadas son las que harían daño de verdad: un ZIP o un PDF viejo descargado como nuevo, la revisión de un plano
con las cotas del viejo, un RAIL de otro plano en el PDF, los BSR cambiados de ascensor y guardar un cálculo viejo.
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
G = "verif_v761"
TOPE_S = 900
PR = "core/preparado.py"
PS = "core/plan_store.py"
HU = "core/handover_ui.py"
IU = "core/inventory_ui.py"
PL = "core/plumb_ui.py"
RC = "core/rail_cut_ui.py"
BC = "core/buffer_cut_ui.py"
BE = "core/belting_ui.py"
SV = "core/survey_ui.py"
DG = "core/diagrams.py"
OP = "core/optimizer.py"
PU = "core/projects_ui.py"
PN = "core/plan_ui.py"


def corre(g=G):
    """True = verde, False = rojo, None = COLGADO (supero el tope)."""
    try:
        r = subprocess.run([sys.executable, os.path.join(SCRW, g + ".py")],
                           cwd=RAIZ, capture_output=True, env=ENV, timeout=TOPE_S)
    except subprocess.TimeoutExpired:
        return None
    return r.returncode == 0


ROTURAS = [
    # ── A1 · lo preparado ──
    ("⚠️ lo preparado vale aunque la huella haya cambiado (el ZIP sin el anexo nuevo)", PR,
     [('    if not ahora or ahora != g.get("huella"):', '    if not ahora:')]),
    ("⚠️ sin poder calcular la huella, se ofrece lo preparado", PR,
     [('    if not ahora or ahora != g.get("huella"):', '    if ahora and ahora != g.get("huella"):')]),
    ("caducado se olvida (vuelve a ofrecerse si la huella vuelve)", PR,
     [('    if "caducado" in g:\n        return None, True, str(g.get("caducado") or "")',
       '    if "caducado" in g:\n        return None, False, ""')]),
    ("⚠️ el paquete de la obra se descarga sin mirar la huella de ahora", HU,
     [('    _descarga(_k, f"{key_prefix}_paqdl_{pid}", lambda: HP.huella_obra(pid, grupo, prj))',
       '    _descarga(_k, f"{key_prefix}_paqdl_{pid}", lambda: st.session_state[_k]["huella"])')]),
    ("⚠️ el paquete del edificio, lo mismo", HU,
     [('    _descarga(_k, f"ag_paqdl_{aid}", lambda: HP.huella_agrupacion(ag, grupo, proys))',
       '    _descarga(_k, f"ag_paqdl_{aid}", lambda: st.session_state[_k]["huella"])')]),
    ("⚠️ el lote de etiquetas no se rehace cuando cambia un activo", IU,
     [('        if et.get("huella") != _h:', '        if not et.get("huella"):')]),
    # ── A2 · el contenido ──
    ("⚠️ la huella de un archivo vuelve a ser solo su nombre (BH07: la revisión con el mismo nombre no se lee)", PS,
     [('    return "%s#%s" % (getattr(archivo, "name", ""), hashlib.sha1(datos or b"").hexdigest()[:20])',
       '    return "%s" % getattr(archivo, "name", "")')]),
    ("⚠️ Plumb vuelve a comparar el NOMBRE", PL,
     [('        if pdf is not None and _hf != st.session_state.get("plb_pdf_name"):',
       '        if pdf is not None and pdf.name != st.session_state.get("plb_pdf_name"):'),
      ('            st.session_state["plb_pdf_name"] = _hf', '            st.session_state["plb_pdf_name"] = pdf.name')]),
    ("los ascensores del PDF vuelven a «nombre:tamaño»", PN,
     [('        ident = plan_store.huella(pdf)          # v761 · A2: por el CONTENIDO (era nombre:tamaño)',
       '        ident = f"{getattr(pdf, \'name\', \'\')}:{len(pdf.getvalue())}"')]),
    # ── A3 + D6 · lo del plano anterior ──
    ("⚠️ soltar no suelta nada (el LFGK y el TKSW del plano viejo se quedan)", PS,
     [('        if v:\n            st.session_state[k] = 0.0\n            out.append(k)',
       '        if v:\n            out.append(k)')]),
    ("sin plano anterior también se suelta (se borra lo tecleado a mano)", PS,
     [('    if not habia_plano:\n        return []', '    if False:\n        return []')]),
    ("⚠️ Plumb deja de soltar lo del plano anterior", PL,
     [('            plan_store.soltar(list(mapping.values()), [mapping[x] for x in found], _habia)',
       '            pass')]),
    ("⚠️ D6: Plumb conserva el RAIL de otro plano cuando el nuevo no trae riel", PL,
     [('            elif _habia:', '            elif False:')]),
    ("⚠️ Rails deja de soltar el LFGK del plano anterior", RC,
     [('            plan_store.soltar(["rc_lfkk", "rc_lfgk"],', '            (lambda *a: None)(["rc_lfkk", "rc_lfgk"],')]),
    ("Buffers deja de soltar el HKP del plano anterior", BC,
     [('            plan_store.soltar([_kd], [_kd] if ex.get(_S) is not None else [], _habia)', '            pass')]),
    ("Belting deja de soltar el HGP del plano anterior", BE,
     [('            plan_store.soltar(list(_mapa_b.values()), [v for k, v in _mapa_b.items() if ex.get(k) is not None],',
       '            (lambda *a: None)(list(_mapa_b.values()), [v for k, v in _mapa_b.items() if ex.get(k) is not None],')]),
    ("⚠️ New project: lo que puso el plano A se queda al cargar el B (X07/X08)", PU,
     [('            if "ns" in _puso_a and st.session_state.get(f"np_ns_{key}") == _puso_a["ns"]:',
       '            if False and "ns" in _puso_a and st.session_state.get(f"np_ns_{key}") == _puso_a["ns"]:')]),
    # v771 · re-anclada (cambió la forma, no lo que se rompe)
    ("⚠️ Plumb: el BSR vuelve a ir por la POSICIÓN de la fila (AU10/AU11)", 'core/ascensores.py',
     [('    if any(x in de for x in nombres):',
       '    if False:')]),
    # v771 · re-anclada (cambió la forma, no lo que se rompe)
    ("⚠️ nombres que no casan: ya no se pide confirmar", 'core/ascensores.py',
     [('    return en_fila, any(medido(v) for v in antes)',
       '    return en_fila, False')]),
    ("⚠️ mientras se pide confirmar, se calcula igual (con los BSR quizá cambiados de ascensor)", PL,
     [('    if st.session_state.get("_plb_bsr_confirmar"):\n        # v761 · A3 (Codex AUL04)',
       '    if False:\n        # v761 · A3 (Codex AUL04)')]),
    # ── A8 · Survey ──
    ("⚠️ el cargador del Excel con clave fija («Clear all» lo vuelve a cargar)", SV,
     [("key=f\"excel_uploader_{int(st.session_state.get('_sv_pdf_gen', 0))}\")", 'key="excel_uploader")')]),
    ("«Import again» con el cargador vacío", SV,
     [('        if (uploaded_excel is not None and st.session_state.get("last_excel_id")',
       '        if (st.session_state.get("last_excel_id")')]),
    ("⚠️ se guarda en la obra con el cálculo desactualizado (ZL05)", SV,
     [('disabled=(_prj is None) or _calc_viejo):', 'disabled=(_prj is None)):')]),
    ("⚠️ el informe del cliente sale con el cálculo desactualizado", SV,
     [('key="sv_gen_informe_cliente", disabled=_calc_viejo)', 'key="sv_gen_informe_cliente")')]),
    ("el PDF de diagramas se prepara con el cálculo desactualizado", SV,
     [('                             disabled=_viejo_d):', '                             disabled=False):')]),
    ("⚠️ el filtro de plantas vuelve al límite general (AVL03: la planta con OL 175 desaparece)", DG,
     [('            if LM.fuera(v, LM.efectivo(lim, col, i, n, _cfg), col):', '            if LM.fuera(v, lim, col):')]),
    ("el controlador cuenta en TODOS los pisos", 'core/limites.py',
     [('return bool(p.get("CTRL_IN_FRAME")) and i == n - 1 and col ==', 'return bool(p.get("CTRL_IN_FRAME")) and col ==')]),
    ("⚠️ el título de la planta se separa de su dibujo en el PDF (AVL05)", DG,
     [('        story += [KeepTogether([Paragraph(_d("Floor {n}", n=i + 1), ss["Heading3"]), dib]), Spacer(1, 10)]',
       '        story += [Paragraph(_d("Floor {n}", n=i + 1), ss["Heading3"]), dib, Spacer(1, 10)]')]),
    ("⚠️ el radio negativo vuelve a dar un barrido VACÍO (AVL04)", OP,
     [('    max_rl   = abs(float(limits["MAX_OFF_RL"]))', '    max_rl   = float(limits["MAX_OFF_RL"])')]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo",
           PS, [('def soltar(claves, encontrados, habia_plano) -> list:',
                 'def soltar(claves, encontrados, habia_plano) -> list:  # control')])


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
        print("⚠️ %d rotura(s) NO se pudieron aplicar: la bateria no las ha probado" % len(saltadas))
    if colgadas:
        print("⚠️ %d rotura(s) COLGADAS (superaron %d s)" % (len(colgadas), TOPE_S))
    sys.exit(0 if (cazadas == total and control_ok and not saltadas and not colgadas) else 1)
