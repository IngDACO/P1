# -*- coding: utf-8 -*-
"""Bateria de roturas de v756 (el tracker validado el 14/12, 6ª tanda: la gente — desmarcar cierra la ficha (#10), la
terminación del correo (#21), el nombre en la ficha (#22), «Crew» (#24), los avisos de credenciales en dos niveles
(#16), «Workers» (D8) — y lo visto al medir v755: las migas alineadas, la miga de Users a tiempo, el icono de RAIL y
el atrás del navegador en el Cloud).
⚠️ Verde de BASE primero (v459) y NO en paralelo con la suite (v455). Con TOPE de tiempo (v522). Cada rotura es una
LISTA de cambios (v526).

⚠️ Las marcadas son las que harían daño de verdad: una ficha que no se cierra al desmarcar, un nombre guardado en
OTRA persona, una credencial de nivel bajo que manda avisos o que pasa por importante (o al revés, una vencida que
baja a «Low»), una errata del correo que pasa sin preguntar o un correo real al que se le inventa una errata, y un
atrás del navegador que va hacia delante.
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
G = "verif_v756"
TOPE_S = 900
AU = "core/auth.py"
AUI = "core/auth_ui.py"
CR = "core/credentials.py"
HU = "core/home_ui.py"
AD = "core/admin_digest.py"
OU = "core/operaciones_ui.py"
NU = "core/necesita_ui.py"
PU = "core/projects_ui.py"
PLU = "core/plumb_ui.py"
CA = "core/chat_agent.py"


def corre(g=G):
    """True = verde, False = rojo, None = COLGADO (supero el tope)."""
    try:
        r = subprocess.run([sys.executable, os.path.join(SCRW, g + ".py")],
                           cwd=RAIZ, capture_output=True, env=ENV, timeout=TOPE_S)
    except subprocess.TimeoutExpired:
        return None
    return r.returncode == 0


ROTURAS = [
    # ── #21 la terminación del correo ──
    ("⚠️ la terminación ya no se mira («a@b.commom» pasa sin preguntar)", AU,
     [('    _d = _errata_terminacion(dom)             # v756', '    _d = ""  # _errata_terminacion(dom)             # v756')]),
    ("⚠️ una terminación de país (.cl, .jp) se toma por errata", AU,
     [('    if len(tld) == 2 or tld in _TLD_CONOCIDAS:\n', '    if tld in _TLD_CONOCIDAS:\n')]),
    ("«.cm» / «.om» pasan (Camerún y Omán, las erratas famosas de .com)", AU,
     [('_TLD_ERRATA = {"cm": "com", "om": "com"}', '_TLD_ERRATA = {}')]),
    ("«.comau» ya no se lee como «.com.au»", AU,
     [('        if tld.endswith(pais) and tld[:-len(pais)] in seg and len(partes) >= 2:',
       '        if False and tld.endswith(pais) and tld[:-len(pais)] in seg and len(partes) >= 2:')]),
    ("⚠️ «.comm.au» pasa: el segundo nivel no se mira", AU,
     [('    if tld in _SEGUNDO_NIVEL and len(partes) >= 3 and partes[-2] not in _SEGUNDO_NIVEL[tld]:',
       '    if False and tld in _SEGUNDO_NIVEL and len(partes) >= 3 and partes[-2] not in _SEGUNDO_NIVEL[tld]:')]),
    # ── #16 los dos niveles ──
    ("⚠️ el nivel bajo se queda en 30 días (nada entre 31 y 60)", CR,
     [('DIAS_AVISO_BAJO = 60', 'DIAS_AVISO_BAJO = 30')]),
    ("⚠️ una vencida cae a «Low»", CR,
     # (la 1ª versión de esta rotura era EQUIVALENTE: `or dias < 0` en una línea a la que solo se llega con > 30 d)
     [('    if dias <= DIAS_AVISO:\n        return NIVEL_IMPORTANTE', '    if 0 <= dias <= DIAS_AVISO:\n        return NIVEL_IMPORTANTE')]),
    ("una credencial incompleta avisa por fecha en la ficha", CR,
     [('    return nivel(dias_para(r.get("ExpiryDate"))) if completa(r) else ""',
       '    return nivel(dias_para(r.get("ExpiryDate")))')]),
    ("`expiring` deja de decir el nivel", CR,
     [('                        "nivel": nivel(dd)})', '                        "nivel": ""})')]),
    ("⚠️ la campana lee a 30 días (la de nivel bajo no sale)", HU,
     [('            _cr = [e for e in C.expiring(grupo, days=C.DIAS_AVISO_BAJO)',
       '            _cr = [e for e in C.expiring(grupo)')]),
    ("la campana no pone primero las importantes", HU,
     [('            _cr.sort(key=lambda e: (e.get("nivel") != C.NIVEL_IMPORTANTE, e["dias"]))\n', '')]),
    ("la campana no dice el nivel", HU,
     [('_q} — {est} · {_niv}",', '_q} — {est}",')]),
    ("⚠️ la campana del campo enseña las credenciales de los compañeros", HU,
     [('                   if not _es_campo or str(e.get("usuario", "")).strip().lower() == _yo]',
       '                   ]')]),
    ("la campana vuelve a decir el login", HU,
     [('_q = _lmd_c(str(_nmc.get(str(e.get("usuario", "")), e.get("usuario", ""))))',
       '_q = _lmd_c(str(e.get("usuario", "")))')]),
    ("⚠️ el resumen pone las de nivel bajo como importantes (cuentan como pendiente)", AD,
     [('                (cred_venc if _c.get("nivel") == credentials.NIVEL_IMPORTANTE else cred_pronto).append(_c)',
       '                cred_venc.append(_c)')]),
    ("el texto del asistente no dice las de nivel bajo", AD,
     [('    if d.get("cred_pronto"):      # v756', '    if False and d.get("cred_pronto"):      # v756')]),
    ("Needs you today: lo de nivel bajo sube ARRIBA de lo ámbar", OU,
     [('    out.sort(key=lambda x: {"rojo": 0, "gris": 2}.get(x["tono"], 1))',
       '    out.sort(key=lambda x: {"rojo": 0, "gris": 0}.get(x["tono"], 1))')]),
    ("Needs you today: la fila de nivel bajo no dice «Low»", OU,
     [('          abrir=(t("Open Workers"), t("Open Workers")), extra=" · " + t("Low"))',
       '          abrir=(t("Open Workers"), t("Open Workers")))')]),
    ("Needs you today: la fila de nivel bajo sin su «Renew» desplegable", NU,
     [('           "vencen_pronto": _p_credenciales,          # v756', '           # v756')]),
    ("la ficha: la cifra «Soon» filtra las importantes", AUI,
     [('    _vis = [r for r in creds if not _f or (C.nivel_de(r) == C.NIVEL_BAJO if _f == "bajo" else C.estado(r) == _f)]',
       '    _vis = [r for r in creds if not _f or (C.nivel_de(r) == C.NIVEL_IMPORTANTE if _f == "bajo" else C.estado(r) == _f)]')]),
    ("la ficha: la tabla sin la columna «Alert»", AUI,
     [('                "Alert": C.etiqueta_nivel(C.nivel_de(r)) or "—",', '')]),
    ("las tarjetas del campo no dicen «Low»", AUI,
     [(' + " · " + t(":blue[Low]")\n', '\n')]),
    # ── #22 el nombre ──
    ("⚠️ el nombre se guarda en OTRA columna (el usuario)", AUI,
     [('        ok, msg = auth.set_login_setting(sel, "Name", _limpio)',
       '        ok, msg = auth.set_login_setting(sel, "User", _limpio)')]),
    ("el nombre se guarda con los espacios tal cual", AUI,
     [('    _limpio = " ".join(str(_nuevo or "").split())', '    _limpio = str(_nuevo or "")')]),
    ("«Save name» encendido sin cambios (guardaría lo mismo)", AUI,
     [('                             disabled=not _limpio or _limpio == _actual)', '                             disabled=not _limpio)')]),
    ("el nombre repetido ya no se avisa", AUI,
     [('    if _limpio and _otros:\n', '    if False and _otros:\n')]),
    ("el nombre no está en la ficha", AUI,
     [('        _nombre_persona(u, grupo, k)     # v756', '        pass     # v756')]),
    # ── #10 desmarcar / la miga a tiempo ──
    ("⚠️ desmarcar la fila ya no cierra la ficha (#10)", AUI,
     [('    else:\n        st.session_state.pop("_gu_tocado", None)\n        st.session_state.pop("_gu_open", None)\n',
       '    else:\n        st.session_state.pop("_gu_tocado", None)\n')]),
    ("tocar otra celda de la misma fila vuelve a bajar", AUI,
     [('        if st.session_state.get("_gu_tocado") != _u:\n            st.session_state["_gu_tocado"] = _u\n'
       '            st.session_state["_bajar_cpx_gu_ficha"] = True\n',
       '        st.session_state["_gu_tocado"] = _u\n        st.session_state["_bajar_cpx_gu_ficha"] = True\n')]),
    ("⚠️ la tabla de Users vuelve a releer en la pasada (la miga va tarde)", AUI,
     [('                       on_select=functools.partial(_gu_al_tocar, _clave_gu, tuple(u["User"] for u in vista)),',
       '                       on_select="rerun",')]),
    # ── D8 / #24 ──
    ("la sub-pestaña vuelve a llamarse «Users»", HU,
     [('("👷 Usuarios", ":material/badge: Workers")]),', '("👷 Usuarios", ":material/badge: Users")]),')]),
    ("la cuadrilla vuelve a «Field users assigned»", PU,
     [('asignados = st.multiselect(t(":material/engineering: Crew"), _opts,',
       'asignados = st.multiselect(t(":material/engineering: Field users assigned"), _opts,')]),
    ("Costs vuelve a mandar a «Planning → Users»", PU,
     [('                         "Planning → Workers."', '                         "Planning → Users."')]),
    ("el asistente no conoce «Workers»", CA,
     [('- **Planning → Workers (administrator; it used to be called «Users»):**', '- **Planning → Users (administrator):**')]),
    # ── lo visto al medir v755 ──
    ("(1) las migas vuelven 8 px más bajas", HU,
     [(".st-key-cpx_crumbs [data-testid='stMarkdownContainer']{margin-bottom:0 !important;}",
       ".st-key-cpx_crumbs [data-testid='stMarkdownContainer']{}")]),
    ("(3) RAIL siempre con el icono «del plano»", PLU,
     [('    return _m\n', '    return False\n')]),
    ("(3) el PDF subido a mano no dice si RAIL va a mano", PLU,
     [('    if _pdf and _pdf[0] == st.session_state.get("plb_pdf_name") and _pdf[1] == pid:',
       '    if False and _pdf and _pdf[0] == st.session_state.get("plb_pdf_name") and _pdf[1] == pid:')]),
    ("(3) el PDF de OTRA obra decide el icono", PLU,
     [('and _pdf[1] == pid:', ':')]),
    ("⚠️ (4) el atrás del navegador pulsa «→»", HU,
     # v757 · re-anclada: la dirección sale ahora de la posición propia (`__cpx`); la misma rotura
     [("var sel=(n!==null&&n>o)?'.st-key-nav_fwd_btn button':'.st-key-nav_back_btn button';",
       "var sel=(n!==null&&n<o)?'.st-key-nav_fwd_btn button':'.st-key-nav_back_btn button';")]),
    ("(4) la trampa no se instala arriba", HU,
     [('if(b&&!b.disabled){b.click();}});}catch(e){}})();</script>" + _TRAMPA_ARRIBA)',
       'if(b&&!b.disabled){b.click();}});}catch(e){}})();</script>")')]),
    ("(4) la trampa se instala dos veces arriba (cada «←» saltaría dos)", HU,
     [('"if(T.__copexBackTop)return;T.__copexBackTop=true;"', '"T.__copexBackTop=true;"')]),
    ("(4) tras un pushState del envoltorio la dirección se pierde", HU,
     # v757 · re-anclada: el `pushState` envuelto apunta ahora la posición propia; la misma rotura (no la apunta)
     [('"else{T.__copexPos+=1;r=oP.call(this,withPos(s,T.__copexPos),ti,u);}return r;};"',
       '"else{r=oP.call(this,s,ti,u);}return r;};"')]),
    ("(4) en local (sin envoltorio) también se instala", HU,
     [('if(!T||T===P)return;T.__copexApp=P;', 'if(!T)return;T.__copexApp=P;')]),
    # ── lo visto en la tanda: una batería que deja un fichero en CRLF (romper_v459: 82 anclas muertas) ──
    ("⚠️ lo que una batería deja en CRLF no vuelve a LF", "../guardianes/bateria_segura.py",
     [('        p.write_bytes(p.read_bytes().replace(b"\\r\\n", b"\\n"))\n', '        p.read_bytes()\n')]),
    ("se devuelve a LF también lo que ya estaba en CRLF (no es cosa de la batería)", "../guardianes/bateria_segura.py",
     [('    for f in sorted(con_crlf() - set(ya_estaban)):', '    for f in sorted(con_crlf()):')]),
    ("⚠️ la tanda no lo devuelve a LF", "../guardianes/tanda.py",
     # 22/12/2026 · re-anclada (la misma rotura): la tanda restaura la copia de cada batería
     [('            C.restaurar(self.patron, c, self.listas[c], t)\n', '')]),
    ("la batería relanzada sola no lo devuelve", "../guardianes/bateria_segura.py",
     [('_bloqueadas(red, desde), devolver_lf(crlf))', '_bloqueadas(red, desde))')]),
    ("romper_v459 vuelve a guardar con `write_text` (en CRLF)", "../guardianes/romper_v459.py",
     [('    open(p, "w", encoding="utf-8", newline="").write(bak)\n', '    p.write_text(bak, encoding="utf-8")\n')]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo",
           CR, [('DIAS_AVISO_BAJO = 60', 'DIAS_AVISO_BAJO = 60  # control')])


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
