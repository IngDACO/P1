"""
Credenciales / tickets por usuario (White Card, Forklift, Dogging/Rigging, EWP,
licencia de conducir, etc.) con vencimiento, foto/documento en Drive y avisos.

Hoja `Credenciales`. El admin/propietario las gestiona (crea al usuario o después);
cada usuario ve las suyas en solo lectura. Las que están por vencer/vencidas entran
al radar del admin (admin_digest) y se avisan por email/Telegram (deduplicado).
"""
import logging

import streamlit as st

from core import timeclock
from core import clock
from core import columnas
from core.num import col_letter as _col_letter

from core.i18n import t, etiqueta as _etq
logger = logging.getLogger(__name__)

SHEET   = "Credentials"
HEADERS = ["ID", "User", "Group", "Type", "Number", "Class", "IssueDate",
           "ExpiryDate", "DriveID", "File", "Note", "LastNotice",
           "UpdatedBy", "Date"]

# Catálogo de tipos (construcción AU) + "Otro" libre
CATALOGO = [
    "White Card", "Forklift (LF)", "Dogging (DG)", "Rigging Basic (RB)",
    "Rigging Intermediate (RI)", "Rigging Advanced (RA)", "EWP / Boom (WP)",
    "Working at Heights", "First Aid", "Driver License", "Other",
]
CLASES_LICENCIA = ["", "C", "LR", "MR", "HR", "HC", "MC"]

# v633 · Lo único que no vence (decisión del usuario): todo lo demás lleva fecha.
SIN_VENCIMIENTO = ("White Card",)

DIAS_AVISO = 30   # umbral "por vencer"
# v756 · #16 del tracker: dos niveles de aviso. «Important» = vencida o a 30 días o menos (lo de siempre, y lo único
# que se manda por correo o Telegram); «Low» = de 31 días a 2 meses, solo en la campana, el Home y la ficha.
DIAS_AVISO_BAJO = 60
NIVEL_IMPORTANTE, NIVEL_BAJO = "importante", "bajo"
FMT_FECHA  = "%Y-%m-%d"



def _libro_de(_hoja) -> str:
    """El id del libro que le toca a esta hoja AHORA (v378).

    Va como primer argumento del lector cacheado para que la clave distinga
    inquilinos. No se usa dentro: `hojas.registros` resuelve el libro por su
    cuenta; aquí solo hace falta que el VALOR entre en la clave.
    """
    from core import timeclock
    return timeclock.libro_de(_hoja)          # v769 · una sola definición: sin poder saberlo, lanza

def is_configured() -> bool:
    return timeclock._secrets_present()


def _ws():
    if not timeclock._secrets_present():
        return None
    try:
        return timeclock.get_sheet(SHEET, tuple(HEADERS))
    except Exception as e:
        logger.warning("credentials: no se pudo abrir la hoja: %s", e)
        return None


@st.cache_data(ttl=120, show_spinner=False)
def _records_cached(libro: str) -> list:
    """Registros de SHEET (por lote, v339)."""
    from core import hojas          # perezoso: evita el ciclo con timeclock
    return hojas.registros(SHEET, HEADERS) or []




def _records():
    """Envoltorio: resuelve el libro y delega en la versión cacheada (v378).

    ⚠️ El id del libro va en la CLAVE de caché. Sin él, `st.cache_data` —que se
    comparte por PROCESO— servía al segundo cliente lo que dejó memoizado el
    primero: una fuga de datos entre inquilinos, no un problema de rendimiento.
    """
    return _records_cached(_libro_de(SHEET))
def _invalidate():
    # ⚠️ v339: además de la caché propia hay que tirar el LOTE compartido
    # (`hojas._lote`). Si no, tras escribir, el dato seguiría saliendo del lote
    # cacheado hasta 120 s y parecería que no se guardó.
    from core import hojas
    hojas.invalidar(SHEET)
    try:
        _records_cached.clear()
    except Exception:
        pass


def _col(h):
    return HEADERS.index(h) + 1


def _parse(d):
    from core.num import parse_date               # v767 · A15: UNA manera de leer una fecha
    return parse_date(d)


def status(vencimiento) -> str:
    """'' (sin vencimiento) | 'vigente' | 'por_vencer' (≤30 d) | 'vencido'."""
    v = _parse(vencimiento)
    if not v:
        return ""
    dd = (v - clock.today()).days
    if dd < 0:
        return "vencido"
    if dd <= DIAS_AVISO:
        return "por_vencer"
    return "vigente"


def falta_dato(tipo, numero, vencimiento) -> str:
    """v633 · Lo que le falta a una credencial para valer, o "". ⚠️ El formulario vacío se aceptaba
    y `compliance` daba por vigente lo que no tenía fecha: una ficha de Forklift sin nada hacía
    apto a quien no tenía el ticket (medido en producción)."""
    if not str(numero or "").strip():
        return t("The credential number is required.")
    if str(tipo or "").strip() not in SIN_VENCIMIENTO and not str(vencimiento or "").strip():
        return t("The expiry date is required: only a White Card does not expire.")
    return ""


def completa(r) -> bool:
    return not falta_dato(r.get("Type"), r.get("Number"), r.get("ExpiryDate"))


def estado(r) -> str:
    """v633 · 'incompleta' | 'vigente' | 'por_vencer' | 'vencido' de una FILA. `status` solo mira la
    fecha y no dice nada de lo que no vence, que está vigente."""
    if not completa(r):
        return "incompleta"
    return status(r.get("ExpiryDate")) or "vigente"


def status_label(vencimiento) -> str:
    """Cómo se MUESTRA el estado. ⚠️ `status()` sigue devolviendo el valor español,
    que es el DATO con el que se compara en medio repo; aquí solo se traduce de cara
    afuera, con `etiqueta()` — el mapa a mano que había traducía «vigente»→«vigente»
    y dejaba las celdas en español bajo una leyenda ya en inglés."""
    _e = status(vencimiento)
    return _etq(_e) if _e else "—"


def dias_para(vencimiento):
    v = _parse(vencimiento)
    return (v - clock.today()).days if v else None


def nivel(dias) -> str:
    """v756 · El nivel del aviso por los días que le quedan: NIVEL_IMPORTANTE (vencida o ≤ DIAS_AVISO),
    NIVEL_BAJO (≤ DIAS_AVISO_BAJO) o "" (sin aviso, o sin fecha)."""
    if dias is None:
        return ""
    if dias <= DIAS_AVISO:
        return NIVEL_IMPORTANTE
    return NIVEL_BAJO if dias <= DIAS_AVISO_BAJO else ""


def nivel_de(r) -> str:
    """v756 · El nivel del aviso de una FILA; una incompleta no avisa por fecha (ya sale como incompleta)."""
    return nivel(dias_para(r.get("ExpiryDate"))) if completa(r) else ""


def etiqueta_nivel(niv) -> str:
    """«Important» / «Low», como se LEE."""
    return {NIVEL_IMPORTANTE: t("Important"), NIVEL_BAJO: t("Low")}.get(niv, "")


# ── Lecturas ─────────────────────────────────────────────────────
def list_for(usuario) -> list:
    u = str(usuario or "").strip().lower()
    return [r for r in _records() if str(r.get("User", "")).strip().lower() == u]


def list_group(grupo) -> list:
    g = str(grupo or "").strip()
    return [r for r in _records() if str(r.get("Group", "")) == g]


def compliance(usuario, requeridos) -> dict:
    """Cumplimiento de un usuario contra una lista de tipos de credencial REQUERIDOS.

    Devuelve {'por_tipo': {tipo: estado}, 'cumple': bool} donde estado ∈
    'vigente' | 'por_vencer' | 'vencido' | 'falta' (no la tiene). Una credencial sin
    fecha de vencimiento (la White Card, que no caduca) cuenta como 'vigente'; ⚠️ v633 · una
    incompleta no cuenta: es como no tenerla.
    **cumple** = ningún tipo requerido queda 'vencido' ni 'falta' (por-vencer SÍ cumple,
    solo se marca para renovar; decisión del usuario v219). Si un usuario tiene varias
    del mismo tipo, se toma la de MEJOR estado (la vigente manda sobre la vencida)."""
    creds = list_for(usuario)
    _orden = {"vigente": 3, "por_vencer": 2, "vencido": 1, "falta": 0}
    por_tipo, cumple = {}, True
    for tipo in requeridos:
        matching = [c for c in creds if str(c.get("Type", "")).strip() == str(tipo).strip()
                    and completa(c)]
        if not matching:
            por_tipo[tipo] = "falta"
            cumple = False
            continue
        est = max(((status(c.get("ExpiryDate")) or "vigente") for c in matching),
                  key=lambda e: _orden.get(e, 0))
        por_tipo[tipo] = est
        if est == "vencido":
            cumple = False
    return {"por_tipo": por_tipo, "cumple": cumple}


def requeridos_de(prj) -> list:
    """v694 · Las credenciales que exige una obra (`RequiredCerts`, separadas por «;»)."""
    return [x.strip() for x in str((prj or {}).get("RequiredCerts", "") or "").split(";") if x.strip()]


def incumplidas(usuario, requeridos) -> list:
    """v694 · H4 del ciclo 6: lo exigido que esta persona NO cumple, `[(tipo, estado, vence)]`.

    `estado` es 'vencido' o 'falta' —la regla de `compliance`: «por vencer» cumple— y `vence`, la fecha de la
    última de ese tipo que venció ("" si no tiene ninguna). Campo000 fichó y firmó en una obra que exige Working at
    Heights con la suya vencida y no vio nada: la oficina lo sabía al asignar, el campo no."""
    if not requeridos or not str(usuario or "").strip():
        return []
    _c = compliance(usuario, requeridos)
    mias = list_for(usuario)
    out = []
    for tipo in requeridos:
        est = _c["por_tipo"].get(tipo)
        if est not in ("vencido", "falta"):
            continue
        _fs = [_parse(c.get("ExpiryDate")) for c in mias
               if str(c.get("Type", "")).strip() == str(tipo).strip() and completa(c)]
        _fs = [f for f in _fs if f]
        out.append((tipo, est, max(_fs).isoformat() if (est == "vencido" and _fs) else ""))
    return out


def texto_incumplidas(malas) -> str:
    """v694 · «Working at Heights expired on 19/11/2026; Forklift not on file» ("" sin nada)."""
    from core.num import dmy
    return "; ".join(t("{c} expired on {d}", c=tp, d=dmy(f)) if est == "vencido" and f
                     else t("{c} not on file", c=tp) for tp, est, f in malas or [])


def matrix(grupo) -> tuple:
    """Matriz de compliance: (tipos, filas) = usuarios × credenciales con semáforo.
    Celda: 🟢 vigente · 🟡 por vencer · 🔴 vencido · — no tiene."""
    from core import auth
    creds = list_group(grupo)
    tipos = sorted({str(c.get("Type", "")) for c in creds if str(c.get("Type", "")).strip()})
    filas = []
    for u in auth.list_users(grupo):
        fila = {"User": u.get("Name") or u.get("User"), "Role": u.get("Role", "")}
        for _tp in tipos:
            mias = [c for c in creds
                    if str(c.get("User", "")) == u.get("User") and str(c.get("Type", "")) == _tp]
            if not mias:
                fila[_tp] = "—"
            else:
                # v633 · Sacaba «vencido» y «por vencer» en español, bajo un título en inglés.
                sts = [estado(c) for c in mias]
                fila[_tp] = _etq(next((e for e in ("vencido", "por_vencer", "vigente") if e in sts),
                                      "incompleta"))
        filas.append(fila)
    return tipos, filas


def expiring(grupo, days=DIAS_AVISO) -> list:
    """Credenciales del grupo por vencer (≤days) o vencidas, ordenadas por urgencia. v756 · cada una con su `nivel`
    (con `days=DIAS_AVISO_BAJO` entran también las de nivel bajo)."""
    out = []
    for r in list_group(grupo):
        dd = dias_para(r.get("ExpiryDate"))
        if dd is not None and dd <= days:
            # v733 · y su ID: «Renew» de «Needs you today» la actualiza sin buscarla por usuario, tipo y fecha
            out.append({"usuario": r.get("User", ""), "tipo": r.get("Type", ""),
                        "vencimiento": r.get("ExpiryDate", ""), "dias": dd,
                        "estado": status(r.get("ExpiryDate")), "id": str(r.get("ID", "")),
                        "nivel": nivel(dd)})
    out.sort(key=lambda x: x["dias"])
    return out


# ── Escrituras ───────────────────────────────────────────────────
def _next_id(recs) -> str:
    """CR-#### sin reciclar (v428): `delete` borra la fila de verdad, así que su ID
    quedaría libre. Hoy nada referencia una credencial desde otra hoja, pero el
    documento en Drive se nombra con `{usuario}_{tipo}_{archivo}` y el histórico de
    avisos vive en la propia fila: reutilizar el número mezclaría dos expedientes."""
    mx = 0
    for r in recs:
        i = str(r.get("ID", ""))
        if i.startswith("CR-"):
            try:
                mx = max(mx, int(i.split("-")[1]))
            except Exception:
                pass
    # ⚠️ v768 · A16: sin un `except` que dé el ID de respaldo: `siguientes_ids_libres` ya tiene su propia red,
    # y un `max + 1` dado desde un `except` se saltaba la reserva de v654 (lo vigila verif_v768).
    from core import hojas
    return hojas.siguiente_id_libre("CR-", mx, propia=SHEET)


def add(usuario, grupo, tipo, numero="", clase="", emision="", vencimiento="",
        drive_id="", archivo="", nota="", actualizado_por="") -> tuple:
    # ⚠️ v498: `str(tipo)` de una FUNCIÓN da «<function t at 0x…>», que pasaba la guarda
    # vieja tan campante — y así se guardaron dos credenciales. El tipo tiene que ser
    # TEXTO, y se comprueba ANTES de abrir la hoja: un dato inválido no merece una llamada.
    if not isinstance(tipo, str) or not tipo.strip():
        return False, t("The credential type is required.")
    _falta = falta_dato(tipo, numero, vencimiento)
    if _falta:
        return False, _falta
    w = _ws()
    if w is None:
        return False, t("Google Sheets is not configured.")
    try:
        cid = _next_id(columnas.canonizar(w.get_all_records(numericise_ignore=["all"])))
        w.append_row([cid, str(usuario), str(grupo), str(tipo), str(numero), str(clase),
                      str(emision), str(vencimiento), str(drive_id), str(archivo),
                      str(nota), "", str(actualizado_por),
                      clock.now().strftime("%Y-%m-%d %H:%M")],
                     value_input_option="RAW")
    except Exception as e:
        return False, f"{t('Error saving')}: {e}"
    _invalidate()
    return True, f"{t('Credential')} «{tipo}» {t('added.')}"


def update(cred_id, fields: dict) -> tuple:
    w = _ws()
    if w is None:
        return False, t("Google Sheets is not configured.")
    from core import hojas
    with hojas.cerrojo(w):                # v768 · D3: la lectura que encuentra la fila y la escritura, juntas (`hojas.cerrojo`)
        try:
            recs = columnas.canonizar(w.get_all_records(numericise_ignore=["all"]))
        except Exception as e:
            return False, t("Error reading: {e}", e=e)
        for i, r in enumerate(recs):
            if str(r.get("ID", "")) == str(cred_id):
                # v633 · Solo si se tocan estos datos: `notify_expiring` también pasa por aquí.
                if {"Type", "Number", "ExpiryDate"} & set(fields):
                    _n = {**r, **fields}
                    _falta = falta_dato(_n.get("Type"), _n.get("Number"), _n.get("ExpiryDate"))
                    if _falta:
                        return False, _falta
                row = i + 2
                batch = [{"range": f"{_col_letter(_col(k))}{row}", "values": [[str(v)]]}
                         for k, v in fields.items() if k in HEADERS]
                if batch:
                    try:
                        w.batch_update(batch, value_input_option="RAW")
                    except Exception as e:
                        return False, f"{t('Error updating')}: {e}"
                _invalidate()
                return True, t("Credential updated.")
    return False, t("Credential not found.")


def delete(cred_id) -> tuple:
    w = _ws()
    if w is None:
        return False, t("Google Sheets is not configured.")
    from core import hojas
    did = None
    with hojas.cerrojo(w):                # v768 · D3: la lectura que encuentra la fila y la escritura, juntas (`hojas.cerrojo`)
        try:
            recs = columnas.canonizar(w.get_all_records(numericise_ignore=["all"]))
        except Exception as e:
            return False, t("Error reading: {e}", e=e)
        for i, r in enumerate(recs):
            if str(r.get("ID", "")) == str(cred_id):
                did = str(r.get("DriveID", "")).strip()
                try:
                    w.delete_rows(i + 2)
                except Exception as e:
                    return False, f"Error: {e}"
                _invalidate()
                break
    if did is None:
        return False, t("Credential not found.")
    if did:                               # v769 · DAT-08: fuera del cerrojo (con Drive lento, nadie más podía guardar)
        try:
            from core import drive_store
            drive_store.delete(did)
        except Exception as e:
            logger.warning("credentials.delete: el archivo %s se queda en Drive: %s", did, e)
    return True, t("Credential deleted.")


_FOLDER = "COPEX Credenciales"


def upload_file(usuario, tipo, filename, data, mime="application/octet-stream") -> str:
    """Sube la foto/documento de una credencial a Drive. Devuelve el fileId (o '')."""
    try:
        from core import drive_store
        if not drive_store.is_available():
            return ""
        safe = f"{usuario}_{tipo}_{filename}".replace("/", "-").replace(" ", "_")
        return drive_store.upload_to(drive_store.folder(_FOLDER), safe, data, mime)
    except Exception as e:
        logger.warning("credentials.upload_file: %s", e)
        return ""


# ── Avisos de vencimiento (deduplicado por UltimoAviso) ───────────
def notify_expiring(grupo, days=DIAS_AVISO) -> int:
    """Avisa (email/Telegram) al admin/propietario + al usuario dueño de cada credencial
    por vencer/vencida, sin repetir dentro de ~25 días. Devuelve nº de avisos enviados."""
    w = _ws()
    if w is None:
        return 0
    try:
        from core import notify, auth
    except Exception:
        return 0
    try:
        recs = columnas.canonizar(w.get_all_records(numericise_ignore=["all"]))
    except Exception:
        return 0

    # destinatarios admin/propietario del grupo
    admins = []
    try:
        for u in auth.list_users():
            rol = str(u.get("Role", "")).lower()
            if rol == "owner" or (rol == "administrator" and str(u.get("Group", "")) == str(grupo)):
                admins.append(u["User"])
    except Exception:
        pass

    hoy = clock.today()
    enviados = 0
    marcar = []                    # filas a sellar con la fecha de aviso
    for i, r in enumerate(recs):
        if str(r.get("Group", "")) != str(grupo):
            continue
        dd = dias_para(r.get("ExpiryDate"))
        if dd is None or dd > days:
            continue
        # dedup: no reenviar si ya se avisó hace <25 días
        ult = _parse(r.get("LastNotice"))
        if ult and (hoy - ult).days < 25:
            continue
        tipo = r.get("Type", "")
        usr  = r.get("User", "")
        estado = "EXPIRED" if dd < 0 else f"expires in {dd} d"
        subject = f"🎫 Credential {estado}: {tipo} ({usr})"
        lines = [f"The <b>{tipo}</b> credential for <b>{usr}</b> {('has EXPIRED' if dd < 0 else f'expires in {dd} days')}"
                 f" ({r.get('ExpiryDate','')}).", "Update it in the app → Planning → Workers → their record → Credentials."]
        dests = list(dict.fromkeys(admins + [usr]))
        sent_any = False
        for d in dests:
            try:
                rr = notify.notify_user(d, subject, lines)
                if rr.get("email") or rr.get("telegram"):
                    sent_any = True
            except Exception:
                pass
        if sent_any:
            enviados += 1
            marcar.append(str(r.get("ID", "")))      # v768 · D3: por su ID, no por la fila (se sella al final)

    # ⚠️ v323: esto era UN `update_cell` por credencial DENTRO del bucle, y
    # `notify_expiring` corre en CADA login de administrador (v187). Con varias
    # credenciales venciendo a la vez eran N llamadas seguidas a Sheets justo al
    # entrar — el escenario del 429 que v80 arregló en proyectos, contra un techo
    # DURO de 60 lecturas/min. Ahora es **1 batch_update** pase lo que pase.
    # ⚠️ v768 · D3 (Codex A17): entre la lectura de arriba y aquí van los avisos (correo y Telegram, segundos), y en ese
    # rato otra pestaña puede BORRAR una credencial: sellar las filas leídas arriba sellaría la de debajo. Se sellan por
    # su ID, con una lectura fresca justo antes y bajo el cerrojo de la hoja (`hojas.cerrojo`).
    if marcar:
        col = _col_letter(_col("LastNotice"))
        sello = hoy.strftime(FMT_FECHA)
        try:
            from core import hojas
            with hojas.cerrojo(w):
                _ids = set(marcar)
                _filas = [i + 2 for i, _r in enumerate(columnas.canonizar(w.get_all_records(numericise_ignore=["all"])))
                          if str(_r.get("ID", "")) in _ids]
                if _filas:
                    w.batch_update([{"range": f"{col}{f}", "values": [[sello]]}
                                    for f in _filas])
        except Exception as e:
            logger.warning("credentials: no se pudo sellar UltimoAviso: %s", e)
    if enviados:
        _invalidate()
    return enviados
