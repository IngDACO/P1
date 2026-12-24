# -*- coding: utf-8 -*-
"""Exportación contable: el CSV que el contable importa en Xero o en MYOB (v483).

El dolor que quita: hoy cada factura y cada recibo se teclean DOS veces, una en COPEX
y otra en la contabilidad. Es la objeción más fácil de anticipar en la venta.

⚠️ **Los importes que salen son SIEMPRE sin impuesto**, con el impuesto en su propia
columna. Xero pregunta al importar si el archivo viene «tax inclusive» o «exclusive»:
si el exportador cambiara de criterio según el caso, esa pregunta se contestaría mal
tarde o temprano y el GST del cliente saldría mal. Un solo criterio, dicho en pantalla.

⚠️ **El impuesto se REPARTE entre las líneas de forma que sume exactamente el de la
factura.** Redondear línea a línea da diferencias de un centavo contra el total que ya
está emitido y cobrado, y una factura que no cuadra al centavo la rebota el contable.

⚠️ **El mapa de cuentas es por PERFIL, no compartido**: en Xero las ventas son `200` y
en MYOB `4-1000`. Un solo mapa habría exportado a MYOB códigos que no existen en su
archivo — y MYOB rechaza la fila entera, no la avisa.

Lo que este módulo NO hace, dicho aquí para que no se suponga:
  · no habla con Xero ni con MYOB: eso es `core/xero.py` (v488), que manda las
    facturas por la API usando `documento_venta` — la misma definición que el CSV;
  · no crea los contactos: los dos casan por NOMBRE y MYOB además exige que la ficha
    ya exista;
  · no inventa el plan de cuentas: trae el de fábrica de cada uno y se edita.
"""
import csv
import datetime as _dt
import io
import json
import logging

from core import auth, clientes, expenses, invoices
from core import csv_seguro          # v654 · ninguna celda empieza como una fórmula
from core.num import num as _num, parse_date as _parse_date

from core.i18n import t
from core.fallos import LecturaFallida

logger = logging.getLogger(__name__)

# ⚠️ DERIVADO de la lista real de categorías de gasto, nunca copiado (v433). Si mañana
# se añade una categoría, aparece sola en el editor de cuentas en vez de exportarse con
# la cuenta vacía —que en MYOB es una fila rechazada— sin que nadie se entere.
CATEGORIAS = tuple(expenses.CATEGORIAS)

VENTAS = "_ventas"          # clave del mapa para la cuenta de ingresos

# Plan de cuentas DE FÁBRICA de cada producto. No es una recomendación contable: es el
# punto de partida para que la exportación funcione el primer día, y se edita.
_CUENTAS_DEFECTO = {
    "xero": {VENTAS: "200", "Materials": "300", "Tools": "429", "Transport": "425",
             "Fuel": "449", "Subcontractor": "310", "Rental": "469", "Other": "429"},
    "myob": {VENTAS: "4-1000", "Materials": "5-1000", "Tools": "6-1000",
             "Transport": "6-1000", "Fuel": "6-1000", "Subcontractor": "5-1000",
             "Rental": "6-1000", "Other": "6-1000"},
}

_DEFECTOS = {
    "moneda": "AUD",
    "gastos_incluyen_impuesto": True,   # en AU el recibo viene con el GST dentro
    "categoria_seguimiento": "Project",
    "seguimiento": True,
    "cuentas": _CUENTAS_DEFECTO,
}

# ── Parte de horas (fase 2.2) ───────────────────────────────────────────────
# El nombre del «earnings rate» con el que cada concepto entra en la nómina. Son los
# nombres de fábrica de Xero Payroll AU; se editan, porque cada organización los tiene
# a su manera y el proveedor casa por NOMBRE.
ORDINARIAS = "ordinarias"
_CONCEPTOS_DEFECTO = {
    ORDINARIAS:   "Ordinary Hours",
    "vacaciones": "Annual Leave",
    "enfermedad": "Personal/Carer's Leave",
    # v785 · lo que pone la empresa. Xero Payroll no trae estos tipos de fábrica: si no existen allí, esas horas van en el parte
    # como ordinarias, que pagan lo mismo (`xero_nomina.enviar`), y se dice.
    "company":    "Company Day Off",
    "holiday":    "Public Holiday",
}
_MAX_DIAS = 62          # tope de columnas: un año daría 365 y no lo lee nadie


def conceptos() -> tuple:
    """Las claves del parte: ordinarias + los tipos de ausencia **PAGADA**.

    ⚠️ Los tipos se DERIVAN de `ausencias.TIPOS`, no se copian (v433/v434): un tipo
    nuevo aparece solo, y uno que deje de pagarse desaparece. Copiarlos dejaría el
    parte pagando lo que la app ya no paga, sin que nada avise.

    ⚠️ Y es una FUNCIÓN, no una constante de módulo: una constante se evaluaría al
    importar y se quedaría congelada (la familia del `t()` congelado, v445).
    """
    try:
        from core import ausencias as _AU
        # v785 · y los que pone la empresa: sin ellos el festivo salía de la nómina y no del parte
        pag = tuple(k for k, v in {**_AU.TIPOS, **_AU.TIPOS_EMPRESA}.items() if v.get("pagado"))
    except Exception as e:
        logger.warning("contable: no se pudieron leer los tipos de ausencia: %s", e)
        pag = ()
    return (ORDINARIAS,) + pag

GST_AU = 10.0                # «GST on Income», 10 % (v773: aquí, para el CSV y para la API)
_FECHA = "%d/%m/%Y"          # AU, día primero: lo mismo en Xero y en MYOB
_MAX_OPCION = 50             # tope de una opción de seguimiento en Xero


# ─────────────────────────────────────────────────────────────────────────────
# Configuración del grupo
# ─────────────────────────────────────────────────────────────────────────────
PLAZO_DEFECTO = 14               # días, solo si la empresa no ha puesto ninguno


def dias_plazo(celda) -> int:
    """El plazo de pago guardado, o 14 si la celda está VACÍA. ⚠️ v773 · COB-12: con `… or 14`, un 0 («al recibir») se
    guardaba, se decía guardado, y seguían siendo 14 días en todas partes."""
    return max(0, int(_num(celda, PLAZO_DEFECTO))) if str(celda if celda is not None else "").strip() else PLAZO_DEFECTO


def plazo_pago(grupo: str) -> int:
    """El plazo de pago del grupo, para quien solo quiere eso; sin poder leerlo, el de fábrica (como antes)."""
    try:
        return int(identidad(grupo)["plazo"])
    except Exception as e:
        logger.warning("contable.plazo_pago(%s): %s", grupo, e)
        return PLAZO_DEFECTO


def identidad(grupo: str) -> dict:
    """Identidad fiscal del grupo: {abn, legal, plazo}.

    `legal` cae al nombre del grupo si no se ha puesto, para que un grupo sin migrar
    se comporte como antes en vez de sacar una factura sin emisor.
    """
    return {
        "abn": auth.group_text_setting(grupo, "ABN", ""),
        "legal": auth.group_text_setting(grupo, "LegalName", "") or str(grupo or ""),
        "plazo": dias_plazo(auth.group_text_setting(grupo, "PaymentTermsDays", "")),
        # v672 · contacto del emisor y datos de pago (H24 del ciclo 2), para los PDF que piden dinero
        "direccion": auth.group_text_setting(grupo, "Address", ""),
        "email": auth.group_text_setting(grupo, "ContactEmail", ""),
        "telefono": auth.group_text_setting(grupo, "ContactPhone", ""),
        "titular": auth.group_text_setting(grupo, "BankAccountName", ""),
        "bsb": auth.group_text_setting(grupo, "BankBSB", ""),
        "cuenta": auth.group_text_setting(grupo, "BankAccountNumber", ""),
    }


def tiene_razon_social(grupo: str) -> bool:
    """¿Tiene la empresa su nombre LEGAL puesto? (v691) ⚠️ `identidad()["legal"]` cae al nombre del grupo, así que
    preguntarle a ella siempre dice que sí: el aviso del emisor de v689 no salía nunca (visto en producción)."""
    return bool(str(auth.group_text_setting(grupo, "LegalName", "") or "").strip())


def contacto_emisor(ident: dict) -> list:
    """Las líneas de contacto del emisor bajo su nombre y su ABN (v672): la dirección, y el email y el teléfono
    juntos. Sin nada puesto, `[]` (el PDF sale como antes)."""
    ident = ident or {}
    _dir = str(ident.get("direccion") or "").strip()
    _con = " · ".join(x for x in (str(ident.get("email") or "").strip(), str(ident.get("telefono") or "").strip()) if x)
    return [x for x in (_dir, _con) if x]


def tiene_datos_pago(ident: dict) -> bool:
    """¿Dice la factura dónde pagar? Hace falta el BSB y el número de cuenta (el titular cae al nombre legal)."""
    ident = ident or {}
    return bool(str(ident.get("bsb") or "").strip() and str(ident.get("cuenta") or "").strip())


def bsb_normal(v) -> str:
    """«062000», «062 000» o «062-000» → «062-000»; "" si no son 6 cifras (un BSB australiano)."""
    _d = "".join(c for c in str(v or "") if c.isdigit())
    return f"{_d[:3]}-{_d[3:]}" if len(_d) == 6 else ""


def cuenta_ok(v) -> bool:
    """Un número de cuenta australiano: de 5 a 10 cifras (se admiten espacios y guiones al escribirlo)."""
    _s = str(v or "").replace(" ", "").replace("-", "")
    return _s.isdigit() and 5 <= len(_s) <= 10


def aviso_sin_pago(icono: bool = False) -> str:
    """El aviso cuando faltan los datos de pago (v672), el mismo en la factura nueva y en Accounting (con o sin el
    icono). Al llamarla, no al importar: `t()` a nivel de módulo se congela en el idioma de ese instante (v445)."""
    if icono:
        return t(":material/warning: This company has no bank details: its invoices don't say how to pay. The "
                 "account owner sets them in Administration → Groups → «Tax identity and payment terms».")
    return t("This company has no bank details: its invoices don't say how to pay. The account owner sets "
             "them in Administration → Groups → «Tax identity and payment terms».")


def mapa(grupo: str) -> dict:
    """Ajustes contables del grupo, con los de fábrica debajo.

    Lo guardado solo SOBRESCRIBE; nunca sustituye el diccionario entero. Así una
    categoría nueva (o un perfil nuevo) trae su cuenta por defecto en vez de salir
    vacía porque el JSON se guardó antes de que existiera.
    """
    cfg = dict(_DEFECTOS)
    cfg["cuentas"] = {p: dict(c) for p, c in _CUENTAS_DEFECTO.items()}
    cfg["conceptos"] = dict(_CONCEPTOS_DEFECTO)
    crudo = auth.group_text_setting(grupo, "AccountingJSON", "")
    if crudo:
        try:
            guardado = json.loads(crudo)
        except Exception as e:
            logger.warning("contable: AccountingJSON ilegible en %s: %s", grupo, e)
            guardado = {}
        for k, v in (guardado or {}).items():
            if k == "cuentas" and isinstance(v, dict):
                for p, c in v.items():
                    cfg["cuentas"].setdefault(p, {}).update(
                        {kk: str(vv) for kk, vv in (c or {}).items()})
            elif k == "conceptos" and isinstance(v, dict):
                # ⚠️ Mismo criterio que las cuentas: SOBRESCRIBE lo tocado y conserva
                # el resto. Sustituir el diccionario dejaría sin nombre un tipo de
                # ausencia añadido despues de guardar, y esa línea saldría en blanco.
                cfg["conceptos"].update({kk: str(vv) for kk, vv in (v or {}).items()})
            else:
                cfg[k] = v
    return cfg


def guardar_claves(grupo: str, cambios: dict) -> tuple:
    """Guarda SOLO estas claves de los ajustes contables; lo demás guardado se conserva.

    ⚠️ v492 — antes cada guardado escribía `mapa()` ENTERO, que es lo guardado ya
    FUSIONADO con los valores de fábrica: guardar un emparejado con Xero congelaba en
    el grupo todos los valores por defecto (cuentas, nombres de nómina, moneda…) y un
    cambio futuro de un valor de fábrica en el código dejaba de llegarle, sin avisar.
    Visto al limpiar la prueba de v490: `AccountingJSON` estaba vacío y salió lleno.

    Una clave cuyo valor es un dict se fusiona UN nivel (así guardar las cuentas de
    Xero no borra las de MYOB); el resto sustituye.

    ⚠️ Lee lo guardado FRESCO: decide qué se escribe, y fusionar sobre la caché de
    120 s perdería la clave que otra sesión acaba de guardar (v323). Si no se puede
    leer, NO se escribe: escribir solo lo nuevo borraría lo que había.
    """
    try:
        crudo = auth.group_text_setting_fresco(grupo, "AccountingJSON", "")
    except Exception as e:
        return False, f"{t('The accounting settings could not be read; nothing was saved.')} ({e})"
    try:
        guardado = json.loads(crudo) if crudo else {}
        if not isinstance(guardado, dict):
            raise ValueError("no es un objeto JSON")
    except Exception as e:
        # Ilegible = ya nadie podía leerlo (`mapa()` lo trata como vacío): no hay nada
        # legible que perder, y queda rastro en vez de sobrescribir en silencio.
        logger.warning("contable: AccountingJSON ilegible en %s, se reemplaza: %s", grupo, e)
        guardado = {}
    for k, v in (cambios or {}).items():
        if isinstance(v, dict) and isinstance(guardado.get(k), dict):
            guardado[k] = {**guardado[k], **v}
        else:
            guardado[k] = v
    try:
        nuevo = json.dumps(guardado, ensure_ascii=False)
    except Exception as e:
        return False, f"Error: {e}"
    return auth.set_group_setting(grupo, "AccountingJSON", nuevo)


# ─────────────────────────────────────────────────────────────────────────────
# Perfiles de formato
# ─────────────────────────────────────────────────────────────────────────────
_XERO_COLS = ["*ContactName", "EmailAddress", "POAddressLine1", "POAddressLine2",
              "POAddressLine3", "POAddressLine4", "POCity", "PORegion", "POPostalCode",
              "POCountry", "*InvoiceNumber", "Reference", "*InvoiceDate", "*DueDate",
              "InventoryItemCode", "*Description", "*Quantity", "*UnitAmount", "Discount",
              "*AccountCode", "*TaxType", "TaxAmount", "TrackingName1", "TrackingOption1",
              "TrackingName2", "TrackingOption2", "Currency"]

_MYOBVENTAS_COLS = ["Co./Last Name", "Invoice #", "Date", "Customer PO", "Description",
                     "Account #", "Amount", "Inc-Tax Amount", "Job", "Tax Code"]
_MYOB_COMPRAS_COLS = ["Co./Last Name", "Purchase #", "Date", "Supplier Invoice #",
                      "Description", "Account #", "Amount", "Inc-Tax Amount", "Job",
                      "Tax Code"]

# ⚠️ Verificados en la documentación de Xero (Accounting API · Types and Codes, tabla de
# Australia), no de memoria. La API usa el CÓDIGO (`OUTPUT`) y el CSV el NOMBRE que se ve
# en pantalla; aquí va el nombre porque esto es el CSV. Cuando se construya la API (2.3)
# hará falta el código, por eso van los dos.
IMPUESTOS_XERO = {
    "venta_con":  ("OUTPUT",         "GST on Income"),
    "venta_sin":  ("EXEMPTOUTPUT",   "GST Free Income"),
    "compra_con": ("INPUT",          "GST on Expenses"),
    "compra_sin": ("EXEMPTEXPENSES", "GST Free Expenses"),
}
# MYOB va por código corto: GST (10 %), FRE (libre de GST), N-T (no declarable).
IMPUESTOS_MYOB = {"venta_con": "GST", "venta_sin": "FRE",
                  "compra_con": "GST", "compra_sin": "FRE"}


def _numero(v) -> str:
    """Número plano para un importador: sin separador de miles, punto decimal.

    ⚠️ Sirve para importes Y para horas (el parte de v484), así que NO se llama
    `_dinero`: un nombre que miente sobre lo que hace es como se cuelan los errores.
    """
    return f"{round(_num(v), 2):.2f}"


def _fila_xero(c: dict) -> list:
    seg_n = c["cfg"].get("categoria_seguimiento", "Project") if c["seguimiento"] else ""
    seg_v = c["proyecto"] if c["seguimiento"] else ""
    return [c["contacto"], c["email"], c["direccion"], "", "", "", "", "", "", "",
            c["numero"], c["referencia"], c["fecha"], c["vence"], "",
            c["descripcion"], "1", _numero(c["neto"]), "",
            c["cuenta"], c["impuesto_nombre"], _numero(c["impuesto"]),
            seg_n, seg_v, "", "", c["cfg"].get("moneda", "AUD")]


def _fila_myob(c: dict) -> list:
    # ⚠️ La 4ª columna de MYOB es «Customer PO» / «Supplier Invoice #»: el número de
    # pedido DEL CLIENTE o la factura DEL PROVEEDOR. La app no tiene ninguno de los dos,
    # así que va VACÍA — meter ahí el proyecto llenaría un campo con un dato que no es
    # ese, y el contable lo leería como el número del proveedor. El proyecto viaja en
    # `Job`, que es su sitio. En Xero sí se usa `Reference`, que es texto libre.
    return [c["contacto"], c["numero"], c["fecha"], "", c["descripcion"],
            c["cuenta"], _numero(c["neto"]), _numero(_num(c["neto"]) + _num(c["impuesto"])),
            c["proyecto"] if c["seguimiento"] else "", c["impuesto_codigo"]]


PERFILES = {
    "xero": {"nombre": "Xero", "ventas": _XERO_COLS, "compras": _XERO_COLS,
             "fila": _fila_xero},
    "myob": {"nombre": "MYOB", "ventas": _MYOBVENTAS_COLS,
             "compras": _MYOB_COMPRAS_COLS, "fila": _fila_myob},
}


def perfiles() -> list:
    """[(id, nombre)] para el desplegable."""
    return [(k, v["nombre"]) for k, v in PERFILES.items()]


# ─────────────────────────────────────────────────────────────────────────────
# Cálculo
# ─────────────────────────────────────────────────────────────────────────────
def reparte_impuesto(importes, impuesto_total) -> list:
    """Reparte `impuesto_total` entre `importes` de modo que la suma CUADRE exacta.

    ⚠️ Redondear cada línea por su cuenta da diferencias de centavos contra el total
    que ya está emitido y cobrado (100 líneas de 0,333 al 10 % no suman el impuesto de
    la factura). El resto se le da a la línea MÁS GRANDE, que es donde menos se nota y
    donde el contable lo esperaría.
    """
    importes = [_num(x) for x in (importes or [])]
    total = round(_num(impuesto_total), 2)
    if not importes:
        return []
    base = sum(importes)
    if base == 0:
        # Sin base no hay proporción posible: todo a la primera, y la suma cuadra igual.
        return [total] + [0.0] * (len(importes) - 1)
    partes = [round(total * x / base, 2) for x in importes]
    resto = round(total - sum(partes), 2)
    if resto:
        i = max(range(len(importes)), key=lambda k: abs(importes[k]))
        partes[i] = round(partes[i] + resto, 2)
    return partes


def _opcion_seguimiento(pid: str, etiqueta: str) -> str:
    """La opción de seguimiento (Xero) o el Job (MYOB) de un proyecto.

    ⚠️ Xero corta las opciones de seguimiento en 50 caracteres. Recortar la etiqueta
    podría hacer que dos proyectos distintos acabaran con la MISMA opción —y el costo
    de uno se cargaría al otro—, así que cuando no cabe se usa el ID, que es la
    identidad y siempre es único.
    """
    etq = str(etiqueta or "").strip()
    if not etq or len(etq) > _MAX_OPCION:
        return str(pid or "")
    return etq


def _rango(f, desde, hasta) -> bool:
    d = _parse_date(f)
    if not d:
        return False            # sin fecha legible no se puede afirmar que esté dentro
    return (not desde or d >= desde) and (not hasta or d <= hasta)


def _etiquetas(grupo: str) -> dict:
    """{pid: etiqueta única}. Una lectura, e incluye archivados e internos: una factura
    vieja puede apuntar a un proyecto que ya se archivó, y sin él la línea saldría sin
    seguimiento."""
    try:
        from core import projects as P
        proys = P.list_projects(grupo, incluir_archivados=True, incluir_internos=True)
        etq = P.etiqueta_proyectos(proys)
    except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
        raise
    except Exception as e:
        logger.warning("contable: no se pudieron leer los proyectos de %s: %s", grupo, e)
        return {}
    # ⚠️ v727 · y los TRABAJOS (JOB-####), que `list_projects` oculta: sin esto, su línea salía sin seguimiento. El
    # aislado lleva su código («JOB-0003 Delivery…», o el ID si no cabe); el de una obra, la opción de SU obra —su
    # coste es de ella en COPEX, y así lo es también en la contabilidad— y su código va en la descripción.
    try:
        from core import jobs as J
        for j in J.list_jobs(grupo, incluir_archivados=True):
            jid, par = str(j.get("ID", "")), str(j.get("ParentID", "")).strip()
            etq[jid] = (_opcion_seguimiento(par, etq.get(par, "")) if par
                        else f"{jid} {str(j.get('Name', '')).strip()}".strip())
    except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
        raise
    except Exception as e:
        logger.warning("contable: no se pudieron leer los trabajos de %s: %s", grupo, e)
    return etq


def _padres_trabajo(grupo: str) -> dict:
    """v727 · {JOB-id: PRJ-id} de los trabajos de una obra (su código viaja en la descripción de la línea)."""
    try:
        from core import jobs as J
        return {str(j.get("ID", "")): str(j.get("ParentID", "")).strip()
                for j in J.list_jobs(grupo, incluir_archivados=True) if str(j.get("ParentID", "")).strip()}
    except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
        raise
    except Exception as e:
        logger.warning("contable: trabajos de %s: %s", grupo, e)
        return {}


def _escribe(columnas, filas) -> str:
    buf = io.StringIO()
    w = csv.writer(buf, lineterminator="\r\n")
    w.writerow(csv_seguro.fila(columnas))
    for f in filas:
        w.writerow(csv_seguro.fila(f))
    return buf.getvalue()


# ─────────────────────────────────────────────────────────────────────────────
# Ventas (facturas emitidas)
# ─────────────────────────────────────────────────────────────────────────────
_ANULADAS = ("anulada", "cancelled", "void")


def fichas_clientes(grupo: str) -> dict:
    """{ClientID: ficha}, incluidos los inactivos: una factura vieja puede ser de un
    cliente que ya se archivó, y sin su ficha saldría sin email ni dirección."""
    return {str(c.get("ID", "")): c
            for c in clientes.list_clientes(grupo, incluir_inactivos=True) or []}


def documento_venta(f: dict, etq: dict, fichas: dict):
    """Una factura, ya repartida en líneas. **La definición ÚNICA** de lo que se exporta.

    La usan el CSV (v483) y el envío por API a Xero (v488). ⚠️ Si cada uno repartiera
    el impuesto o eligiera el contacto a su manera, la misma factura llegaría a la
    contabilidad con dos importes distintos según por dónde entrara — y ninguno de los
    dos caminos daría error (la familia de los cinco `_num` divergentes de v323).

    Devuelve None si no hay nada que exportar (anulada o sin líneas). Las fechas van
    como `date` (o None): cada destino las escribe en su formato.
    """
    if str(f.get("Status", "")).strip().lower() in _ANULADAS:
        return None
    lineas = invoices.lineas_de(f) or []
    if not lineas:
        return None
    pct = _num(f.get("TaxPct"))
    # ⚠️ v765 · A9, BFL02: cada línea iba con su importe tal cual (33.333) y el exporte lo escribe en céntimos, así que
    # 3 × 33.333 llegaban como 99.99 + 10.00 = 109.99 con la factura emitida a 110.00, sin aviso. Ahora cada línea va
    # en céntimos y la diferencia de redondeo con el subtotal de la factura se le da a la línea MÁS GRANDE (como el
    # impuesto); lo que aun así no cuadre con el total, se dice.
    netos = [round(_num(ln.get("importe")), 2) for ln in lineas]
    _sub_txt = str(f.get("Subtotal", "") or "").strip()
    _sub = round(_num(_sub_txt), 2) if _sub_txt else round(sum(netos), 2)
    _dif = round(_sub - sum(netos), 2)
    ajuste = 0.0
    if _dif and abs(_dif) <= 0.01 * len(netos) + 1e-9:        # solo céntimos de redondeo
        _i = max(range(len(netos)), key=lambda k: abs(netos[k]))
        netos[_i] = round(netos[_i] + _dif, 2)
        ajuste = _dif
    impuestos = reparte_impuesto(netos, _num(f.get("Tax")))
    _tot_txt = str(f.get("Total", "") or "").strip()
    descuadre = (round(sum(netos) + sum(impuestos) - _num(_tot_txt), 2) if _tot_txt else 0.0)
    cli = fichas.get(str(f.get("ClientID", ""))) or {}
    vence = str(f.get("ExpiryDate", "") or "").strip()
    fecha_d = _parse_date(f.get("Date"))
    salida = []
    for ln, neto, imp in zip(lineas, netos, impuestos):
        pid = str(ln.get("proyecto_id", "") or "")
        salida.append({
            "descripcion": str(ln.get("concepto", "") or t("Services"))[:255],
            "neto": neto,
            "impuesto": imp,
            "proyecto_id": pid,
            "opcion": _opcion_seguimiento(pid, etq.get(pid, "")) if pid else "",
        })
    return {
        "id": str(f.get("ID", "")),
        "numero": str(f.get("Number", "")),
        # ⚠️ v773 · XER-08: el CONTACTO de la contabilidad es el cliente (su `ClientID`), con el nombre que tiene HOY: con
        # el escrito en la factura, un cliente renombrado se partía en dos contactos, o caía en el de otro que se llame
        # ahora como él antes. El PDF ya emitido conserva el suyo (v690).
        "contacto": str(cli.get("Name", "") or f.get("ClientName", "")),
        "contacto_emitido": str(f.get("ClientName", "") or ""),
        "cliente_id": str(f.get("ClientID", "") or ""),
        "total": round(sum(netos) + sum(impuestos), 2),
        "email": str(cli.get("Email", "")),
        "direccion": str(cli.get("Address", "")),
        "fecha": fecha_d,
        "vence": _parse_date(vence) or fecha_d,
        "sin_vence": not vence,
        # v765 · A9, AML03: un vencimiento escrito que no es una fecha («31/02/2026») se cambiaba por la emisión en
        # silencio. Se sigue usando la emisión, pero se dice cuál y por qué
        "vence_malo": vence if (vence and not _parse_date(vence)) else "",
        "ajuste": ajuste,              # v765 · céntimos dados a la línea más grande para cuadrar el subtotal
        "descuadre": descuadre,        # v765 · lo exportado − el total de la factura (0 = cuadra)
        "pct": pct,
        "clave_impuesto": "venta_con" if pct else "venta_sin",
        "lineas": salida,
    }


def motivo_fuera(f: dict) -> str:
    """Por qué una factura NO anulada no entra en el exporte («» si entra). ⚠️ v765 · A9, AML03: una factura con las
    líneas ilegibles se quedaba fuera del CSV sin un aviso (`documento_venta` devuelve None, como a una anulada)."""
    if str(f.get("Status", "")).strip().lower() in _ANULADAS:
        return ""
    _fe = str(f.get("Date", "") or "").strip()
    if not _parse_date(_fe):               # v773 · COB-11: una fecha ilegible la dejaba fuera de cualquier periodo, callada
        return t("its date «{v}» is not a real date", v=_fe or "—")
    if invoices.lineas_de(f):
        return ""
    if str(f.get("LinesJSON", "") or "").strip() not in ("", "[]"):
        return t("its lines could not be read")
    return t("it has no lines")


def csv_ventas(grupo: str, perfil: str, desde=None, hasta=None) -> dict:
    """CSV de facturas del periodo. {csv, filas, documentos, avisos, opciones}."""
    p = PERFILES.get(perfil)
    if not p:
        return {"csv": "", "filas": 0, "documentos": 0,
                "avisos": [t("Unknown format profile.")], "opciones": []}
    cfg = mapa(grupo)
    ident = identidad(grupo)
    cuentas = cfg.get("cuentas", {}).get(perfil, {})
    etq = _etiquetas(grupo)
    seg = bool(cfg.get("seguimiento", True))
    fichas = fichas_clientes(grupo)

    avisos, filas, docs, opciones = [], [], 0, set()
    if not ident["abn"]:
        # ⚠️ v584 · UN aviso (la pantalla sacaba otro, con una ruta que no existe:
        # «Administration → Companies») y con el sitio REAL. Solo el propietario lo ve: el
        # administrador, que es quien está en esta pantalla, no puede ponerlo.
        avisos.append(t("This company has no ABN: its invoices say «TAX INVOICE» without one, "
                        "and Australia requires it above $82.50. The account owner sets it "
                        "in Administration → Groups → «Tax identity and payment terms»."))
    if not tiene_datos_pago(ident):
        avisos.append(aviso_sin_pago())           # v672 · H24

    # v773 · COB-11: la de fecha ilegible no está en ningún periodo, así que se dice en todos
    facturas = [f for f in invoices.list_facturas(grupo)
                if _rango(f.get("Date"), desde, hasta) or not _parse_date(f.get("Date"))]
    for f in sorted(facturas, key=lambda x: str(x.get("Number", ""))):
        doc = documento_venta(f, etq, fichas) if _parse_date(f.get("Date")) else None
        if not doc:
            _m = motivo_fuera(f)
            if _m:
                avisos.append(t("Invoice {n} is NOT in the file: {m}. Open it in Invoices and check it.",
                                n=str(f.get("Number", "")), m=_m))
            continue
        if doc["sin_vence"]:
            avisos.append(t("Invoice {n} has no due date; the date of issue is used.",
                            n=doc["numero"]))
        elif doc["vence_malo"]:
            avisos.append(t("Invoice {n}: its due date «{v}» is not a real date; the date of issue is used.",
                            n=doc["numero"], v=doc["vence_malo"]))
        if doc["ajuste"]:
            avisos.append(t("Invoice {n}: its lines have fractions of a cent, so its largest line goes {d} to add up "
                            "to the invoice.", n=doc["numero"], d=f"{doc['ajuste']:+.2f}"))
        if abs(doc["descuadre"]) > 0.005:
            avisos.append(t("Invoice {n} does NOT add up: its lines and tax come to {a} and the invoice says {b}. "
                            "Check it in Invoices before importing.", n=doc["numero"],
                            a=_numero(_num(f.get("Total")) + doc["descuadre"]), b=_numero(f.get("Total"))))
        if perfil == "xero" and doc["pct"] and abs(doc["pct"] - GST_AU) > 1e-9:
            # v773 · COB-11: por la API se rechaza por esto mismo; el CSV se lo daba a «GST on Income» sin decir nada
            avisos.append(t("Invoice {n}: its tax is {p}% and Xero's «GST on Income» is 10%. Check its tax rate in Xero "
                            "after importing.", n=doc["numero"], p=f"{doc['pct']:g}"))
        docs += 1
        for ln in doc["lineas"]:
            opcion = ln["opcion"]
            if seg and opcion:
                opciones.add(opcion)
            filas.append(p["fila"]({
                "cfg": cfg, "seguimiento": seg,
                "contacto": doc["contacto"],
                "email": doc["email"],
                "direccion": doc["direccion"],
                "numero": doc["numero"],
                "referencia": opcion,
                "fecha": doc["fecha"].strftime(_FECHA) if doc["fecha"] else "",
                "vence": doc["vence"].strftime(_FECHA) if doc["vence"] else "",
                "descripcion": ln["descripcion"],
                "neto": ln["neto"],
                "impuesto": ln["impuesto"],
                "cuenta": cuentas.get(VENTAS, ""),
                "impuesto_nombre": IMPUESTOS_XERO[doc["clave_impuesto"]][1],
                "impuesto_codigo": IMPUESTOS_MYOB[doc["clave_impuesto"]],
                "proyecto": opcion,
            }))
    avisos += _avisos_comunes(perfil, cuentas, [VENTAS], cfg, seg, opciones, con_opciones=False)
    return {"csv": _escribe(p["ventas"], filas), "filas": len(filas),
            "documentos": docs, "avisos": avisos, "opciones": sorted(opciones), "seguimiento": seg}


# ─────────────────────────────────────────────────────────────────────────────
# Compras (gastos con recibo)
# ─────────────────────────────────────────────────────────────────────────────
def criterio_compras(grupo: str) -> tuple:
    """(pct, dentro): el impuesto de las compras del grupo y si los recibos lo llevan DENTRO. La usan el exporte y el
    P&L (v765, D4), para que los dos digan lo mismo de una compra."""
    return auth.group_tax_default(grupo), bool(mapa(grupo).get("gastos_incluyen_impuesto", True))


def compra_sin_impuesto(bruto, pct, dentro) -> tuple:
    """(neto, impuesto) de una compra. **La definición ÚNICA** del exporte (v483) y del P&L (v765, D4).

    Con el impuesto DENTRO del recibo se saca (110 al 10 % → 100 + 10); si no, el importe ya es el neto y el
    impuesto va encima (no está en lo gastado)."""
    bruto = _num(bruto)
    if dentro and pct:
        neto = round(bruto / (1.0 + pct / 100.0), 2)
        return neto, round(bruto - neto, 2)
    return round(bruto, 2), round(bruto * pct / 100.0, 2)


def csv_compras(grupo: str, perfil: str, desde=None, hasta=None) -> dict:
    """CSV de gastos del periodo, como facturas de proveedor."""
    p = PERFILES.get(perfil)
    if not p:
        return {"csv": "", "filas": 0, "documentos": 0,
                "avisos": [t("Unknown format profile.")], "opciones": []}
    cfg = mapa(grupo)
    cuentas = cfg.get("cuentas", {}).get(perfil, {})
    etq = _etiquetas(grupo)
    seg = bool(cfg.get("seguimiento", True))
    pct = auth.group_tax_default(grupo)
    dentro = bool(cfg.get("gastos_incluyen_impuesto", True))

    filas, avisos, opciones, proveedores = [], [], set(), {}
    _todos = expenses.list_group(grupo) or []
    gastos = [g for g in _todos if _rango(g.get("Date"), desde, hasta)]
    # v773 · COB-11: los de fecha ilegible, dichos (no están en ningún periodo)
    avisos += [t("Expense {n} ({m}) is NOT in the file: its date «{v}» is not a real date. Correct it in Expenses.",
                 n=str(g.get("ID", "")), m=_numero(g.get("Amount")), v=str(g.get("Date", "") or "—"))
               for g in _todos if _num(g.get("Amount")) and not _parse_date(g.get("Date"))]
    usadas = set()
    _padres = _padres_trabajo(grupo)
    for g in sorted(gastos, key=lambda x: str(x.get("ID", ""))):
        bruto = _num(g.get("Amount"))
        if not bruto:
            continue
        # ⚠️ Siempre se exporta el importe SIN impuesto, venga el recibo como venga:
        # un solo criterio para no depender de qué casilla marque quien importa.
        # v765 · D4: con `compra_sin_impuesto`, la misma que usa el P&L
        neto, imp = compra_sin_impuesto(bruto, pct, dentro)
        cat = str(g.get("Category", "") or "Other")
        usadas.add(cat)
        pid = str(g.get("ProjectID", "") or "")
        opcion = _opcion_seguimiento(pid, etq.get(pid, "")) if pid else ""
        if seg and opcion:
            opciones.add(opcion)
        prov = str(g.get("Supplier", "") or "").strip()
        if prov:
            proveedores.setdefault(" ".join(prov.lower().split()), set()).add(prov)
        fecha_d = _parse_date(g.get("Date"))
        cod, nombre = IMPUESTOS_XERO["compra_con" if pct else "compra_sin"]
        filas.append(p["fila"]({
            "cfg": cfg, "seguimiento": seg,
            "contacto": prov or t("Unnamed supplier"),
            "email": "", "direccion": "",
            "numero": str(g.get("ID", "")),
            "referencia": opcion,
            "fecha": fecha_d.strftime(_FECHA) if fecha_d else "",
            "vence": fecha_d.strftime(_FECHA) if fecha_d else "",
            # v727 · el recibo de un trabajo de una obra: la opción es la de la obra, y el trabajo, aquí
            "descripcion": ((f"{pid} · " if pid in _padres else "")
                            + str(g.get("Description", "") or cat))[:255],
            "neto": neto, "impuesto": imp,
            "cuenta": cuentas.get(cat, ""),
            "impuesto_nombre": nombre,
            "impuesto_codigo": IMPUESTOS_MYOB["compra_con" if pct else "compra_sin"],
            "proyecto": opcion,
        }))

    # ⚠️ Los dos casan el proveedor por NOMBRE EXACTO: «Bunnings» y «bunnings  » son dos
    # fichas distintas, y el gasto del año queda partido en dos sin que nada avise.
    for _k, variantes in proveedores.items():
        if len(variantes) > 1:
            avisos.append(t("The supplier «{p}» is written {n} different ways; they "
                            "will become separate contacts.",
                            p=sorted(variantes)[0], n=len(variantes)))
    avisos += _avisos_comunes(perfil, cuentas, sorted(usadas), cfg, seg, opciones, con_opciones=False)
    return {"csv": _escribe(p["compras"], filas), "filas": len(filas),
            "documentos": len(filas), "avisos": avisos, "opciones": sorted(opciones), "seguimiento": seg}


def _avisos_comunes(perfil, cuentas, claves, cfg, seg, opciones, con_opciones=True) -> list:
    """Lo que va a fallar AL IMPORTAR, dicho antes de descargar.

    ⚠️ v703 · H15 del ciclo 7: cada fichero (facturas y gastos) decía el suyo de las opciones de seguimiento, y
    Accounting enseñaba dos casi iguales («…with these 2 options» y «…with these 5 options») sin decir de qué fichero
    era cada uno, junto a una cifra y una lista que cuentan las de LOS DOS. Los CSV ya no lo dicen
    (`con_opciones=False`): la pantalla dice UNO, con las opciones de los dos (`aviso_opciones`)."""
    avisos = []
    faltan = [k for k in claves if not str(cuentas.get(k, "")).strip()]
    if faltan:
        legibles = [t("Sales") if k == VENTAS else k for k in faltan]
        avisos.append(t("No account is set for: {c}. MYOB rejects a row without a valid "
                        "account; Xero leaves it unallocated.",
                        c=", ".join(legibles)))
    if con_opciones:
        avisos += aviso_opciones(perfil, cfg, seg, opciones)
    return avisos


def aviso_opciones(perfil, cfg, seg, opciones) -> list:
    """El aviso de las opciones de seguimiento (Xero) o de las obras (MYOB) que tienen que existir antes de importar.
    v703 · uno solo, con las opciones de los dos ficheros, desde Accounting (ver `_avisos_comunes`)."""
    avisos = []
    if seg and opciones and perfil == "xero":
        # v584 · el plural (salía «with these 1 options»)
        _c = cfg.get("categoria_seguimiento", "Project")
        avisos.append(t("In Xero, create the tracking category «{c}» with this option "
                        "BEFORE importing, or the file is rejected.", c=_c)
                      if len(opciones) == 1 else
                      t("In Xero, create the tracking category «{c}» with these {n} "
                        "options BEFORE importing, or the file is rejected.",
                        c=_c, n=len(opciones)))
    if seg and opciones and perfil == "myob":
        avisos.append(t("In MYOB, the job must already exist in the file.")
                      if len(opciones) == 1 else
                      t("In MYOB, the {n} jobs must already exist in the file.",
                        n=len(opciones)))
    return avisos


# ─────────────────────────────────────────────────────────────────────────────
# Parte de horas para la nómina (fase 2.2-A)
# ─────────────────────────────────────────────────────────────────────────────
def partes(grupo: str, desde, hasta) -> dict:
    """Las horas PAGADAS del periodo, persona × concepto × día.

    `{dias: [date...], filas: [{usuario, nombre, payroll_id, concepto, etiqueta,
      horas: {date: h}, total}], avisos: [...], total: h, personas: n}`

    ⚠️ **Formato ANCHO (una columna por día) a propósito.** Un parte de Xero Payroll es
    `TimesheetLines[] = {EarningsRateID, NumberOfUnits[]}`, y `NumberOfUnits` es un
    ARRAY con una entrada por día del periodo — verificado en su documentación, no
    supuesto. Construirlo largo (una fila por día) obligaría a pivotarlo cuando exista
    OAuth; así, 2.3 es un mapeo: cada fila de aquí ES una línea de allí y el orden de
    las columnas ES el orden del array.

    ⚠️ **Son las horas que se PAGAN, no las que se cargan a obra.** La base es la
    JORNADA fichada (lo mismo que usa `payroll.generar`), más las ausencias pagadas.
    Las horas de proyecto son otra cosa —lo que se le cobra al cliente— y meterlas
    aquí pagaría de más: la app ya mide que pueden superar la jornada (v320/v422). Por
    eso el desvío se AVISA en vez de sumarse.

    ⚠️ El día de ausencia sale de `ausencias.horas_pagadas_dia`, que es donde vive el
    criterio de v432 («un día vale UNA jornada, nunca dos»). Recalcularlo aquí sería
    una segunda definición de lo que se paga.
    """
    d0, d1 = _parse_date(desde), _parse_date(hasta)
    if not d0 or not d1 or d1 < d0:
        return {"dias": [], "filas": [], "avisos": [t("The dates could not be read.")],
                "total": 0.0, "personas": 0}

    avisos = []
    dias = []
    d = d0
    while d <= d1 and len(dias) < _MAX_DIAS:
        dias.append(d)
        d += _dt.timedelta(days=1)
    if d <= d1:
        avisos.append(t("The period is longer than {n} days: only the first {n} are "
                        "exported (up to {f}). A timesheet goes per pay period.", n=_MAX_DIAS,
                        f=dias[-1].strftime("%d/%m/%Y")))
        d1 = dias[-1]
    # ⚠️ v765 · A9, AML04: una lectura que fallaba dejaba el parte a medias (3 + 8 = 11 h) con solo un aviso, y se
    # descargaba y se mandaba a Xero igual. Lo que falle se apunta aquí y, con algo apuntado, no se exporta.
    fallidas = []

    cfg = mapa(grupo)
    nombres_concepto = cfg.get("conceptos", {})

    # ── de dónde salen las horas ──
    try:
        from core import timeclock as _TC
        # ⚠️ v774 · HOR-01/GAS-01: las reglas de la NÓMINA (`payroll.generar`). Contaba una jornada abierta «hasta ahora» (un
        # olvido del viernes eran 73 h de parte en Xero) y las cerradas imposibles de más de 16 h, sin avisar. Quien tiene
        # una de las dos queda FUERA hasta arreglarla, como en la nómina.
        jornada = _TC.horas_por_usuario_dia(grupo, d0, d1, solo_cerradas=True) or {}
        _abiertas = _TC.jornadas_abiertas(grupo, d0, d1)
        _largas = {}
        for _j in _TC.jornadas_largas(grupo, desde=d0, hasta=d1):
            _largas.setdefault(_j["usuario"], _j)
        fuera = set(_abiertas) | set(_largas)
        if _abiertas:
            avisos.append(t("Left out because their workday is still open: {q}. Close it (Finance → Hours) and export this "
                            "period again.", q=", ".join(sorted(_abiertas.values()))))
        if _largas:
            avisos.append(t("Left out because they have a workday of more than 16 h to fix first: {q}. Fix it in Finance → "
                            "Hours and export this period again.",
                            q=", ".join(f"{j['nombre']} ({j['horas']:.2f} h, {j['entrada'][8:10]}/{j['entrada'][5:7]})"
                                        for j in _largas.values())))
    except Exception as e:
        logger.warning("contable: no se pudo leer la jornada de %s: %s", grupo, e)
        jornada, fuera = {}, set()
        fallidas.append("jornada")
        avisos.append(
            t("The clocked hours could not be read: the timesheet is incomplete."))
    try:
        from core import ausencias as _AU
        aus = _AU.horas_pagadas_dia(grupo, d0, d1) or {}
    except Exception as e:
        logger.warning("contable: no se pudieron leer las ausencias de %s: %s", grupo, e)
        aus = {}
        fallidas.append("ausencias")
        avisos.append(
            t("The paid absences could not be read: the timesheet is incomplete."))

    # ── quién es quién ──
    try:
        usuarios = auth.list_users(grupo) or []
    except Exception as e:
        logger.warning("contable: no se pudieron leer los usuarios de %s: %s", grupo, e)
        usuarios = []
        fallidas.append("usuarios")
        avisos.append(t("The people could not be read: names and payroll IDs are missing, so the timesheet is "
                        "incomplete."))
    por_login = {str(u.get("User", "")): u for u in usuarios}
    _cuenta_nombre = {}
    _por_codigo = {}
    for u in usuarios:
        _n = str(u.get("Name", "") or u.get("User", "")).strip().lower()
        _cuenta_nombre[_n] = _cuenta_nombre.get(_n, 0) + 1
        _c = str(u.get("PayrollID", "") or "").strip()
        if _c:
            _por_codigo.setdefault(_c, []).append(u)

    filas, sin_id, de_baja = [], [], []
    claves = sorted((set(jornada) | set(aus)) - fuera)
    for clave in claves:
        u = por_login.get(clave) or {}
        nombre = str(u.get("Name", "") or aus.get(clave, {}).get("nombre") or clave)
        pid = str(u.get("PayrollID", "") or "").strip()
        if not u:
            # ⚠️ Tiene horas y NO está en Login: una cuenta dada de baja con fichajes
            # históricos (el caso de v325). El proveedor no la conoce, así que se dice
            # en vez de exportar una línea que su nómina va a rechazar.
            de_baja.append(nombre)
        elif not pid and _cuenta_nombre.get(nombre.strip().lower(), 0) > 1:
            # ⚠️ Sin código y con el nombre REPETIDO: el proveedor casa por nombre y
            # no puede distinguirlos. Con el nombre único, no tener código es normal.
            sin_id.append(nombre)

        porc = {}
        for f, h in (jornada.get(clave) or {}).items():
            if _num(h):
                porc.setdefault(ORDINARIAS, {})[f] = round(_num(h), 2)
        for f, portipo in ((aus.get(clave) or {}).get("dias") or {}).items():
            for tipo, h in (portipo or {}).items():
                if _num(h):
                    porc.setdefault(tipo, {})[f] = round(_num(h), 2)

        for concepto in conceptos():
            horas = porc.get(concepto)
            if not horas:
                continue
            filas.append({
                "usuario": clave, "nombre": nombre, "payroll_id": pid,
                "concepto": concepto,
                "etiqueta": nombres_concepto.get(concepto, concepto),
                "horas": horas,
                "total": round(sum(horas.values()), 2)})

    # ── lo que hay que saber ANTES de mandarlo a la nómina ──
    if de_baja:
        avisos.append(t("These people have paid hours and are no longer in the app, so "
                        "the payroll provider does not know them: {q}",
                        q=", ".join(sorted(set(de_baja)))))
    if sin_id:
        avisos.append(t("Same name, no payroll ID — the provider matches by name and "
                        "cannot tell them apart: {q}",
                        q=", ".join(sorted(set(sin_id)))))
    # ⚠️ v765 · A9, BFL05: dos personas con el MISMO código de nómina (con el mismo nombre, o no) son una sola para el
    # proveedor, que les suma las horas: 4 + 4 = 8 h a una de ellas, sin un aviso.
    _con_horas = {f["usuario"] for f in filas}
    _repes = {c: us for c, us in _por_codigo.items()
              if len(us) > 1 and any(str(u.get("User", "")) in _con_horas for u in us)}
    if _repes:
        avisos.append(t("The same payroll ID on more than one person — the provider adds their hours together as "
                        "if they were one: {q}",
                        q=" · ".join(f"{c}: " + ", ".join(sorted(str(u.get("Name", "") or u.get("User", ""))
                                                                  for u in us))
                                     for c, us in sorted(_repes.items()))))
    recortes = [(aus[k].get("nombre") or k, r) for k in aus
                for r in (aus[k].get("recortados") or [])]
    if recortes:
        avisos.append(t("Days with BOTH an absence and clocked hours — one day pays one "
                        "shift, so the absence only pays the remainder: {q}",
                        q=" · ".join(f"{n} {r['fecha']}: {r['pagadas']} h"
                                     for n, r in recortes[:6])))
    # ⚠️ v633 · Lo mismo que avisa Payroll: esos días no van en este parte.
    try:
        from core import ausencias as _AU2
        _exc = _AU2.excesos_por_decidir(grupo, d0, d1)
        if _exc:
            avisos.append(t("Sick leave over the balance with no decision: those days are not in "
                            "this timesheet until you decide in Planning · Absences: {q}",
                            q=", ".join(sorted(f"{x['nombre']} ({len(x['dias'])} d)" for x in _exc))))
    except Exception as e:
        logger.warning("contable: no se pudieron leer las bajas sin decidir: %s", e)
    # ⚠️ Horas de obra por encima de la jornada = alguien fichó a una obra sin abrir
    # jornada (v320). Sus horas PAGADAS salen de la jornada, así que ese parte va corto
    # y hay que decirlo: es el hueco que el resumen financiero llama «horas sin nómina».
    try:
        from core import timeclock as _TC2
        jp = _TC2.jornada_y_proyecto(grupo, d0, d1) or {}
        _desc = [str(v.get("nombre") or k) for k, v in jp.items()
                 if _num(v.get("proyecto")) > _num(v.get("jornada")) + 0.05]
        if _desc:
            avisos.append(t("More hours on projects and jobs than workday hours, so they clocked onto one "
                            "without opening their workday and these paid hours "
                            "fall short: {q}", q=", ".join(sorted(set(_desc)))))
    except Exception as e:
        logger.warning("contable: no se pudo contrastar jornada y obra: %s", e)

    return {"dias": dias, "filas": filas, "avisos": avisos,
            "total": round(sum(f["total"] for f in filas), 2),
            "personas": len({f["usuario"] for f in filas}),
            "incompleto": bool(fallidas), "fallidas": fallidas}


def csv_partes(grupo: str, desde, hasta) -> dict:
    """El parte en CSV ancho. {csv, filas, personas, total, avisos, dias}.

    ⚠️ **Xero Payroll AU no importa partes por CSV** —comprobado en su documentación,
    en sus Product Ideas (la petición sigue abierta) y en sus foros—, así que este
    fichero es para que lo lea una persona y lo teclee, y sirve para cualquier
    proveedor. El camino que SÍ conecta con Xero es la API (`POST /timesheets`), que
    necesita OAuth y los GUID de empleado y de earnings rate: eso es la fase 2.3, y
    esta forma ancha es exactamente la que esa API pide.
    """
    r = partes(grupo, desde, hasta)
    cab = ([t("Employee"), t("Payroll ID"), t("Earnings rate")]
           + [d.strftime(_FECHA) for d in r["dias"]] + [t("Total")])
    filas = [[f["nombre"], f["payroll_id"], f["etiqueta"]]
             + [(_numero(f["horas"][d]) if d in f["horas"] else "") for d in r["dias"]]
             + [_numero(f["total"])]
             for f in r["filas"]]
    return {"csv": _escribe(cab, filas), "filas": len(filas),
            "personas": r["personas"], "total": r["total"],
            "avisos": r["avisos"], "dias": r["dias"], "incompleto": r.get("incompleto", False)}
