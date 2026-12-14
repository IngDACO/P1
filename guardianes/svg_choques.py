# -*- coding: utf-8 -*-
"""v752 · #47 del tracker: ¿algún TEXTO de un dibujo cruza una FORMA (una línea, el borde de un rectángulo, un trazo)
u otro texto? Hasta v751 los guardianes medían texto contra texto; el rótulo «standard stack» cruzaba su barra de 36 px
en los 4 cálculos reales de Rails, y la cifra del corte de Buffers caía sobre el rayado.

`choques(svg)` devuelve una lista de choques legibles (vacía = nada se cruza). Mide:
  · la caja de cada `<text>` con `core.texto_svg.ancho` (el mismo ancho con que la app mide al dibujar) y su alto por el
    tamaño de letra (de 0,72·tam por encima de la línea base a 0,22·tam por debajo);
  · los segmentos de cada `<line>`, los bordes de cada `<rect>` y los tramos M/L de cada `<path>`;
  · otro `<text>` (solape de cajas);
  · y el borde del propio dibujo (`viewBox`): un texto que se sale se pierde en el PDF y en pantalla.
Un trazo TAPADO no cuenta: si después de él, y antes del texto, se pinta un rectángulo opaco que cubre la caja del texto
(el «≈» de la cota de Buffers va sobre un cuadro blanco que corta la línea), el texto se lee limpio.
Un rectángulo cuya caja contiene ENTERA la del texto tampoco: el texto va dentro (el «CAR STRIKER» blanco en su barra).

⚠️ Trampa 12: una sonda negativa no vale hasta ver que caza lo malo. `validar()` la prueba con casos conocidos.
Desde v752 la MEDIDA vive en la app (`core/svg_geom.py`): la usan los dibujos para colocar sus rótulos y este
guardián para comprobarlos. Por eso aquí se quedan los casos conocidos (`validar`): si la medida se
estropea, se ve aquí y no solo en un «0 choques».
"""
import os
import sys

RAIZ = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "survey_app")
if RAIZ not in sys.path:
    sys.path.insert(0, RAIZ)
from core.svg_geom import NoMedible, choques, colocar, piezas   # noqa: E402,F401  (la medida vive en la app)


def validar() -> list:
    """Los casos conocidos: devuelve lo que la sonda NO supo ver (vacío = la sonda sirve)."""
    mal = []
    cruz = ('<svg><line x1="0" y1="20" x2="200" y2="20" stroke="#000"/>'
            '<text x="10" y="23" font-size="10">texto encima</text></svg>')
    if not choques(cruz):
        mal.append("un texto sobre una línea")
    barra = ('<svg><rect x="30" y="10" width="36" height="200" fill="#eee" stroke="#888"/>'
             '<text x="48" y="100" text-anchor="middle" font-size="6.5">standard stack</text></svg>')
    if not choques(barra):
        mal.append("un rótulo más ancho que su barra")
    tapado = ('<svg><line x1="24" y1="60" x2="24" y2="130" stroke="#000"/>'
              '<rect x="18" y="89" width="12" height="12" fill="#ffffff"/>'
              '<text x="24" y="98" text-anchor="middle" font-size="9">≈</text></svg>')
    if choques(tapado):
        mal.append("un texto sobre un cuadro opaco que corta la línea (no es choque)")
    dentro = ('<svg><rect x="0" y="0" width="300" height="20" fill="#1a3a5c"/>'
              '<text x="150" y="14" text-anchor="middle" font-size="8">CAR STRIKER</text></svg>')
    if choques(dentro):
        mal.append("un texto dentro de su barra (no es choque)")
    dos = '<svg><text x="10" y="20" font-size="10">uno</text><text x="14" y="22" font-size="10">dos</text></svg>'
    if not choques(dos):
        mal.append("dos textos que se pisan")
    encima = ('<svg><text x="10" y="23" font-size="10">texto debajo</text>'
              '<line x1="0" y1="20" x2="200" y2="20" stroke="#000"/></svg>')
    if not choques(encima):
        mal.append("una línea pintada DESPUÉS, encima del texto")
    fuera = '<svg viewBox="0 0 100 50"><text x="60" y="20" font-size="10">se sale por la derecha</text></svg>'
    if not choques(fuera):
        mal.append("un texto que se sale del dibujo")
    limpio = ('<svg viewBox="0 0 300 60"><line x1="0" y1="40" x2="300" y2="40" stroke="#000"/>'
              '<text x="10" y="30" font-size="10">texto sobre la línea</text></svg>')
    if choques(limpio):
        mal.append("un texto por encima de una línea, sin tocarla (no es choque)")
    # una cota vertical (girada −90°) al lado de su línea vertical: no la toca; la misma, encima de la línea, sí
    al_lado = ('<svg viewBox="0 0 100 200"><line x1="40" y1="20" x2="40" y2="180" stroke="#000"/>'
               '<text x="35" y="100" text-anchor="middle" font-size="9" transform="rotate(-90 35 100)">'
               'DBPW 815.0</text></svg>')
    if choques(al_lado):
        mal.append("una cota girada junto a su línea, sin tocarla (no es choque)")
    if not choques(al_lado.replace('x1="40"', 'x1="33"').replace('x2="40"', 'x2="33"')):
        mal.append("una cota girada atravesada por su línea")
    try:
        choques('<svg><g transform="translate(10,0)"><text x="0" y="10">x</text></g></svg>')
        mal.append("un <g transform> medido como si no lo tuviera")
    except NoMedible:
        pass
    flecha = ('<svg><polygon points="40,10 36,20 44,20" fill="#c0392b"/>'
              '<text x="40" y="18" text-anchor="middle" font-size="9">HKP 520</text></svg>')
    if not choques(flecha):
        mal.append("un texto sobre una flecha (polygon)")
    plomo = '<svg><circle cx="50" cy="20" r="4" fill="#fff" stroke="#000"/><text x="50" y="22" font-size="8">C1</text></svg>'
    if not choques(plomo):
        mal.append("un texto sobre un círculo")
    try:
        choques('<svg><path d="M0,0 C10,10 20,20 30,0"/></svg>')
        mal.append("un <path> con curvas medido como si fueran rectas")
    except NoMedible:
        pass
    # `colocar`: con el primer sitio ocupado por una línea, el segundo; con todo ocupado, el primero
    _base = '<svg viewBox="0 0 200 60"><line x1="0" y1="20" x2="200" y2="20" stroke="#000"/>'
    if colocar(_base, [(100, 23), (100, 45)], "964.8", 9) != (100, 45):
        mal.append("colocar() no salta el sitio que cruza una línea")
    if colocar(_base, [(100, 23), (100, 21)], "964.8", 9) != (100, 23):
        mal.append("colocar() sin sitio libre no vuelve al primero")
    if colocar(_base, [(195, 45), (100, 45)], "964.8", 9) != (100, 45):
        mal.append("colocar() acepta un sitio que se sale del dibujo")
    debajo = ('<svg><text x="10" y="20" font-size="10">P1</text>'
              '<polygon points="0,0 60,0 60,40 0,40" fill="#f7fafd" fill-opacity="0.55" stroke="#9aa7b8"/></svg>')
    if not any("under a shape" in c for c in choques(debajo)):
        mal.append("un texto tapado por una losa translúcida pintada después")
    encima_cara = ('<svg><line x1="0" y1="20" x2="100" y2="20" stroke="#000"/>'
                   '<polygon points="0,0 100,0 100,40 0,40" fill="#4d8fd0" fill-opacity="0.95"/>'
                   '<text x="40" y="24" font-size="9" fill="#fff">CAR</text></svg>')
    if choques(encima_cara):
        mal.append("un texto sobre una cara opaca que tapa la línea de debajo (no es choque)")
    # un texto OBLICUO (−30°) junto a una línea paralela, sin tocarla: limpio. Su caja envolvente sí la cruza, así que
    # esto solo pasa midiendo en el marco del texto (los dibujos de hoy solo giran −90°, donde las dos coinciden)
    oblicuo = ('<svg viewBox="0 0 200 200"><line x1="44.34" y1="60.20" x2="113.62" y2="20.20" stroke="#000"/>'
               '<text x="50" y="50" font-size="10" transform="rotate(-30 50 50)">ABCDEF</text></svg>')
    if choques(oblicuo):
        mal.append("un texto oblicuo junto a su línea (no es choque: se mide en su marco)")
    return mal
