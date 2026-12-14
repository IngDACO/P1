"""v753 · #36/#40 del tracker: mide `schindler.extract_lift_numbers` (LIFT NUMBER (S)) sobre el corpus de planos de la
oficina, ya pasado a texto (`C:\\CopeX\\tracker\\corpus_textos\\*.json`, una lista de páginas (texto, plano) por plano;
FUERA del repo: son planos reales).

Imprime SOLO recuentos y la FORMA de los nombres con las cifras tapadas («Lift 9A.9»): el repo es público y los
nombres de obra y de ascensor de los planos no salen de C:\\CopeX.

Medido al escribir v753: 451 planos, 28 con la etiqueta, 27 dan nombre (23 uno, 4 dos) y ninguno sin la etiqueta.

    cd C:\\Users\\diego\\P1\\survey_app ; py -3.12 ..\\guardianes\\sueltos\\corpus_lift_numbers.py
"""
import collections
import glob
import json
import os
import re
import sys

sys.stdout.reconfigure(encoding="utf-8")
sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "..", "survey_app"))

from extractors import schindler as S        # noqa: E402

CORPUS = r"C:\CopeX\tracker\corpus_textos"
_ETQ = re.compile(r"LIFT\s*NUMBER\s*\(\s*S\s*\)", re.I)


def main():
    c = collections.Counter()
    formas = collections.Counter()
    sin_etiqueta_con_nombre = 0
    ficheros = [f for f in sorted(glob.glob(os.path.join(CORPUS, "*.json")))
                if not os.path.basename(f).startswith("_")]
    if not ficheros:
        print(f"Sin corpus en {CORPUS}: nada que medir.")
        return 1
    original = S.page_texts
    try:
        for f in ficheros:
            with open(f, encoding="utf-8") as fh:
                pags = [tuple(p) for p in json.load(fh)["paginas"]]
            S.page_texts = lambda _x, _p=pags: _p
            r = S.extract_lift_numbers(None)
            c["planos"] += 1
            c[f"{len(r)} nombre(s)"] += 1
            etq = any(_ETQ.search(a + b) for a, b in pags)
            c["con etiqueta"] += etq
            if r and not etq:
                sin_etiqueta_con_nombre += 1
            for n in r:
                formas[re.sub(r"\d", "9", n)] += 1
    finally:
        S.page_texts = original
    print(dict(c))
    print(dict(formas))
    print("con nombre SIN la etiqueta:", sin_etiqueta_con_nombre)
    return 0


if __name__ == "__main__":
    sys.exit(main())
