# -*- coding: utf-8 -*-
"""El icono y la pantalla de arranque de COPEX, DIBUJADOS desde la marca (v715). Ver IDENTIDAD_VISUAL.md § 1.

Hasta v714 el icono (`static/icon-512.png`, el de la web instalable, la pestaña del navegador, la portada del informe
del cliente y la app Android) decía «COPEX ELEVATOR», y la app dice «Lift». Ahora sale de aquí: el degradado de la
marca (`theme.MARINO` → `theme.AZUL`, 135°), «COPEX» en blanco con la letra de la app (Source Sans, la que trae
Streamlit, en su peso Black) y «LIFT» en `theme.SOBRE_MARCA`. Todo dentro del 66 % central, la zona que Android y
la web instalable («maskable») no recortan.

`python -m core.iconos` (desde `survey_app`) vuelve a escribir `static/icon-192.png` e `icon-512.png`, y, si existe
la carpeta de la app Android (`C:\\Users\\diego\\copex_mobile`), sus `assets/` para `@capacitor/assets`.
`verif_v715` dibuja el icono en memoria y lo compara con el fichero: si alguien lo cambia a mano, salta.
"""
import glob
import os

from PIL import Image, ImageDraw, ImageFont

from core import theme as T

ESTATICO = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "static")
ANDROID = r"C:\Users\diego\copex_mobile\assets"
ESCALA_ANDROID = 0.72    # el primer plano de Android solo enseña el 66 % central: «COPEX» a un 49 % del ancho


def _rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) for i in (0, 2, 4))


def _letra(px, peso=b"Black"):
    """Source Sans (la variable que trae Streamlit) en el peso pedido."""
    import streamlit
    d = os.path.join(os.path.dirname(streamlit.__file__), "static")
    f = sorted(glob.glob(os.path.join(d, "**", "SourceSansVF-Upright*"), recursive=True))[0]
    ft = ImageFont.truetype(f, px)
    ft.set_variation_by_name(peso)
    return ft


def degradado(lado) -> Image.Image:
    """El degradado de la marca a 135° (de arriba a la izquierda, MARINO, a abajo a la derecha, AZUL)."""
    import numpy as np
    a, b = np.array(_rgb(T.MARINO), float), np.array(_rgb(T.AZUL), float)
    i = np.arange(lado, dtype=float)
    k = (i[None, :] + i[:, None]) / (2 * (lado - 1))
    return Image.fromarray(np.round(a + (b - a) * k[..., None]).astype("uint8"), "RGB")


def _espaciado(draw, centro_x, y, texto, letra, color, tracking):
    """Texto centrado con espacio entre letras (`letter-spacing`, en fracción del tamaño)."""
    anchos = [draw.textlength(c, font=letra) for c in texto]
    extra = letra.size * tracking
    total = sum(anchos) + extra * (len(texto) - 1)
    x = centro_x - total / 2
    for c, w in zip(texto, anchos):
        draw.text((x, y), c, font=letra, fill=color, anchor="ls")
        x += w + extra


def marca(lado, fondo=True, sub="LIFT", escala=1.0) -> Image.Image:
    """El icono a `lado` px. `fondo=False`: solo las letras, sobre transparente (el primer plano de Android, que solo
    enseña el 66 % central: ahí va con `escala` 0.72, y «COPEX» ocupa el 49 % del ancho)."""
    img = degradado(lado).convert("RGBA") if fondo else Image.new("RGBA", (lado, lado), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    grande = _letra(round(lado * 0.19 * escala))
    _base = lado * (0.5 + 0.03 * escala)
    _espaciado(d, lado / 2, _base, "COPEX", grande, (255, 255, 255, 255), 0.14)
    if sub:
        peq = _letra(round(lado * 0.075 * escala), b"Bold")
        _espaciado(d, lado / 2, _base + lado * 0.13 * escala, sub, peq, _rgb(T.SOBRE_MARCA) + (255,), 0.32)
    return img


def arranque(lado=2732) -> Image.Image:
    """La pantalla de arranque de Android: la marca con «Lift installation management» (sin mayúsculas forzadas)."""
    img = degradado(lado).convert("RGBA")
    d = ImageDraw.Draw(img)
    _espaciado(d, lado / 2, lado * 0.5, "COPEX", _letra(round(lado * 0.085)), (255, 255, 255, 255), 0.18)
    _espaciado(d, lado / 2, lado * 0.5 + lado * 0.05, "Lift installation management", _letra(round(lado * 0.026), b"Regular"),
               _rgb(T.SOBRE_MARCA) + (255,), 0.0)
    return img


def escribir(android=True) -> list:
    out = []
    for n in (192, 512):
        p = os.path.join(ESTATICO, "icon-%d.png" % n)
        marca(n).convert("RGB").save(p, optimize=True)
        out.append(p)
    if android and os.path.isdir(ANDROID):
        marca(1024).convert("RGB").save(os.path.join(ANDROID, "icon.png"))
        marca(1024, fondo=False, escala=ESCALA_ANDROID).save(os.path.join(ANDROID, "icon-foreground.png"))
        degradado(1024).save(os.path.join(ANDROID, "icon-background.png"))
        arranque().convert("RGB").save(os.path.join(ANDROID, "splash.png"))
        arranque().convert("RGB").save(os.path.join(ANDROID, "splash-dark.png"))
        out += [os.path.join(ANDROID, x) for x in ("icon.png", "icon-foreground.png", "icon-background.png",
                                                   "splash.png", "splash-dark.png")]
    return out


if __name__ == "__main__":
    for p in escribir():
        print("escrito", p)
