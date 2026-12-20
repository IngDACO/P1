# -*- coding: utf-8 -*-
"""Bateria de roturas de v760 (los controles segmentados `cpxseg_*` en filas REPARTIDAS: el CSS del kit en theme.py y
la regla por control de core/segmentado.py, instalada por botones.instalar()).
⚠️ Verde de BASE primero (v459) y NO en paralelo con la suite (v455). Con TOPE de tiempo (v522). Cada rotura es una
LISTA de cambios (v526).

⚠️ Las marcadas son las que harían daño de verdad: un control que vuelve a partir «To-do», opciones cortadas en una
celda, un generador consumido (el control sin opciones), una pantalla que cae por un fallo al calcular y los
verticales centrados.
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
G = "verif_v760"
TOPE_S = 900
TH = "core/theme.py"
SG = "core/segmentado.py"
BO = "core/botones.py"


def corre(g=G):
    """True = verde, False = rojo, None = COLGADO (supero el tope)."""
    try:
        r = subprocess.run([sys.executable, os.path.join(SCRW, g + ".py")],
                           cwd=RAIZ, capture_output=True, env=ENV, timeout=TOPE_S)
    except subprocess.TimeoutExpired:
        return None
    return r.returncode == 0


ROTURAS = [
    # ── el CSS del kit ──
    ("la raya entre opciones desaparece (hueco 0)", TH,
     [('  gap: 1px !important; display: inline-flex !important; background: {BORDE};',
       '  gap: 0 !important; display: inline-flex !important; background: {BORDE};')]),
    ("⚠️ el grupo no se parte en filas (se sale del teléfono)", TH,
     [('  flex-wrap: wrap !important; max-width: 100%; align-items: stretch !important;',
       '  max-width: 100%; align-items: stretch !important;')]),
    ("vuelve la franja gris arriba y abajo de una fila (sin `align-items: stretch`)", TH,
     [('  flex-wrap: wrap !important; max-width: 100%; align-items: stretch !important;',
       '  flex-wrap: wrap !important; max-width: 100%;')]),
    ("el bloque no es un contenedor (las reglas `@container` no miden nada)", TH,
     [('[class*="st-key-cpxseg_"] {{ width: 100% !important; container-type: inline-size; }}',
       '[class*="st-key-cpxseg_"] {{ width: 100% !important; }}')]),
    ("el bloque no toma todo el ancho (mide su contenido, no su hueco)", TH,
     [('[class*="st-key-cpxseg_"] {{ width: 100% !important; container-type: inline-size; }}',
       '[class*="st-key-cpxseg_"] {{ container-type: inline-size; }}')]),
    ("las opciones no crecen (la fila no se llena)", TH,
     [('  margin: 0 !important; flex: 1 1 auto; display: flex !important; background: #fff;',
       '  margin: 0 !important; display: flex !important; background: #fff;')]),
    ("vuelve el borde a la derecha de cada opción (raya doble con el hueco)", TH,
     [('  flex: 1 1 auto; display: flex !important; align-items: center;\n}}',
       '  flex: 1 1 auto; display: flex !important; align-items: center;\n  border-right: 1px solid {BORDE};\n}}')]),
    ("⚠️ los verticales también se centran (Xero)", TH,
     [('[class*="st-key-cpxseg_"] div[role="radiogroup"][aria-orientation="horizontal"] [data-testid="stRadioOption"] '
       '> div {{\n  justify-content: center;',
       '[class*="st-key-cpxseg_"] div[role="radiogroup"] [data-testid="stRadioOption"] > div {{\n  justify-content: center;')]),
    ("⚠️ en el teléfono vuelven los 14 px (las pestañas de la obra parten «To-do» otra vez)", TH,
     [('{{ padding: 6px 8px !important; min-height: 44px; }}', '{{ padding: 6px 14px !important; min-height: 44px; }}')]),
    ("en el teléfono, 35 px de alto (cortos para el dedo)", TH,
     [('{{ padding: 6px 8px !important; min-height: 44px; }}', '{{ padding: 6px 8px !important; }}')]),
    ("el corte del teléfono del CSS ya no es el de la regla (600 en vez de 640)", TH,
     [('@media (max-width: 640px) {{\n  [class*="st-key-cpxseg_"]', '@media (max-width: 600px) {{\n  [class*="st-key-cpxseg_"]')]),
    # ── la regla de cada control ──
    ("⚠️ una holgura de 30 px (las pestañas de la obra se apilan aunque quepan en una línea)", SG,
     [('HOLGURA_PX = 2 ', 'HOLGURA_PX = 30 ')]),
    ("⚠️ el reparto redondea hacia abajo (7 en 2 filas → 3 + 3 + 1)", SG,
     [('        k = math.ceil(n / filas)', '        k = n // filas')]),
    ("⚠️ los iconos no cuentan (la estimación se queda corta: textos cortados en su celda)", SG,
     [('ICONO_PX = 14.0 ', 'ICONO_PX = 0.0 ')]),
    ("⚠️ la negrita de la elegida no cuenta", SG,
     [('    neg = [ancho_texto(e, True) + 2 * relleno for e in etiquetas]',
       '    neg = [ancho_texto(e) + 2 * relleno for e in etiquetas]')]),
    ("las celdas no comprueban que la opción más ancha quepa", SG,
     [('        umbral = min(umbral, k * mayor + (k - 1) + 2)', '        umbral = min(umbral, umbral)')]),
    ("el teléfono usa los umbrales del escritorio", SG,
     [('    rep_m, rep_e = repartos(etiquetas, RELLENO_MOVIL_PX), repartos(etiquetas, RELLENO_PX)',
       '    rep_m, rep_e = repartos(etiquetas, RELLENO_PX), repartos(etiquetas, RELLENO_PX)')]),
    ("la clase va una sola vez (puede perder contra el CSS del kit)", SG,
     [('    sel = f".{c}.{c}"', '    sel = f".{c}"')]),
    ("la clase no cambia lo raro por «-» (un correo en la clave: la regla no alcanza a su control)", SG,
     [('    return "st-key-" + re.sub(r"[^a-zA-Z0-9_-]", "-", str(clave).strip())',
       '    return "st-key-" + str(clave).strip()')]),
    ("las celdas sin el «- 1px» (con el hueco no caben y saltan de fila)", SG,
     [('f"{g}>div{{flex:1 1 calc({100 / k:.4f}% - 1px)!important}}}}"', 'f"{g}>div{{flex:1 1 {100 / k:.4f}%!important}}}}"')]),
    # ── el envoltorio ──
    ("⚠️ el generador se consume y Streamlit recibe el ORIGINAL ya vacío", SG,
     [('            return orig(self, label, ops, *args, **kwargs)', '            return orig(self, label, options, *args, **kwargs)')]),
    ("un vertical también lleva regla", SG,
     [('        if isinstance(key, str) and key.startswith(PREFIJO) and kwargs.get("horizontal"):',
       '        if isinstance(key, str) and key.startswith(PREFIJO):')]),
    ("cualquier clave lleva regla", SG,
     [('        if isinstance(key, str) and key.startswith(PREFIJO) and kwargs.get("horizontal"):',
       '        if isinstance(key, str) and kwargs.get("horizontal"):')]),
    ("⚠️ un fallo al calcular tumba la pantalla", SG,
     [('            except Exception as e:                      # el control se pinta igual, sin repartir',
       '            except ZeroDivisionError as e:              # el control se pinta igual, sin repartir')]),
    ("se ignora el `format_func`", SG,
     [('                regla = css(key, [str(ff(o)) for o in ops])', '                regla = css(key, [str(o) for o in ops])')]),
    ("la clave por posición no se lee", SG,
     [('        key = kwargs.get("key", args[2] if len(args) > 2 else None)', '        key = kwargs.get("key")')]),
    ("`instalar()` envuelve dos veces si se llama dos", SG,
     [('    if not getattr(orig, _MARCA, False):\n        setattr(DeltaGenerator, "radio", _envolver(orig))',
       '    if True:\n        setattr(DeltaGenerator, "radio", _envolver(orig))')]),
    ("`st.radio` no se vuelve a ligar (la app llama a `st.radio`, no al envuelto)", SG,
     [('        st.radio = getattr(_p, "radio")', '        pass')]),
    ("⚠️ `botones.instalar()` no instala los segmentados", BO,
     [('    if segmentado.instalar():\n        hechos.append("radio")', '    if False:\n        hechos.append("radio")')]),
    # ── la app ──
    ("⚠️ el filtro de Invoices (creado por `filtrar`, con la clave que le pasan) dentro de un contenedor horizontal",
     "core/invoices_ui.py",
     [('    _rows = filtrar(facturas, "fac", "cpxseg_fac_filt")\n',
       '    with st.container(horizontal=True):\n        _rows = filtrar(facturas, "fac", "cpxseg_fac_filt")\n')]),
]
CONTROL = ("CONTROL: un comentario inocuo no puede poner nada rojo",
           SG, [('def repartos(etiquetas, relleno=RELLENO_PX) -> list:',
                 'def repartos(etiquetas, relleno=RELLENO_PX) -> list:  # control')])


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
