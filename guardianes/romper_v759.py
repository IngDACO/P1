# -*- coding: utf-8 -*-
"""Bateria de roturas de v759 (lo visto al medir v758 en producción: las cuatro cifras de la barra de dinero cortadas
con el menú abierto —sin céntimos y 2 por fila por el ancho del bloque cuando las de ESA obra no caben— y una obra a
costo facturada por delante de lo trabajado que decía «Fully invoiced»).
⚠️ Verde de BASE primero (v459) y NO en paralelo con la suite (v455). Con TOPE de tiempo (v522). Cada rotura es una
LISTA de cambios (v526).

⚠️ Las marcadas son las que harían daño de verdad: una obra a costo cobrada de más que se da por «entera», un contrato
entero facturado que pasa a «por delante», cifras cortadas otra vez y una regla de CSS que no alcanza a las columnas.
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
G = "verif_v759"
TOPE_S = 900
IN = "core/invoices.py"
PU = "core/projects_ui.py"


def corre(g=G):
    """True = verde, False = rojo, None = COLGADO (supero el tope)."""
    try:
        r = subprocess.run([sys.executable, os.path.join(SCRW, g + ".py")],
                           cwd=RAIZ, capture_output=True, env=ENV, timeout=TOPE_S)
    except subprocess.TimeoutExpired:
        return None
    return r.returncode == 0


ROTURAS = [
    # ── (2) el caso de una obra a costo facturada de más ──
    ("⚠️ a costo, facturar por encima de lo trabajado vuelve a ser «Fully invoiced»", IN,
     [('    if not cerrado and not rev.get("sin_precio") and adelantado > 0.5:', '    if False:')]),
    ("⚠️ con precio cerrado, el contrato entero facturado pasa a «por delante»", IN,
     [('    if not cerrado and not rev.get("sin_precio") and adelantado > 0.5:',
       '    if not rev.get("sin_precio") and adelantado > 0.5:')]),
    ("un trabajo SIN precio con una factura pasa a «por delante» (sin valor con que compararse)", IN,
     [('    if not cerrado and not rev.get("sin_precio") and adelantado > 0.5:',
       '    if not cerrado and adelantado > 0.5:')]),
    ("unos céntimos de más (redondeos) ya cuentan como «por delante»", IN,
     [('    if not cerrado and not rev.get("sin_precio") and adelantado > 0.5:',
       '    if not cerrado and not rev.get("sin_precio") and adelantado > 0.005:')]),
    # ── (1) las cuatro cifras ──
    ("⚠️ las cifras vuelven a llevar céntimos (cortadas con el menú abierto)", PU,
     [('    _m = lambda v: _T.dinero(v, 0)                                     # noqa: E731',
       '    _m = lambda v: _T.dinero_justo(v)                                  # noqa: E731')]),
    ("el umbral baja de 600 px (las etiquetas ya no caben en cuatro)", PU,
     [('    return max(600, int(4 * (_w + 34) + 52))', '    return int(4 * (_w + 34) + 52)')]),
    ("⚠️ el umbral vuelve a ser fijo (700 px: a 650 van 2 por fila aunque quepan cuatro)", PU,
     [('f"@container (max-width:{_umbral}px){{{_ck}', 'f"@container (max-width:700px){{{_ck}')]),
    ("⚠️ las cuatro columnas salen FUERA del contenedor con clave (la regla de CSS no las alcanza)", PU,
     [('    k1, k2, k3, k4 = st.container(key=f"cpx_money_kpis_{pid}").columns(4)',
       '    k1, k2, k3, k4 = st.columns(4)')]),
    ("el bloque deja de ser un contenedor de CSS (`@container` no mide nada)", PU,
     [('+ f"{_ck}{{container-type:inline-size}}"', '+ f"{_ck}{{}}"')]),
    ("la regla de 2 por fila pierde el `flex-wrap` (siguen cuatro, más estrechas)", PU,
     [('f"{{flex-wrap:wrap!important}}{_ck}', 'f"{{}}{_ck}')]),
    ("un dígito mide 10 px (el umbral se queda corto y se cortan)", PU,
     [('        return sum(14 if c.isdigit() else 7 if c in ",." else 15', '        return sum(10 if c.isdigit() else 7 if c in ",." else 15')]),
    ("⚠️ la barra del «\\$» de markdown cuenta como carácter (umbral de más)", PU,
     [('for c in str(s).replace("\\\\", ""))', 'for c in str(s))')]),
    ("la regla mira solo la PRIMERA cifra, no la mayor", PU,
     [('    _w = max((_ancho(c) for c in cifras), default=0)', '    _w = _ancho(cifras[0]) if cifras else 0')]),
    ("sin presupuesto, «$0» en vez de «—»", PU,
     [('               _m(_pp) if _pp > 0 else "—"]', '               _m(_pp)]')]),
    ("⚠️ «Invoiced» enseña lo NO facturado (las etiquetas no usan las cifras del umbral)", PU,
     [('{_cifras[0]}', '{_cifras[1]}')]),
]

CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo",
           PU, [('def umbral_cuatro_cifras(cifras) -> int:', 'def umbral_cuatro_cifras(cifras) -> int:  # control')])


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
