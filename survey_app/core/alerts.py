"""
Alarmas / avisos por proyecto (hoja 'Alarmas' en Google Sheets) + Telegram/email.

Dos flujos:
  - problema (campo → admin): el campo reporta un inconveniente. Llega a los admins del
    grupo + propietarios. El admin la resuelve → se apaga.
  - cambio  (admin → campo): al guardar cambios en el proyecto, se avisa al campo asignado.
    El campo la marca como vista → se apaga.

Estado: abierta | resuelta.
"""
import logging

from core.i18n import d as _d

import streamlit as st

from core import timeclock
from core import notify
from core import auth
from core import clock
from core import columnas
from core.num import col_letter as _col_letter
from core.fallos import LecturaFallida, tras_guardar

logger = logging.getLogger(__name__)

ALERTS_SHEET   = "Alerts"
ALERTS_HEADERS = ["ID", "ProjectID", "Group", "Source", "Type", "Message",
                  "CreatedBy", "Date", "Status", "ResolvedBy", "ResolvedDate",
                  # ⚠️ v665 · qué se hizo al cerrarla (obligatorio en una de SEGURIDAD). Al final → migra sola.
                  "Resolution"]
_COL = {h: i + 1 for i, h in enumerate(ALERTS_HEADERS)}

# ⚠️ v665 · Las alarmas de SEGURIDAD, por cómo empieza el mensaje que escriben sus tres orígenes
# (`prestart.submit` ×2, `falsecar.submit`). Ciclo 1: un near miss se cerraba con un clic, sin decir
# qué se hizo ni quién lo comprobó. El texto de esas alarmas es inglés fijo (es el dato, no se traduce).
PREFIJOS_SEGURIDAD = ("Near Miss/Hazard", "Pre-Start with", "False car check with")


def es_seguridad(al) -> bool:
    """¿Es una alarma de seguridad (near miss, Pre-Start con NO, false car con X)? (v665)"""
    return (str((al or {}).get("Type", "")) == "problema"
            and str((al or {}).get("Message", "")).strip().startswith(PREFIJOS_SEGURIDAD))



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
        return None, _d("Google Sheets is not configured.")
    try:
        return timeclock.get_sheet(ALERTS_SHEET, tuple(ALERTS_HEADERS)), None
    except Exception as e:
        logger.warning("alerts: no se pudo abrir la hoja: %s", e)
        return None, f"{_d("Could not open sheet")} {ALERTS_SHEET}: {e}"


@st.cache_data(ttl=120, show_spinner=False)
def _records_cached(libro: str):
    """Registros de "Alarmas" (por lote, v339)."""
    from core import hojas          # perezoso: evita el ciclo con timeclock
    return hojas.registros("Alerts", ALERTS_HEADERS) or []




def _records():
    """Envoltorio: resuelve el libro y delega en la versión cacheada (v378).

    ⚠️ El id del libro va en la CLAVE de caché. Sin él, `st.cache_data` —que se
    comparte por PROCESO— servía al segundo cliente lo que dejó memoizado el
    primero: una fuga de datos entre inquilinos, no un problema de rendimiento.
    """
    return _records_cached(_libro_de(ALERTS_SHEET))   # v590 · el nombre de HOY (era «Alarmas»)
def _invalidate():
    # ⚠️ v339: además de la caché propia hay que tirar el LOTE compartido
    # (`hojas._lote`). Si no, tras escribir el dato seguiría saliendo del lote
    # cacheado hasta 120 s y parecería que no se guardó.
    from core import hojas
    hojas.invalidar("Alerts")
    try:
        _records_cached.clear()
    except Exception:
        pass
    # v694 · H27 del ciclo 6: y el resumen del día, del que sale la campana (guardado 120 s): tras resolver seguía
    # «2 open alarms» con 1 abierta, 3 min después. Perezoso: `admin_digest` importa este módulo.
    try:
        from core import admin_digest
        admin_digest.invalidar()
    except Exception:
        pass


# ── Lecturas ─────────────────────────────────────────────────────
def es_alarma(al) -> bool:
    """v711 · ¿Le pide algo a la OFICINA? Lo que reporta el campo y las de seguridad (tipo «problema»). Un aviso que
    la oficina MANDA al campo («cambio»: obra en pausa, reanudada, datos cambiados) no es una alarma para ella.

    ⚠️ Decisión del usuario (29/11), validando los reportes de uso de Codex: «Open alarms» contaba esos avisos, y en
    cliente1 las 11 abiertas eran de la oficina al campo (C7 con 7: «on hold», «restarted»…), ninguna del campo."""
    return str((al or {}).get("Type", "")) == "problema"


def list_alerts(pid, estado=None) -> list:
    out = [r for r in _records() if str(r.get("ProjectID", "")) == str(pid)]
    if estado:
        out = [r for r in out if str(r.get("Status", "")) == estado]
    return out


def open_counts_all() -> dict:
    """{ProyectoID: nº alarmas abiertas} de todos los proyectos (1 lectura, para badges).

    ⚠️ v379: no recibe grupo, así que lee el libro de la SESIÓN — y la del propietario
    no tiene ninguno. Con un libro por cliente (v359) sus tarjetas mostraban **0
    alarmas** mientras el admin del mismo grupo veía 19. Para el propietario se
    recorren los libros; para el resto, una sola lectura como siempre.

    ⚠️ v711 · Solo las ALARMAS (`es_alarma`): lo usan las vistas de la oficina y del propietario (el resumen del
    día, la campana, la cartera, Contacts), y un aviso que la oficina mandó al campo no le pide nada a la oficina.
    """
    d = {}
    for r in _alarmas_visibles():
        if str(r.get("Status", "")) == "abierta" and es_alarma(r):
            k = str(r.get("ProjectID", ""))
            d[k] = d.get(k, 0) + 1
    return d


def _alarmas_visibles() -> list:
    from core import tenant
    if not tenant.es_propietario() or tenant.grupo_activo():       # v769 · ACC-04: en el ámbito de una empresa, su libro
        return _records()
    try:
        from core import auth as _auth
        libros = _auth.grupos_por_libro()
    except LecturaFallida:                 # v769 · «no se pudo leer» no es «no hay»
        raise
    except Exception as e:
        logger.warning("alerts: no se pudieron listar los libros: %s", e)
        return _records()
    out = []
    for g, _sid in libros:
        with tenant.como_grupo(g):
            out.extend(_records())
    return out


def seguridad_abiertas_por_obra() -> dict:
    """v694 · H26 del ciclo 6: `{ProyectoID: nº de alarmas de SEGURIDAD abiertas}`, las que no pueden salir de la
    campana aunque la obra se archive, se complete o se cancele."""
    d = {}
    for r in _alarmas_visibles():
        if str(r.get("Status", "")) == "abierta" and es_seguridad(r):
            k = str(r.get("ProjectID", ""))
            d[k] = d.get(k, 0) + 1
    return d


def resueltas_para(usuario, dias=2) -> list:
    """v694 · D4 del ciclo 6: las alarmas de SEGURIDAD que levantó `usuario` y resolvió OTRA persona en los últimos
    `dias` días, la más reciente primero (la campana del campo). Lo que resolvió él mismo ya lo sabe."""
    from core.num import parse_date
    u = str(usuario or "").strip().lower()
    if not u:
        return []
    hoy = clock.today()
    out = []
    for r in _records():
        if (str(r.get("Status", "")) != "resuelta" or not es_seguridad(r)
                or str(r.get("CreatedBy", "")).strip().lower() != u
                or str(r.get("ResolvedBy", "")).strip().lower() == u):
            continue
        _f = parse_date(str(r.get("ResolvedDate", ""))[:10])
        if _f and 0 <= (hoy - _f).days <= dias:
            out.append(r)
    return sorted(out, key=lambda r: str(r.get("ResolvedDate", "")), reverse=True)


# ── Escrituras ───────────────────────────────────────────────────
def _next_id(recs) -> str:
    mx = 0
    for r in recs:
        i = str(r.get("ID", ""))
        if i.startswith("ALR-"):
            try:
                mx = max(mx, int(i.split("-")[1]))
            except Exception:
                pass
    # ⚠️ v581 · saltando los IDs que otra hoja aún referencia (la auditoría incluida),
    # igual que los otros generadores desde v427: borrar la fila del ID más alto lo
    # liberaba y el alta siguiente heredaba el historial ajeno.
    # ⚠️ v768 · A16: sin un `except` que dé el ID de respaldo: `siguientes_ids_libres` ya tiene su propia red,
    # y un `max + 1` dado desde un `except` se saltaba la reserva de v654 (lo vigila verif_v768).
    from core import hojas
    return hojas.siguiente_id_libre("ALR-", mx, propia=ALERTS_SHEET)


def create_alert(pid, grupo, origen, tipo, mensaje, creado_por) -> tuple:
    w, err = _ws()
    if err:
        return False, err
    aid = _next_id(columnas.canonizar(w.get_all_records(numericise_ignore=["all"])))
    w.append_row([aid, str(pid), str(grupo), origen, tipo, str(mensaje), str(creado_por),
                  clock.now().strftime("%Y-%m-%d %H:%M"), "abierta", "", ""],
                 value_input_option="RAW")
    _invalidate()
    return True, aid


def puede_resolver(al, usuario, gestor) -> bool:
    """v616 · Quién da una alarma por resuelta (decisión del usuario): la OFICINA (admin o
    propietario), cualquiera; el CAMPO, los avisos que le manda la oficina («cambio») y los
    problemas que reportó ÉL. ⚠️ Antes el campo resolvía cualquiera: también el problema que
    reportó un compañero y la oficina todavía no había visto, que así desaparecía sin que nadie
    de la oficina lo leyera."""
    if gestor:
        return True
    tipo = str((al or {}).get("Type", ""))
    return tipo == "cambio" or (tipo == "problema"
                                and str((al or {}).get("CreatedBy", "")) == str(usuario))


NOTA_SEGURIDAD = "A safety alert needs a note: what was done and who checked it."


def resolve_alert(alert_id, resuelto_por, gestor=True, nota="") -> tuple:
    """`gestor` (v616): False para el campo — el permiso se mira AQUÍ, sobre la fila FRESCA, no
    solo en la pantalla. Por defecto True: los llamadores de la oficina no cambian.
    ⚠️ v665 · `nota`: qué se hizo. Una de SEGURIDAD (`es_seguridad`) no se cierra sin ella, también
    aquí y no solo en la pantalla (el Management assistant llama a esto sin pasar por ella)."""
    nota = str(nota or "").strip()
    w, err = _ws()
    if err:
        return False, err
    recs = columnas.canonizar(w.get_all_records(numericise_ignore=["all"]))
    for i, r in enumerate(recs):
        if str(r.get("ID", "")) == str(alert_id):
            if not puede_resolver(r, resuelto_por, gestor):
                return False, _d("Only the office can resolve that alert.")
            if es_seguridad(r) and not nota:
                return False, _d(NOTA_SEGURIDAD)
            row = i + 2
            lote = [
                {"range": f"{_col_letter(_COL['Status'])}{row}", "values": [["resuelta"]]},
                {"range": f"{_col_letter(_COL['ResolvedBy'])}{row}", "values": [[str(resuelto_por)]]},
                {"range": f"{_col_letter(_COL['ResolvedDate'])}{row}",
                 "values": [[clock.now().strftime("%Y-%m-%d %H:%M")]]},
            ]
            if nota:
                lote.append({"range": f"{_col_letter(_COL['Resolution'])}{row}", "values": [[nota[:1000]]]})
            w.batch_update(lote, value_input_option="RAW")
            _invalidate()
            # v694 · D4 del ciclo 6 (decisión del usuario): una de SEGURIDAD resuelta por la oficina se le dice a quien
            # la levantó, con lo que se hizo. La nota solo quedaba en la obra y el campo no sabía si ya podía usar el
            # false car.
            _autor = str(r.get("CreatedBy", "")).strip()
            if gestor and es_seguridad(r) and _autor and _autor.lower() != str(resuelto_por).strip().lower():
                _avisar_resuelta(r, resuelto_por, nota)
            return True, _d("Alert resolved.")
    return False, _d("Alert not found.")


def _avisar_resuelta(r, resuelto_por, nota) -> None:
    """v694 · D4: Telegram/correo a quien levantó la alarma de seguridad, con la nota. La campana del campo la saca
    `resueltas_para`."""
    try:
        from core import projects as _P
        _pid = str(r.get("ProjectID", ""))
        _nom = str((_P.get_project(_pid) or {}).get("Name") or _pid)
        _quien = str((auth.get_user(resuelto_por) or {}).get("Name") or resuelto_por)
        # ⚠️ Por `notify.notify_user`, que lo escapa TODO (lo vigila `guardianes/html_seguro.POR_AVISO`)
        notify.notify_user(str(r.get("CreatedBy", "")).strip(),
                           f"{_d('Your alert was resolved')}: {_nom}",
                           [f"<b>{_d('Resolved by')}</b> {_quien}:", str(nota or ""),
                            f"{_d('Your alert')}: {str(r.get('Message', ''))[:300]}",
                            f"{_d('Project')}: {_nom}."])
    except Exception as e:
        logger.warning("alerts: no se pudo avisar de la resolución: %s", e)


def ampliar(alert_id, texto, quien, project_name="") -> tuple:
    """v694 · H15 del ciclo 6: lo mismo que ya dice una alarma ABIERTA va a ESA alarma, no a otra. El balanceo de la
    plataforma salió dos veces: la X del false car y «Tell the office» del parte. Se añade al final del mensaje
    (que conserva su principio: si era de SEGURIDAD lo sigue siendo) y se avisa a la oficina. Lee FRESCO."""
    texto = str(texto or "").strip()
    if not texto:
        return False, _d("Write what the office should know first.")
    w, err = _ws()
    if err:
        return False, err
    recs = columnas.canonizar(w.get_all_records(numericise_ignore=["all"]))
    for i, r in enumerate(recs):
        if str(r.get("ID", "")) != str(alert_id):
            continue
        if str(r.get("Status", "")) != "abierta":
            return False, _d("That alert is already resolved: send it as a new one.")
        _nuevo = "%s\n\n+ %s · %s: %s" % (str(r.get("Message", "")), quien,
                                         clock.now().strftime("%d/%m %H:%M"), texto)
        w.batch_update([{"range": f"{_col_letter(_COL['Message'])}{i + 2}", "values": [[_nuevo[:4000]]]}],
                       value_input_option="RAW")
        _invalidate()
        _p = notify.ajeno(project_name or str(r.get("ProjectID", "")))
        _notify(tras_guardar(_admins_and_owners, str(r.get("Group", ""))), f"{_d('Alert updated on')} {_p}",
                [f"<b>{_d('Added by')}</b> {notify.ajeno(quien)} ({alert_id}):", notify.ajeno(texto), f"{_d('Project')}: {_p}."])   # v778 · IAS-18
        return True, str(alert_id)
    return False, _d("Alert not found.")


# ── Destinatarios ────────────────────────────────────────────────
def _admins_and_owners(grupo) -> list:
    users = auth.list_users()
    out = [u["User"] for u in users
           if str(u.get("Role", "")).lower() == "administrator" and str(u.get("Group", "")) == str(grupo) and auth.activo(u)]
    out += [u["User"] for u in users if str(u.get("Role", "")).lower() == "owner" and auth.activo(u)]
    return list(dict.fromkeys(out))


def _notify(usuarios, subject, lines):
    for u in usuarios or []:
        try:
            notify.notify_user(u, subject, lines)
        except Exception as e:
            logger.warning("alerts notify %s: %s", u, e)


# ── Alto nivel ───────────────────────────────────────────────────
def report_problem(pid, grupo, mensaje, creado_por, project_name="") -> tuple:
    """El campo reporta un problema → alarma abierta + aviso a admins/propietarios."""
    ok, aid = create_alert(pid, grupo, "campo", "problema", mensaje, creado_por)
    if not ok:
        return False, aid
    _p = notify.ajeno(project_name or pid)                     # v778 · IAS-18: lo que escribió una persona no es una etiqueta de la app
    _notify(tras_guardar(_admins_and_owners, grupo),
            f"{_d("Alert on project")} {_p}",
            [f"<b>{_d("Problem reported by")}</b> {notify.ajeno(creado_por)}:", notify.ajeno(mensaje),
             f"{_d("Project")}: {_p}."])
    return True, aid


def notify_change(pid, grupo, mensaje, creado_por, assigned_users, project_name="") -> tuple:
    """El admin cambió algo → aviso al campo asignado (in-app + Telegram)."""
    ok, aid = create_alert(pid, grupo, "admin", "cambio", mensaje, creado_por)
    if assigned_users:
        _p = notify.ajeno(project_name or pid)
        _notify(assigned_users,
                f"{_d("Update on")} {_p}",
                [f"{_d("The administrator updated project")} <b>{_p}</b>:", notify.ajeno(mensaje)])
    return ok, aid
