# -*- coding: utf-8 -*-
"""Documentar una versión (23/12/2026): la fila ENTERA a HISTORIAL.md y UNA LÍNEA a CLAUDE.md.

    py -3.12 doc_version.py 769 fila.md        # fila.md empieza por «| v769 | **Título.** …»
    py -3.12 doc_version.py --recortar         # deja en una línea las filas de CLAUDE.md

⚠️ CLAUDE.md se carga ENTERO en cada turno de cada sesión. Su propia regla pide una línea por versión y el 23/12/2026
sus 15 filas sumaban 85 KB de 208: cada turno pagaba el detalle que ya está en HISTORIAL.md.
"""
import re
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
FILAS, LARGO = 15, 320


def leer(p):
    s = Path(p).read_bytes().decode("utf-8")
    return s.replace("\r\n", "\n"), "\r\n" in s


def escribir(p, s, crlf):
    Path(p).write_bytes((s.replace("\n", "\r\n") if crlf else s).encode("utf-8"))


def linea(fila):
    """La fila en una línea: la versión y su título (lo que va en negrita al principio), sin el detalle."""
    v, resto = re.match(r"\| (v\d+) \| (.*)", fila, re.S).groups()
    m = re.match(r"\*\*(.+?)\*\*", resto, re.S)
    t = re.sub(r"\s+", " ", (m.group(1) if m else resto).strip()).rstrip(" |.")
    if len(t) > LARGO:
        t = t[:LARGO].rsplit(" ", 1)[0].rstrip(",;:·(—") + "…"
        if t.count("`") % 2:
            t += "`"
    return "| %s | %s |" % (v, t)


def recortar(s):
    i = s.index("## Últimas versiones desplegadas")
    j = s.find("\n## ", i + 5)
    j = len(s) if j < 0 else j
    ls = [linea(x) if re.match(r"\| v\d+ \| ", x) else x for x in s[i:j].split("\n")]
    filas = [k for k, x in enumerate(ls) if re.match(r"\| v\d+ \| ", x)]
    for k in reversed(filas[FILAS:]):
        del ls[k]
    return s[:i] + "\n".join(ls) + s[j:]


def main(argv):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    c = REPO / "CLAUDE.md"
    s, crlf = leer(c)
    if argv == ["--recortar"]:
        n = recortar(s)
        escribir(c, n, crlf)
        print("CLAUDE.md: %d → %d caracteres" % (len(s), len(n)))
        return 0
    v = argv[0]
    fila = Path(argv[1]).read_text(encoding="utf-8").strip("\n")
    assert fila.startswith("| v%s |" % v) and fila.endswith("|") and "\n" not in fila and "{{" not in fila, "fila mal formada"
    prev = str(int(v) - 1)
    p = REPO / "HISTORIAL.md"
    h, hcrlf = leer(p)
    cab = "## Versiones desplegadas (v%s = actual)" % prev
    assert h.count(cab) == 1 and "\n| v%s |" % v not in h, "HISTORIAL no está en v%s" % prev
    h = h.replace(cab, "## Versiones desplegadas (v%s = actual)" % v)
    j = h.index("\n| v%s |" % prev, h.index("## Versiones desplegadas (v%s = actual)" % v))
    escribir(p, h[:j] + "\n" + fila + h[j:], hcrlf)
    cab = "## Últimas versiones desplegadas (v%s = actual)" % prev
    assert s.count(cab) == 1, "CLAUDE no está en v%s" % prev
    s = s.replace(cab, "## Últimas versiones desplegadas (v%s = actual)" % v)
    j = s.index("\n| v%s |" % prev, s.index("## Últimas versiones desplegadas (v%s = actual)" % v))
    escribir(c, recortar(s[:j] + "\n" + linea(fila) + s[j:]), crlf)
    print("ok · v%s en HISTORIAL y en una línea de CLAUDE.md" % v)
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
