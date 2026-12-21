"""Roturas de v453. Un guardián que solo aprueba no demuestra nada."""
__import__("bateria_segura").proteger(__name__, __file__)
import os
import pathlib
import subprocess
import sys

sys.stdout.reconfigure(encoding="utf-8", errors="replace")
CORE = pathlib.Path(r"C:\Users\diego\P1\survey_app\core")
AQUI = pathlib.Path(__file__).parent
ENV = {**os.environ, "PYTHONIOENCODING": "utf-8"}

ROTURAS = [
    ("projects_ui.py",
     '''st.warning(t(":material/stethoscope: Not started and already due: **{x}**.")
                   .replace("{x}", ", ".join(x["nombre"] for x in d["paradas"][:3])))''',
     '''st.warning(":material/stethoscope: Not started and already due: **"
                   + ", ".join(x["nombre"] for x in d["paradas"][:3]) + "**.")''',
     "una frase vuelve a partirse en una concatenacion"),

    # ⚠️ v515: el ancla decia `ProyectoID` y la columna se llama `ProjectID` desde la
    # migracion al ingles, asi que esta rotura llevaba tiempo sin probar nada.
    ("quotes_ui.py",
     '.replace("{x}", str(c.get("ProjectID")))',
     '',
     "⚠️ se quita el .replace() y el marcador {x} se pintaria LITERAL"),

    # ⚠️ v515: rompia la BANDERA de `PHASES` contra `detect_flags`, y las dos se
    # borraron. El mismo invariante vive ahora entre `EXCLUYENTES` (donde se pregunta)
    # y `ACTIVIDADES` (donde se escribe el nombre): si divergen, la opcion no casa
    # NUNCA y la actividad mas pesada del desmontaje se queda fuera del plan sin error.
    ("stages.py", '("Rip out mechanical components - traction",\n',
     '("Rip out mechanical components - tracción",\n',
     "⚠️ se traduce la OPCION excluyente y deja de casar con su actividad"),

    # v671 · re-anclada a la de `generar`: la colilla de ajuste (saldar_horas) también la escribe, ANTES en el fichero
    # v766 · re-anclada: a céntimos con `_redondeo` y con su `pct` (Codex ATL04); la misma rotura
    ("payroll.py", '"tipo": "deduccion", "monto": _redondeo(bruto * ret_pct / 100.0), "pct": float(ret_pct)',
     '"tipo": "deduction", "monto": _redondeo(bruto * ret_pct / 100.0), "pct": float(ret_pct)',
     "⚠️ se traduce el TIPO del concepto (neto() dejaria de restar la deduccion)"),
    # v671 · la segunda fuente: la colilla de AJUSTE de saldar_horas
    # v766 · re-anclada: el ajuste calcula sobre su bruto (con la ausencia que resta, Codex ATL03); la misma rotura
    ("payroll.py", 'con.append({"concepto": "Income tax withheld (PAYG)", "tipo": "deduccion",',
     'con.append({"concepto": "Income tax withheld (PAYG)", "tipo": "deduction",',
     "⚠️ se traduce el TIPO en la colilla de ajuste (su neto no restaria la retencion)"),

    ("schedule.py", '("Puertas de rellano".replace("x","x"))', None, None),  # placeholder
    # ⚠️ v515: el nombre vivia en `schedule.PHASES`; ahora en el catalogo. El fallo es
    # el mismo — un nombre traducido deja de casar con lo GUARDADO en la hoja.
    ("stages.py", '(PISTA_INSTALL, 7, "Landing Doors", 11)',
     '(PISTA_INSTALL, 7, "Puertas de rellano", 11)',
     "un nombre de actividad vuelve al espanol y deja de casar con la hoja migrada"),
]

cazadas = total = 0
for i, r in enumerate(ROTURAS, 1):
    mod, viejo, nuevo, desc = r
    if desc is None:
        continue
    total += 1
    p = CORE / mod
    bak = p.read_text(encoding="utf-8")
    n = bak.count(viejo)
    if n == 0:
        print(f"{i}. ANCLA MALA (0) — la rotura no probaria NADA: {desc}")
        continue
    p.write_text(bak.replace(viejo, nuevo, 1), encoding="utf-8")
    res = subprocess.run([sys.executable, str(AQUI / "verif_v453.py")],
                         capture_output=True, text=True, encoding="utf-8",
                         errors="replace", cwd=r"C:\Users\diego\P1\survey_app", env=ENV)
    p.write_text(bak, encoding="utf-8")
    ok = res.returncode != 0
    cazadas += ok
    print(f"{i}. {'CAZADA ' if ok else 'SE ESCAPA'} — {desc}")

print(f"\n{cazadas}/{total} roturas cazadas")
sys.exit(0 if cazadas == total else 1)
