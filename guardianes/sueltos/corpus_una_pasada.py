# -*- coding: utf-8 -*-
"""v751 · D5 del tracker (14/12/2026): ¿leer cada página UNA vez da EXACTAMENTE el mismo texto que las dos pasadas?

Decisión del usuario: «no quiero perder calidad, la lectura total y correcta de los planos es fundamental». Por eso la
pasada única (`schindler._page_texts_una_pasada`) solo entra en `page_texts` si, en TODOS los planos de la oficina y en
cada página, el texto posicional y el plano salen carácter por carácter iguales que con las dos pasadas de v750
(`_page_text_positional(page)` + `page.extract_text()`). Si son iguales, todo lo que se lee de ellos es igual.

Uso (solo lectura; no toca la app ni ningún PDF):
    cd C:\\Users\\diego\\P1\\survey_app
    py -3.12 ..\\guardianes\\sueltos\\corpus_una_pasada.py [procesos]

Los planos viven FUERA del repo (`CARPETA`), y los textos de cada uno se guardan también fuera (`SALIDA`) para
escribir lectores nuevos sin volver a leer los PDF (D1, el lado del contrapeso, salió de ahí). Imprime solo cuentas y
tiempos: las rutas de los planos llevan nombres de obras (el repo es público).
"""
import hashlib
import io
import json
import os
import sys
import time
import traceback
from concurrent.futures import ProcessPoolExecutor, as_completed

RAIZ = os.path.join("C:" + os.sep, "Users", "diego", "P1", "survey_app")
CARPETA = os.path.join("C:" + os.sep, "CopeX", "Lifts")
SALIDA = os.path.join("C:" + os.sep, "CopeX", "tracker", "corpus_textos")


def _uno(ruta):
    sys.path.insert(0, RAIZ)
    import logging
    logging.disable(logging.WARNING)
    from pypdf import PdfReader
    from extractors import schindler as S

    r = {"ruta": ruta, "paginas": 0, "iguales": 0, "distintas": [], "t_hoy": 0.0, "t_nuevo": 0.0, "error": ""}
    try:
        data = open(ruta, "rb").read()
        t0 = time.perf_counter()
        hoy = []
        for page in PdfReader(io.BytesIO(data)).pages:          # v750: dos pasadas por página
            try:
                pos = S._page_text_positional(page)
            except Exception:
                pos = ""
            try:
                pl = page.extract_text() or ""
            except Exception:
                pl = ""
            hoy.append((pos, pl))
        r["t_hoy"] = time.perf_counter() - t0
        t0 = time.perf_counter()
        nuevo = [S._page_texts_una_pasada(p) for p in PdfReader(io.BytesIO(data)).pages]   # un lector NUEVO
        r["t_nuevo"] = time.perf_counter() - t0
        r["paginas"] = len(hoy)
        for i, (a, b) in enumerate(zip(hoy, nuevo)):
            if tuple(a) == tuple(b):
                r["iguales"] += 1
            else:
                r["distintas"].append({"pag": i, "pos_igual": a[0] == b[0], "plano_igual": a[1] == b[1]})
        if len(nuevo) != len(hoy):
            r["distintas"].append({"pag": -1, "n_hoy": len(hoy), "n_nuevo": len(nuevo)})
        h = hashlib.md5(ruta.encode("utf-8")).hexdigest()[:12]
        with open(os.path.join(SALIDA, h + ".json"), "w", encoding="utf-8") as f:
            json.dump({"ruta": ruta, "paginas": hoy}, f, ensure_ascii=False)
    except Exception:
        r["error"] = traceback.format_exc()[-600:]
    return r


def main():
    os.makedirs(SALIDA, exist_ok=True)
    rutas = sorted(os.path.join(a, f) for a, _d, fs in os.walk(CARPETA) for f in fs if f.lower().endswith(".pdf"))
    res, t0 = [], time.time()
    with ProcessPoolExecutor(max_workers=int(sys.argv[1]) if len(sys.argv) > 1 else 8) as ex:
        for n, fu in enumerate(as_completed([ex.submit(_uno, r) for r in rutas]), 1):
            res.append(fu.result())
            if n % 25 == 0:
                print(f"{n}/{len(rutas)} · {time.time() - t0:.0f} s", flush=True)
    with open(os.path.join(SALIDA, "_resultado.json"), "w", encoding="utf-8") as f:
        json.dump(res, f, ensure_ascii=False, indent=1)
    pags = sum(x["paginas"] for x in res)
    ig = sum(x["iguales"] for x in res)
    dist = [x for x in res if x["distintas"]]
    err = [x for x in res if x["error"]]
    th, tn = sum(x["t_hoy"] for x in res), sum(x["t_nuevo"] for x in res)
    print(f"PDF {len(res)} · páginas {pags} · idénticas {ig} · PDF con alguna distinta {len(dist)} · errores {len(err)}")
    print(f"tiempo dos pasadas {th:.0f} s · una pasada {tn:.0f} s · x{th / max(tn, 1e-9):.2f}")
    print("(el detalle, con las rutas, en", os.path.join(SALIDA, "_resultado.json") + ")")


if __name__ == "__main__":
    main()
