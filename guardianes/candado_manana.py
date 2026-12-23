# -*- coding: utf-8 -*-
"""Las librerías del trabajo de la mañana, con versión y huella (v780 · WHA-20).

El trabajo de GitHub que manda el resumen del día tiene TODOS los secretos delante. Con `requirements.txt` (rangos) ejecutaba lo que
`pip` resolviera ese día: un paquete comprometido los leería sin dejar rastro. Ahora instala `.github/requisitos_manana.txt`: las
versiones exactas que resuelve uv para Linux / Python 3.12 y el sha256 de cada fichero, y solo ruedas (nada se compila allí).

    py -3.12 candado_manana.py              # lo vuelve a hacer (después de tocar survey_app/requirements.txt)
    py -3.12 candado_manana.py --comprobar  # ¿está al día con requirements.txt? (sin red; lo usa verif_v780)
"""
import pathlib
import re
import subprocess
import sys
import tempfile

REPO = pathlib.Path(__file__).resolve().parent.parent
REQ = REPO / "survey_app" / "requirements.txt"
CANDADO = REPO / ".github" / "requisitos_manana.txt"
# Se compila al instalar (no publica rueda) y solo sirve para los PDF con dibujos: el correo de la mañana no hace ninguno.
FUERA = ("svglib",)


def pedidos(texto) -> list:
    return [ln.split("#")[0].strip() for ln in texto.splitlines() if ln.split("#")[0].strip()
            and not ln.strip().lower().startswith(FUERA)]


def versiones(texto) -> dict:
    return {m.group(1).lower().replace("_", "-"): m.group(2) for m in re.finditer(r"(?m)^([A-Za-z0-9._-]+)==(\S+)", texto)}


def mal(req_texto, candado_texto) -> list:
    """Lo que no cuadra: un paquete pedido que no está, una versión fuera de lo pedido, o uno sin huella."""
    from packaging.requirements import Requirement
    vs, out = versiones(candado_texto), []
    for r in pedidos(req_texto):
        q = Requirement(r)
        v = vs.get(q.name.lower().replace("_", "-"))
        if v is None or v not in q.specifier:
            out.append("%s: en el candado, %s" % (r, v or "no está"))
    bloques = re.split(r"(?m)^(?=[A-Za-z0-9])", candado_texto)
    out += ["%s sin huella" % b.split()[0] for b in bloques if "==" in b.split("\n")[0] and "--hash=sha256:" not in b]
    return out


def main(argv) -> int:
    if "--comprobar" in argv:
        f = mal(REQ.read_text(encoding="utf-8"), CANDADO.read_text(encoding="utf-8"))
        print("\n".join(f) if f else "candado al día")
        return 1 if f else 0
    with tempfile.TemporaryDirectory() as d:
        p = pathlib.Path(d) / "r.txt"
        p.write_text("\n".join(pedidos(REQ.read_text(encoding="utf-8"))), encoding="utf-8")
        r = subprocess.run([sys.executable, "-m", "uv", "pip", "compile", str(p), "--python-version", "3.12", "--python-platform",
                            "x86_64-unknown-linux-gnu", "--generate-hashes", "--only-binary", ":all:", "--no-header", "--no-annotate",
                            "--quiet"], capture_output=True, encoding="utf-8", errors="replace")
    if r.returncode:
        raise SystemExit("uv no resuelve:\n" + (r.stderr or r.stdout)[-2000:])
    CANDADO.write_text("# Hecho por guardianes/candado_manana.py a partir de survey_app/requirements.txt: no se toca a mano.\n" + r.stdout,
                       encoding="utf-8", newline="\n")
    print("%d paquetes" % len(versiones(r.stdout)))
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
