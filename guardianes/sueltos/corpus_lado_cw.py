# -*- coding: utf-8 -*-
"""v751 · D1 del tracker: el lector del lado del contrapeso (`schindler.extract_counterweight_side`) contra los textos
de TODOS los planos de la oficina (los guarda `corpus_una_pasada.py` fuera del repo). Solo cuentas: las rutas llevan
nombres de obras.

Comprueba: cuántos planos traen la etiqueta, cuántos dan un lado, cuántos los dos (DUPLEX), y que ningún
«SIDE (LEFT/RIGHT)» aparece en una página SIN la etiqueta (la razón de mirar solo esas páginas).
"""
import glob
import json
import os
import re
import sys
from collections import Counter

RAIZ = os.path.join("C:" + os.sep, "Users", "diego", "P1", "survey_app")
TEXTOS = os.path.join("C:" + os.sep, "CopeX", "tracker", "corpus_textos")
sys.path.insert(0, RAIZ)
sys.stdout.reconfigure(encoding="utf-8", errors="replace")
from extractors import schindler as S        # noqa: E402

c, fuera = Counter(), 0
for f in sorted(glob.glob(os.path.join(TEXTOS, "*.json"))):
    if os.path.basename(f).startswith("_"):
        continue
    with open(f, encoding="utf-8") as fh:
        pags = [tuple(p) for p in json.load(fh)["paginas"]]
    S.page_texts = lambda _x, _p=pags: _p
    r = S.extract_counterweight_side(None)
    etiqueta = any("COUNTERWEIGHT LOCATION" in (a + b).upper() for a, b in pags)
    c["planos"] += 1
    c["con la etiqueta"] += etiqueta
    c["lado " + str(r["lado"])] += 1 if r["lados"] else 0
    c["los dos (duplex)"] += len(r["lados"]) > 1
    c["etiqueta sin valor"] += etiqueta and not r["lados"]
    fuera += sum(1 for a, b in pags if "COUNTERWEIGHT LOCATION" not in (a + b).upper()
                 and re.search(r"SIDE\s*\(\s*(LEFT|RIGHT)\s*\)", (a + b).upper()))
for k, v in sorted(c.items()):
    print(f"{k:22s} {v}")
print(f"{'SIDE(L/R) sin etiqueta':22s} {fuera}   ← debe ser 0")
sys.exit(1 if fuera else 0)
