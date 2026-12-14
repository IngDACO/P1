"""Lectura de valores de celda: número, fecha y letra de columna (v323).

⚠️ Módulo HOJA: no importa nada de `core`, así que puede usarlo cualquiera sin
riesgo de import circular.

Existía UNA copia de cada uno de estos helpers en cada módulo que tocaba la hoja
(`_num` ×14, `_parse_date` ×3, `_col_letter` ×7) y **habían divergido**: cinco
implementaciones distintas de `_num` y dos de `_parse_date`. La divergencia no era
cosmética, era el fallo — ver abajo.
"""
import re
from datetime import date, datetime

# separadores de miles: 1,234,567 (AU/US) o 1.234.567 (EU)
_MILES = re.compile(r"^[+-]?\d{1,3}(?:([.,])\d{3})+$")
_LIMPIA = re.compile(r"[^\d,.\-+]")


def num(v, default=0.0) -> float:
    """Valor de celda → float, tolerante al formato con que Sheets lo devuelva.

    ⚠️ EL FALLO QUE ARREGLA (v323): las 5 variantes anteriores hacían
    `float(str(v).replace(",", "."))` o directamente `float(v)`, así que un
    importe con **separador de miles** —`1,234.56`, que es justo como Sheets
    formatea el dinero en AU/US— reventaba y devolvía **0.0 en silencio**.
    Cualquier cifra de $1.000 para arriba escrita a mano en la hoja se leía
    como cero, sin un solo aviso, en costos, facturas, nóminas e inventario.

    Reglas (probadas en `verif_v323.py`):
      - `1,234.56` / `1.234,56` → hay los dos separadores: el ÚLTIMO es el
        decimal y el otro es de miles.
      - `1,234` → solo coma en grupos de 3 → es separador de miles → 1234.
      - `1234,56` → solo coma sin forma de grupo → es decimal → 1234.56.
      - `1.234` → solo punto: **decimal, siempre**. Es lo que la app escribe
        (tarifas, horas, pesos), así que tratarlo como miles cambiaría números
        que hoy son correctos.
      - símbolos de moneda y espacios se ignoran; vacío/basura → `default`.
    """
    if isinstance(v, bool):                      # bool ES int en Python
        return default
    if isinstance(v, (int, float)):
        return float(v)

    s = _LIMPIA.sub("", str(v).strip())
    if not s or s in ("-", "+", ".", ","):
        return default

    tiene_c, tiene_p = "," in s, "." in s
    if tiene_c and tiene_p:                      # el último manda: es el decimal
        dec = "," if s.rfind(",") > s.rfind(".") else "."
        s = s.replace("." if dec == "," else ",", "").replace(dec, ".")
    elif tiene_c:
        s = s.replace(",", "") if _MILES.match(s) else s.replace(",", ".")
    # solo punto → ya está en formato float

    try:
        return float(s)
    except ValueError:
        return default


def medida(v) -> float:
    """v753 · Una medida de las herramientas (una celda de su tabla editable o un campo) → float; si está VACÍA,
    no es un número o es NaN o infinita → 0.0, y la comprobación de siempre (`<= 0` → «Fill in … before
    calculating») la para.

    ⚠️ EL FALLO QUE ARREGLA (visto al medir v752): Buffers, Belting, Plumb y Rails caso 1 leían sus tablas con
    `float(x or 0)`, y una celda borrada en el `data_editor` llega como NaN, que es VERDADERO: pasaba como NaN, no
    la paraba ninguna comprobación (`NaN <= 0` es falso) y el cálculo salía con «nan». `num` tampoco basta: un
    float NaN lo devuelve tal cual."""
    f = num(v, 0.0)
    return f if f == f and f not in (float("inf"), float("-inf")) else 0.0


def pct(v) -> str:
    """El AVANCE (0-100) como se lee, SIN el «%» (v730 · B2, H10 de Codex): nunca redondea a 0 ni a 100 si no lo es.
    PRJ-0049, con 2 de 144 actividades hechas, vale 0,5 y la cabecera decía «0 %»; un 99,6 decía «100 %» sin estar
    terminada. → «<1» y «99». Lo demás, entero (`:.0f`, como siempre)."""
    x = num(v)
    if 0 < x < 1:
        return "<1"
    if 99 < x < 100:
        return "99"
    return f"{x:.0f}"


def pct_tabla(v) -> int:
    """El avance para una COLUMNA de tabla (`ProgressColumn`/`NumberColumn` con `"%d%%"`), con la regla de `pct`
    (v731). Una tabla pinta un NÚMERO con un formato fijo y no puede decir «<1»: un 0,5 sale «1» —nunca «0» con algo
    hecho— y un 99,6, «99». Lo demás, redondeado como `pct` (con `%d` a secas, 45,6 salía «45» y la cabecera «46»)."""
    x = num(v)
    if 0 < x < 1:
        return 1
    if 99 < x < 100:
        return 99
    return int(round(x))


def parse_date(v):
    """Texto de celda → `date`, o `None` si no hay fecha legible.

    ⚠️ EL FALLO QUE ARREGLA (v323): `invoices` e `inventory` usaban
    `date.fromisoformat`, que **solo** acepta ISO. Una fecha `16/08/2026` —el
    formato de texto libre que hubo hasta v149— se leía como `None`, y una fila
    sin fecha legible queda FUERA de todo filtro por periodo: esa factura
    desaparecía del P&L sin decir nada.

    Día primero (`%d/%m`), que es la convención de AU, igual que `admin_digest`.
    """
    if isinstance(v, datetime):
        return v.date()
    if isinstance(v, date):
        return v
    s = str(v or "").strip()
    if not s:
        return None
    s = s[:10] if len(s) >= 10 and (s[4] in "-/" or s[2] in "-/") else s
    for fmt in ("%Y-%m-%d", "%d/%m/%Y", "%d-%m-%Y", "%Y/%m/%d"):
        try:
            return datetime.strptime(s, fmt).date()
        except ValueError:
            pass
    return None


def dmy(v) -> str:
    """Fecha de celda → «13/10/2026» (DD/MM/YYYY, la convención de AU). v574: Payroll —la
    pantalla y la colilla— iba en ISO. Lo que no se lee como fecha sale tal cual (o «—»)."""
    d = parse_date(v)
    if d:
        return d.strftime("%d/%m/%Y")
    return str(v or "").strip() or "—"


def col_letter(n: int) -> str:
    """Índice de columna 1-based → letra(s) A1 (1→A, 26→Z, 27→AA)."""
    s = ""
    while n > 0:
        n, r = divmod(n - 1, 26)
        s = chr(65 + r) + s
    return s


_NO_ARCHIVO = re.compile(r"[^A-Za-z0-9._-]+")


def nombre_archivo(texto, defecto: str = "survey") -> str:
    """`texto` como trozo de NOMBRE DE ARCHIVO: solo letras, cifras, «.», «_» y «-» (v590).

    ⚠️ Antes se hacía `.replace(" ", "_")` y nada más: «Bondi Junction Tower — Lift 1»
    salía «Bondi_Junction_Tower_—_Lift_1», con la raya larga dentro del nombre del PDF que
    se le manda al cliente (y una barra o dos puntos lo romperían en Windows).
    """
    s = _NO_ARCHIVO.sub("_", str(texto or "").strip()).strip("._-")
    return re.sub(r"_+", "_", s) or defecto
