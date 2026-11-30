# -*- coding: utf-8 -*-
"""El manual de identidad visual (`IDENTIDAD_VISUAL.md`) dice lo mismo que el código (v714).

El usuario pidió «un archivo en el que se tengan todas las reglas de imagen de la app; vamos a mantener un manual».
Un manual que nadie compara se queda viejo en silencio (como CLAUDE.md, que llegó a decir cosas reemplazadas hacía
meses). Esto lo compara en cada suite: los tokens de color de `theme.py` (todos, y con su valor), la escala de letra,
la paleta categórica, el tema oficial (`config.toml`), los tintes de estado del Home y el degradado de la marca.
Y la sonda se valida con un manual ROTO (trampa 12): si no lo ve, no vale su verde.
"""
import io
import os
import re
import sys

RAIZ = os.path.join("C:" + os.sep, "Users", "diego", "P1")
APP = os.path.join(RAIZ, "survey_app")
os.chdir(APP)
sys.path.insert(0, APP)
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


MANUAL = io.open(os.path.join(RAIZ, "IDENTIDAD_VISUAL.md"), encoding="utf-8").read()
from core import theme as T                                                     # noqa: E402
from core import operaciones_ui as HO                                           # noqa: E402

_HEX = re.compile(r"^#[0-9a-fA-F]{6}$")


def tokens_manual(txt) -> dict:
    """`| `NOMBRE` | `#hex` |` → {NOMBRE: #hex}."""
    return {m.group(1): m.group(2).lower() for m in re.finditer(r"^\| `([A-Z_]+)` \| `(#[0-9a-fA-F]{6})` \|", txt, re.M)}


def escala_manual(txt) -> dict:
    return {m.group(1): int(m.group(2)) for m in re.finditer(r"^\| `(FS_[A-Z0-9]+)` \| (\d+) \|", txt, re.M)}


def tema_manual(txt) -> dict:
    return {m.group(1): m.group(2) for m in re.finditer(r"^\| `([a-zA-Z]+)` \| `([^`]+)` \|", txt, re.M)}


def tintes_manual(txt) -> dict:
    return {m.group(1): (m.group(2).lower(), m.group(3).lower())
            for m in re.finditer(r"^\| (Rojo|Ámbar|Verde|Gris) \| `(#[0-9a-fA-F]{6})` \| `(#[0-9a-fA-F]{6})` \|", txt, re.M)}


def paleta_manual(txt) -> list:
    i = txt.find("### 2.4")
    bloque = txt[i:txt.find("Los trabajos del tablero", i)] if i >= 0 else ""
    return [h.lower() for h in re.findall(r"`(#[0-9a-fA-F]{6})`", bloque)]


def comprueba(txt) -> list:
    """Las diferencias entre un manual y el código. [] = dicen lo mismo."""
    dif = []
    codigo = {n: v.lower() for n, v in vars(T).items() if n.isupper() and isinstance(v, str) and _HEX.match(v)}
    man = tokens_manual(txt)
    for n, v in codigo.items():
        if n not in man:
            dif.append("token sin documentar: %s %s" % (n, v))
        elif man[n] != v:
            dif.append("token distinto: %s código %s · manual %s" % (n, v, man[n]))
    for n in man:
        if n not in codigo:
            dif.append("el manual cita un token que no existe: %s" % n)
    esc = escala_manual(txt)
    for n in [x for x in vars(T) if re.match(r"^FS_[A-Z0-9]+$", x)]:
        if esc.get(n) != getattr(T, n):
            dif.append("escala: %s código %s · manual %s" % (n, getattr(T, n), esc.get(n)))
    if sorted(esc.values()) != sorted(T.ESCALA_FS):
        dif.append("la escala del manual no es ESCALA_FS: %s" % sorted(esc.values()))
    if paleta_manual(txt) != [h.lower() for h in T.PALETA]:
        dif.append("paleta: %s" % paleta_manual(txt))
    cfg = io.open(os.path.join(APP, ".streamlit", "config.toml"), encoding="utf-8").read()
    _th = cfg[cfg.index("[theme]"):]
    tema = {m.group(1): m.group(2) for m in re.finditer(r'^(\w+)\s*=\s*"([^"]+)"', _th, re.M)}
    tman = tema_manual(txt)
    for k, v in tema.items():
        if tman.get(k, "").lower() != v.lower():
            dif.append("tema: %s config %s · manual %s" % (k, v, tman.get(k)))
    tin = tintes_manual(txt)
    for nombre, (bg, tx) in (("Rojo", (HO.ROJO_BG, HO.ROJO_TX)), ("Ámbar", (HO.AMBAR_BG, HO.AMBAR_TX)),
                             ("Verde", (HO.VERDE_BG, HO.VERDE_TX)), ("Gris", (HO.GRIS_BG, HO.GRIS_TX))):
        if tin.get(nombre) != (bg.lower(), tx.lower()):
            dif.append("tinte %s: código %s · manual %s" % (nombre, (bg, tx), tin.get(nombre)))
    if "`DEGRADADO_MARCA` = `%s`" % T.DEGRADADO_MARCA not in txt:
        dif.append("el degradado de la marca no es el del código: %s" % T.DEGRADADO_MARCA)
    return dif


print("== 1 · El manual dice lo mismo que el código ==")
_d = comprueba(MANUAL)
chk("se leyeron los tokens, la escala, el tema, los tintes y la paleta (no es un paso en vacío)",
    len(tokens_manual(MANUAL)) >= 14 and len(escala_manual(MANUAL)) == 9 and len(tema_manual(MANUAL)) >= 5
    and len(tintes_manual(MANUAL)) == 4 and len(paleta_manual(MANUAL)) == 12,
    (len(tokens_manual(MANUAL)), len(escala_manual(MANUAL)), len(tema_manual(MANUAL)), len(tintes_manual(MANUAL)),
     len(paleta_manual(MANUAL))))
chk("⚠️ IDENTIDAD_VISUAL.md y el código coinciden (tokens, escala, paleta, tema, tintes, degradado)", not _d, _d)

print("\n== 2 · La sonda VE un manual roto (trampa 12) ==")
_casos = [("un color cambiado", MANUAL.replace("| `AZUL` | `#2e6da4` |", "| `AZUL` | `#2e6da5` |", 1)),
          ("un token que falta", re.sub(r"^\| `PISTA` \|.*\n", "", MANUAL, flags=re.M)),
          ("un tamaño fuera", MANUAL.replace("| `FS_MD` | 13 |", "| `FS_MD` | 12.5 |", 1)),
          ("la paleta en otro orden", MANUAL.replace("`#2e6da4` · `#BA7517`", "`#BA7517` · `#2e6da4`", 1)),
          ("un tinte cambiado", MANUAL.replace("| Ámbar | `#fff4e0` | `#8a5600` |", "| Ámbar | `#fff4e0` | `#c77700` |", 1)),
          ("el tema cambiado", MANUAL.replace("| `primaryColor` | `#2e6da4` |", "| `primaryColor` | `#ff4b4b` |", 1)),
          ("el degradado cambiado", MANUAL.replace("linear-gradient(135deg,#1a3a5c,#2e6da4)",
                                                   "linear-gradient(90deg,#1a3a5c,#2e6da4)"))]
for nombre, roto in _casos:
    chk("ve %s" % nombre, roto != MANUAL and comprueba(roto), nombre)

print("\n== 3 · La marca usa los tokens (login y Home) ==")
_au = io.open(os.path.join(APP, "core", "auth_ui.py"), encoding="utf-8").read()
chk("el login pinta la marca con `DEGRADADO_MARCA` y `SOBRE_MARCA`",
    "background:{T.DEGRADADO_MARCA}" in _au and "color:{T.SOBRE_MARCA}" in _au)
chk("…con la escala de letra (el logotipo a FS_H1, 34 px; en el móvil, FS_H2)",
    ".lg-logo{{font-size:{T.FS_H1}px;font-weight:900;letter-spacing:.18em" in _au
    and ".lg-logo{{font-size:{T.FS_H2}px}}" in _au)
chk("`theme.icono` existe y pinta la fuente de los iconos", "Material Symbols Rounded" in T.icono("folder_open"))

print()
print("%d comprobaciones OK" % N_OK)
if FALLOS:
    print("HAY FALLOS: %d" % len(FALLOS))
    sys.exit(1)
print("TODO OK")
