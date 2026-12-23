# -*- coding: utf-8 -*-
"""Batería de roturas de v783 (lo visto al reconectar Xero): `verif_v783` contra el código ROTO, una a una.
⚠️ Verde de BASE primero (v459). Con TOPE de tiempo (v522).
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
G = "verif_v783"
TOPE_S = 200
TH, X, XU = "../survey_app/core/theme.py", "../survey_app/core/xero.py", "../survey_app/core/xero_ui.py"
SEL = '[data-testid="stButton"] button:not(:where([data-testid="stBaseButton-primary"])):hover {{'

ROTURAS = [
    ("⚠️ la letra del botón principal, otra vez azul sobre azul", TH, [(SEL, '[data-testid="stButton"] button:hover {{')]),
    ("…por otra regla suelta", TH, [("/* ── ACUSE DE RECIBO", '[data-testid="stFormSubmitButton"] button:hover {{ color: {AZUL_OSC}; }}\n/* ── ACUSE DE RECIBO')]),
    ("los demás dejan de encenderse", TH, [("  border-color: {AZUL}; color: {AZUL};\n  box-shadow: 0 2px 8px -2px", "  border-color: {AZUL};\n  box-shadow: 0 2px 8px -2px")]),
    ("la excepción pesa y gana a la de los indicadores", TH, [(SEL, '[data-testid="stButton"] button:not([data-testid="stBaseButton-primary"]):hover {{')]),
    ("al reconectar no se dice que hay que abrirla antes", XU, [("        st.caption(t(\":material/info: If Xero says", "        (lambda *_: None)(t(\":material/info: If Xero says")]),
    ("…solo con la conexión caída", XU, [("        st.caption(t(\":material/info: If Xero says", "        (st.caption if _reconectar else (lambda *_: None))(t(\":material/info: If Xero says")]),
    ("⚠️ se manda a quitar la que Xero dijo que no existe", X, [('\n            and str(previa.get("Status", "") or "") != RECONECTAR):', "):")]),
    ("…y la que sigue viva, no se dice", X, [('and str(previa.get("Status", "") or "") != RECONECTAR):', 'and str(previa.get("Status", "") or "") == CADUCADA):')]),
    ("con la MISMA organización también lo dice", X, [('viejo != elegida.get("id") and previa.get("TenantID") != elegida.get("tenantId")\n', 'viejo != elegida.get("id")\n')]),
    ("⚠️ una cuenta sin organización vale para cualquiera", X, [("    return {} if _hoy and _suya != _hoy else dict(v)\n", "    return {} if _suya and _hoy and _suya != _hoy else dict(v)\n")]),
    ("⚠️ la de OTRA también", X, [("    return {} if _hoy and _suya != _hoy else dict(v)\n", "    return {} if _hoy and not _suya else dict(v)\n")]),
    ("sin conexión se pierde la guardada", X, [("    return {} if _hoy and _suya != _hoy else dict(v)\n", "    return {} if _suya != _hoy else dict(v)\n")]),
]
CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo", X,
           [("    # ⚠️ v783 · y una guardada sin decir de cuál", "    # (control)\n    # ⚠️ v783 · y una guardada sin decir de cuál")])


def corre():
    try:
        r = subprocess.run([sys.executable, os.path.join(SCRW, G + ".py")], cwd=RAIZ,
                           capture_output=True, env=ENV, timeout=TOPE_S)
    except subprocess.TimeoutExpired:
        return None
    return r.returncode == 0


def aplica(rel, cambios):
    p = os.path.normpath(os.path.join(SCRW, rel))
    bak = io.open(p, encoding="utf-8", newline="").read()
    txt = bak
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
    print("0. Verde de base: ok", flush=True)
    cazadas, malas = 0, []
    for desc, rel, cambios in ROTURAS:
        ok, bak, p, msg = aplica(rel, cambios)
        if ok is None:
            print("  ?? ancla %s: %s" % (desc, msg), flush=True)
            malas.append(desc)
            continue
        try:
            r = corre()
        finally:
            io.open(p, "w", encoding="utf-8", newline="").write(bak)
        cazadas += r is False
        print("  %s %s" % ("CAZADA  " if r is False else "COLGADA " if r is None else "ESCAPADA", desc), flush=True)
        if r is not False:
            malas.append(desc)
    desc, rel, cambios = CONTROL
    ok, bak, p, msg = aplica(rel, cambios)
    try:
        r = corre() if ok else None
    finally:
        io.open(p, "w", encoding="utf-8", newline="").write(bak)
    print("  %s %s" % ("ok      " if r is True else "ESCAPADA", desc))
    if r is not True:
        malas.append(desc)
    print("=== %d de %d roturas cazadas ===" % (cazadas, len(ROTURAS)))
    sys.exit(1 if malas else 0)
