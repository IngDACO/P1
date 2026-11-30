# -*- coding: utf-8 -*-
"""v715 · LOS TRES QUE VIO EL MANUAL DE IDENTIDAD (v714 § 10), ARREGLADOS («Arreglalos», 30/11/2026):

  1. la cabecera del menú lateral (`app.py`) con los tokens de la marca: la letra de la app (era 'Segoe UI', que no hay
     en Android ni en Mac) y el subtítulo en `SOBRE_MARCA` (era #b0c8e8, 3.2:1 contra el extremo claro);
  2. el icono de la app sin «ELEVATOR»: lo DIBUJA `core/iconos.py` desde la marca, dentro de la zona que no se recorta;
     la web instalable se llama «COPEX — Lift installation management»;
  3. el Home (`operaciones_ui`) con todo lo que se toca a 36 px como mínimo (v326; en v713, 28–30).
"""
import io
import json
import math
import os
import re
import sys

RAIZ = os.path.join("C:" + os.sep, "Users", "diego", "P1", "survey_app")
os.chdir(RAIZ)
sys.path.insert(0, RAIZ)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
FALLOS, N_OK = [], 0


def chk(q, cond, det=""):
    global N_OK
    if cond:
        N_OK += 1
        print("  ok   %s" % q)
    else:
        FALLOS.append(q)
        print("  FALLO %s%s" % (q, ("  -> " + str(det)[:400]) if det != "" else ""))


def fuente(rel):
    return io.open(os.path.join(RAIZ, rel), encoding="utf-8").read()


from core import theme as T                                                         # noqa: E402

print("== 1 · La cabecera del menú lateral, con los tokens de la marca ==")
APP = fuente("app.py")
_i = APP.index('st.markdown(f"""', APP.index("# ── Cabecera COPEX"))     # el CÓDIGO, no el comentario que lo explica
CAB = APP[_i:APP.index("unsafe_allow_html=True)", _i)]
chk("el degradado es el de la marca (`DEGRADADO_MARCA`)", "background:{_cpx_theme.DEGRADADO_MARCA};" in CAB, CAB[:300])
chk("⚠️ el subtítulo en `SOBRE_MARCA` (no #b0c8e8, 3.2:1)", "color:{_cpx_theme.SOBRE_MARCA};" in CAB and "#b0c8e8" not in CAB)
chk("⚠️ la letra de la app: sin `font-family` propia ('Segoe UI' cambiaba según el aparato)",
    "font-family" not in CAB and "Segoe" not in CAB)
chk("los tamaños de la escala (COPEX a FS_H2, el subtítulo a FS_SM)",
    "font-size:{_cpx_theme.FS_H2}px;font-weight:900;" in CAB and "font-size:{_cpx_theme.FS_SM}px;" in CAB)
chk("…y sigue diciendo «Lift installation management»", "Lift installation management" in CAB)

print("\n== 2 · El icono lo dibuja la marca, y no se recorta ==")
from PIL import Image                                                               # noqa: E402
from core import iconos as I                                                        # noqa: E402
for n in (192, 512):
    _f = Image.open(os.path.join(RAIZ, "static", "icon-%d.png" % n)).convert("RGB")
    _g = I.marca(n).convert("RGB")
    chk("⚠️ static/icon-%d.png ES el que dibuja `core/iconos.py` (nadie lo cambió a mano)" % n,
        _f.size == (n, n) and _f.tobytes() == _g.tobytes(), _f.size)
_fondo = I.degradado(512).convert("RGB")
chk("el fondo es el degradado de la marca: MARINO arriba a la izquierda, AZUL abajo a la derecha",
    _fondo.getpixel((0, 0)) == I._rgb(T.MARINO) and _fondo.getpixel((511, 511)) == I._rgb(T.AZUL))


def _radio_max(img, fondo):
    """La distancia al centro (en fracción del lado) del píxel de letra más lejano."""
    a, b = img.convert("RGB").tobytes(), fondo.convert("RGB").tobytes()
    n = img.size[0]
    r = 0.0
    for idx in range(0, len(a), 3):
        if a[idx:idx + 3] != b[idx:idx + 3]:
            p = idx // 3
            x, y = p % n, p // n
            r = max(r, math.hypot(x + .5 - n / 2, y + .5 - n / 2) / n)
    return r


_r = _radio_max(I.marca(512), _fondo)
chk("⚠️ la web instalable («maskable»): las letras dentro del círculo del 80 % (radio ≤ 0.40)", 0.2 < _r <= 0.40, _r)
_fg = I.marca(1024, fondo=False, escala=I.ESCALA_ANDROID)
_bb = _fg.getbbox()
_ra = max(math.hypot(x - 512, y - 512) for x in (_bb[0], _bb[2]) for y in (_bb[1], _bb[3])) / 1024
chk("⚠️ Android: el primer plano dentro del círculo que se ve (el 66 % central: radio ≤ 0.33)", 0.1 < _ra <= 0.33, _ra)
chk("la letra es la de la app (Source Sans, la que trae Streamlit)", "SourceSans" in I._letra(20).getname()[0])
_src = fuente("core/iconos.py")
chk("debajo de COPEX dice «LIFT» (era «ELEVATOR»)", 'sub="LIFT"' in _src and "ELEVATOR" not in _src.replace('decía «COPEX ELEVATOR»', ""))
_man = json.loads(fuente(os.path.join("static", "manifest.webmanifest")))
chk("la web instalable se llama «COPEX — Lift installation management», en inglés y sin «Elevator»",
    _man["name"] == "COPEX — Lift installation management" and "levator" not in json.dumps(_man)
    and "Análisis" not in json.dumps(_man, ensure_ascii=False), _man["name"])
chk("…con sus dos iconos y el color de la marca", {i["src"] for i in _man["icons"]} == {"icon-192.png", "icon-512.png"}
    and _man["theme_color"].lower() == T.MARINO)

print("\n== 3 · El Home: todo lo que se toca, al menos 36 px ==")
from core import operaciones_ui as HO                                               # noqa: E402
chk("`ALTO_TOQUE` = 36 (v326)", HO.ALTO_TOQUE == 36, HO.ALTO_TOQUE)
_mins = re.findall(r"min-height:(\d+)px", HO._CSS)
chk("⚠️ ningún `min-height` del Home por debajo de 36 px (y se leyeron, no es un paso en vacío)",
    len(_mins) >= 7 and min(int(x) for x in _mins) >= 36, _mins)
for k in ("opsr_", "opsw_p_", "opsn_v_", "opsp_", "opsx_", "opsw_j_", "opsk_"):
    _reg = [r for r in re.findall(r"[^{}]*\{[^{}]*\}", HO._CSS) if "st-key-%s" % k in r.split("{")[0] and "min-height" in r]
    chk("…%s: con su alto mínimo de 36" % k, _reg and all("min-height:36px" in r for r in _reg), _reg[:1])

print()
print("%d comprobaciones OK" % N_OK)
if FALLOS:
    print("HAY FALLOS: %d" % len(FALLOS))
    sys.exit(1)
print("TODO OK")
