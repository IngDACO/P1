# -*- coding: utf-8 -*-
"""Bateria de roturas de v748 (D2: Files con revisiones).
⚠️ Verde de BASE primero (v459) y NO en paralelo con la suite (v455). Con TOPE de tiempo (v522). Cada rotura es una
LISTA de cambios (v526).

⚠️ Las marcadas son las que harían daño de verdad: borrar del Drive un archivo que otra revisión usa, borrar la fila de
la revisión equivocada, que el campo vea (o busque) las anteriores, una revisión escrita con las columnas en otro orden
o con el tipo cambiado, que el expediente de entrega o el asistente lean una revisión vieja.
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
G = "verif_v748"
TOPE_S = 600
PJ = "core/projects.py"
PU = "core/projects_ui.py"
CT = "core/chat_tools.py"
HP = "core/handover_pack.py"
HU = "core/handover_ui.py"


def corre(g=G):
    """True = verde, False = rojo, None = COLGADO (supero el tope)."""
    try:
        r = subprocess.run([sys.executable, os.path.join(SCRW, g + ".py")],
                           cwd=RAIZ, capture_output=True, env=ENV, timeout=TOPE_S)
    except subprocess.TimeoutExpired:
        return None
    return r.returncode == 0


ROTURAS = [
    # ── el modelo ──
    ("⚠️ las columnas nuevas, en otro orden", PJ,
     [('                     "DocID", "Rev"]', '                     "Rev", "DocID"]')]),
    ("una fila sin letra cuenta como otra cosa que la A", PJ,
     [('    if not s or not s.isascii() or not s.isalpha():\n        return 1',
       '    if not s or not s.isascii() or not s.isalpha():\n        return 0')]),
    ("⚠️ dos filas de antes con el mismo archivo se juntan en un documento", PJ,
     [('            _id = _did if _did and _did in _explicitos else "#%d" % i', '            _id = _did or "#%d" % i')]),
    ("⚠️ la vigente es la PRIMERA revisión, no la última", PJ,
     [('"actual": revs[-1], "anteriores": revs[-2::-1]', '"actual": revs[0], "anteriores": revs[-2::-1]')]),
    ("⚠️ una revisión de tipo foto (o Pre-Start) se acepta", PJ,
     [('    if str(tipo) not in REVISABLES:\n        return False, t("That type of file has no revisions.")\n'
       '    dws, err = _documents_ws()',
       '    if False:\n        return False, t("That type of file has no revisions.")\n    dws, err = _documents_ws()')]),
    # v768 · D3: re-anclada: lo que rompe va ahora bajo el cerrojo de su hoja o la reserva de su alta (`hojas.cerrojo`/`hojas.en_curso`), +4 de sangría; la misma rotura
    ("⚠️ la revisión de otra obra se encuentra (no se filtra por obra)", PJ,
     [('            _filas = [r for r in _documentos_frescos(dws) if str(r.get("ProjectID", "")) == str(pid)]\n            _d, letra = _siguiente(pid, doc_id, _filas)\n            if _d is None:\n                return False, t("That document is no longer in Files.")\n            if str(_d["actual"]',
       '            _filas = list(_documentos_frescos(dws))\n            _d, letra = _siguiente(pid, doc_id, _filas)\n            if _d is None:\n                return False, t("That document is no longer in Files.")\n            if str(_d["actual"]')]),
    ("⚠️ lo que acredita en la entrega no pasa a la revisión nueva", PJ,
     [('                        str(_d["actual"].get("HandoverItem", "") or ""),     # lo que acredita es del DOCUMENTO',
       '                        "",')]),
    ("⚠️ «Make current» vale también para la vigente (una copia de sí misma)", PJ,
     [('        _r = next((r for r in _d["anteriores"] if rev_de(r)', '        _r = next((r for r in _d["revs"] if rev_de(r)')]),
    ("⚠️ borrar ignora la letra: se va la primera fila con ese archivo (la revisión vieja)", PJ,
     [('and (rev is None or str(r.get("Rev", "") or "").strip() == str(rev or "").strip()):', 'and True:')]),
    ("⚠️ el lector fresco con los valores de PROJECTS («otro» → «other»)", PJ,
     [('numericise_ignore=["all"])), DOCUMENTS_SHEET)', 'numericise_ignore=["all"])), PROJECTS_SHEET)')]),
    # ── quien lee fuera de Files ──
    ("⚠️ el asistente lee también las revisiones viejas", CT,
     [("    for d in P.documentos_vigentes(pid) or []:", "    for d in P.list_documents(pid) or []:")]),
    ("⚠️ el expediente de entrega manda también las revisiones viejas", HP,
     [("        docs = P.documentos_vigentes(pid) or []", "        docs = P.list_documents(pid) or []")]),
    ("la entrega busca lo que acredita en todas las revisiones", HU,
     [('        _vig = P.documentos_vigentes(pid) or [] ', '        _vig = P.list_documents(pid) or [] ')]),
    # ── la pantalla ──
    ("⚠️ el campo ve un documento si ALGUNA revisión es de lo suyo (no la vigente)", PU,
     [('              if ver_tipos is None or str(g["actual"].get("Type", "")) in ver_tipos]',
       '              if ver_tipos is None or any(str(r.get("Type", "")) in ver_tipos for r in g["revs"])]')]),
    ("⚠️ al campo le llegan las anteriores", PU,
     [('            "grupo": g if not es_campo else {**g, "anteriores": []},', '            "grupo": g,')]),
    ("⚠️ el campo encuentra por el nombre de una anterior", PU,
     [('            "antes_nombres": [] if es_campo else [str(r.get("Name", "")) for r in g["anteriores"]]})',
       '            "antes_nombres": [str(r.get("Name", "")) for r in g["anteriores"]]})')]),
    ("la oficina no encuentra por el nombre de una anterior", PU,
     [("e['por_n'],\n                                    *e.get(\"antes_nombres\", []))",
       "e['por_n'])")]),
    ("sin la columna «Rev»", PU,
     [('            **({"Rev": _rev_txt(e)} if _con_rev else {}),\n', '')]),
    ("el campo ve «B · 2 revs» (cuántas hay)", PU,
     [('        return e["rev"] if es_campo else t("{r} · {n} revs", r=e["rev"], n=e["n_revs"])',
       '        return t("{r} · {n} revs", r=e["rev"], n=e["n_revs"])')]),
    ("⚠️ borrar quita el archivo de Drive aunque otra revisión lo use", PU,
     [('            _otras = bool(_did) and sum(1 for r in P.list_documents(pid)',
       '            _otras = False and sum(1 for r in P.list_documents(pid)')]),
    ("⚠️ borrar sin la letra (se iba la fila de la A)", PU,
     [('_ok, _msg = P.delete_document_record(pid, _did, rev=_pend.get("rev"))',
       '_ok, _msg = P.delete_document_record(pid, _did)')]),
    ("tras borrar no dice qué revisión vuelve a ser la vigente", PU,
     [('"antes": P.rev_de(_antes[0]) if _antes else ""}', '"antes": ""}')]),
    ("la pregunta dice «se borra de Drive» con el archivo en uso por una anterior", PU,
     [('_comp = any(str(r.get("DriveID", "")).strip() == did for r in _antes)', '_comp = False')]),
    ("⚠️ «Make current» lo ejecuta cualquiera con la marca en la sesión (el campo)", PU,
     [("    if _hz and _oficina:", "    if _hz:")]),
    ("⚠️ «Save as Rev X» lo ejecuta cualquiera con la marca en la sesión (el campo)", PU,
     [("    if _rn and _oficina:", "    if _rn:")]),
    ("tras «Make current» la tabla conserva su clave (la fila elegida apunta a otro, trampa 31)", PU,
     [('            flash.error(_res)\n        st.session_state[f"_arch_gen_{pid}"] = '
       'st.session_state.get(f"_arch_gen_{pid}", 0) + 1\n        st.rerun()\n    _revision_sin_registro',
       '            flash.error(_res)\n        st.rerun()\n    _revision_sin_registro')]),
    ("una revisión en Drive sin su fila no se ofrece reintentar", PU,
     [("    _revision_sin_registro(pid, usuario)\n    es_campo", "    es_campo")]),
    ("«Add revision» también para el plano (o un Pre-Start)", PU,
     [('if puede_borrar and es_doc and did and g.get("id") and e["tipo"] in P.REVISABLES:',
       'if puede_borrar and es_doc and did and g.get("id"):')]),
    ("el tipo de la revisión ofrece la foto", PU,
     [("    ops = [x for x in _DOC_SUBIR if x in P.REVISABLES]", "    ops = list(_DOC_SUBIR)")]),
    ("el tipo de la revisión no empieza en el del documento", PU,
     [('index=_ops.index(e["tipo"]),', 'index=0,')]),
    ("quién la verá, al revés", PU,
     [("    _ve_nuevo, _ve_antes = nuevo in _CAMPO_VER, actual in _CAMPO_VER",
       "    _ve_nuevo, _ve_antes = actual in _CAMPO_VER, nuevo in _CAMPO_VER")]),
    ("⚠️ el «Download» de una anterior baja el archivo al PINTAR (todas, en cada pasada)", PU,
     [("data=(lambda _d=_did: drive_store.download(_d))", "data=drive_store.download(_did)")]),
    ("«Make current» se ofrece para el mismo archivo que la vigente", PU,
     [("                if _did and _did == _actual_did:", "                if False:")]),
    ("subir sin cambiar la clave de la tabla (trampa 31)", PU,
     [('                        # v748 · la lista cambió: la fila elegida (por su número, trampa 31) señalaría a otro '
       'archivo\n                        st.session_state[f"_arch_gen_{pid}"] = '
       'st.session_state.get(f"_arch_gen_{pid}", 0) + 1\n', '')]),
    ("«Save to the project» sin el azul", PU,
     [('key=f"upbtn_{pid}",\n                     type="primary", disabled=', 'key=f"upbtn_{pid}",\n                     disabled=')]),
    ("sin la pista de «Add revision» al subir", PU,
     [('            st.caption(t("A new version of a file in the list? Tap it and use «Add revision»."))',
       '            pass')]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo",
           PJ, [("# ── v748 · D2 · Las revisiones de un documento ──", "# ── v748 · D2 · (c) Las revisiones de un documento ──")])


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
    if "--anclas" in sys.argv:
        _malas = 0
        for desc, rel, cambios in ROTURAS + [CONTROL]:
            p = os.path.normpath(os.path.join(RAIZ, rel.replace("/", os.sep)))
            txt = io.open(p, encoding="utf-8", newline="").read()
            for viejo, _ in cambios:
                if txt.count(viejo) != 1:
                    _malas += 1
                    print("  x%d  %s" % (txt.count(viejo), desc))
        print("anclas: %d malas de %d roturas" % (_malas, len(ROTURAS) + 1))
        sys.exit(1 if _malas else 0)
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
