# Survey App — IngDACO/P1  
## Referencia completa para Claude (leer siempre al inicio)

---

## ⚠️ REGLA DE ESTE DOCUMENTO — leer antes de escribir acá

Este archivo se inyecta **entero, en cada turno, de cada sesión**. Su tamaño es presupuesto de contexto:
lo que se escribe acá se paga siempre, aunque nadie lo lea.

- **Las secciones por versión (`## ... (vNNN)`) van a `HISTORIAL.md`, NO acá.**
- Un deploy nuevo agrega como mucho **una línea** en «Últimas versiones desplegadas» (al final), y se
  borra la más vieja para que esa lista no crezca.
- Acá solo va **lo que sigue siendo verdad hoy**: cómo se despliega, cómo está armado, qué módulo hace
  qué, y las trampas de verificación. Si algo describe una decisión ya reemplazada o revertida, su lugar
  es `HISTORIAL.md`.

_Por qué la regla: el 19/09/2026 este archivo llegó a 1,07 MB (~300k tokens; la ventana son 200k) y mató
la sesión — la compactación ya no podía ni resumirse («Prompt is too long — automatic compaction failed»).
Se partió el 20/09/2026: 1,07 MB → ~80 KB._

## Links
- **GitHub:** https://github.com/IngDACO/P1 (rama: main)
- **Streamlit:** https://dwl6s39d7u3yfwfkbpcpah.streamlit.app/
- **Drive:** https://drive.google.com/drive/folders/1PK7znRaCGWcycDJ6neUJPy72TqwgSxQW

## Identidad visual (v714)
Las reglas de imagen de la app (colores, letra, iconos, forma, piezas, textos) están en **`IDENTIDAD_VISUAL.md`**:
léelo antes de hacer pantalla. Un token nuevo o cambiado en `core/theme.py` → el manual en el MISMO commit
(`verif_identidad` los compara en cada suite).

## Deploy (siempre hacer esto al terminar cambios)
```powershell
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass -Force
& "C:\Users\diego\P1\backup_survey.ps1" -Version N -Mensaje "descripcion"
```
Hace: git push → ZIP → rclone Drive. Streamlit redeploy es automático. Y al final lanza la tarea «COPEX copia»
(`copia_copex.ps1`, también cada noche a las 02:30: C:\CopeX, P1 y la memoria a Drive; lo que solo vive en Drive
y las hojas por ID, `exportar_hojas.py`, a `C:\CopeX_copia_drive`; registro en `C:\CopeX\copias`).

⚠️ **`NEGOCIO.md`** (el brief del chat estratégico; `check_negocio_al_dia` lo pide a las 15 versiones): subir su
última línea SIN releer «Funciones clave» y «Estado actual» es mentir en el documento. Pasó ~170 veces (30/09 →
30/11) y el brief se quedó en v531 diciendo que la capa con IA no existía (visto en v729). Si no hay nada que
añadir, se dice en la fila de la versión.

⚠️ **rclone fuera de Claude** (v728): Claude es una app MSIX y su `%APPDATA%` está VIRTUALIZADO. La config de rclone
(`gdrive:`, con el token) vive en `%LOCALAPPDATA%\Packages\Claude_*\LocalCache\Roaming\rclone\rclone.conf`: desde
Claude se ve en `%APPDATA%`, desde una tarea programada o una terminal suya NO («Config file … not found»).
`copia_copex.ps1` la busca en los dos sitios y la pasa en `RCLONE_CONFIG`.

⚠️ **El script vive DENTRO del repo desde el 20/09/2026** (antes suelto en el home, sin historial:
se arregló un fallo suyo y el arreglo no dejaba rastro en ningún sitio). El `$repo` sale
de `$PSScriptRoot`, así que no puede apuntar a otro árbol. Y **si el `git commit` falla,
aborta**: antes cantaba «GitHub OK» igual y el ZIP y el Drive salían sin haber subido
nada — pasó en v504. Ahora el OK lleva el SHA al lado.

⚠️ **Streamlit NO recarga los `core.*` al desplegar**: el `app.py` nuevo corría con los
módulos viejos en memoria, y en v535 eso TUMBÓ la app (`AttributeError`). Desde v536
`app.py`, antes de importar nada de la app, compara `VERSION` con `core._VERSION_CARGADA`
y, si no coinciden, descarta todos los `core.*`/`extractors.*` y los reimporta en esa
pasada. Si aun así el chip del topbar dijera la versión vieja: **Settings → Reboot app**
(el chip lee la versión AL IMPORTAR justo para delatarlo, `home_ui._VERSION`).

⚠️ **Un despliegue NO reinicia el servidor** (v618: 0 reconexiones, la sesión abierta sigue). Un cambio
en `.streamlit/config.toml` que se lea al arrancar no actúa hasta **Settings → Reboot app**, que solo
puede hacer el usuario y cierra todas las sesiones (v619: `disconnectedSessionTTL`).

## Guardianes: la suite de verificación (`guardianes/`)
`verif_*.py` (afirmaciones) · `romper_*.py` (baterías de roturas) · `run_suite.py` (la
suite ENTERA, regla v385) · `tanda.py` (la tanda de una versión) · `doc_v*.py` (documentar
una versión) · `ejercitar_*_real.py` (contra la hoja real, método v344). Los de un solo uso,
en `guardianes/sueltos/`.

```powershell
cd C:\Users\diego\P1\guardianes ; $env:PYTHONIOENCODING="utf-8" ; py -3.12 tanda.py --salida=CARPETA
```
`--sin=romper_vNNN` salta una batería nueva y larga que ya pasó (romper_v625: 32 min). Una batería puede dejar un fichero en LF: no cuenta como tocado (la huella ignora los finales de línea).

**`tanda.py` (01/11/2026): suite → baterías → anclas, en ese orden**, y si la suite está en rojo no
corre las baterías. Elige las viejas `baterias_afectadas.py` (las que anclan a ≤3 líneas de lo
cambiado o corren un guardián cambiado), que en v617 acertó dos que se me habían pasado a mano; las
nuevas van siempre y SIN corte. Tras cada batería compara el código: una que deje una rotura puesta
para la tanda. La suite tarda 4-5 min (eran 35), una batería entre un 40 y un 50 % menos.
`arnes/sitecustomize.py` entra por PYTHONPATH solo con `run_suite.py` y `tanda.py`, sin tocar ni un
guardián: apunta lo que sale a la red, guarda cada lectura de la hoja para toda la tanda (30 lecturas
reales, eran 1100; la app comparte esa cuota) y corta el guardián en su primer FALLO en las baterías.
⚠️ Las lecturas guardadas son datos reales: en una carpeta temporal que se borra al acabar.
⚠️ **El arnés PARA toda escritura en Sheets o Drive, Telegram y correo** (v643), y un intento pone la suite en rojo. Una batería suelta sin
`PYTHONPATH=guardianes/arnes` no lo lleva: se lanzan por la tanda. Lo que imprime la suite al final (`Escriben en la hoja real`, `Salen a otros sitios`) se lee. Un rojo enseña su primer FALLO y su detalle (`ROJO ↳`, v658); el arnés reintenta 5 s el apunte de un intento (con el registro bloqueado un instante se perdía en silencio) y si no puede, el guardián sale en rojo.
⚠️ La suite corre en paralelo (`run_suite.py --procesos=1`, de uno en uno) con `cwd=survey_app` (lo
hace el runner), y pasarse de 50 lecturas/min es ROJO. ⚠️ **Nunca en paralelo con una batería** (v455):
las baterías modifican el árbol y lo restauran. La suite NO (v573: `run_suite.py` pone en rojo al
guardián que cambie un byte del código de la app; un guardián valida sus sondas EN MEMORIA).
`run_suite.py verif_v57` filtra por nombre; para desplegar, siempre entera. Lo que generan al correr
está en `.gitignore` — en especial las fotos de la hoja, que son **datos reales**.
⚠️ Las baterías viejas no llevan `if __name__`: **importarlas las EJECUTA**, y cortar su
salida (`Select-Object -First`) puede dejar un fichero roto a medias (v569: se libró).
⚠️ Y una batería que no entiende `--anclas` se EJECUTA entera con él: nunca con `timeout`
(v600: cortada, dejó dos roturas en catalogo_ui y projects_ui — vistas en el diff y restauradas).
⚠️ `check_anclas_roturas` (con `anclas_lectura.py`, v575) sitúa el ANCLA de cada rotura por la
posición que le da su batería y exige CERO muertas, ilegibles o sin forma: una batería
nueva se escribe en una forma legible (o se le enseña la forma). Y una batería solo
restaura lo que RESPALDA: romper_v438 dejó `stages.py` roto al anclar fuera de su `F`.

### ⚠️ Entorno de Streamlit Cloud (NO romper) — v66
- **Python 3.12** en Streamlit Cloud (Settings → Python version). **NO usar 3.14**: solo tiene ruedas
  nativas de versiones bleeding-edge que **segfaultean** (pasó en v65 con pandas 3.0/reportlab 5.0/
  numpy 2.5/pyarrow 25 → `Segmentation fault`, no una excepción Python).
- **`requirements.txt` va PINEADO** con topes de major (pandas<2.3, numpy<2, reportlab<5, svglib<1.6,
  lxml<7, pillow<14, pyarrow<24, cryptography<51). NO volver a dejar todo `>=` sin tope.
  ⚠️ **Los componentes de terceros van FIJOS (==)**, no con tope de major: `streamlit-drawable-canvas`
  pasó de 0.9 a 0.13 dentro de `<1` y dejó el Pre-Start caído (v537). El Cloud reinstala todo cada
  vez que la app despierta. Desde v538 lo vigila `verif_v538` (detecta los componentes por lo que
  instalan) y exige tope en todo lo demás salvo `tzdata`.
- **Streamlit va FIJO (`==1.67.0`, v531; de la 1.64 en v661)**, la versión del Cloud: con un rango, cada reinicio reinstala la última. Desde v532 la app ya no usa `st.components.v1.html` (anunciado para quitarse): todo HTML incrustado pasa por `core/incrustar.py`. **El local tiene que estar en la misma** (en v531 estaba en 1.57): la suite prueba lo que tenga instalado.
- **El local tiene el Python del Cloud (3.12.10, v535)** con las librerías de `requirements.txt` (`py -3.12`): `run_suite.py` lanza los guardianes con él aunque se arranque con el 3.14, y lo dice en la primera y la última línea. Las baterías usan el Python con que se lanzan: `py -3.12 romper_vNNN.py`.
- Un segfault en los logs = problema de dependencias/entorno, **nunca** del código Python.
- ⚠️ **El Cloud instala con `uv` (estricto) en Linux; el local, con pip en Windows.** En v655 la suite entera pasaba
  y el Cloud no arrancó: con `lxml>=6` el resolvedor elegía svglib 1.6.0, que trae pycairo (solo ruedas de Windows;
  en Linux hay que compilarla y no se puede). → **Antes de tocar `requirements.txt`: `py -3.12 guardianes/libs_cloud.py`**
  (resuelve como el Cloud, enseña lo que cambia, pide rueda para Linux de cada paquete y compara con el local), y se
  sube de UNA en UNA mirando el registro del Cloud (share.streamlit.io → Manage app; el Reboot lo borra). El local va
  con el conjunto EXACTO que resuelve uv (v657: 19 indirectas iban por detrás). Pillow solo abre JPEG, PNG y WEBP
  (`core/imagenes.limitar_pillow`, desde `app.py`), por si sale otra: desde v662, Pillow 13 (con Streamlit 1.67).

---

## Estructura de archivos
```
C:\Users\diego\P1\survey_app\
├── app.py                  # UI Streamlit — login + navegación por rol (NO st.tabs, ver abajo)
├── VERSION                 # texto "vNN" — se actualiza solo en cada deploy, lo lee app.py (utf-8-sig)
├── whatsapp_puente.py      # puente LOCAL (PC de la oficina, cada 5 min): captura de C:\CopeX\whatsapp → hojas + Drive (v719; en C: desde v728)
├── requirements.txt        # streamlit, pypdf, pandas, numpy, openpyxl, reportlab,
│                           #   anthropic, svglib, gspread, google-auth
├── .streamlit/
│   ├── secrets.toml        # LOCAL (gitignored): ANTHROPIC_API_KEY, GMAIL_*, gcp_service_account, TIMECLOCK_SHEET_ID,
│   │                       #   [gdrive] (docs), TELEGRAM_BOT_TOKEN/USERNAME (avisos), APP_URL
│   └── config.toml         # enableStaticServing = true (para el manifest/íconos PWA)
├── static/                 # PWA: manifest.webmanifest + icon-192/512.png (COPEX) — versionados (ver .gitignore)
├── core/
│   ├── estado_vivo.py      # pasada(): las entradas de las 5 herramientas sobreviven a cambiar de sección, mientras sea la MISMA obra (v534-v535); respetar(h, obra): lo cargado a propósito es de SU obra (v539); olvidar() ASIGNA el valor por defecto y vacía las tablas de lo medido con una tabla editable nueva (v540); al_pintar(): se olvida solo al pintarse con OTRA obra real, sin obra nunca (v541); tabla_nueva() al REEMPLAZAR una tabla editable, y el Survey empieza de cero de una obra a otra (cambio_de_obra) salvo lo duplicado (adoptar_siguiente) (v542); de_la_cuenta(): los datos de trabajo son de UNA cuenta (v535). Lista CERRADA
│   ├── calculations.py     # calculate_limits(), apply_offsets(), analyze_matrix(), validate_inputs()
│   ├── optimizer.py        # optimize() — itera RL×FB (incluye frame_opening + FB extra preciso)
│   ├── highlighting.py     # cell_state(), streamlit_style(), reportlab_commands()
│   ├── bs_logic.py         # find_bs_step() — BSR vs BS (triangular)
│   ├── excel_io.py         # export/import survey Excel
│   ├── survey_ui.py        # render_survey_tab(_ROL,_GRUPO) — TODA la seccion Survey (v125)
│   ├── field_pack.py       # field_pack_pdf() — paquete de obra en 1 PDF (v126)
│   ├── plan_store.py       # plano UNICO de la sesion, compartido por 5 herramientas (v128)
│   ├── plan_data.py        # extraer_todo/guardar/del_proyecto — datos del plano EN el proyecto (v137)
│   ├── plan_ui.py          # selector_proyecto/aplicar — el plano segun el rol (v137)
│   ├── ui_common.py        # elegir() sin preseleccion + confirmar_borrado() (v139)
│   ├── clock.py            # now()/today() en la hora LOCAL del grupo (Grupos.Zona; UTC->local, v173)
│   ├── toolruns.py         # hoja Calculos: cada uso de una herramienta alimenta el proyecto (v129)
│   ├── tool_pdf.py         # PDF comun de las 4 herramientas de calculo (v129)
│   ├── tool_save_ui.py     # bloque compartido descargar + guardar en el proyecto (v129)
│   ├── survey_calc.py      # recalcular() — solucion determinista desde ParamsJSON (v128)
│   ├── diagrams.py         # floor_plan_svg() planta técnica a escala + shaft_iso_svg() isométrica (v119)
│   ├── schedule.py         # build_schedule/schedule_svg — cronograma Gantt + curva S (v51)
│   ├── report.py           # generate_report() — INFORME ADMIN (completo)
│   ├── user_report.py      # generate_user_report() — INFORME CLIENTE (limpio, COPEX)
│   ├── interpretation.py   # IA: interpretación admin (7 secc) + cliente (5 secc); anthropic LAZY import
│   ├── chat_agent.py       # get_chat_response() — asistente experto (sidebar), confidencialidad; anthropic LAZY
│   ├── email_notify.py     # send_usage_notification() — correo interno + informe admin adjunto
│   ├── plumb.py            # compute_plumb/plumb_svg/plumb_table — plomadas (LINE_NAMES v58)
│   ├── plumb_ui.py         # render_plumb_tab() — plomadas (lee PDF autocompleta, v57)
│   ├── rail_cut.py         # extract_lf + compute_case1/case2 — corte de rieles (v52)
│   ├── rail_cut_ui.py      # render_rail_cut_tab() — corte de rieles
│   ├── buffer_cut.py       # extract_hkp + compute_buffer_cut — corte de buffers (v96)
│   ├── buffer_cut_ui.py    # render_buffer_cut_tab() — corte de buffers
│   ├── prestart.py         # submit()/list — Daily Pre-Start: hoja PreStarts + Drive + alarma (v97)
│   ├── prestart_pdf.py     # generate_prestart_pdf() — PDF del pre-start (marca=grupo)
│   ├── prestart_ui.py      # render_prestart_tab() — pestaña 🦺 Pre-Start diario
│   ├── falsecar.py/_pdf/_ui # Daily False Car Checklist (hoja FalseCarChecks, v636): los 18 puntos, vive dentro de Pre-Start;
│   │                       #   se exige de lo MARCADO (Install sky climber → Remove…), no del calendario; `dias_sin_registro` = lista de oficina
│   │                       #   es UNA forma, la del Head installer (`le_toca`); sin él, de todos + alerta a la oficina (v718)
│   ├── whatsapp.py         # WhatsApp → COPEX (v719): hojas WhatsApp (registro) y WhatsAppStatus (señal), `tachar` (D4), `aviso` (campana)
│   ├── whatsapp_agente.py  # el agente de la etapa 2 (v722): ajustes de la empresa → `leer` un lote → propuestas validadas
│   ├── whatsapp_ui.py      # Projects → WhatsApp (To confirm, chats, personas, ajustes) + la pestaña WhatsApp de la obra (v722-v724)
│   ├── timeclock.py        # clock_in/out — fichaje por login+grupo (sin PIN, v54)
│   ├── timeclock_ui.py     # render_timeclock_tab() — fichaje (usa identidad del login)
│   ├── auth.py             # login, roles, grupos, sesión única, contacto (Sheets, PBKDF2) — v53+
│   ├── auth_ui.py          # render_login/user_bar/owner_panel(grupos/usuarios/proyectos/rieles)/group_panel + ficha 360 (v184) + credenciales
│   ├── home_ui.py          # LA shell de la app (v190-192, POR ROL desde v297-299): sidebar de 2 niveles + top bar (← atrás, buscador, versión, campana) + router de secciones; el HOME del admin lo pinta operaciones_ui
│   ├── operaciones_ui.py   # HOME de la oficina «Operations» (v713): cifras, resumen del día en una franja, Projects | Needs you today, mapa con el estado en el pin | Next 7 days, Today's crew (tablero × fichaje × Pre-Start × credenciales) | Cash & billing; `fichaje_hoy` + `estado_hoy` = LA regla del estado de una persona hoy (la comparte Day route, v740)
│   ├── theme.py            # sistema de diseño COPEX (v283): inject() + kpi_row/chip/section + PALETA. USARLO en UI nueva
│   ├── route_ui.py         # 🗺 Ruta del día (v270): obras ordenadas para ir a terreno + link a Google Maps; oficina rediseñada en v740 (dia_de_ruta, _estado_dia = la regla del Home, pin con estado, «Stops in travel order», tabla plegada)
│   ├── location_ui.py      # location_picker: dirección→coordenadas (Google Geocoding + respaldo OSM) + pin en mapa (v193/v268)
│   ├── clientes.py/_ui     # 👥 Contactos = CRM de clientes (hoja Clientes, v254-256)
│   ├── invoices.py/_ui     # facturas: cobrar + PDF (v257-261)
│   ├── payroll.py/_ui      # nóminas y colillas: pagar + PDF (v257-261)
│   ├── inventory.py/_ui    # 📦 Inventario de activos con QR, movimientos y depreciación (v263-265)
│   ├── expenses.py         # costos: compras + mano de obra + presupuesto + P&L (v105+)
│   ├── orders.py           # órdenes de compra = dinero COMPROMETIDO (hoja Ordenes, v343)
│   ├── auditoria.py        # rastro de cambios: quién tocó margen/tarifa/fechas (hoja Auditoria, v342)
│   ├── tareas.py/_ui       # «To-do» de la obra (hoja Tasks, v615): UNA lista por obra; marca cualquiera,
│   │                       #   borra el autor o la oficina (oculta: Active=NO); no acredita avance
│   ├── hojas.py            # lector por LOTES del libro (1 batchGet para todas las hojas, v339);
│   │                       #   una hoja creada por OTRO proceso entra en ≤10 min (`_indice_al_dia`, v611)
│   ├── num.py              # helpers únicos: num() / parse_date() / col_letter() (v323)
│   ├── flash.py            # mensajes que SOBREVIVEN a un st.rerun() (v365-v367). Módulo HOJA.
│   │                       #   flash.exito/aviso/error/info() encolan; la shell y el login
│   │                       #   los pintan con mostrar(). ⚠️ 87 mensajes se tiraban antes.
│   ├── tenant.py           # aislamiento por empresa cliente: puede_ver/exigir (v351). Módulo HOJA.
│   ├── credentials.py      # credenciales/tickets por usuario (hoja Credenciales): vencimiento, Drive, avisos (v104)
│   ├── session_cookie.py   # login persistente por cookie (extra-streamlit-components); manager unico por sesion (v188)
│   ├── projects.py         # gestión de proyectos: Proyectos/Actividades/Agrupaciones/Documentos (Sheets) — v65+
│   ├── projects_ui.py      # panel admin/propietario/campo + docs + alarmas + cronograma real vs plan
│   ├── drive_store.py      # documentos por proyecto en Google Drive (OAuth drive.file) — v74
│   ├── notify.py           # notificaciones email + Telegram (asignación, avisos) — v77
│   ├── alerts.py           # alarmas/avisos por proyecto (campo↔admin) — v88
│   ├── belting.py          # compute_belting/belting_svg — belting (DSTS) — v86; caso II (CW arriba): compute_caso2/elongacion/caso2_svg (v738); piezas finas ampliadas + pila de etiquetas (v739)
│   ├── belting_ui.py       # render_belting_tab()
│   ├── rails.py            # catálogo de rieles (referencia→medidas) para autocompletar RAIL — v84
│   ├── jobs.py             # TRABAJOS que no son obra (v726): JOB-#### = fila de Projects (`es_trabajo`, ocultos
│   │                       #   por defecto en `list_projects`), tipos en `JobTypes`, el ciclo (To schedule → … →
│   │                       #   Done del campo → Closed de la oficina; Archived/Cancelled con `restaurar`), `ParentID`
│   ├── jobs_ui.py          # Projects → Jobs: cifras, lista, ficha, alta, tipos; la tarjeta del campo (My jobs)
│   ├── roster.py           # tablero de cuadrilla: hoja Roster (v159; el catálogo TRB se retiró en v726).
│   │                       #   DIAS (lun-vie) + DIAS_EXTRA (sab/dom) + DIAS_TODOS en orden
│   │                       #   de weekday(); `dias_con_datos` decide qué columnas se pintan (v390)
│   └── roster_ui.py        # 📅 Planificacion (admin): Semana (rejilla editable en sitio, v217; v725: el nombre
│                           #   corto de la obra en CADA día, barras, «Needs attention» arriba, `_editor_celda`
│                           #   también en el móvil, un día cada vez) · Día (eje de horas, v390); «Free» se fue
│                           #   en v725. + «Ver el día» de UNA persona con carriles (v387)
└── extractors/
    └── schindler.py        # extract_from_pdf() + extract_car_guide_rail() + extract_belting() — pypdf CAD PDF

C:\Users\diego\copex_mobile\   # App Android (Capacitor) — carga la URL de Streamlit; ver sección Móvil
```

**Versión (v35+):** `app.py` lee `survey_app/VERSION` con `utf-8-sig` (evita el BOM que agrega
PowerShell). `backup_survey.ps1` escribe `"vNN"` antes de cada commit → se actualiza sola.

## NAVEGACIÓN — una sola shell para los 3 roles (v299) ⚠️ ACTUALIZADO

⚠️ **La navegación vieja YA NO EXISTE.** Hasta v296 había DOS: la shell nueva (`core/home_ui.py`,
solo admin desde v190) y, en `app.py`, la cabecera COPEX + un `st.radio` horizontal (`main_nav`)
con su cadena `if/elif _seccion == _L_*` para propietario y campo. **v297-v299 migraron los tres
roles a la shell y borraron la vieja entera** (132 líneas de `app.py` + `auth_ui.render_owner_panel`).
Si lees `_L_SURVEY`, `_NAV_DISPLAY`, `main_nav`, `_nav_pending` o `render_group_panel` en algún
sitio: **son de la nav muerta**, están solo en el historial de git.

### Cómo se navega ahora
**Menú lateral de 2 niveles** (acordeón, `home_ui.sidebar_menu`) + **barra superior**
(`render_topbar`: botón ← Atrás, buscador —solo gestión; busca de verdad desde v330, `home_ui.buscar`—, versión y campana).
`app.py` ya no enruta nada: llama a `render_topbar` + `render_admin_content` y se acabó.

**Las secciones dependen del ROL** (`home_ui._SECCIONES_ROL` / `_SUBSECCIONES_ROL`):

| Rol | Secciones (nivel 1) |
|---|---|
| **administrador** | Home · Fichaje · Planificación · Proyectos · Finanzas · Inventario · Herramientas · Contactos |
| **campo** | Mis proyectos · Fichaje · Pre-Start · Herramientas · Mis credenciales · Mis colillas |
| **propietario** | Administración · Pre-Start · Herramientas (no ficha, v93) |

- ⚠️ El **rol se resuelve DENTRO** de `home_ui` (`_rol()`, lee `session_state.auth`), no se pasa por
  parámetro: así ninguna firma cambió al migrar y el camino del admin quedó intacto.
- ⚠️ **El default de `_secciones()`/`_subsecciones()` es el del CAMPO, no el del admin.** Es a
  propósito: la shell sirve a todos, así que ese default decide qué ve un `Rol` que no
  reconozcamos (un typo en la hoja Login). Caer en la nav de gestión sería regalar acceso.
- **Sub-pestañas = (ID, display)** (v232): el ID conserva el emoji porque es el IDENTIFICADOR que
  usan los deep-links y el match en los `_seccion_*`; el display es lo único que cambia. La
  sub-key del propietario es **`owner_sec`**, la MISMA del radio viejo, para no romper el
  deep-link de `survey_ui`.
- **Deep-links**: SOLO `_admin_nav_pending` (`home_ui.navegar` / `projects_ui._ir_a`), aplicado en
  `_aplicar_nav_pending()` ANTES de instanciar los menús (regla v111).

### Lo que sigue vigente
**NO usar `st.tabs`** (v56): causaba mezcla de contenido. Toda sub-navegación va con `st.radio`
o con el sidebar.

**5 HERRAMIENTAS TÉCNICAS (v154):** 📐 Survey · 🔩 Plomada · ✂️ Rieles · 🛡 Buffers · 🎗 Belting,
dentro de la sección **Herramientas** (+ una página "Inicio" con una tarjeta por herramienta, v231).
El Survey es UNA MÁS (la más potente, no un caso aparte). El **🦺 Pre-Start NO es una herramienta
técnica**: es SEGURIDAD de obra → sección PROPIA para campo y propietario; para el admin está
dentro de Herramientas.

⚠️ **El rol `conductor` se ELIMINÓ en v163** (era un subconjunto del campo tras unificar el fichaje en
v150). Solo quedan 3 roles: propietario, administrador, campo.

---

## ⚠️ TRAMPAS DE VERIFICACIÓN (v289-v299) — leer antes de "verificar" algo

Un chequeo que pasa en falso es PEOR que no tener chequeo: da confianza sin dar evidencia.
Estas cinco mordieron en una sola tanda:

1. **El paso en VACÍO.** Un test comparó `None == None` y dio "OK": el regex no capturaba la rama
   del propietario, así que el rol que más importaba proteger **no se verificó**. → Todo test que
   compare dos cosas extraídas debe **primero afirmar que se extrajo algo** (`bool(antes) and
   bool(ahora)`).
   ⚠️ También por SANGRÍA (v568): un `check` fuera del `for` solo mira el ÚLTIMO elemento —
   verif_v313 llevaba desde el 20/09/2026 sin comprobar dos de sus tres funciones.
2. **Grep ≠ uso.** Un guardián bloqueó un borrado por una referencia que era **mi propio
   comentario**; y un chequeo de "no queda `main_nav`" falló por lo mismo. → Para saber si un
   símbolo se usa, **AST** (Name/Attribute/import); para buscar en código, quitar comentarios con
   `tokenize`.
3. **Falsos positivos del chequeo de nombres libres**: argumentos de `lambda`, el **operador
   morsa** (`if x := ...`, `ast.NamedExpr`) y `__file__` salen como "sin definir" si no se
   contemplan.
4. **`key = f"..."` no es una key de widget.** Contar keys duplicadas por regex mezcla la variable
   local con el `key=` de la llamada. → Sacar los `keyword` de los `ast.Call`.
5. **El icono puede no ser un `<svg>`.** El chevron del `st.popover` es `expand_more`, un Material
   Symbol renderizado como **ligadura de fuente** (`span[data-testid=stIconMaterial]`). Un
   `button svg{display:none}` no hace nada. → Medir el DOM antes de escribir CSS (regla v121:
   *medir, no mirar*), y apoyarse en `data-testid` (contrato de Streamlit), NUNCA en las clases
   `st-emotion-cache-*`, que cambian de versión.

**Añadidas en v363-v368 (una tanda de simular datos reales):**

6. **El FALLO en falso, gemelo del OK en falso.** Comparar un total antes/después en dos
   ejecuciones dio 20 h de diferencia y parecía que el cambio movía cifras: era una sesión
   de fichaje ABIERTA acumulando contra el reloj. → Comparar las dos lógicas **sobre las
   mismas filas y el mismo instante**, no en dos corridas.
7. **Un epsilon simbólico hace fallar el test por su propia aritmética.** `1e-6` sobre una
   suma de 473 flotantes (3.309 h) daba FALLO por 0,02 s de ruido. → Tolerancia con sentido
   FÍSICO.
8. **Un guardián de EJECUCIÓN no sustituye a uno ESTÁTICO.** El de v306 cortaba
   `create_project` correctamente… pero solo al pulsar el botón, y como nadie creó un
   proyecto en 3 versiones, el fallo vivió escondido. → Si se puede comprobar sin tocar
   producción, hazlo estático.
9. **Al convertir un patrón en masa, mirar el DIFF antes de desplegar.** El parche de los
   mensajes convirtió una insignia de ESTADO (`st.success` + `if st.button()`), que habría
   desaparecido de pantalla y reaparecido como fantasma en otra. Se vio revisando, se
   revirtió desde el respaldo y se afinó la regla.
10. **Comprobar el ÁMBITO, no la presencia** (v342, repetido): un import local dentro de
    OTRA función hace creer que el módulo está disponible. Y el verificador no debe
    descender a los `def` al mirar el ámbito de módulo — ahí es donde se autoengaña.
13. ⚠️ **Correr un SUBCONJUNTO de guardianes es peor que no tenerlos** (v385). Venía
    ejecutando la lista que recordaba: «13 en verde» mientras la suite completa tenía
    48 y **13 fallaban**, dos de ellos introducidos ese mismo día. Un subconjunto
    curado da la sensación de cobertura sin la cobertura. → **La suite ENTERA, siempre.**
    Y cuando un guardián lleva tiempo en rojo, clasificarlo: *caducado* (el código
    cambió a propósito → se actualiza la afirmación **con la razón escrita**) o
    *regresión* (se arregla el código). Relajarlo porque molesta es taparse los ojos;
    y ⚠️ **antes de «arreglar» lo que denuncia, mirar el código acusado** — uno de
    ellos señalaba un fallo que no existía (`get_all_records` contiene `_records`).
12. ⚠️ **Una sonda NEGATIVA no vale hasta validarla con un caso conocido-bueno** (v375).
    Concluí que un modal «no se pintaba nunca» porque mi `MutationObserver` buscaba
    `div[role="dialog"]` —el marcado del Streamlit LOCAL— y el del Cloud es
    `[data-testid="stDialog"]`. El modal estaba ahí. Un observador que «no vio nada»
    suena a prueba y es solo una sonda mal apuntada. → Antes de afirmar «X no está»,
    comprobar que la sonda SABE ver X cuando X está; y mirar la captura antes de
    diagnosticar. Es la nº5 (ligaduras) y v304 (CSS caducado) otra vez: **el DOM de
    Streamlit cambia entre versiones y el entorno de prueba no es el que corre.**
11. ⚠️ **El `secrets.toml` LOCAL no es el del Cloud.** `telegram_configured()`,
    `app_url()`, `is_configured()`… medidos en local dicen qué tengo YO, no qué tiene
    producción. En v368 medí Telegram en local (`False`), lo presenté como el estado real
    y describí «7 usuarios encerrados sin salida»; en el Cloud el bot SÍ estaba y siempre
    tuvieron camino. Es la regla de v145 («auditar contra lo real») aplicada a la
    CONFIGURACIÓN: para afirmar algo del entorno real, mirarlo EN el entorno real.

**Añadidas en v387-v395 (la tanda de la vista por día y el fin de semana):**

14. ⚠️ **El navegador NORMALIZA el atributo `style`, y un selector literal falla.**
    Mi sonda buscaba `div[style*="position:absolute"]` y daba **cero resultados**
    con los bloques perfectamente pintados: el DOM guarda `position: absolute`
    **con espacio**. Iba a reportar «Streamlit sanitiza el CSS». → Para comprobar
    estilos, `getComputedStyle`, NUNCA una subcadena del atributo. Es la nº12
    (sonda negativa) otra vez: **antes de decir «no está», comprobar que la sonda
    ve el caso conocido-bueno.**
15. ⚠️ **`sorted()` es alfabético; el dominio casi nunca lo es.** Mi test de
    auto-poblado dio 4 FALLOS con el código correcto porque comparaba
    `['jue','lun','mar','mie','vie']` contra el orden de la semana. → Ordenar por
    la clave del DOMINIO (`key=DIAS_TODOS.index`). Gemelo del `"40"` vs `"40.0"`
    de v372: **un test que ordena o formatea distinto que el código genera fallos
    en falso**, y cada uno cuesta media hora de buscar un fallo que no existe.
16. ⚠️ **Un guardián atado a la FORMA caduca cuando la forma cambia a propósito.**
    `verif_panel` exigía literalmente que existiera la columna `b5`; al pasar la
    barra de 5 a 4 columnas (con la misma cantidad de chrome) se puso rojo sin que
    nada estuviera mal. Igual el de v302, atado al literal «Toda la semana
    (Lun–Vie)». → La afirmación se escribe sobre el PRINCIPIO (el chrome no vuelve
    a ser cuatro bandas; el atajo cubre los días visibles) y el número se DERIVA
    del propio código. Y al actualizarlo, la razón queda escrita al lado (v385).
17. ⚠️ **Todo componente de terceros trae un tamaño por defecto que no es el tuyo.**
    `st_canvas` nace con `width=600` y no tiene `use_container_width`: en un móvil
    de 375 px el lienzo salía de 600 dentro de un hueco de 343 y **la mitad derecha
    de la firma quedaba fuera de la pantalla**. Es el `st_folium` de 500 px de v307
    repetido. → Al integrar un componente, mirar su firma (`inspect.signature`) y
    medirlo EN EL TAMAÑO EN QUE SE VA A USAR — para el Pre-Start, el teléfono.

**Añadidas en v397-v399 (la tanda de facturar desde la cartera y el formato del dinero):**

18. ⚠️ **Lo que pinta `st.dataframe` NO está en el DOM: está en un canvas.**
    glide-data-grid pinta las celdas en `<canvas>` y su nodo accesible lleva el
    valor **CRUDO** (`27882.67`), no el formateado. Así que ninguna sonda del DOM
    puede responder «¿cómo se ve esta columna?». → La técnica que SÍ funciona es
    **interceptar `CanvasRenderingContext2D.prototype.fillText`** y forzar un
    repintado (mover el scroll de verdad, o un `resize_window` REAL — un
    `new Event('resize')` sintético no dispara nada, glide observa su contenedor).
    Con eso se lee exactamente lo que ve el usuario. Y ⚠️ los `[role="columnheader"]`
    miden **0×0 en (0,0)**: preguntarles por geometría da «está fuera de pantalla»
    hasta para la primera columna. Lo que sí informa es la **virtualización**: solo
    las columnas EN VISTA existen en el DOM (validado moviendo el scroll y viendo
    cambiar el conjunto entero).
19. ⚠️ **Un guardián lanzado desde el directorio equivocado da rojos que no existen.**
    Streamlit busca `.streamlit/secrets.toml` **relativo al CWD**, así que correr la
    suite desde `C:\Users\diego` tumbó 16 guardianes con «No secrets found» y
    parecían regresiones. Se corren con `cwd=survey_app`. Y ⚠️ sin amontonar lecturas de
    la hoja real, con un techo de 60/min — es provocarse un 429 y volver a leer un rojo
    falso (es el error de v377, cometido en el script que venía a verificar). Desde el
    01/11/2026 lo cuida el arnés (trampa 47).
20. ⚠️ **Antes de sustituir un especificador de formato, mirar qué hace con los
    decimales.** `%d` **trunca** y `%.0f` **redondea**: 3305.76 sale `$3,305` con uno
    y `$3,306` con el otro. «Unificar los formatos» habría movido cifras en pantalla
    sin que nadie lo pidiera. Se inserta la coma y cada columna conserva su semántica.

**Añadida en v408 (la tanda del barrido de pantallas):**

21. ⚠️ **`st.dataframe` recorta el texto por CLIP, sin elipsis — buscar «…» es una
    sonda ciega.** Al estrechar columnas, interceptar `fillText` y filtrar por `…` dio
    **0 truncados** con nueve textos cortados de verdad: glide llama a `fillText` con la
    cadena ENTERA y deja que el canvas la recorte, así que ni hay «…» ni el DOM lo
    delata. Lo que sí mide es **`this.measureText(t).width` dentro del propio hook**,
    comparado con el ancho declarado de esa columna menos el padding: ahí aparecieron
    los 60 px que se comía el nombre de obra y los 60 del cliente. Es la nº12 (sonda
    negativa sin validar) en su forma más cara, porque el «0 truncados» **invitaba a
    apretar más**. → Y la sonda quedó validada por el camino: el mismo medidor que
    encontró los 9 cortes es el que después dio 0, así que ese 0 significa algo.
22. ⚠️ **Encoger para que quepa puede cambiar un problema visible por uno invisible.**
    Con 12-13 columnas y nombres de obra reales NO hay reparto de anchos que entre en
    1054 px. «Que quepa todo» habría dejado la tabla sin scroll y con los nombres
    leídos a medias — peor que desplazarse, porque el corte no se anuncia. La cura es
    la de v398: **no achicar, PRIORIZAR** lo que se ve primero, y `pinned` para que la
    identidad no se escape por la izquierda mientras miras la derecha.
23. ⚠️ **Un rojo de la SUITE puede ser de la consola, no del código.** Cuatro
    guardianes salían con código ≠ 0 imprimiendo `TODO OK`: el hijo hereda un stdout
    en **cp1252** y morían con `UnicodeEncodeError` al pintar un emoji (🔩, 🌐). Se
    arregla en el runner (`env` con `PYTHONIOENCODING=utf-8`), no relajando a los
    guardianes. Misma familia que el CWD de v19: **el entorno de ejecución fabricando
    falsos rojos**, que es lo que empuja a «arreglar» código sano.

24. ⚠️ **El `selectbox` de Streamlit ya NO es baseweb: es `react-aria`** (visto en
    v430, en el Cloud). No hay `data-baseweb="select"` ni
    `div[data-testid="stSelectboxVirtualDropdown"]` —el marcado que documentó
    v420—: hoy es `div.react-aria-ComboBox` con un `<input role="combobox">` y un
    `<button>` de chevron, y las opciones salen en un `[role="listbox"]`. Una sonda
    escrita contra el marcado viejo devuelve **cero opciones con el desplegable
    delante**. Es v304 y v375 otra vez: **el DOM de Streamlit cambia entre
    versiones**, así que al tocar una sonda vieja hay que volver a mirar el DOM.
    ⚠️ Y de paso: **las OPCIONES de un `selectbox` NO interpretan `:material/…:`** —
    se pintan como texto plano y el `:material/sick:` sale LITERAL en pantalla. En
    `st.radio` sí funciona (v234, verificado en vivo), así que la regla es POR
    WIDGET. Para afirmarlo hay que mirar el nodo: un icono de verdad es un
    `<span role="img">` con `font-family: "Material Symbols Rounded"`; si el texto
    trae los dos puntos y la fuente del cuerpo, es un literal (no una ligadura).
25. ⚠️ **Un clic que «no hace nada» puede ser que la pestaña esté OCULTA.** En v430
    ni el desplegable ni un checkbox respondían, y estuve a punto de reportar que el
    formulario no funcionaba. Lo que pasaba lo dijo una sola línea:
    `document.visibilityState === "hidden"` — con el panel del navegador no visible,
    los eventos sintéticos no llegan. → **Antes de culpar a la app, validar la
    entrada con un control conocido-bueno** (si el checkbox tampoco cambia, el
    problema es tuyo) **y mirar `visibilityState`**. Es la nº12 aplicada a la
    escritura en vez de a la lectura. ⚠️ Y `visibilityState` puede decir «visible» con
    el panel SIN pintar (v560: 0 `requestAnimationFrame` en 1 s): la animación de un
    desplegable no termina, su `<details>` se queda en 40 px con `overflow:hidden` y el
    clic cae en lo de DEBAJO (llevó dos veces a Finance desde «Generate the read»).
    Contar rAF en 1 s, y antes de clicar, `elementFromPoint` = el botón; una captura
    obliga a pintar.

26. ⚠️ **Un `\b` escrito dentro de un heredoc de bash se convierte en el
    carácter 0x08.** El regex queda pidiendo un backspace literal y **no casa
    nunca**, sin dar ningún error: en v436 dejó pasar un texto del Pre-Start en
    español y en v438 una etiqueta de plomada, las dos con un OK en verde. Se ve
    con `cat -A` (`^H`), no leyendo el fichero. → **Todo `\b`, `\n` o `\w` se
    escribe a un fichero con la herramienta de escritura, nunca por heredoc.** Es
    la familia de v429 (los `\n` escapados que rompieron un guardián dos veces).
27. ⚠️ **Un barrido del FUENTE no mide lo que se ve.** El volcado de literales por
    AST de v438 se dejó **cinco** etiquetas en español: filtraba cadenas de más de
    95 caracteres y exigía `>texto</text>` en una sola línea, así que no vio los
    títulos largos ni los que llevan entidades HTML (`&#183;`). Aparecieron al
    **generar el SVG y leer su texto**. → Para afirmar «no queda nada en X»,
    medirlo sobre la SALIDA, no sobre el código que la produce.

28. ⚠️ **Un detector por IDIOMA no sirve para decir «ya no queda español».** El
    barrido de i18n busca acentos y palabras funcionales, así que **«Fichar», «Firma»,
    «Iniciales», «Pendientes», «Sitios», «Registrados», «Planificado» o «Mis ausencias»
    son invisibles para él**: no llevan ni acento ni artículo. Con ese detector di F2
    por terminada y quedaban **47 etiquetas**; el mismo agujero dejó pasar una etiqueta
    de plomada en v438 y una rotura del guardián en v439 — **tres veces**. → Para
    afirmar «no queda nada sin traducir» hay que medir por **POSICIÓN**, no por idioma:
    todo literal que llega a una función de display y NO está envuelto en `t()`, y
    revisarlo a mano para separar ETIQUETA de DATO (una clave de dict y un texto se ven
    igual en el AST). Y para los chequeos, **afirmaciones POSITIVAS**: que el inglés
    esperado ESTÉ, en vez de que el español no esté.
29. ⚠️ **«Compila e importa» no verifica NADA de una traducción.** Los dos
    `UnboundLocalError` de v439 —uno dejaba «Mis ausencias» sin abrir— y las 47
    etiquetas convivieron con `compileall` en verde y los cuatro módulos importando sin
    queja. **Importar no ejecuta** (v378). Lo que las encontró fue LLAMAR a las
    funciones con las dependencias de Sheets sustituidas y mirar lo que pintan. Si al
    traducir aparece una llamada `t(...)` en una función donde `t` ya era una variable,
    Python la marca local en el ámbito ENTERO y revienta — y nada de lo anterior lo ve.
30. ⚠️ **Un invariante mide una FORMA, no el fenómeno — y su «0» solo cubre esa forma.**
    El de v440 («toda cadena de display envuelta en `t()`») daba **0** con **230 frases
    en español** delante: mira el ARGUMENTO de la llamada, así que un trozo de f-string
    y una cadena armada antes en una variable (`msg = f"…"; st.success(msg)`) pasan por
    delante sin que salte nada. Es **literalmente** el guardián del LaTeX de v309, que
    tampoco veía las variables, y el aviso de v349 («cuando el mismo fallo reaparece, la
    pregunta no es solo ¿lo arreglo? sino **¿por qué mi chequeo no lo vio?**») aplicado
    al i18n. → Un «0» hay que leerlo como *«0 de lo que esta red puede ver»*, y por eso
    hacen falta VARIAS redes cuyos huecos no coincidan: en v441, posición (etiquetas
    sueltas) + idioma sobre frases largas (lo que la posición no alcanza) + un barrido
    propio para lo que no es display (el PDF de las herramientas). ⚠️ Y el corolario
    incómodo: **cada red nueva descubre una bolsa nueva** — tras las dos primeras
    quedaban aún ~215 etiquetas CORTAS dentro de listas de tuplas, invisibles para las
    dos. «No queda nada» solo se puede afirmar de la forma que se ha medido.
    ⚠️ v731, otra vez: la red de v730 («el avance nunca redondea a 0») miraba `{avance:.0f}%` y la cabecera de
    la obra iba con `int(round())` en una variable — salió al MEDIR en producción. verif_v731 lleva cinco redes
    (f-string, concatenación, `%`, `t()`/`.replace`, columnas de tabla). Y `num.pct` devuelve «<1»: en un SVG
    va por `_esc`, o el SVG deja de ser XML.
    ⚠️ v732, y otra: esas redes reconocían el avance por el NOMBRE (`avance`, `_av`, `Progress`…) y quedaban
    cuatro llamados `pct`, `d['pv']` y `d['ev']` (vistos leyendo, no midiendo). verif_v732 suma esos nombres y
    declara EXENTO, con su razón, lo que caza sin ser avance (dinero, impuesto, la rejilla de la curva S).

31. ⚠️ **Borrar el valor de un widget EN PANTALLA no le llega al navegador.** Streamlit
    1.64 identifica `number_input`/`radio` solo por su clave, y el navegador solo recibe un
    valor cuando el código lo ASIGNA (`proto.set_value`): con `del`/`pop` se queda con el
    viejo y lo devuelve en el clic siguiente. Mordió DOS veces —la caja del parte (v529) y el
    cambio de obra sin salir de la herramienta (v535, visto en v540 con el admin)— y las dos
    con AppTest en verde, porque AppTest lee el SERVIDOR. ⚠️ Una tercera en v620: borrar el valor del
    control al restaurar la sesión, con su guardián en verde porque preparaba a mano una clave que en
    una sesión recién nacida ni existe. → Lo que depende del navegador se mide en el navegador; para
    limpiarlo de verdad, recargar (v622, `auth_ui._RECARGAR_SI_VIEJA`). Un `data_editor` con clave y filas
    fijas, además, conserva sus ediciones mientras la forma de los datos no cambie: para
    vaciarlo hace falta OTRA clave. → Para «vaciar», ASIGNAR; y el guardián mira
    `proto.set_value`, no solo `.value`.

32. ⚠️ **Una pasada cortada por `st.rerun()` no es «haber salido» de la pantalla.**
    `estado_vivo` decidía si una herramienta «volvía» mirando si se pintó en la pasada
    anterior; los botones del fichaje del menú lateral terminan en `st.rerun()` ANTES de que
    se pinte la herramienta, así que cerrar la jornada desde Rieles contaba como salir y
    volver (v541). AppTest lo reproduce si el botón del guion hace `st.rerun()`; uno que solo
    cambie el estado no. → No deducir navegación del contador de pasadas.

33. ⚠️ **Streamlit 1.64 pinta en UNA línea la etiqueta de un botón que va EN COLUMNAS.**
    El contenedor del markdown lleva `white-space:nowrap` + elipsis y los `<p>` salen `inline`;
    el texto entero se va a un `title`. Un botón de varias líneas (`a\n\nb\n\nc`) se queda en
    «AC…». Fuera de columnas (los resultados del buscador) no pasa. Lo destapó el recorrido del
    Home (v544): las tarjetas KPI llevaban así desde la subida a 1.64 sin que nada fallara. Es
    el parámetro `wrap` de `st.button`/`st.popover` (1.64): `None` = «decide Streamlit» = en una
    columna, recortar. → Desde v549 la app pone `wrap=True` POR DEFECTO (`core/botones`,
    instalado en app.py); `wrap=False` explícito para una línea a propósito. Y una CIFRA
    dentro de un botón que parte líneas necesita `nowrap` (v550: «0» / «%» en 62 px).

34. ⚠️ **`st_folium` devuelve el ÚLTIMO clic en CADA pasada, no solo en la del clic.** Por eso
    el Home filtra los repetidos — y un filtro que no se reinicia deja ese pin muerto para
    siempre (v544: pin → «Back» → mismo pin = nada). → Para «otra vez el mismo», la clave del
    componente lleva generación y el recuerdo se borra cuando el componente vuelve sin clic.

35. ⚠️ **Un `st.expander` SIN clave se cierra solo cuando cambia lo que tiene encima.**
    Cada acción deja un aviso por `flash`, que se pinta una pasada y se va: al aparecer o
    irse, Streamlit crea de nuevo el desplegable de debajo y nace CERRADO. Con controles
    dentro, el usuario pone la hora y el botón desaparece (v546, el panel «Did you forget…»
    de Fichaje, 3 veces; y la lectura de la IA del Home). Comprobado en una mini-app 1.64:
    CON clave sigue abierto. → Un desplegable con controles dentro lleva `key=`.

36. ⚠️ **«X no aparece» dentro de datos ALEATORIOS falla por azar.** `verif_v488` buscaba el
    refresh token de prueba «R1» dentro del token cifrado (Fernet = base64url con IV al azar):
    medido, el 11,9 % de los cifrados lo contienen, y la suite de v552 dio un rojo sin tocar
    `xero.py`. → La aguja tiene que ser IMPOSIBLE por azar (caracteres fuera del alfabeto:
    `|`, espacios) y larga; y antes de «arreglar» un rojo intermitente, medir su tasa.

37. ⚠️ **Un bloque CON CLAVE puede quedarse FANTASMA en el navegador.** Streamlit 1.64 deja
    en pantalla un contenedor o desplegable con `key=` que la pasada ya no pinta cuando la
    acción que lo quita es LENTA (escribir en la hoja + avisar) y corre DENTRO de él con un
    `st.rerun()`, y lo que ocupa su sitio tiene otra forma (v555: «Reject» en Absences).
    AppTest NO lo ve (lee el servidor). → ACCIÓN DIFERIDA: el botón solo apunta y relanza;
    la acción se ejecuta arriba, antes de pintar la lista. Quitar la clave también lo
    cura, pero la trampa 35 la exige. Revisarlo en cada lista de tarjetas con acciones.
    ⚠️ v600 · la regla de v582 los oculta solo con la pasada PARADA: durante otra se veían
    (en la lista de Inventory, el botón de una ficha). Medido en una mini-app: los deja un
    bloque con clave que desaparece tras un `st.rerun()` lanzado DESDE DENTRO; la acción
    diferida NO basta. Lo cura `theme.script_fantasmas` (marca al acabar cada pasada lo que
    sigue «stale», que con la pasada parada solo puede ser fantasma) + su CSS, para toda la
    app. Para medirlo: nodos (no claves: un fantasma comparte clave con el vivo) y
    `setInterval`, no `requestAnimationFrame` (con el panel sin pintar no corre).

38. ⚠️ **Un dict literal con una clave REPETIDA no avisa: la segunda pisa a la primera.**
    La migración al inglés (v444) tradujo «Situación» y «Estado» las dos a `"Status"`, y la
    columna del ritmo dejó de existir en dos tablas sin un solo error: Python lo acepta, el
    DataFrame sale con una columna menos y los guardianes que buscaban la clave la
    encontraban… la otra (v558). → Al renombrar claves en masa, buscar colisiones;
    `verif_v558` barre la app entera (ningún dict literal con una clave repetida).

39. ⚠️ **Un componente que se MONTA relanza la página, y lo que vive una pasada se pierde.**
    La firma `st_canvas` del Pre-Start manda su valor al montarse y Streamlit relanza ~100 ms
    después: el aviso de `flash` (que se pinta UNA pasada) salía un instante y desaparecía
    (v560: «Clock OUT…» cerrando la jornada desde el Pre-Start). En AppTest no se ve: no
    hay componente que relance. → `flash.mostrar` repite lo recién pintado 2,5 s si no
    llega nada nuevo; y al verificar un aviso en producción, mirarlo a los ~5 s, no solo
    justo tras el clic.
    ⚠️ Y el CLIC (v561, reproducido en una mini-app): si el componente pide su pasada
    mientras corre la de un clic, la corta y el clic se pierde (0 de 8; con `on_click`,
    que corre antes del cuerpo, 4 de 4). Al medirlo, ⚠️ un contador pintado ARRIBA de la
    página lleva UNA pasada de retraso: dio «el primer clic se pierde» con la cura puesta
    hasta que un rastro por pasada enseñó que cada clic se ejecutaba una vez.
    → Desde v562 `core/botones` lo cura (nota en `on_click`, True una vez en la pasada
    siguiente). ⚠️ Un `st.button` nuevo lleva SIEMPRE `key=`: sin clave la cura no lo
    reconoce (`verif_v562` lo vigila).

40. ⚠️ **AppTest (hasta 1.64) clasificaba un `st.expander` CON icono como `Status`; desde 1.65, como `Expander`.**
    `at.expander` no lo encuentra y una sonda de «empieza abierto» da `[]` con el código bien
    (v563: 2 de los 9 rojos del primer `verif_v563` eran esto; los otros 7, también sondas:
    el JSON de columnas lleva espacios, la gráfica es `vega_lite_chart`, y un `setdefault` en
    el guion reabría en cada pasada lo que el botón acababa de cerrar). → Buscar en
    `list(at.expander) + list(at.status)`, y antes de tocar el código ante un rojo nuevo,
    preguntarse si es la sonda.
    ⚠️ Otra del mismo tipo (v564): el proto de `multiselect` guarda `select_all` como NÚMERO
    (False = 0; por defecto 1000, el umbral; True = -1) y `is False` daba rojo con el código
    bien. Y `py_compile` en verde dejó pasar un `pid` usado en la MISMA asignación que lo
    define (`pid, nom = …, … or pid`): lo vio `pyflakes` → pasarlo por lo tocado.

41. ⚠️ **Un guion de prueba montado en OTRO orden que la shell aprueba lo que en producción
    falla.** La shell pinta los avisos de `flash` ANTES de la sección; los guiones de
    verif_v563/v564/v568/v569 los pintaban DESPUÉS, así que un aviso encolado sin
    `st.rerun()` (anular una factura, asignar una compra) salía en AppTest y en producción
    salía un clic tarde, ya en otra pantalla (v570). → El guion copia el ORDEN del
    llamador real, no solo sus datos. `verif_v570` vigila ese orden y barre la app: ningún
    `flash` sin un `st.rerun()` que se EJECUTE detrás (uno bajo el `if st.button` de OTRO
    botón no cuenta: con él como prueba, los dos fallos pasaban; ni uno bajo un `if` cuya
    condición se decide DESPUÉS del aviso, como el `if _sel:` de una tabla de más abajo).

42. ⚠️ **Un sustituto que contesta a un LITERAL hereda el error del literal — y una LECTURA
    puede ESCRIBIR.** `datos_asociados` (el aviso antes de BORRAR una obra) pedía «Gastos», nombre
    de antes del renombrado, y el sustituto de verif_v381 contestaba a «Gastos»: el guardián
    EXIGÍA el fallo mientras el recuento real salía 0. Y como `get_sheet` crea la pestaña que
    falta, leer una que no existe la fabricaba vacía (v590). → El sustituto contesta a la
    CONSTANTE del módulo, nunca a un literal; una lectura sin cabecera conocida pasa `None`
    (no crea); `verif_v590` barre los nombres viejos de pestaña en toda la app.
    ⚠️ Y un sustituto de una FUNCIÓN contesta lo que yo creo que devuelve (v691): el de `contable.identidad` con
    «legal» vacío dejó en verde el aviso del emisor de v689, que en producción no salía nunca (la de verdad cae al
    nombre del grupo). Antes de sustituir una función, llamarla de verdad una vez y copiar su forma.

43. ⚠️ **Streamlit 1.64 CONSERVA el desplazamiento al cambiar de vista, y el markdown re-enlaza
    los emails.** (v603) Abrir una ficha, crear algo o tocar otra sección del menú dejaba la
    página donde estaba la anterior (la ficha nueva ~190 px abajo, en el móvil 917; un aviso de
    `flash` a -488 px): desde v603 la shell sube al cambiar de vista (`home_ui._vista`: sección,
    sub-pestaña, búsqueda y las claves `_…_open…`/`_…_nueva/o`) o a un aviso nuevo oculto; lo que
    se pidió BAJAR (`_bajar_a`) manda. ⚠️ Una marca de sesión nueva NO puede llamarse `_x_nuevo`
    ni `_x_open`: entraría en la firma de la vista (pasó con `_flash_nuevo`: subía siempre).
    Y un email como TEXTO de un `<a>` sale como un enlace VACÍO + otro (el autoenlace de GFM):
    un enlace con texto va por `maps.enlace_md`, y lo que va en HTML se escapa.

44. ⚠️ **AppTest LEE el `secrets.toml` local, con la clave de la API de PAGO.** (v607) Un guardián
    que pinta una pantalla que llama a un modelo lo llamaría DE VERDAD en cada suite —los de la
    tarjeta del parte (v523, v524, v525…) ya la pintaban—. `parte_agente.clave_api()` devuelve vacío
    si está cargado `streamlit.testing` (la app no lo importa nunca, lo vigila `verif_v607`); un
    guardián que quiera el agente sustituye `clave_api` y `_llamar` a propósito. Y la clave del
    examen (`sueltos/examen_agente_parte.py`) se pasa explícita: ese sí gasta, a mano y con permiso.

45. ⚠️ **Lo que crea un script mío en el libro NO lo ve al instante el proceso del Cloud.** (v610)
    Sembré `AgentMemory` desde local y producción dijo «Nothing learned yet» con 8 filas en la hoja: el
    índice de pestañas (`timeclock._libro`, `cache_resource`) era de antes y el lote solo pide lo que
    hay en él. Desde v611 se rehace como mucho cada 10 min (`hojas._indice_al_dia`), así que tras crear
    una hoja desde fuera hay que esperar hasta 10 min (o que la app escriba en ella: `get_sheet` rehace
    el índice) antes de concluir que «no sale». Es la nº 11 (lo local no es lo del Cloud) en el tiempo.

46. ⚠️ **`st.form` envía con Enter por defecto, y en un formulario de varios campos eso guarda a
    medias.** (v617) Un Enter en el importe guardó un recibo sin proveedor ni foto; el «Ir» del teclado
    del móvil hace lo mismo. → Todo formulario de 2 campos o más lleva `enter_to_submit=False`
    (lo vigila `verif_v617`); los de UN campo (la caja de «To-do») lo conservan. ⚠️ Y al teclear desde
    el panel en un `number_input` DENTRO de un formulario: sin Enter, o se envía el formulario.

47. ⚠️ **Lo que «se sabe» de la propia suite también se mide.** (01/11/2026) Este documento decía que
    16 guardianes leían la hoja real, y por ellos dormía la suite 2,5 s tras cada uno. Medido con el
    arnés: 110 guardianes y 1351 peticiones, casi todas la misma lectura de arranque (`clock` lee los
    grupos), y 9 de los «16» no la leían. Con la lista de memoria, el paralelo habría ido a ~180
    lecturas/min contra un techo que comparte producción, y SIN un solo rojo: `timeclock` reintenta los
    429. → Y antes de alarmarse por un dato raro, mirar cómo se midió: el host «is.com» que apareció
    era mi registro, dos hilos pisándose la línea (el trozo final de «googleapis.com»).
    ⚠️ Y **tres pasadas limpias en paralelo no prueban nada** (v618): la primera suite tras tocar código
    dio 2 rojos. Windows rechaza reemplazar un fichero que otro proceso tiene abierto, y eso rompía la
    lectura guardada y `py_compile` (siempre escribe el .pyc; lo usan 33 guardianes). → Una carrera se
    prueba provocándola: borrar `__pycache__` y varias pasadas sin memoria a más procesos.

48. ⚠️ **Un guardián no ve lo que el escapado cambia, ni estrena proceso.** (v625-v627) Los guiones de AppTest corren en
    el MISMO proceso: lo sustituido en uno (`TR.registrar`) sigue puesto en el siguiente, y el guardián probaba el falso →
    guardar lo real al principio del guardián. Y con `literal_md`, «(automatic)» llega como `\(automatic\)`: la comprobación
    `"(automatic)" not in texto` no veía nada, lo destapó la rotura → se busca la palabra, sin los signos.

49. ⚠️ **Un botón `cpxkpi_*` de DOS líneas pinta el número como un pie** (12 px y gris). El tema agranda la cifra con
    `p:nth-child(2):not(:last-child)`, que exige TRES líneas (v628, medido). Belting, Buffers y Rieles van así porque sus
    valores largos no cabrían a 26 px; una cifra corta lleva pie.

50. ⚠️ **Cambiar de modelo no es cambiar el nombre.** Sonnet 5.5 razona por defecto: la respuesta puede empezar por un
    bloque `thinking` (sin `.text`), el razonamiento gasta del mismo `max_tokens` y un rechazo llega como 200 con el
    contenido vacío → leer por `type`, mirar `stop_reason` antes y decir `output_config.effort` (`chat_agent._texto_de`,
    verif_v632). Y una regla en el prompt no basta: lo que debe decir va como pasos concretos y se pregunta de verdad.

51. ⚠️ **Un PDF se MIRA, y a ZapfDingbats se le da el carácter.** (v636) `<font name="ZapfDingbats">4</font>` pinta un cuadro
    negro en cada ✓, sin error: reportlab espera el carácter Unicode (`✓`), no su byte. Solo se vio renderizando el PDF; el
    guardián cuenta los ✓. En `py -3.12` no hay rasterizador: `pip install --target <scratchpad> pypdfium2`, fuera del proyecto.

52. ⚠️ **Lo que el modelo hace no lo prueba un modelo simulado.** (v641) Con guardianes en verde, el examen real destapó que reintentaba una acción
    sin que nadie se lo pidiera y que negaba haberla hecho: de los turnos anteriores solo ve el texto, no sus herramientas. → Un cambio en lo que
    el agente puede HACER lleva examen real (con permiso, con las escrituras bloqueadas y contadas), y la descripción de una herramienta es
    parte de su comportamiento: la palabra «remember» bastó para que apuntara en To-do lo que solo debía recordar.

53. ⚠️ **Una rotura puede llevar al guardián a lo REAL, y la suite ya avisaba.** (v643) `romper_v623` quitaba una validación y el guardián seguía hasta `alerts.report_problem`: 4 pasadas,
    4 alarmas en cliente1 y aviso a 5 cuentas, todas con la fecha FIJA del guardián. `verif_v640` escribía en `ChatMemory` en cada suite, con el aviso impreso y sin leer. Lo vio un examen,
    no un guardián. → El arnés lo para abajo del todo; sustituir en cada guardián no basta, porque una rotura abre caminos que el guardián en verde nunca pisa.

54. ⚠️ **A un modelo hay que darle el día, con el mes en letras, y el idioma justo antes de responder.** (v643) Sin fecha leyó 03/11 como marzo y eligió 2025; con «03/11/2026, day first» aún
    entendió febrero. Con la guía en español arrancaba en español con datos delante, aunque la regla estuviera dos veces: citarle su pregunta tras los resultados lo dejó en 0 de 7. Y un total a 0
    no se explica solo: dijo «no hubo horas» porque el P&L cuenta nóminas. Lo que una cifra NO incluye va en lo que devuelve la herramienta.

55. ⚠️ **Al compartir una función, una protección queda doble, y la rotura de una ya no se ve.** (v644) Absences y Time fixes miran la empresa en la bandeja y otra vez en
    `decidir` y `hacer`, que comparte el Management assistant. Las roturas de v555 y v556 quitaban la de la bandeja y la prueba (aprobar) seguía en verde: la otra lo paraba.
    Pero cancelar solo pasa por la bandeja, y el asistente llama a `hacer` sin ella. → Cada protección se prueba por el camino donde es la ÚNICA.

56. ⚠️ **Lo que la app escribe con la voz del asistente, el modelo lo toma como suyo y lo niega.** (v645) Tras Confirm, «✅ … assigned» iba como turno del asistente;
    en la pregunta siguiente dijo «I hadn't confirmed that» con la asignación hecha (2 de 2 en producción). Ni la regla «no te corrijas» bastó. → Lo que no dijo el
    modelo no va como suyo: `chat_agent._para_el_modelo` lo manda como nota de la persona, y la marca (`app`) se guarda con la memoria.

57. ⚠️ **Una batería no se carga para leerla: algunas ARRANCAN al importarse.** (v646) Para ver sus roturas importé romper_v516 (sin `if __name__`),
    se puso a romper el árbol, y al pararla dejó una rotura puesta en `daily_log.py` (el tope del parte ×1000). → Se leen del TEXTO (grep o
    `anclas_lectura`), nunca con `exec_module`; y si una se para a medias, `git diff` de sus ficheros antes de seguir.

58. ⚠️ **Desde Streamlit 1.65, AppTest IGNORA lo puesto en un control de un FORMULARIO si la pasada no lo envía.** (v661)
    En el navegador lo tecleado sigue en la caja hasta enviar; en AppTest, `set_value` + `at.run()` sin el botón de envío
    lo pierde, y el nombre del alta llegaba vacío. → Lo de FUERA del formulario primero; los campos del formulario se
    ponen justo antes del clic de envío, en la misma pasada. Un «NO crea» tras relanzar puede pasar en vacío.

59. ⚠️ **Una columna nueva en unos `HEADERS` pone la suite en rojo: abrir la hoja la MIGRA, y eso escribe.** (v664-v665)
    Los guardianes que abren la hoja real (check_f5b_smoke, verif_v446) salían «intentó escribir de verdad»: `get_sheet`
    añadía la columna. → Validar ANTES de abrir la hoja lo que se puede rechazar sin ella, y adelantar la migración con
    el `get_sheet` de la app en el libro de cliente1 (`with tenant.como_grupo("cliente1")`: sin sesión cae en el
    MAESTRO) y en el maestro, comprobando antes que la versión desplegada tolera la columna de más.

60. ⚠️ **Una fecha TECLEADA en un `date_input` (1.67) no llega al servidor si el botón se pulsa desde JavaScript.** (ciclo 2)
    La caja enseña la fecha nueva, pero un `el.click()` del botón manda la de antes: dos facturas salieron con el
    vencimiento por defecto. Reproducido en una mini-app: con un clic REAL del panel llega bien. → Tras teclear una fecha,
    el botón que envía se pulsa con un clic real (coordenadas de la CAPTURA) y se comprueba lo guardado.

61. ⚠️ **Un módulo de PANTALLA se llama `*_ui.py`, y su CSS no lleva comentarios ni clases con palabras españolas.** (v713)
    Las redes de idioma tratan un módulo sin `_ui` como backend (verif_v448/v449 leyeron los comentarios del CSS como
    mensajes en español) y la de etiquetas cortas (verif_v442) parte una f-string de CSS en trozos: `ops-dia`,
    `ops_obras` u `opsw_sin` cuentan como «dia», «obras», «sin». → Pantalla nueva = `algo_ui.py`, los comentarios del
    estilo en Python y los nombres de clase o de clave en inglés.

**Y la regla de siempre, que volvió a aplicar:** antes de borrar el LECTOR de un mecanismo, buscar
sus ESCRITORES y convertirlos. En v299 `_nav_pending` tenía dos vivos («Abrir proyecto» tras el
survey y «Reabrir cálculo»); borrar solo el lector los habría dejado como botones que no hacen
nada, sin ningún error (patrón v140/v146).

---

## Parámetros de entrada

### Del PDF (schindler.py los extrae)
`TKSW, BKS, TKA, TKS, TSW, BGS, BKF1, BKF2, BS, BT, BK, TK, TS, SF1, SF2, SG, TG`

⚠️ **BT = apertura de la puerta de rellano** (NO es el ancho de la cabina)  
⚠️ **BS = SF1 + BKS + 2×RAIL + SF2** = ancho total del hueco según plano  
⚠️ **Ancho del bloque cabina = BKS + 2×RAIL** (tratado como un solo bloque)

### Del usuario (app.py — USER_ONLY)
`BSR, FS, FRAME, RAIL, OFFSET_CABIN`  
⚠️ `BC` fue **eliminado** de inputs — ahora se calcula como `BC_CALC`  
⚠️ `WALL_LEFT` / `WALL_RIGHT` fueron **eliminados** — reemplazados por `OFFSET_CABIN` + `OFFSET_SIDE`  
⚠️ **BSR** = ancho real del hueco medido en obra (puede diferir de BS)

### Configuración
- `OMEGA_SIDE`: R o L (lado del Omega)
- `WALL_LIMITING`: True/False → **Caso 1** o **Caso 2**
- `WALL_STOP`, `WALL_SIDE`: solo si WALL_LIMITING=True
- `WALL_LEFT`, `WALL_RIGHT`: muros de la apertura

### Totales de survey (última fila)
`WRT, FRT, ORT, WLT, FLT, OLT`

---

## calculations.py — calculate_limits(p)

### Límites geométricos
```python
LIMIT_WR = SF2 + RAIL/2
LIMIT_WL = SF1 + RAIL/2
LIMIT_FR = TKSW - 150
LIMIT_FL = TKSW - 150
base     = BKS/2 + RAIL/2 - BT/2 - FRAME
LIMIT_OR = base + OFFSET_CABIN  (si OFFSET_SIDE=L)  |  base - OFFSET_CABIN  (si OFFSET_SIDE=R)
LIMIT_OL = base - OFFSET_CABIN  (si OFFSET_SIDE=L)  |  base + OFFSET_CABIN  (si OFFSET_SIDE=R)
```

### Límites Omega/Z (dependen de OMEGA_SIDE)
```
limit_ob_raw = (SG - TG/2) × 0.3

Omega=R → LIMIT_R = limit_ob_raw, LIMIT_L = SF1×0.3, Z_SIDE=L
Omega=L → LIMIT_R = SF2×0.3,      LIMIT_L = limit_ob_raw, Z_SIDE=R
```

### Restricción FB hacia atrás (NUEVO — v6/v7)
```python
BC_CALC     = TS - TKSW - (TK/2) - 25    # espacio libre detrás cabina
DIF_TSW_FS  = FS - TSW
FB_MAX_BACK = 0.0            if DIF_TSW_FS > BC_CALC or BC_CALC <= 0
            = float(BC_CALC) otherwise
```

### Offsets
```python
Offset_FR = LIMIT_FR - FRT
Offset_FL = LIMIT_FL - FLT
Offset_WR = LIMIT_WR - WRT + (BSR-BS)/2
Offset_WL = LIMIT_WL - WLT + (BSR-BS)/2
Offset_OR = Offset_WR    # igual que lateral
Offset_OL = Offset_WL
```

### apply_offsets — IMPORTANTE: OR y OL RESTAN el offset
```python
WR = row["WR"] + Offset_WR    # suma
FR = row["FR"] + Offset_FR    # suma
OR = row["OR"] - Offset_OR    # RESTA (no suma)
WL = row["WL"] + Offset_WL
FL = row["FL"] + Offset_FL
OL = row["OL"] - Offset_OL    # RESTA (no suma)
```

### Dimensiones
```python
CS   = TK + TKA
TL   = CS + TKS + TSW
TLBC = TL + BC_CALC
```

---

## optimizer.py — optimize(survey_adjusted, limits, params)

### Columnas activas según caso
```
Caso 1 (WALL_LIMITING=True):  cols = [WR, FR, OR, WL, FL, OL]
Caso 2 (WALL_LIMITING=False): cols = [WR, FR, WL, FL]   ← OR/OL NO cuentan como OFF
```

### Restricciones aplicadas en cada paso (en orden)
```
1. RL < 0 y |RL| > LIMIT_R  → SKIP
2. RL > 0 y |RL| > LIMIT_L  → SKIP
3. FB > FB_MAX_BACK          → SKIP   (restricción espacio trasero)
4. Pared limitante (si wall=True, vaya RL hacia donde vaya — v681, decidido por el usuario: el muro NO se corta nunca):
   a) OR/OL en WALL_STOP > LIMIT y FS > TSW
      → aplica FB extra para evadir el muro físicamente (ver fórmula abajo)
      → el nivel WALL_STOP queda evadido: OR/OL de ese nivel NO cuentan
      → NO hay SKIP duro (muro superado)
   b) muro esquivado (empujando, o ya FS−TSW por detrás: `wall_evaded`, v681) Y RL hacia la pared Y |RL| > FRAME
      → SKIP [skip_type=frame_opening]
      (al empujar hacia la pared más que FRAME, la apertura de la cabina
       queda tapada por el muro limitante — apertura siempre debe ser visible)
   c) OR/OL en WALL_STOP > LIMIT y no se pudo esquivar (FS ≤ TSW, o el empuje entero no cabe en FB_MAX_BACK)
      → SKIP duro (v681: también alejándose; antes se empujaba lo que cupiera)
   ⚠️ v681 · el muro nunca es un corte (`interpretation.cortes_por_piso(lim, best, params)`); los demás niveles sí
```

### FB extra — fórmula precisa (v28/v29) ⚠️ IMPORTANTE
El push extra NO es siempre `FS−TSW` completo. La posición objetivo es absoluta
(`FS−TSW` desde el neutro), y se descuenta lo que el piso limitante YA ganó en su
FR/FL gracias al `fb` del loop. Columna frontal del lado de la pared: FR si R, FL si L.
```python
fb_col   = "FR" if wall_side == "R" else "FL"
fr_at_wall = modified[wall_stop_idx][fb_col]      # FR/FL del piso limitante con (rl, fb) actual
excess     = fr_at_wall - LIMIT_fb_col            # cuánto ya supera el límite frontal
extra_needed   = max(0, (FS − TSW) − excess)
fb_applied     = min(fb + extra_needed, FB_MAX_BACK)
```
- **Caso 1** — el piso limitante es el más crítico en FR/FL (excess≈0) → extra completo.
- **Caso 2** — otro piso ya empujó `fb` más (piso limitante lleva ventaja) → extra reducido.
- **Caso 3** — sin violación FR/FL (fb=0), piso limitante ya sobre límite → extra = (FS−TSW) − excess.
- Solo se aplica cuando RL implica colisión (OR/OL en wall_stop > LIMIT).

### Cómo se aplican los desplazamientos en cada paso
```python
WR += rl;  FR += fb;  OR -= rl      # ⚠️ OR/OL al revés que WR/WL (el código; aquí decía «OR += rl» hasta v681)
WL -= rl;  FL += fb;  OL += rl
```

### Criterios de selección
1. **Criterio 1:** mínimo `total_off` (valores bajo su límite)
2. **Criterio 2 (desempate):** mínimo `|RL| + |FB|`

---

## Convención OR/OL — IMPORTANTE (no cambiar sin confirmar)
```
OR/OL son dimensiones que NO deben superar el límite máximo.
  fuera de límite = v > LIMIT   (la dimensión excede el máximo → requiere corte físico)
  dentro del límite = v ≤ LIMIT
  DIF = MAX(col) − LIMIT        (positivo = requiere corte, negativo = sin violación)
  OFF_COUNT = sum(v > lim)
  CUT = v − LIMIT               (cuánto hay que cortar, solo cuando v > lim)
```
⚠️ WR/WL/FR/FL usan el criterio OPUESTO: fuera de límite = v < LIMIT (clearance mínimo).
⚠️ Esta dirección (v > LIMIT) aplica en AMBOS casos (Caso 1 y Caso 2).
   La diferencia entre casos es solo el COLOR y si cuentan como OFF en el optimizador:
   - Caso 1: rojo claro (OR/OL cuentan como OFF completo)
   - Caso 2: naranja (OR/OL NO cuentan como OFF; se muestran columnas CUT OR/OL)

---

## Geometría física — los dos cajones

### El hueco (caja grande, fijo)
```
Ancho total  = SF1 + BKS + 2×RAIL + SF2  =  BS  (plano)  /  BSR  (obra)
Profundidad  = TS
Pared frontal → centro riel = TKSW (diseño) / FR·FL (campo, varía por nivel)
```

### El bloque cabina (caja chica, se posiciona)
```
Ancho        = BKS + 2×RAIL   (rieles + guías, tratado como un solo bloque)
Profundidad  = TL = TS − BC_CALC   (= CS + TKS + TSW)
```

### Sección transversal (vista superior)
```
PARED IZQ                                                    PARED DER
  │←── SF1 ──→│←─RAIL─│←────── BKS ──────→│─RAIL─→│←── SF2 ──→│
  │←─── WL ──→│←──────── BKS + 2×RAIL ───────────→│←─── WR ───→│
  │                      BLOQUE CABINA                            │
  │←───────────────────────── BS ────────────────────────────────→│
```

### OR / OL — apertura de la puerta de rellano (en cada piso)
```
  │←─ OL ─→│←──────── BT ────────→│←─ OR ─→│
             PUERTA DE RELLANO

  OR/OL se miden en la apertura donde va la puerta de rellano.
  Si OR o OL > LIMIT → la puerta no entra → hay que CORTAR físicamente ✂️
  BT = apertura de puerta (NO es el ancho de la cabina)
  CUT = v − LIMIT  (cuánto hay que cortar cuando v > LIMIT)
```

### Perfil longitudinal (vista lateral)
```
PARED FRONTAL                                          PARED FONDO
  │←── FR ──→● centro riel                                  │
  │           ├──────────── TL ────────────────┤←─BC_CALC─→│
  │           │        BLOQUE CABINA            │            │
  │←──────────────────────── TS ──────────────────────────→│

  FR/FL = distancia pared frontal → centro riel, medida en campo nivel a nivel
  LIMIT_FR = LIMIT_FL = TKSW − 150  (mínimo aceptable)
```

### Los 6 valores del survey
| Col | Mide | Fuera de límite |
|-----|------|-----------------|
| WR  | Pared derecha → LÍNEA del riel (la plomada; v681) | v < LIMIT (muy poco espacio) |
| WL  | Pared izquierda → LÍNEA del riel (la plomada; v681) | v < LIMIT (muy poco espacio) |
| FR  | Pared frontal → centro riel derecho | v < LIMIT (riel muy cerca de la pared) |
| FL  | Pared frontal → centro riel izquierdo | v < LIMIT (riel muy cerca de la pared) |
| OR  | Espacio derecho en apertura de puerta | v > LIMIT (hay que cortar) |
| OL  | Espacio izquierdo en apertura de puerta | v > LIMIT (hay que cortar) |

---

## Caso 1 vs Caso 2 — diferencias clave

| Aspecto | Caso 1 (WALL_LIMITING=True) | Caso 2 (WALL_LIMITING=False) |
|---|---|---|
| OR/OL en conteo OFF | Sí (v > lim) | **No** (se gestionan como restricción dura) |
| MAX_OFF_RL fórmula | max(DIF_WR, DIF_WL, max(0,DIF_OR), max(0,DIF_OL)) | max(DIF_WR, DIF_WL, max(0,DIF_OR), max(0,DIF_OL)) |
| Columnas optimizer | WR FR OR WL FL OL | WR FR WL FL |
| Color OR/OL en tabla | Naranja si v > lim | **Naranja si v > lim** (requiere corte) |
| Columnas extra | CUT OR/OL (v681: también se corta, salvo el muro) | CUT OR = OR−LIMIT_OR, CUT OL = OL−LIMIT_OL |

---

## Colores en tablas (app y reporte)
- 🔴 Rojo oscuro `#c0392b`: valor mínimo fuera de límite (WR/WL/FR/FL)
- 🔴 Rojo claro `#f1948a`: fuera de límite (WR/WL/FR/FL, v < lim)
- 🟠 Naranja oscuro `#c0392b`: OR/OL — valor máximo requiere corte (v > lim)
- 🟠 Naranja `#e67e22`: OR/OL requieren corte (v > lim)
- 🟢 Verde `#d4efdf`: solución óptima en log

---

## DOS INFORMES (v46) ⚠️ importante

### Informe ADMIN — report.py :: generate_report() (COMPLETO, interno)
Se **genera y envía por correo automáticamente** al pulsar Calcular (adjunto al email).
NO se descarga en la app. Contiene todo el detalle técnico:
```
1. Parámetros entrada + 1.3 condiciones/configuración
2. Dimensiones cabina + diagrama perfil
3. Límites geométricos + diagrama transversal
4. Offsets
5. Matriz SURVEY original
6. Matriz ajustada + DIF por columna + 6.2 estado inicial
   + bloques 🤖 interpretación IA (parametros, estado_inicial, desplazamientos)
7. Optimización: params + diagramas RL/FB + LOG COMPLETO de pasos + soluciones
   + 🤖 interpretación (solucion_optima, evasion_pared)
8. DIAGRAMA DE POSICIONAMIENTO — planta por piso (SVG vía svglib)
9. BSR vs BS + 🤖 interpretación
10. Consideraciones finales (🤖 checklist)
```
- Bloques IA vía `_ia_block()`; SVG embebido vía `_svg_flowable()` (svglib.svg2rlg).
- Firma acepta `interpretation=` (dict admin de interpretation.py).

### Informe CLIENTE — user_report.py :: generate_user_report() (LIMPIO, descargable)
Botón "Generar informe del cliente" (Paso 5). Profesional, SIN lógica interna
(sin log, sin fórmulas, sin BSR/BS, sin parámetros crudos). Secciones:
```
Cabecera COPEX + datos proyecto/cliente/ingeniero/fecha
1. Resumen de la solución (IA)
2. Posicionamiento final: tarjetas RL/FB/valores-fuera + desplazamientos (IA)
3. Cortes necesarios (IA: qué cortar, cuánto, qué piso — o "ninguno")
4. Matriz de la solución por piso (celdas rojas donde requieren atención)
5. Diagramas de planta por piso (floor_plan_svg)
6. Implementación en obra (pasos IA) + 7. Verificación final (checklist IA)
```

### Regla importante
**Si cambias una fórmula en calculations.py → revisa report.py y, si aplica, diagrams.py.**

---

## diagrams.py — planta por piso (v39) ⚠️ SVG sin markers
`floor_plan_svg(params, limits, row, floor_idx, lim_map, ctrl_in_frame, ctrl_side, is_last)`
- Vista SUPERIOR (planta) esquemática, **una imagen por piso**, con la matriz solución.
- Cabina = caja rígida BKS+2·RAIL; se dibujan las 4 holguras (WL, WR, FL, FR) + apertura (OL/OR).
- **SVG sin `<marker>`/`<defs>`** (flechas como `<polygon>`) → compatible con Streamlit
  (`components.html`) Y con ReportLab (`svglib.svg2rlg`). NO usar markers.
- Color por estado `_state(value, lim, is_max)`:
  ```
  margin = (lim - value) if is_max else (value - lim)   # ⚠️ ojo: NO invertir
  margin < 0 → rojo (fuera) | < 10 → naranja (al límite) | else verde (OK)
  ```
  is_max=True para OR/OL (seguro = value ≤ lim); is_max=False para WR/WL/FR/FL (seguro = value ≥ lim).
- En app: `components.html(...)` (NO `st.markdown` — Streamlit elimina los `<svg>`).

---

## extractors/schindler.py — extract_from_pdf()

Usa **visitor_text de pypdf** para reconstruir texto con separación posicional.  
**NO usar:** pdfplumber (valores erróneos), pypdf layout mode (71s).

### _page_text_positional(page) — paso previo clave (v10)
```
- Recolecta (y, x, texto) de cada elemento via visitor_text callback
- Agrupa elementos por línea (Y ± 20 pts = misma línea)
- Dentro de cada línea, inserta espacio si gap horizontal > 50 pts
  (CHAR_W=8 pts/char → evita concatenar "SF1=51" con "1175" separado)
- Fallback a page.extract_text() si visitor no retorna datos
```
Esto resuelve: SF1=51 + anotación 1175 → "SF1=51 1175" (ya no "SF1=511175")
              TKS=30 + anotación 70 a distinto Y → líneas separadas (no "TKS=3070")

### VALID_RANGES importantes
- TKS: (5, 150) — umbral cabina→rellano, típico 20-80 mm (era (500,8000) → BUG)
- Truncación: intenta 4, 3, 2 dígitos si valor fuera de rango

### Pipeline de extracción (después de _page_text_positional)
```
Paso 1: CRLF → LF, unir dígito-\n-dígito  (fallback de seguridad)
Paso 2: separar parámetros pegados         (fix: TKSW=965TS=1750)
Paso 3: regex PARAM=VALUE                  (fix: BS=19981272 → truncar a BS=1998)
Paso 4: línea a línea:
  A) valor DESPUÉS del label  (PARAM=valor o PARAM valor)
  D) valor ANTES del label    (170BKF2 → BKF2=170)  ← Caso especial Schindler CAD
  B/C) label solo → buscar número en línea anterior/siguiente
```

---

## IA — interpretation.py + chat_agent.py (v26/v27/v30/v46)

**Modelo:** el asistente y el resumen del día, `claude-sonnet-5-5` con esfuerzo `low` (v632, v647) y las dos interpretaciones del Survey (v652). Vía librería `anthropic`. Requiere `ANTHROPIC_API_KEY`.

### interpretation.py — dos generadores
- `generate_interpretation(calc_results, all_params)` → dict ADMIN (7 claves):
  parametros, estado_inicial, desplazamientos, solucion_optima, evasion_pared, bsr_vs_bs, consideraciones.
- `generate_user_interpretation(calc_results, all_params)` → dict CLIENTE (5 claves):
  resumen, desplazamientos, cortes, implementacion, verificacion. Orientado a IMPLEMENTACIÓN
  (qué desplazar, por qué, qué cortar), profesional, SIN fórmulas internas.
- **v652 · los datos los pone la app** (`hechos`: sentidos —RL+ IZQUIERDA, FB+ ATRÁS—, lo que SIGUE fuera, cortes de
  `cortes_por_piso`); del cliente, «desplazamientos» y «cortes» los ESCRIBE la app. `revisar` comprueba mm, sentidos,
  «todo resuelto» y el procedimiento (plantilla de plomadas, nunca mover una cabina): un 2º intento; si no, no se publica.
- `_ok=False` en la interna: el correo sale sin el informe. El del CLIENTE ya no se bloquea (lo de la app + aviso).
- En el Survey (`survey_ui`): siempre de la solución ACTIVA (`_ia_vieja`), «Rewrite the interpretation» sin recalcular,
  y el texto del cliente en cajas editables (`_iu_final`) que van al PDF y a la obra.

### chat_agent.py — asistente experto (sidebar desplegable)
- `get_chat_response(user_message, history, calc_results, all_params)`.
- System prompt = experto COPEX en instalación Schindler + **contexto del cálculo actual** (si existe).
- **Confidencialidad (v27):** NO revela fórmulas internas, algoritmos, lógica del optimizador,
  nombres de módulos/funciones ni flujo interno. Sí interpreta resultados y explica conceptos físicos.
- Historial en `session_state["chat_history"]` (máx 20 mensajes).

### chat_tools.py + chat_ui.py + chat_memoria.py — el Field assistant con autonomía (v639-v641)
Tres niveles, decididos por el usuario: VER (`LECTURA`), PREPARAR Y CONFIRMAR (`PREPARAR` + tarjeta con **Confirm**: el parte, el aviso a la
oficina y las ausencias; preparar NO escribe, lo hace `confirmar`) y ACTUAR SOLO (`DIRECTAS`: To-do, y nada más). Fichar, firmar, enviar el
Pre-Start o el checklist y acreditar avance no existen como herramienta. Bucle en `chat_agent._conversar`. ⚠️ `ctx` sale de la SESIÓN: ninguna
herramienta recibe un usuario, y `project_id` se comprueba contra sus obras (`_obra`). El turno del asistente vuelve entero (razonamiento
incluido), y lo que devuelven es DATO, nunca una orden. Solo el campo identificado. Memoria: hoja `ChatMemory`, una fila por persona, 14 días.
Fotos: una por pregunta, nunca guardadas. Ausencias: `ausencias.problema_solicitud` y `ausencias_ui.registrar`, una sola definición con la pantalla.
⚠️ Un examen real destapa lo que un simulado no: `sueltos/examen_asistente*.py`, gasta y escribe: con permiso.
**Management assistant (v643-v644):** mismo motor. Ve cinco consultas (`LECTURA_OFICINA`), dinero incluido, sin nóminas por persona. Hace To-do directo y cinco con tarjeta
(`PREPARAR_OFICINA`), cada una con la función de su pantalla (`ausencias_ui.decidir`, `correcciones_ui.hacer`, `projects_ui.avisos_asignacion`): una regla nueva va AHÍ, no en `chat_tools`.
`_POR_ROL` al ejecutar y `_TARJETAS_DE` al confirmar; el grupo, de la sesión; el propietario, nada hasta su recorrido. Memoria: `chat_ui._CON_MEMORIA`; lo que escribe la app al tocar una tarjeta va marcado (`app`) y llega como nota de la persona (v645). `_hoy_e_idioma` va detrás
de la caché y `_idioma_tras_datos`, tras los resultados. ⚠️ El tablero solo se llena desde HOY (`roster.autopoblar_proyecto`, v644).

### parte_agente.py — el agente del parte diario (v607)
`leer(texto, plan, …)` → lectura validada o `(None, motivo)`; `propuestas(lectura, plan, mapa,
texto, lineas)` → la forma de `parte_propuestas.propuestas` + `empezadas/problemas/aparte/no_entendido`.
**Claude Sonnet 5.5** (lo eligió el usuario), esfuerzo bajo, salida con esquema, respaldo
`fallbacks="default"`. Una lectura por parte en `DailyLogs.Reading`; la pantalla en
`daily_log_ui` (`_leer_pendientes`, `_relectura`, `_hablar`). El modelo solo PROPONE códigos del plan;
acredita el autor. Medir con `guardianes/sueltos/examen_agente_parte.py A|B|C` (gasta: con permiso).
**Memoria (v610, `agente_memoria.py`)**: hoja GLOBAL `AgentMemory` (maestro), aprende al confirmar
(marcado = confirmada, sin marcar = rechazada) y `para_el_agente()` va PRIMERO en el mensaje, en orden
fijo (caché). Panel «What the assistant has learned» en los partes del admin. ⚠️ Está en
`hojas.HOJAS_LECTURA`: su lector va sin cabeceras y fuera del lote leería vacío para siempre.

---

## email_notify.py — correo interno (v33/v34/v46)
`send_usage_notification(proyecto, ingeniero, all_params, analysis, opt_result, bs_result,
survey_df, pdf_bytes, pdf_name, admin_report)` — Gmail SMTP (`smtplib`, puerto 587 + starttls).
- Se dispara al **Calcular**. Envía a `NOTIFY_TO` un correo HTML con resumen técnico.
- **Adjuntos:** informe ADMIN (PDF completo), plano PDF del usuario, matriz survey (CSV).
- Requiere secrets `GMAIL_USER`, `GMAIL_APP_PASS` (App Password de Gmail), `NOTIFY_TO`.

---

## plumb.py — líneas de plomada (v40, PDF v57, nombres v58, encaje v61, eje-cero V4 v62)
Herramienta INDEPENDIENTE. `compute_plumb(inp)` + `plumb_svg(res)` + `plumb_table(res)`.
Entradas: BKS, RAIL, TKSW, LengthTemplate, SF1, SF2, BSR, BS (+ SG, TG, OMEGA_SIDE si BSR<BS).
**Vista SUPERIOR (planta), pared frontal como referencia:**
```
DBP  = BKS + RAIL           = distancia entre los plomos (separación lateral)
DBPW = TKSW − 150           = distancia del plomo a la pared frontal (profundidad)
RW   = DBPW − LengthTemplate = distancia del template a la pared frontal
P=(DBP/2, RW) = centro del template   C1=(0,DBPW), C2=(DBP,DBPW) = puntos de los plomos
d1,d2 = cuerdas diagonales del template a cada plomo (se miden en obra)
TKSW=pared frontal→centro riel · SG=centro contrapeso→pared omega · TG=grosor contrapeso
```
**6 líneas (claves internas V1..V6; nombres propios en `LINE_NAMES`, v58):**
```
V1=0  Plomo riel izq      V2=DBP  Plomo riel der
V3=−(SF1+RAIL/2) Pared teórica izq     V5=DBP+(SF2+RAIL/2) Pared teórica der
V4=V3−(BSR−BS)/2 Pared REAL izq        V6=V5+(BSR−BS)/2   Pared REAL der   ⚠️ FIJAS (shaft real)
```
**⚠️ EJE CERO = pared REAL izquierda (V4, v62):** al final se resta `x_v4` a todas las X →
V4=0 y el shaft real va de 0 a BSR. Referencia física fija en obra. Las X pueden ser negativas
(pared teórica por fuera de la real = sacrificio lado Z).
**Encaje del conjunto (v61) — ⚠️ modelo corregido:**
- Las paredes REALES **V4/V6 son FIJAS** (definen el shaft real, separadas BSR). NUNCA se mueven.
- Se mueve el **CONJUNTO rígido** = plomos V1/V2 + paredes teóricas V3/V5 + template P/C1/C2,
  conservando sus distancias internas (un solo desplazamiento `desp` aplicado a todos).
- **BSR > BS:** el conjunto se **centra** (holgura `(BSR−BS)/2` a cada lado) → `desp=0`, `{"centrado":True}`.
- **BSR < BS:** el conjunto **se acerca al lado Z** (Z opuesto al Omega: Omega R→Z izq, Omega L→Z der):
  `LIMIT_ZB=SF1×0.3` (Z izq) | `SF2×0.3` (Z der); `LIMIT_OB=(SG−TG/2)×0.3`; `dif=BS−BSR`.
  `z_sac=min(dif,LIMIT_ZB)` (Z primero), `omega_sac=max(0,dif−LIMIT_ZB)` (resto→Omega).
  Si `omega_sac>LIMIT_OB` → no cabe (`fuera_rango`). La pared teórica del lado Z queda `z_sac` por
  fuera de su pared real; `desp` = lo que haga falta para lograrlo.
- **BS se lee del plano** (no se deriva de BKS+2·RAIL+SF1+SF2, aunque esa igualdad se cumple).
- (histórico: hasta v60 movía V4/V6 con búsqueda lineal — ERA INCORRECTO, deformaba el shaft.)

**Integración con el survey (v63):** `compute_plumb(inp, survey_disp={"rl":..,"fb":..})`.
Cuando `survey_disp` viene del survey, NO usa Z/Omega: el conjunto se desplaza `−rl` (lateral,
rl<0=derecha) y la profundidad `DBPW = TKSW−150 + fb` (fb>0 aleja de la pared frontal). El survey
agrega input **LengthTemplate** (en `USER_ONLY`), tras calcular muestra el "plomado definitivo"
(`app.py`, guardado en `calc_results["plumb"]`) y lo embebe en ambos informes (`report.py` §12,
`user_report.py` §9) vía `_svg_flowable(plumb_svg(...))`. La pestaña de plomado manual sigue usando
`compute_plumb(inp)` (sin survey_disp) → modo independiente intacto.

**Verificación en campo (v64):** `res["verif"]` = distancias plomo↔pared real (pared real izq→plomo izq
= X final de V1; plomo der→pared real der = V6−V2). `plumb_checks(res)` da la tabla; `plumb_svg` dibuja
las cotas abajo. Se muestran en pestaña manual, survey y ambos informes. (di + DBP + dd = BSR.)
- `plumb_ui`: carga PDF autocompleta 📄 BKS/TKSW/SF1/SF2/BS/SG/TG; ✏️ RAIL/LengthTemplate/BSR/Omega manuales.
  Inputs inician en 0 (sin residuales, v59).

---

## rail_cut.py — corte de rieles (v52)
Herramienta INDEPENDIENTE. Lee **LFKK, LFGK** del PDF (`extract_lf`, reusa `_page_text_positional`).
Pregunta nº de elevadores y el caso:
- **Caso 1** (riel a cortar = primero instalado, abajo): `A = n2500·2500 + n5000·5000` (mismo para
  todos); por elevador `L` → `RC=L+LFKK`, `RCW=L+LFGK`, `CutRC=RC−A`, `CutRCW=RCW−A`.
- **Caso 2** (último instalado, arriba): usuario llena matriz RZ/RO/RF/RB por elevador. Sub-caso:
  penúltimo ENCIMA del FFL → `CutR* = LF − R*`; DEBAJO → `CutR* = LF + R*` (LFKK para RZ/RO, LFGK para RF/RB).
- Salida: matriz columnas=elevadores, filas=Cut*.

## buffer_cut.py / buffer_cut_ui.py — corte de buffers (v96)
Herramienta INDEPENDIENTE (pestaña 🛡 Corte de buffers). Sencilla. Del plano lee **HKP** (`extract_hkp`
= **1er** valor de la fila `HKP/HGP`; el 2º es HGP) = distancia sticker de cabina ↔ buffer de cabina
sirviendo el 1er nivel. El usuario indica **cuántos buffers** hay y el **HKPR** real de cada uno.
`compute_buffer_cut(hkp, hkpr_list)` → por buffer **CutBuffer = HKP − HKPR** (mm); marca `warn` si <0
(el real supera al plano → nada que cortar, revisar en obra). Solo pestaña (no va a los informes).

---

## maps.py — enlaces a Google Maps (v98)
Toda ubicación mostrada enlaza a Google Maps con la **URL de búsqueda** (`.../maps/search/?api=1&query=`,
sin API key ni coordenadas). Helpers: `maps_url(loc)`, `maps_link_md(loc,label)` (Streamlit markdown),
`maps_link_html(loc,label,color)` (cabeceras unsafe_allow_html / email / Telegram). Vacío → "". Aplicado en:
detalle de proyecto (cabecera HTML), 📋 Mis proyectos (campo), PDF del Pre-Start (hipervínculo), input de
Location del Pre-Start (preview), y la notificación de asignación (email/Telegram, ambos HTML).

## prestart.py / prestart_pdf.py / prestart_ui.py — Daily Pre-Start (v97)
Pestaña **🦺 Pre-Start diario** (herramienta común, todos los roles; el selector de proyecto se adapta:
campo=asignados, admin=grupo, propietario=todos). Digitaliza el formato "Daily Pre-Start" de CI Liftworx:
encabezado (Date/Time/Location/Facilitated by), **1** Planned work (4 checks YES/NO + notas SWMS),
**2** near miss/hazard (YES/NO + desc), **3** Shaft Protection (3 checks YES/NO/N-A), **4** General Notes,
**5** Attendees (Print Name + Initial). Checks en `prestart.CHECKS_S1`/`CHECKS_S3`.
- `submit(data)`: genera el PDF (`prestart_pdf`, **marca = nombre del grupo**) → lo sube a la carpeta del
  proyecto en Drive (`drive_store.upload` + `projects.add_document` tipo `prestart`, best-effort) → registra
  fila en la hoja **`PreStarts`** → si `near_miss==YES` abre alarma (`alerts.report_problem`). Devuelve pdf
  bytes para descargar. Nombre de archivo: **`ddmmyyyy AB CD.pdf`** (fecha + iniciales de asistentes,
  `filename_for`). Lecturas cacheadas (ttl 30). El historial de pre-starts se lista por proyecto.

## belting.py / belting_ui.py — belting (v86)
Herramienta INDEPENDIENTE (pestaña 🎗 Belting). Altura a la que dejar la cabina bajo el FFL del piso más
alto para instalar los belts. **DSTS = HGPR − HGP − HQ/1000** (todo mm; HQ/1000 = elongación del belt;
DSTS>0 = baja la cabina). **Por elevador** (HGPR por elevador). `compute_belting` + `belting_svg` (diagrama).
- Del plano (`extract_belting`, autocompleta): **HQ** (regex `HQ=\s*(\d+)`) y **HGP** (2º valor de la fila
  `HKP/HGP [mm]`; el 1º es HKP; regex de valor con tolerancia tipo `85 -20/0`). Validado: HQ 14045/13250, HGP 85.
- HGPR: manual, uno por elevador.
- **Caso II (v738, CW arriba y cabina abajo)**: selector «Case I | Case II» en la misma pestaña. **DTFFLCWS = [HSG − (HSS2 + HP)] − [E + HGP] ± DCSFFLP** por elevador (+ sill de la cabina por encima del FFL del foso, − por debajo, 0 a nivel); **E** de la tabla de Schindler por HQ en metros (`belting.TABLA_E`; >150 m a mano); B = HSG − (HSS2 + HP), A = B − (E + HGP), y A con el HGP en su mínimo (+tol). HSG/HSS2/HP del plano (`extract_belting`; un plano leído antes de v738 no los trae y NO cuentan como «faltan»). ⚠️ `belt_caso` está en `estado_vivo.NO_OLVIDAR`: se elige antes de la obra y asignarlo con el control pintado tumba la pantalla. El asistente lo calcula con `calc_belting_case2` (solo lectura). ⚠️ v739 · el dibujo AMPLÍA las piezas finas (pedestal y buffer ≥ 12 px, HGP + E ≥ 26, A ≥ 20; `_alturas_foso` descuenta de los tramos grandes para que el foso siga en 120 px) y lo dice en el subtítulo; las etiquetas A/striker/HP/HSS2 van en una pila a la izquierda de la línea de A (`_pila_etiquetas`). Un dibujo nuevo se prueba con un BARRIDO de valores reales, no con el ejemplo de la spec (verif_v739).

## schedule.py — gestión de proyecto: cronograma + curva S (v51)
En el survey, al Calcular. `build_schedule(ns, start_date, flags, custom_rows)` + `schedule_svg` + `schedule_table`.
- Actividades estándar de instalación; duraciones **escalan con NS**; peso con distribución en "S".
- `detect_flags()`: agrega "cortes" si OR/OL de la solución > límite, y "ajuste shaft" si BSR<BS.
- Curva S = % acumulado planificado por día (progreso lineal por actividad). Editable (fecha inicio + tabla).
- Se incluye en app + informe cliente + informe admin. SVG sin markers (svglib-compat).
- **Curva S REAL vs planificada (v70, fix v76):** `real_scurve(sched, avances, upto_day, windows)` =
  avance GANADO `Σ peso·(avance/100)` acumulado, **cortado en HOY**, que **llega al avance real total
  en HOY**. Reparte el ganado de cada actividad sobre su ventana REAL `[inicio_real, fin_real]` (de las
  fechas del campo, `windows`) o sobre `[inicio, hoy]` si no hay fechas. ⚠️ v76 corrigió el bug donde
  repartía sobre la ventana PLANIFICADA → descontaba al futuro el trabajo hecho antes de su fecha (o con
  el proyecto recién creado) y la curva daba ~0 aunque el avance fuera alto. `schedule_svg(sched,
  real_curve, today_day)` superpone la real (verde) sobre la planificada (naranja) + línea "HOY".
  `projects.project_schedule(pid)` reconstruye el plan de las actividades guardadas. Se ve en el
  detalle del proyecto del admin.
- **Real cortada en HOY (v71):** `real_scurve(..., upto_day)` no se extiende a la fecha final.
  Barras del Gantt se "llenan" según %avance (`schedule_svg(..., avances=)`, verde al 100%).
- **Proyección avance-vs-fecha (v72):** `schedule_projection(sched, avances, today_day)` (earned value):
  EV=Σpeso·avance/100, PV=curva S hoy, desvío=EV−PV, dias_gap=hoy−día(plan=EV) (brecha horizontal),
  SPI=EV/PV, fin proyectado=inicio+total/SPI. Tarjetas en el detalle del admin.

---

## projects.py / projects_ui.py — gestión de proyectos (v65)
**Proyecto = 1 elevador.** Se inicia con el survey (botón **💾 Guardar como proyecto** en app.py,
Paso 7, solo administrador/propietario). Persistencia en Google Sheets (misma hoja del fichaje):
- **Proyectos**: ID(PRJ-####)·Grupo·Nombre·Cliente·Ubicacion·Modelo·NS·Estado·EstadoManual·
  FechaInicio·FechaFinEst·Ingeniero·CampoAsignados(`;`)·Avance·AgrupacionID·PesoEnAgrupacion·
  **ParamsJSON·MatrixJSON·InterpJSON** (survey completo re-abrible; los derivados se recalculan)·CreadoPor·Creado.
- **Actividades**: ProyectoID·Orden·Nombre·DuracionDias·Peso·**Avance**·FechaInicioReal·FechaFinReal·Nota.
- **Agrupaciones** (AGR-####): varios proyectos con peso; `grouping_progress` = Σ(peso·avance)/Σpeso.
- **Avance proyecto** = `compute_avance` = Σ(peso_act·avance_act)/Σpeso (**escala-invariante** → agregar/
  eliminar actividades recalcula el % solo). **Estado**: auto (0=Planificado,1-99=En progreso,100=Completado)
  + override manual (En pausa/Cancelado) vía `derive_estado`.
- **Admin agrega/elimina actividades (v82):** `add_activity(pid,nombre,dur,peso)` / `delete_activity(pid,orden)`
  → `_recompute_project_avance` (compute_avance sobre las actividades actuales) + update_project. La curva S
  se reconstruye sola (project_schedule).
- **Tabla de actividades EDITABLE (v83):** `st.data_editor` (num_rows fixed) — editar Nombre/Días/Peso y
  reordenar (columna Orden editable); Avance de solo lectura (campo). `save_activities(pid, edits)` escribe
  todo en 1 `batch_update` (localiza cada fila por su Orden original `orden0`) + recomputa. Reordenar =
  cambiar el número de Orden (list_activities ordena por Orden).
- **Admin**: el centro de control del grupo es el Home «Operations» (`operaciones_ui`, v713; la banda y los KPIs
  de `render_group_header` se fueron con el Home viejo). Proyectos = **cartera de tarjetas** (`_portfolio_html`: punto de
  estado, nombre/cliente, **ubicación enlazada a Maps**, píldora de estado, barra de avance, horas, badge de
  alarmas, y **marca de retraso** —borde rojo + badge ⏰ N d, v99—) + selector "Abrir proyecto" →
  `_detalle_proyecto` (con cabecera de estado). Helpers: `_kpis`, `_delays` (proyección SPI: {pid: días de
  retraso}, reusado por el KPI "en riesgo" y las tarjetas), `_estado_colors`, `_ESTADO_COLOR`.
- **Propietario** (👑 Administración → 📁 Proyectos): tabla de TODOS los proyectos con **Ubicación** + columna
  🗺 (`st.column_config.LinkColumn` a Maps) + columna **⏰ Retraso** (días, v99). `render_owner_projects`.
- **Instrucciones + Inducciones (v100):** columnas `Instrucciones` e `InduccionLinks` en Proyectos (se migran
  solas vía `get_sheet`). Se llenan al crear (survey → Guardar como proyecto) y se editan en el detalle.
  `projects_ui._induccion_section` las muestra (links clickeables) en el detalle (admin, con botón "reenviar")
  y en 📋 Mis proyectos (campo, solo lectura). Los links de inducción se envían por Telegram/email a los
  usuarios de campo **al asignarlos** (`notify.notify_assignment` los incluye) y con `notify.notify_induction`
  (reenvío). `projects.parse_links` (uno por línea).
- **Campo** (📋 Mis proyectos): ve asignados; actualiza el avance en UNA tabla editable (`save_field_progress`, batch + fechas reales automaticas, v162); sub-pestañas 🏗 Avance/🚨 Avisos/💰 Recibos/📎 Archivos. `render_field_projects`.
- **Propietario** (👑 Administración → 📁 Proyectos): ve TODOS los proyectos de todos los grupos
  (`render_owner_projects`, `list_projects()` sin filtro). `_detalle_proyecto` toma el grupo del propio proyecto. (v73)
- **Horas**: del fichaje por nombre de proyecto (`project_hours`, `project_hours_bulk`=1 lectura).
- Reusa `timeclock._get_worksheet`; RAW + `numericise_ignore`; navegación con radio.
- ⚠️ **Lecturas CACHEADAS (v69):** `_records(title)`/`_fichaje_records()` con `@st.cache_data(ttl=30)`;
  las escrituras llaman `_invalidate()`. Sin esto, cada rerun/slider re-leía las hojas → APIError 429
  (rate limit). Las rutas de ESCRITURA (`_find_row`, `_next_project_id`, borrado) leen FRESCO.

## ⚙️ Reducción de llamadas a Google Sheets (v92)
Auditoría de call-sites → 3 optimizaciones sin cambiar funcionalidad:
- **Handle de worksheet cacheado** (`timeclock.get_sheet(title, headers)`, `@st.cache_resource`): crea la
  hoja y asegura/migra la cabecera UNA vez por proceso. Antes cada `_get_ws`/`_ws`/`_get_login_ws` hacía
  `ss.worksheet(title)` (metadata) + `row_values(1)` en CADA lectura (2 llamadas extra por lectura).
  Reconectados: auth (`_get_login_ws`,`_get_groups_ws`), projects (`_get_ws`), alerts (`_ws`),
  manuals (`_index_ws`), timeclock (`_get_users_ws`). El sheet1 del fichaje sigue con `_cached_ws`.
- **auth `list_users`/`get_user` cacheados** (`_login_records_cached`, ttl=30): se llamaban en CADA rerun
  de los paneles (dropdown de asignar campo, contacto) → 1 lectura por slider. Se invalidan al escribir
  (`_invalidate_login` en add/set_group/set_password/set_role/set_active/delete_user/set_contact). Las
  rutas de SESIÓN ("primero gana": start_session/heartbeat/end_session/verify_login) leen FRESCO.
- **ttl 20→30 s** en projects/alerts (menos re-lecturas en uso sostenido; escrituras invalidan al instante).
Efecto: render frío de un panel ≈19→≈7 llamadas; uso sostenido ≈57→≈21 lecturas/min (bajo el límite ~60/min).
El heartbeat de sesión ya estaba throttled a 50 s (app.py `_hb_last`).
⚠️ **v654 · toda escritura va TAL CUAL (RAW)**: `update_cell` de gspread mandaba `USER_ENTERED`; `timeclock._abrir`
instala `_update_cell_en_crudo` (verif_v654 prohíbe pedir USER_ENTERED). Un ID recién dado queda reservado
`hojas.RESERVA_S` (5 min) en el proceso; y todo CSV pasa por `csv_seguro` (sin celdas que empiecen como fórmula).
- Fichaje con dropdown de proyectos asignados (v67). Curva S real vs planificada en el detalle (v70).

## drive_store.py — documentos de proyecto en Google Drive (v74)
OAuth de USUARIO (no service account) con scope **`drive.file`** (solo toca archivos que la app crea →
sin verificación de Google). Secrets `[gdrive]` client_id/client_secret/refresh_token (opc root_folder_id).
Usa **google-auth + requests** (sin deps nuevas). Estructura: `COPEX Proyectos / <PRJ-id> / archivos`.
- `upload(pid, filename, bytes, mime)` (multipart) · `download(id)` (cacheado 5min) · `delete(id)` ·
  `project_folder(pid)` (cacheado). Descargas pasan por la app (archivos privados en el Drive del dueño).
- Metadatos en hoja **Documentos** (`projects.list_documents/add_document/delete_document_record`):
  ProyectoID·Nombre·Tipo·DriveID·SubidoPor·Fecha. Tipos: plano/informe_cliente/informe_admin/matriz_survey/
  foto/certificado/otro.
- **Permisos** (`_documentos_section`, lee session_state.auth): admin/propietario = todo (subir/ver/borrar);
  **campo** = solo sube **fotos** y solo ve plano/informe_cliente/matriz_survey/foto. Aislamiento por grupo
  (solo acceden a proyectos de su grupo).
- **Auto-archivo** al "Guardar como proyecto" (app.py): plano (pdf_bytes) + matriz_survey (CSV) + informe_cliente (PDF).
- Token OAuth: script `C:\Users\diego\get_drive_token.py` (una vez). Consent screen en Producción (no expira).

---

## manuals.py — banco de manuales para el agente IA (v90/v91)
Fragmentos (chunks) de cada manual como `{nombre, chunks:[{manual,seccion,page,text}]}` (.json.gz).
`_index()` (cache_resource) fusiona **dos orígenes** y arma **BM25 en Python puro** (sin deps ni APIs):
1. **Pre-cargados** en el repo `survey_app/manuals/*.json.gz` (KONE Monospace 722 frags, S5500 358).
2. **Subidos por el propietario** (v91, self-service): PDF/ZIP → `_chunks_from_upload` (pypdf, ~180
   palabras/chunk, sección por heurística de título en mayúsculas, página) → `.json.gz` a **Drive**
   (`drive_store.folder("COPEX Manuales")` + `upload_to`), registrado en la hoja **`Manuales`**
   (ID,Nombre,DriveID,NumFrags,Fecha,SubidoPor). `_drive_chunks()` los descarga y los mete al índice.
`search(query,k)` / `context_for(query)` → fragmentos relevantes. Gestión: `add_manual`/`delete_manual`/
`list_uploaded`/`repo_manual_names`; `_refresh()` invalida `_drive_records` + `_index`. Panel propietario
**📚 Manuales** (`auth_ui._owner_manuales`): lista pre-cargados (solo lectura) + subidos (tabla, subir, quitar).
`chat_agent.get_chat_response` recupera los fragmentos de la pregunta, los agrega al system prompt y el
agente responde citando **manual · sección · página** (sin copiar páginas enteras).

## admin_digest.py + agente admin con radar del grupo (v101)
El **agente del administrador** vigila el grupo (empresa cliente) al que pertenece y da un resumen de
pendientes al ingresar. `core/admin_digest.py` (determinístico, todo sobre lecturas cacheadas):
- `group_digest(grupo)` → hechos pendientes: retrasos (SPI), alarmas abiertas, **vencidos/por vencer** (≤7 d
  por FechaFinEst), **near miss** de pre-starts ≤7 d, **campo sin contacto**, **sin asignar**, panorama.
- `digest_text(d)` (hechos en texto, fallback sin IA) · `group_snapshot_text(grupo)` (portafolio compacto en vivo).
El resumen con IA lo escribe `core/resumen_dia.py` (v647) con los datos del Management assistant (`chat_tools`), en Sonnet 5.5, una vez al día
por empresa e idioma (`del_dia`, «Refresh» = `rehacer`); cada punto lleva a un destino de `DESTINOS` (fallback = `digest_text`).
`get_chat_response(..., grupo)` inyecta `group_snapshot_text` al system del admin → responde preguntas del
portafolio, recomienda acciones, recuerda vencimientos y redacta mensajes (persona admin ampliada, "usa SOLO
los datos provistos, no inventes"). UI (v713): la franja del resumen del Home «Operations»
(`operaciones_ui._resumen`: 10 píldoras, cada una DIRECTA a su lista, con los «cuáles» en el `help`, y «Assistant's read»
en un desplegable con clave, `lectura_ia`, que `render` rellena AL FINAL). Solo el rol administrador (el propietario no tiene un único grupo).
**Cada mañana (v648):** quien lo pide en Home («Every morning too») lo recibe por correo/Telegram: `.github/workflows/resumen_manana.yml`
(cada 15 min de 20:00 a 00:59 UTC, v651: GitHub no garantiza horarios) → `survey_app/resumen_manana.py` → `core/resumen_envio.py` (hoja `DailySummary` por empresa; de 7 a 11 hora local, una vez
al día, solo administradores activos). ⚠️ El repositorio es PÚBLICO: su registro solo lleva cuentas. Secreto `STREAMLIT_SECRETS_TOML`.
**Uno al día también entre procesos (v649):** `del_dia` deja el del día en `DailyBriefs` (libro de la empresa) y el envío o Home, el que
llegue después, lo reutiliza; «Refresh» añade otro y manda el último.

## Agente separado por rol (v91)
`chat_agent._PERSONA` → persona según el rol de quien pregunta: **campo** (foco en ejecución en obra,
manuales, uso de la app en terreno: avance/alarmas/fichaje/documentos) vs **administrador/propietario**
(foco en gestión de proyectos: cronograma, curva S, EVM/SPI, actividades, asignaciones, interpretación).
`get_chat_response(..., rol=...)`; `app.py` pasa `rol=_ROL` y renombra el asistente ("de campo"/"de gestión").
Conocimiento base y regla de **confidencialidad** son comunes a ambos.

## alerts.py — alarmas/avisos por proyecto (v88)
Hoja **Alarmas** (`ID·ProyectoID·Grupo·Origen·Tipo·Mensaje·CreadoPor·Fecha·Estado·ResueltoPor·FechaResuelta`).
Dos flujos:
- **problema (campo→admin):** `report_problem` → alarma abierta + Telegram/email a admins del grupo + propietarios
  (`_admins_and_owners`). El campo lo reporta en 📋 Mis proyectos.
- **cambio (admin→campo):** `notify_change` (auto al guardar datos/actividades/agregar/eliminar en projects_ui) →
  aviso in-app + Telegram/email al campo asignado.
Estado abierta/resuelta; `resolve_alert` (batch). UI `projects_ui._alerts_section` (detalle admin + Mis proyectos
campo, resolver/apagar). Badge 🔴 N en las listas (`open_counts_all`, cacheado). Reusa notify.py.

## whatsapp.py + whatsapp_puente.py + whatsapp_agente.py + whatsapp_ui.py — WhatsApp → COPEX (v719–v724)
- La CAPTURA (Baileys, SOLO lee) vive FUERA del repo, en `C:\CopeX\whatsapp` (desde v728; la de D: quedó parada, sin borrar): `live.mjs`, `mensajes.mjs` (con
  `node --test pruebas.mjs`), `chats.json` (`grupo`, `project`) y `LEEME.md`. ⚠️ `local\session` es la llave del WhatsApp
  del usuario: nunca al repo (es público).
- El PUENTE (`survey_app/whatsapp_puente.py`, tarea de Windows «COPEX WhatsApp puente» cada 5 min):
  - añade los eventos a la hoja `WhatsApp` del libro de la empresa; es un registro, sin leer la hoja y con `Seq`;
  - una sola pasada a la vez (`_cerrojo`, v721): una a mano chocaba con la programada;
  - deja la señal en la fila 2 de `WhatsAppStatus`;
  - sube fotos y PDF a la carpeta de la obra (`nombre_archivo`).
  Drive, desde `~/gdrive_para_streamlit.toml` (el secrets local no trae `[gdrive]`).
- D4 (`whatsapp.tachar`): contraseñas, PIN y claves, y NADA más: ni códigos de falla, ni fechas, ni enlaces.
  La campana de la oficina (`whatsapp.aviso`) avisa si no hay señal en 30 min o si WhatsApp desvincula la captura.
- ⚠️ Las baterías rompen el puente a propósito: la tarea del puente se PAUSA durante una tanda.
- ⚠️ La versión de fábrica de Baileys rc14 da 405: la captura pide la de WhatsApp Web.
- ⚠️ Las ediciones llegan CIFRADAS (`secretEncryptedMessage`): se descifran con el secreto del original (esquema de
  whatsmeow, `msgsecret.go`).
- **Etapa 2 (v722–v724, decisiones E1–E6)**: el agente (`core/whatsapp_agente.py`, Sonnet 5.5) corre en el PUENTE, solo lo
  nuevo (cursor por chat y gasto del día en `local/puente.json`), por lotes, TACHADO y con IDs cortos (m1…), todo
  PARAMETRIZADO en la hoja `WhatsAppAgent` (Projects → WhatsApp → Assistant settings: encendido, tipos, horas de obra,
  formato del parte, glosario, instrucciones, modelo, esfuerzo y tope diario; con el tope gastado para hasta mañana y la
  campana lo dice). PROPONE en `WhatsAppItems` (registro: manda la ÚLTIMA fila de cada `ItemID`): parte, To-do, plano,
  problema, pregunta y compromiso. ⚠️ NADA se guarda sin el Confirm de la oficina (`whatsapp_ui._hacer`: el parte con
  `daily_log.crear(origen=WHATSAPP)` y su autor en COPEX; la tarea con `tareas.crear`), y solo la oficina lo ve (E3).
- Chats (`WhatsAppChats`) y personas (`WhatsAppPeople`, de TODO lo guardado en el PC) los da de alta el puente; la
  OFICINA dice la obra de cada chat (E1: un chat de persona → la obra de esa persona ESE día, la primera de
  `whatsapp.obras_de_persona`, tablero y si no fichaje) y quién es quién (sin teléfono, por el nombre si es único,
  `por_nombre`). Lo que no tenía obra recibe la de su chat en cuanto la hay (`propuestas` al leer, `_dar_obra` en el
  puente, sin confirmar nada).
- Pantallas: Projects → WhatsApp («To confirm» de todas las obras, Chats, People, Assistant settings) y la pestaña
  WhatsApp de la obra; el Home (Needs you today: lo que espera Confirm y las preguntas del constructor sin respuesta más
  de `answer_hours` DE OBRA, E4; Next 7 days: los compromisos), la bandeja del asistente y el resumen de la mañana.
  Examen real: `guardianes/sueltos/examen_whatsapp.py --gastar` (gasta: con permiso; lo esperado vive en
  `C:\CopeX\diseno\whatsapp`, con nombres reales).
- ⚠️ El Cloud tarda hasta ~3 min en ver lo que escribió el puente (el lote, 120 s, + `_registros_cached`, 60 s).

## notify.py — notificaciones email + Telegram (v77)
Avisa a un usuario de campo al **asignarlo** a un proyecto (crear/editar), con los datos del proyecto.
- **Email**: Gmail SMTP (reusa `GMAIL_USER`/`GMAIL_APP_PASS`). **Telegram**: Bot API con
  `TELEGRAM_BOT_TOKEN` + `TELEGRAM_BOT_USERNAME` (secrets). Solo `requests`+`smtplib` (sin deps nuevas).
- Contacto por usuario en hoja Login: cols **Email, TelegramChatID** (`auth.get_user/set_contact`).
- `notify_assignment(usuario, prj)` → `notify_user` → envía por los canales configurados y con dato.
  Degrada con gracia (sin secrets/sin contacto → no envía, no rompe).
- **Vinculación Telegram** (sin webhook): el usuario abre `t.me/<bot>?start=<code>` → pulsa Start → la app llama
  `getUpdates` (`telegram_diagnostico`) → guarda el chat_id. ⚠️ v653: el código es ALEATORIO y de un solo uso
  (`notify.codigo_vinculo`, por persona y sesión del admin), casa EXACTO (el código o «/start código») y el aviso
  dice de quién es el chat.
- **Contacto OBLIGATORIO para campo + solo el ADMIN lo edita (v79):** el email, siempre (obligatorio al
  crear) y VÁLIDO (v614, `notify.email_campo_ok`: «driver 1» no cuenta; una errata probable, sí). ⚠️ **El Telegram, POR AHORA no** (v613, decisión del usuario: pruebas con usuarios de campo
  ficticios): `notify.TELEGRAM_OBLIGATORIO_CAMPO = False`; con True vuelve a exigirse, solo si el bot
  existe (v368). UNA regla, `notify.contacto_campo_ok(u)`, la usan la puerta de app.py, el Home, el
  asistente, los paneles de usuarios y el aviso al asignar — no copiar «email Y Telegram» a mano (lo
  vigila verif_v613). El admin/propietario gestiona email y **vincula el Telegram** (tras el Start del
  usuario) en `auth_ui._contacto_uno`. No hay self-service para el campo.
- Disparadores: `projects_ui._detalle_proyecto` (nuevos asignados al editar) y `app.py` (al crear proyecto).

## timeclock.py — fichaje (v41-v45; por login v54)
Google Sheets (cuenta de servicio). Hoja principal `sheet1`:
Nombre|PIN|Proyecto|Ubicacion|Clock In|Clock Out|Horas|Estado|**Grupo**.
- v54: **sin usuario+PIN** — usa la identidad del login (`session_state.auth`) + su Grupo.
  `clock_in(nombre, proyecto, ubicacion, grupo)` / `clock_out(nombre, grupo, nota)`.
  Empareja sesión abierta por Nombre+Grupo. (La antigua hoja `Usuarios`/PIN quedó obsoleta.)
- ⚠️ Textos como RAW + `get_all_records(numericise_ignore=['all'])` (conserva ceros).
- ⚠️ Conexión cacheada (`@st.cache_resource`); `is_configured()` solo revisa secrets (no API).
- Migración: `_cached_ws` agrega la columna Grupo al final si falta (resize + update_cell).
- ⚠️ **Un olvido de un día anterior** (v621): `clock_out` sin hora y `clock_in` se NIEGAN en el motor, no
  solo en la pantalla (`olvidos`): cerrarlo «ahora» apuntaba la noche como trabajada (33,39 h medidas).
  Solo se cierra con la hora real, en `timeclock_ui._aviso_olvido`.
- ⚠️ **Para SALIR de una obra de hoy** (v717, regla del usuario, estricta): `clock_out` exige su Pre-Start y, si usa
  el false car ese día, su checklist —solo a su ENCARGADO, el Head installer; sin ninguno, a todos (v718,
  `falsecar.le_toca`)—, FIRMADOS por quien sale (`requisitos_salida`/`falta_para_salir`, el login manda);
  `cerrar_jornada` y `switch_project` pasan por ahí. Lo de otro día no (R3: lo dice la corrección), ni una oficina, ni un
  fallo de lectura. Las horas de Timeclock se dicen como el reloj (`timeclock.hm`: «7 h 40»).

---

## auth.py / auth_ui.py — login, roles y grupos multi-empresa (v53/v54)
Login con **usuario+contraseña**, contraseñas **PBKDF2-SHA256** (nunca texto plano). Google Sheets:
- Hoja `Login`: Usuario|Password|Rol|Nombre|Activo|Grupo|**SessionToken|SessionTime** (cols nuevas al final = migración segura, `_get_login_ws` agrega faltantes).
- Hoja `Grupos`: Grupo|Descripcion|Activo.
- **Roles:** `propietario` (ve TODO, gestiona grupos+usuarios), `administrador` (solo su grupo:
  proyectos [vacío] + usuarios de campo), `campo` (4 secciones operativas, SIN descargar informes).
- **Multi-tenant:** grupos AISLADOS (cada empresa cliente). Admin/campo pertenecen a UN grupo;
  propietario global (sin grupo). Propietario crea grupos + admins; admin crea sus usuarios de campo.
- **Bootstrap:** si la hoja Login está VACÍA → formulario "crear propietario" (una sola vez).
  ⚠️ No vaciar la hoja Login (reabriría el bootstrap).
- `render_login()` (con **logo COPEX** = static/icon-512.png) devuelve True si hay sesión; si no, st.stop.
- Gate en app.py: `if not render_login(): st.stop()`. `_ROL`, `_GRUPO` de `session_state.auth`.
- Sesión en `session_state`. ⚠️ Sin conexión (un móvil bloqueado), Streamlit la conserva 30 min (v619,
  `config.toml`; por defecto eran 120 s) y después la restaura la cookie de «Keep me signed in»,
  marcada por defecto. `session_cookie.py`: 7 días. Si se restaura sobre una página vieja (más de
  20 s), esta se recarga una vez (v622); abrir la app no recarga nada.
- **Sesión ÚNICA por cuenta (v75, licencias, "primero gana"):** `start_session` guarda un token +
  timestamp; un 2do login se BLOQUEA mientras la sesión activa siga viva (`_session_active`:
  token no vacío y heartbeat < `SESSION_TIMEOUT`=180s). `heartbeat(usuario, token)` (throttled 50s en
  app.py) marca vida; si el token fue desplazado → expulsión. `end_session` libera al salir. Botón
  "🔓 cerrar la otra sesión e iniciar aquí" (force) para recuperación legítima tras un refresh.
  Un usuario solo NUNCA es expulsado (no hay competidor); solo se expulsan cuentas compartidas.
- ⚠️ **v653 · la sesión guardada y la entrada**: `validate_session` solo restaura si la cuenta se usó en los
  últimos `SESION_DIAS` (7, = `session_cookie._DIAS`); token comparado con `_token_igual` (tiempo constante);
  cookie `Secure`. `verify_login`: mismo mensaje (`ERROR_LOGIN`) si no existe o la contraseña no vale, freno por
  cuenta y por proceso (`espera_login`), y lee de la lectura en lote; `has_any_user` no vuelve a preguntar.
- ⚠️ **v653 · texto de la hoja en HTML o PDF, ESCAPADO**: `html.escape` en lo que va a `unsafe_allow_html`,
  `pdf_texto.esc_pdf` en un `Paragraph`. Lo vigila `guardianes/html_seguro.py` (desde verif_v653).
- ⚠️ Paneles owner/admin usan sub-navegación con **radio** (NO st.tabs anidado → causaba mezcla).

---

## Móvil / PWA (Fase 1) + App Android Capacitor
**PWA (v47-v50):** CSS responsive (columnas se apilan en móvil), banner con `clamp()`,
manifest + íconos COPEX (`static/`, `enableStaticServing=true`), favicon COPEX vía `page_icon`
(imagen PIL). ⚠️ En Streamlit Cloud el ícono de app *instalada* es limitado (no controlamos el
`<head>` del servidor) → la app nativa real es el camino fiable.
**App Android (`C:\Users\diego\copex_mobile`):** Capacitor (Node + JDK 21 + Android SDK API 36).
`capacitor.config.json` con `server.url` = la URL de Streamlit (WebView que carga la web).
Ícono/splash COPEX vía `@capacitor/assets`. Build: `gradlew assembleDebug` → APK en
`android/app/build/outputs/apk/debug/`. Solo prueba local (sin publicar en tiendas).

---

## SECRETS requeridos (Streamlit Cloud → Settings → Secrets)
```toml
ANTHROPIC_API_KEY = "sk-ant-..."          # IA: interpretaciones + chat
GMAIL_USER        = "diegoaco93@gmail.com"
GMAIL_APP_PASS    = "..."                  # App Password de Gmail (no la contraseña normal)
NOTIFY_TO         = "diegoaco93@gmail.com"
TIMECLOCK_SHEET_ID = "..."                 # id de la hoja de fichajes
[gcp_service_account]                       # JSON completo de la cuenta de servicio
type = "service_account"
... (todos los campos del JSON) ...
```
Local: mismos valores en `survey_app/.streamlit/secrets.toml` (gitignored).
⚠️ Nunca commitear secrets. GitHub bloquea el push si detecta la API key (push protection).

---

## rails.py — catálogo de rieles + autocompletar RAIL (v84)
Hoja **Rieles** (`Referencia | AnchoDiente | AlturaDiente`), gestionada por el **propietario**
(👑 Administración → 🚆 Rieles: `auth_ui._owner_rieles`). `get_rail(ref)` → {ancho,altura} (cacheado).
`schindler.extract_car_guide_rail(pdf)` lee el código del **CAR GUIDE RAIL** del plano (misma fila que la
etiqueta en la extracción posicional; excluye COUNTERWEIGHT; regex `T\d{2,3}-\d/[A-Z]` tipo `T75-3/B`).
Al cargar el plano en el survey (app.py), autocompleta **RAIL = AlturaDiente** (altura del diente desde la
espalda) del catálogo; si el código no está o no se detecta → aviso + entrada manual. **RAIL = AlturaDiente**
(NO el ancho); AnchoDiente se guarda como dato secundario.


## Últimas versiones desplegadas (v740 = actual)

Historial COMPLETO — las secciones detalladas y el índice de las 440 versiones — en
**`HISTORIAL.md`**. Abrilo solo para el detalle de una versión puntual; no lo cargues entero.

| Ver | Cambio principal |
|---|---|
| v740 | **Planning → Day route (diseño visual, parte 6)**, sobre la maqueta con los datos reales de cliente1 («D1 dejala plegada / D2 si»; «My route» del campo, cuando se mire el perfil de campo: `render_mi_ruta` SIN tocar). Medido en producción con v739: el mapa cortaba 2 de las 3 paradas (`fit_bounds` sin margen), dejaba 224 px en blanco debajo a 1024, el estado de cada persona solo estaba en la tabla y con OTRA regla que «Today's crew» del Home, en el móvil elegir el día ocupaba 282 px, las cifras iban de una en una y la tabla pedía 803 px en 351, «No plan 6 · 6 people» no decía quién y el doble turno no se avisaba. Ahora: **una sola regla** — `operaciones_ui.fichaje_hoy` + `estado_hoy` (la de v713, sacada de `crew._persona`: el Home dice lo mismo) y Day route la usa HOY (`route_ui._estado_dia`; un día pasado, lo fichado ese día — «clocked in here» / «clocked in at …» / «did not clock in» —; un día futuro, «planned»); los datos del día en `route_ui.dia_de_ruta`. La barra del día en UNA fila (◀ fecha ▶ Today · el día en letras; `rd_today`); las cifras según el día (hoy o pasado: Planned · On site · Not there · Free; futuro: Planned · Sites · No location · Free), de dos en dos en el móvil; «On site» y «Not there» → Timeclock; «Free» con nombre («installer leader CI +5»). El mapa con el ESTADO en el pin (el número dentro, el color de la peor persona, nombre corto e iniciales, como el del Home), margen de 40 px, atribución a `_ATRIB_PX`, y tocar un pin abre la obra (`_clic_parada`, generación de clave: trampa 34). Al lado, «Stops in travel order» (caja blanca): cada parada con su número y color, el nombre que abre la obra, «Go», la dirección y cada persona con su estado y «two sites» si está el día entero en dos (con franjas no); la obra sin pin, al final con «Set pin». Tocar a una persona o a un libre abre SU día en el tablero (`_dia_persona`, el camino de `_dia_de` del Home). Debajo, «Free today / on …» con nombre y «Not working …: X (off)». D1: «Who goes where» se queda, PLEGADA (`exp_rd_table`), con el emoji del color en Status. Medido en producción como oficina (Bobo), «COPEX v740»: el domingo 13 abre en el lunes 14 (futuro: 2 · 2 to visit · 1 set the pin · 8, la obra sin pin con «Set pin»); el viernes 11 (pasado) 4 · 0 · 4 «not clocked in» · 6, «did not clock in» y «two sites» en hjg; a 1280 con el menú, los 3 pines dentro (y 141–350 en 492), mapa 492 frente a la caja 559; tocar el pin de C3 abrió PRJ-0044 y «←» volvió al viernes 11 sin reabrirla; «helper 1» abrió el Panel con su día del 11/12 a la vista; a 375, barra de 44 px en una fila, cifras de 2 en 2, paradas antes que el mapa, página 1840 px (era 2435). ⚠️ VISTO AL MEDIR: con el menú lateral abierto a 1024 (contenido 650) y a 768 (394) las columnas NO se apilan (Streamlit apila por la PANTALLA, ≤640): la caja de paradas a 244 y 141 px de ancho y 752 y 2369 de alto, y a 768 «Today» partido en dos líneas; y el día en letras 7 px bajo el centro de la barra (el −16 px del markdown) → propuesto v741, probado en vivo con un estilo temporal. verif_v740 61/61 (el Home y Day route dan la MISMA respuesta persona a persona) · romper_v740 24/24 · tanda: suite 349/349, baterías v740 24/24, v439, v554 14/14 (re-anclada a la forma nueva con su razón), v713 31/31 (re-anclada: la regla salió a `estado_hoy`), 5052 anclas vivas; verif_v554 y verif_v307 adaptados con su razón (la regla vieja, CADUCADA) |
| v739 | **Belting case II, lo visto al MEDIR v738** («Si dale con todo»): (1) el dibujo MONTABA etiquetas con los buffers de los planos reales —pedestal (HSS2), buffer (HP) y tramo HGP + E de 1 a 14 px a escala, y sus 5 etiquetas (A, las 2 del striker, HP, HSS2) en la misma franja, HP y HSS2 encima de la línea roja de A—; el guardián de v738 solo dibujaba el ejemplo inventado de la spec, el único limpio. Ahora las piezas finas se AMPLÍAN a un mínimo (pedestal y buffer 12 px, HGP + E 26, A 20; `belting._alturas_foso` descuenta lo que sobra de los tramos grandes para que el foso siga en 120 px y el striker no suba por encima del FFL del foso con A de 5 mm) y el subtítulo lo dice («pit to scale (thin parts enlarged)»); las etiquetas van en una pila a la izquierda de la línea de A (`_pila_etiquetas`, con la caja de Arial que mide `getBBox`), HP y HSS2 con una guía a su bloque, y la línea del striker empieza en la de A. (2) A 375 px la tabla pedía 362 px en 351: anchos fijos 40 · 84 · 108 · 108 (a 1280 se estiran igual, medido en una mini-app con 4 variantes) y, EN PANTALLA, la cabecera corta «HGP −30 (mm)» (como el pie de la cifra A) con su ayuda; el PDF y el CSV siguen con «With HGP −30 (mm)» (`tabla.mm1` admite `width`/`help`). (3) `tool_pdf` (las 4 herramientas): el título de una tabla ya no queda solo al pie de una página —la que cabe en una página va ENTERA con su título (`KeepTogether`); una más larga empieza donde está con título, cabecera y ~2 filas juntos (`CondPageBreak`), sin dejar media página en blanco—. (4) Files → Drawing data: HSG/HSS2/HP que un plano viejo no trae salen en gris «not read · case II only» (sin ⚠), con `opcionales` en `plan_data.por_herramienta`. Medido en producción como oficina (Bobo), «COPEX v739»: PRJ-0045, caso II con HSG 1800, HSS2 30, HP 80, HGP 90 −20 del plano, HQ 16500, sill 10 debajo → buffer 110 · B 1690 · A 1555 (1575) y 1545.0 (1565.0); el dibujo con `getBBox` real: 0 textos montados o cruzando una cota, pedestal y buffer de 12 px, etiquetas en 330/374/384/398/410; a 375 la tabla 351 de 351 y su lienzo con las 4 columnas enteras («HGP −20 (mm)», 1565.0); Drawing data de PRJ-0045 con los 3 chips grises y «The drawing gave everything the tools need»; y la prueba REAL del asistente de oficina (pagada, con permiso): el caso II de PRJ-0045 con HSG, HSS2 y HP tecleados y «el HGP y el HQ del plano», sill 10 mm por debajo → el mismo DTFFLCWS que la herramienta, con HGP 90 y HQ 16 500 leídos del plano (no se los di), E 45 por el tramo «≤ 30 m» y la cuenta paso a paso (`calc_belting_case2`). El PDF real del caso II (la llamada de la pantalla, en local): el título «DTFFLCWS per lift» abre la página 2 con su tabla; uno de 100 filas empieza en la página 1. verif_v739 35/35 (BARRE 2256 combinaciones inventadas en los rangos de los planos: con el código de v738, 1412 con solapes — los mismos que `getBBox` en el navegador —; con v739, 0) · romper_v739 17/17 · tanda: suite 348/348 (en la 1ª, `check_anclas_roturas` rojo: romper_v596 rompía `tabla.mm1` en su línea vieja, re-anclada con su razón), baterías v739 17/17, v486, v596 4/4, v631 22/22, v738 38/38, 5027 anclas vivas. Y CLAUDE.md vuelve a la lista seguida: en v738 se borró v728 en vez de la más vieja (v723) |
| v738 | **Belting case II: el contrapeso ARRIBA y la cabina abajo** (la spec del usuario `COPEX_Belting_Case2_CW_Striker_Distance_v3.md`; decisiones 1–5 y «Dale con los 3»): `DTFFLCWS = [HSG − (HSS2 + HP)] − [E + HGP] ± DCSFFLP` por ascensor (+ el sill de la cabina por encima del FFL del rellano del foso, − por debajo, 0 a nivel), con E de la tabla de Schindler por HQ en METROS (≤30 → 45 · ≤60 → 70 · ≤90 → 95 · ≤120 → 115 · ≤150 → 140; pasados 150 m, aviso y E a mano) y A también con el HGP en su mínimo (`belting.compute_caso2`, `elongacion`, `caso2_svg`). (1) Un selector «Case I · car on top | Case II · CW on top» DENTRO de Belting (oficina y campo), con el mismo PDF y «Save to the project» (`datos.caso = 2`); (2) lo medido primero —posición del sill y DCSFFLP por ascensor, sin posición no calcula, a nivel la casilla se apaga— y luego los datos del plano (HSG, HSS2, HP, HGP y su tolerancia, HQ), con la tabla de E y su tramo en azul; HQ por debajo de 1000 se rechaza («in mm, not in metres»); (3) tabla de 4 columnas (Lift · Car sill · DTFFLCWS · With HGP −tol), las cifras de 3 líneas (trampa 49) y el dibujo en una caja con desplazamiento lateral y 540 px mínimos en el móvil (la letra no baja a ~5 px). Los lectores del plano leen HSG, HSS2 y HP (y el HGP de la fila `HKP/HGP 70 85` sin tolerancia, que antes salía vacío: también el HKP de Buffers), probados con 5 planos Schindler del PC; un plano leído antes de v738 no los trae (aviso: teclearlos o subirlo otra vez) y no cuentan como «faltan». El asistente (campo y oficina) calcula el caso II con `calc_belting_case2` (solo lectura) y las siglas van en su bloque. ⚠️ Al elegir obra, `olvidar` asignaba `belt_caso` con el control ya pintado y TUMBABA la pantalla (`StreamlitWidgetAlreadyInstantiatedError`, también en la primera obra): `estado_vivo.NO_OLVIDAR`. `NEGOCIO.md`: las cinco herramientas, con el caso II. Medido en producción como oficina (Bobo), chip y pestaña «COPEX v738»: el ejemplo de la spec sin obra (Above 12 · Level · Below 8, HSG 2300, HSS2 400, HP 1125, HGP 250 −30, HQ 101325) → E 115 («≤ 120 m», en azul), buffer 1525 · B 775 · A 410 (440) y 422.0 (452.0) · 410.0 (440.0) · 402.0 (432.0); a 375, las cifras de dos en dos, el dibujo de 540 en 353 con desplazamiento y su letra a ~10 px, nada más se sale; con PRJ-0045 el caso II se queda al elegir obra, el plano rellena HGP 90 y HQ 16500 (E 45) con el aviso del plano viejo, y «Save to the project» → CAL-0030 en la hoja (`caso: 2`, B 1130, A 995, el PDF en Drive), y «Reopen in the tool» desde Files vuelve SOLO al caso II con lo guardado (Level incluido). El PDF real (generado en local con la llamada de la pantalla) en 2 páginas, sin cuadros en «− → ± ≤». La A calculada coincide con la impresa en dos planos (A 723/743 y A 1890). Visto al medir: el dibujo MONTA etiquetas con los buffers reales (HSS2/HP bajos: «HP», «HSS2» y la nota del striker en el foso; probado con los 4 planos) — el guardián solo usaba el ejemplo inventado de la spec —; a 375 la tabla pide 362 px en 351 (la última cifra cortada); en el PDF el título de la tabla queda solo al pie de la página 1; y en Files → Drawing data, «HSG/HSS2/HP ⚠ missing» junto a «The drawing gave everything» · verif_v738 105/105 · romper_v738 38/38 y las 13 afectadas, todas cazadas (v441 9, v447 7, v532 7, v534 36, v540 11, v541 6, v592 21, v595 20, v631 22, v640 60, v644 71, v678 35, v684 6), 5009 anclas vivas (re-ancladas romper_v534, v540 y v631) · al día con su razón verif_v540, v595, v640, v644, v532 (18 dibujos) y check_suite_integra (`extractors` es un paquete de la app) · suite 347/347 (en la 1ª tanda, esos 2 rojos) |
| v737 | **El nombre de la obra, ENTERO en la tabla del Home, y la atribución del mapa en una línea** (lo visto al medir v736; «Ok dale»): (A) el botón del nombre (`opsp_`) pierde `wrap=False` (parte línea con el defecto de la app, v549) y su texto se corta como mucho en `_NOMBRE_LINEAS` = 3 líneas con interlineado `_NOMBRE_LH` = 1,25 (`-webkit-line-clamp`, alineado a la izquierda, `overflow-wrap:anywhere`): dos líneas de FS_MD (2 × 13 × 1,25 = 32,5 px) caben en el alto del botón (36), así que la fila sigue de 39 px; el botón, `vertical-align:top` (en la línea base, con dos líneas su caja ganaba el descendente y la fila pasaba a 43: medido a 375 con un estilo temporal). Medido con v736: cortados 6 de 8 a 1024 (ya pasaba antes de v736, con la tabla ancha) y 7 de 8 a 768; por eso va en toda tabla y no solo en la estrecha (lo propuesto), ya que no la hace más alta. (B) la atribución del mapa del Home a `_ATRIB_PX` = 11 px (salía a 16; Leaflet la trae a 12) en el estilo del `folium.Element`, fuera de la consulta del móvil: en el mapa de 243 px (641 de pantalla) ocupaba 2 líneas y 45 px; a 11, una línea de 15 px y 215 de ancho. Se queda (la licencia de OpenStreetMap la pide). Los otros dos mapas (ubicación y ruta del día) son más anchos y la tenían en una línea: sin tocar. Medido en producción como oficina (Bobo), pestaña «COPEX v737»: 0 de 8 nombres cortados a 1280 (en una línea, como antes), 1024 (6 en dos líneas), 900, 768 y 700 (7 en dos), 640 (apilada, 2 en dos), 641 (6 en dos y los dos de 35 caracteres en TRES: esas dos filas a 52 px, la caja de Projects 468 px, por debajo de «Needs you today», 492: la página no crece) y 375 (7 en dos, sin desbordar); el botón de 36 y las filas de 39 en todos los anchos menos esas dos; la fecha bajo la barra 8/8 donde toca; la atribución, 11 px, 15 de alto y 215 de ancho en todos · verif_v737 24/24 · romper_v737 15/15 y las afectadas, todas cazadas (v716 11, v733 51, v736 16), 4970 anclas vivas · suite 346/346 |
| v736 | **El Home en la tableta, a partes iguales, y la fecha final siempre en la tabla de Projects** (la opción A de la maqueta del 08/12, `C:\CopeX\diseno\home_tableta`; «A y falta agregarle LA fecha final a la tabla de proyectos»): (A) las tres parejas del Home (Projects \| Needs you today · mapa \| Next 7 days · cuadrilla \| Cash & billing) van 1 : 1 cuando la FILA mide ≤ `_FILA_IGUAL_PX` = 880 (contenedor `opsrow` sobre la fila, reconocida por su columna DIRECTA: `:has(> stColumn :is(.st-key-…))` con las seis cajas de `_PAREJAS`), y solo con la pantalla por encima de `_APILA_ST_PX` = 640: Streamlit apila hasta 640 (medido: a 640, una fila de 618 apilada; a 641, de 578 en dos) y sin ese corte la regla le ganaba al apilado (en el móvil, la tabla a 144 px, visto con un estilo temporal). En el escritorio, 1,55 : 1 como siempre. (B) cuando la tabla mide menos de 520 px (la 4ª columna «Finish» se esconde, v561), la misma `_fin_html` va DEBAJO de la barra de avance, en la misma celda (clase `ops-end2`, en gris y la prevista con su color; la fila sigue de 39 px), y la cabecera dice «Progress · Finish» (`ops-colh-end`): el mismo umbral que esconde la columna, nunca las dos y nunca ninguna; `_fin_html(f)` sin clase da lo de v716. `NEGOCIO.md`: v733-v736. Medido en producción como oficina (Bobo), pestaña «COPEX v736»: a 1280, igual (716 \| 456, Finish en su columna, nada bajo la barra); a 1024, igual (561 \| 356); a 900, 396 \| 396 en las tres parejas, la fecha bajo la barra 8/8 sin cortar y «Progress · Finish»; a 768, 330 \| 330 (antes 405 \| 256), «Needs you today» con 301 px de contenido (4 de 6 títulos en una línea; antes, todos en dos), la página de 1859 a 1721 px y la fecha 8/8; a 641, 273 \| 273 y la fecha pide 70 px y tiene 73; a 640, apilada (618) con su columna Finish; a 375, apilada (353): la tabla de 323 con la fecha bajo la barra 8/8 y sin desbordar. Visto al medir: con A, a 768 los nombres de obra se cortan (8 de 8; la maqueta decía 7 de 8) y la atribución del mapa (16 px; la de Leaflet es de 12) ocupa dos líneas (45 px) sobre el mapa: los dos, propuestos al usuario; y el panel del navegador dibuja ahora a DPR 1,25 y la captura salía recortada (para la foto, `zoom: .8` y ancho fijo en el iframe, comprobado que el ancho interior seguía en 768) · verif_v736 24/24 · romper_v736 16/16 (en la pasada suelta, una ESCAPA: quitar una caja de `_PAREJAS` seguía verde → el guardián exige las seis) y las afectadas, todas cazadas (v561 15, v715 11, v716 11; la primera tanda, roja en `check_anclas_roturas`: el CONTROL de romper_v716 anclado en la firma vieja de `_fin_html`, reanclado), 4954 anclas vivas · suite 345/345 |
| v735 | **El verbo de las filas de «Needs you today» se estrecha por el ancho del CUADRO, no de la pantalla** (lo visto al medir v734; «Dale»): el cuadro `ops_necesita` es un contenedor con nombre (`container: opsbox/inline-size`) y, bajo `_VERBO_ESTRECHO_PX` = 360, el verbo de cada fila cerrada pasa de 118 px con su icono a 86 sin icono y con 6 px de relleno (`@container opsbox`; era `@media (max-width:640px)`: el cuadro va en las columnas del Home y la pantalla no dice su ancho). Medido en producción con v734, el contenido del cuadro: 427 px a 1280, 327 a 1024, 323 a 375 y 227 a 768, donde el verbo (118) era más ancho que su texto (100 px) y las filas ocupaban 2–3 líneas. Validado antes en una mini-app con los módulos reales (`?w=` el ancho del cuadro: 456 → 300 | 118 con icono; 356 → 232 | 86; 256 → 132 | 86). Ninguna regla del panel depende ya de la pantalla (`@media`), y los 15 verbos caben en 86 px («New date» y «Schedule», 8 caracteres; ninguno traducido). `NEGOCIO.md`: la línea del diseño propio lo dice (v734-v735). Medido en producción como oficina (Bobo) en el navegador integrado, chip y pestaña «COPEX v735», con el panel del navegador a la vista: a 1280, igual que antes (texto 301 | verbo 118 con `expand_more`, filas de 50 px, una línea); a 1024, texto de 200 a 232 y verbo 86 sin icono, las 6 en una línea; a 375, como en el móvil de siempre (229 | 86, 50 px, sin desbordar); a 768, texto de 100 a 132 y verbo 86 sin icono: las 9 filas («Show all 9»: también Assign y Schedule) con el verbo entero y en 69 px (en v734, de 69 a 88: ya ninguna de 3 líneas), con los títulos en dos líneas (piden de 144 a 213 px y tienen 132). Visto al medir: dentro de cada fila hay un segundo botón auxiliar de 0×0 px antes del visible, y una sonda que tome el primero mide 0 (validada después contra 1024, donde los 6 títulos caben en 232 y salen en una línea) · verif_v735 21/21 · romper_v735 12/12 (en la pasada suelta, un ancla ambigua: «Schedule» sale dos veces; atada a su fila) y las afectadas, todas cazadas (v733 51, v734 16), 4935 anclas vivas · suite 344/344 |
| v734 | **La página ya no SALTA tras una acción, y el panel de «Needs you today» cabe en el móvil y en la tableta** (lo visto al medir v733; «Dale no dejes nada pendiente»): (1) `flash.mostrar` emite su bloque `cpx_flash` SIEMPRE, vacío sin aviso (y oculto por `theme`): Streamlit coloca cada elemento por su POSICIÓN y el bloque que solo existía en la pasada con aviso corría un puesto todo lo de detrás; la página se encogía un instante y la vista saltaba. Demostrado ANTES de tocar la app, en una mini-app con Streamlit 1.67 a 375 px desde carga limpia: A (como v733) el botón tocado bajaba de 300 a 593 px y de 150 a 519; B (bloque fijo y «Saving…» en un hueco fijo), C (sin «Saving…») y D (bloque fijo con el «Saving…» delante del cuadro, como está): 0 px → el «Saving…» que v733 señaló era INOCENTE y se queda donde estaba. (2) Con el bloque fijo, Streamlit REUSA sus nodos y el desvanecido de 9 s no volvía a empezar: el segundo aviso salía ya invisible (medido en la mini-app: el mismo nodo en los dos avisos) → cada aviso NUEVO va en una ranura `cpx_flash_a`/`_b` alterna y el CSS cambia el nombre de la animación con ella (`cpxFlashFueraB`, idéntica; también con «reducir movimiento», donde gana por especificidad); la repetición de v560 conserva la suya. (3) Las filas del panel con campos se APILAN por el ancho del PANEL (`container: opsn/inline-size` y `@container`), no de la pantalla: el cuadro va dentro de las columnas del Home y Streamlit no apila columnas anidadas; medido en producción, el contenido del panel mide 395 px a 1280, 295 a 1024, 292 a 375 y 194 a 768 (la tableta, peor que el móvil: la fecha de Renew en 81 px, «dd / n», y «50MB per fi…»). Dos escalones: bajo `_APILA_PX` = 360, las filas cuyo campo va en la parte estrecha (`_APILA_SLUGS`: la nota de la alarma 2,3:1, la fecha de la credencial 1:1,3 con la tarjeta, el selector de Assign 3:1 y el de Schedule con nombres); bajo `_APILA_TODO_PX` = 270, toda fila con un campo (las casillas y los radios no cuentan); Collect y «fecha + botón» siguen en línea en el móvil, porque caben. (4) El paginador «‹ 1 of 3 ›» con `:material/chevron_left:`/`chevron_right:` a `FS_H3` (21 px; el carácter salía a 14 en un botón de 68). `NEGOCIO.md`: la línea del diseño propio lo dice (v734). Medido en producción como oficina (Bobo) en el navegador integrado, chip «COPEX v734», con el panel del navegador A LA VISTA (oculto, las animaciones no avanzan): a 375 px, «Save the renewed one» sin fecha → la vista 1079 → 1079 y la altura fija en 3234 (en v733, 1142 → 970 → 806), «Set the new expiry date.» flotando a 58 px; el aviso siguiente, con el primero ya terminado (opacidad 0, oculto), en el MISMO nodo, visible y con su animación en marcha; con material de prueba (`ejercitar_necesita_v733_real.py`): ALR-0030 → Resolve con su nota → la vista en 842 todo el rato (en v733, a 0), «Alert resolved.», y en la hoja «resuelta» por Admin2 con «checked in test v734»; ORD-00015 → Chase → la fecha 18/12 por el calendario → New date → 886 todo el rato, «New delivery date: 18/12/2026.», en la hoja ExpectedDate 2026-12-18 con su nota, y cancelada después. Los paneles: a 375 se apilan Renew (fecha y tarjeta a 292, «dd / mm / yyyy» y el pie enteros), la nota de la alarma (el ejemplo, entero: 197 de 270 px), Assign y Schedule, y Collect, New date y Chase siguen en línea (142/161 px, caben); a 1024, Renew apilada y Collect en línea; a 768, todo apilado (194 px) sin un texto cortado; a 1280, nada apilado y la flecha a 21 px. Visto al medir: a 768 el cuadro mide 256 px y el verbo de cada fila (118 px fijos; 86 solo bajo 640 de pantalla) es más ancho que su texto (100 px): las filas cerradas ocupan 2–3 líneas (a 1024, 356 px: texto 200, casi todas en una) · verif_v734 31/31 · romper_v734 16/16 y las afectadas, todas cazadas (v560 26, v603 25 —re-anclada su rotura del bloque del aviso—, v696 2, v698 18), 4921 anclas vivas · suite 343/343 (en la 1ª tanda, 2 rojos: los 24 px de la flecha, fuera de la escala de `theme` —verif_v333 y verif_v733—; ahora `T.FS_H3`) |
| v733 | **«Needs you today» se resuelve en el Home** (la maqueta del 07/12, `C:\CopeX\diseno\home_necesita`: «Si me gusta dale»): cada fila DESPLIEGA dentro del cuadro su forma rápida, una a la vez (`core/necesita_ui.py`: `render`, 15 paneles, «Hide», «Open … ›» a su pantalla de siempre; hasta 5 casos, y el parte, WhatsApp y las preguntas de uno en uno con «‹ 1 of 6 ›»), con la MISMA función que su pantalla o que el Management assistant (una regla nueva va allí): Resolve la alarma con su nota (`resolve_alert`), Chase el pedido (Received con su valor, o «New date» del proveedor: `orders.nueva_fecha`, la única función nueva, porque en Projects no había dónde apuntarla), New date de fin (`update_project` + aviso a la cuadrilla asignada), Renew la credencial (`credentials.update`, con la tarjeta nueva opcional), Approve/Reject la ausencia (`ausencias_ui.decidir`), Approve/Revert la corrección (`correcciones_ui.hacer`; el botón que no vale ni se ofrece, como en su tarjeta), Confirm el parte (`daily_log_ui._propuestas`), Collect (`invoices.registrar_cobro`), Assign (la de Confirm del asistente), Close / Close and invoice y Schedule un trabajo, y Confirm lo de WhatsApp (`whatsapp_ui.tarjeta`); solo se VE lo que debía empezar (con «Plan it»), el near miss (con su PDF y «Resolve its alarm») y las preguntas del constructor. Toda acción va DIFERIDA (trampa 37) y vuelve a mirar la empresa (trampa 55: el ID viaja en la sesión). D1: un near miss deja de contar cuando su alarma se resuelve (`prestart.alarmas_de_near_miss`, una alarma no sirve a dos, ni en el mismo minuto; `admin_digest`). Y la fila de alarmas cuenta las de campo abiertas («2 field alarms open»). `NEGOCIO.md`: la línea del diseño propio lo dice (v733). medido en producción como oficina (Bobo) en el navegador integrado, chip y pestaña «COPEX v733», a 1280 y a 375 px: las filas cerradas con su verbo (See · New date · Renew · Decide · Confirm · Collect, «2 urgent · 9 in all»), «Show all 9» con Assign · Schedule · Confirm, y una abierta cada vez (abrir Decide cierra Renew); los paneles: Renew (fecha, tarjeta, «Save the renewed one», «Open Users ›»), Decide (Approve; Revert no se ofrece en una sesión que quedó abierta), Collect (No. 0006 $250, 42 d, importe y fecha puestos), Assign, Schedule (JOB-0003 con driver 1, apagado sin día), WhatsApp «1 of 11» (Add to To-do / Not needed), See (con «Plan it» y «7 more — Open in Projects ›»), el parte «1 of 6», y New date con las 4 obras y la fecha proyectada; y lo que ESCRIBE, con material de prueba en cliente1 (`ejercitar_v733.py`, sin el arnés): ORD-00014 (vencía el 03/12) → «1 delivery late» → Chase → 14/12/2026 (con el calendario) → «New delivery date: 14/12/2026.» y la fila fuera («3 urgent · 10 in all»), en la hoja ExpectedDate 2026-12-14 con la nota «New date 14/12/2026 (was 03/12/2026)», y cancelada después; ALR-0029 → «1 field alarm open · Darling Park — Lift 4 (false car) · 1 open» → Resolve con su nota → «Alert resolved.», en la hoja «resuelta» por Admin2 con la nota, y «All clear: field alarms · late deliveries…». Visto al medir: tras una acción la página SALTA (en el móvil, de 1142 a 0) — medido: el aviso de `flash` crea su contenedor solo en la pasada que trae mensaje y corre un puesto todos los bloques de detrás (164 px), y el «Saving…» de `_hacer_pendiente` se pinta delante del cuadro y lo saca mientras guarda —; y en el móvil las columnas del panel no se apilan (van anidadas): la fecha de Renew en 123 px («dd/mm/yyy»), el pie de la tarjeta y el ejemplo de la nota de la alarma, cortados (ARREGLADO en v734; y medido después, el «Saving…» era INOCENTE: la causa del salto era solo el contenedor del aviso) · verif_v733 118/118; al día con su razón verif_v713, v665, v444, v728 y v397 (comparaba dos lecturas de la hoja real: ahora una) · romper_v733 51/51 (en la pasada suelta escapó «una alarma sirve a dos near miss»: con dos en el mismo minuto, ahora probado) y las 10 afectadas, todas cazadas (v444 7, v471 5, v665 32, v670 31, v713 31, v715 11, v722 38, v723 24, v728 27, v732 16), 4904 anclas vivas (re-ancladas romper_v444, v713 y v722) · suite 342/342 (en la 1ª tanda, 4 rojos: 3 anclas muertas, un `_etq` local —verif_v442—, los verbos —verif_v444— y los textos «job» —verif_v728—; en la 2ª, verif_v397 intermitente) |
| v732 | **Planning: sábado, domingo y copiar A LA VISTA, y los cuatro avances que la red de v731 no veía** («es mejor mantener los botones de sábado, domingo y copiar semana»; «Me parece bien como propones / Dale»): la barra de Planning → Panel vuelve a llevar «+ Sat», «+ Sun» y «Copy previous week» (v725 los había metido en «⋯»): 8 columnas, `_control_dias(…, cols=(b6, b7))` y `b8.button(key='ros_copy')`, con el mismo comportamiento (el día añadido pasa a «× Sat», no se quita con trabajo dentro, copiar sigue preguntando, v551); la fila hasta 1000 px; con la barra ≤840 px (`@container`) baja lo que no cabe sin partir ningún botón, y en el móvil Sat · Sun · Copy van en una fila suya (25 · 25 · 50 %). Medido antes en una mini-app con los datos de cliente1 (solo lectura): con la fila entera a 696 px «Sun» (62 px) y «Copy previous week» (131) salían en dos líneas. B2 de verdad: la red de v731 reconocía el avance por el NOMBRE y quedaban cuatro con otro (`pct`, `d['pv']`, `d['ev']`), vistos leyendo el Home para la maqueta de «Needs you today»: Home → Next 7 days «should finish · 0% done» (`int(pct)`), la actividad a medias del Stage progress «(100%)» con 99,6, «Should be at» del plan y «**0%** still to complete» con 99,6 hecho → `num.pct`. Y «Needs you today» decía «asfgjjd · » (una corrección sin obra): el detalle, sin partes vacías. `NEGOCIO.md`: nada que añadir (arreglos de pantalla). medido en producción como oficina (Bobo) en el navegador integrado, chip y pestaña «COPEX v732»: Planning → Panel a 1280 una fila (◀ · 07/12 – 11/12 · ▶ · Today · Week | Day · + Sat 97 · + Sun 97 · Copy previous week 223, todo en una línea), a 1024 una fila (91 · 91 · 212), a 796 «Copy» baja a su fila (220) y a 375 tres filas con «+ Sat · + Sun · Copy previous week» juntos (84 · 84 · 173) sin desbordar; «+ Sat» añade «Sat 12» y «× Sat» lo quita; «Copy previous week» pregunta («Copy the previous week into this one? 6 person(s)…») y Cancel; el Home «1 time fix to review · asfgjjd» (sin « · »); PRJ-0049 «<1% progress» y «Should be at 18%». Lo de «should finish» y el Stage progress a medias no tienen hoy un caso en cliente1: los prueba el guardián con las funciones de verdad · verif_v732 34/34 (la red con los nombres nuevos y 6 exentos con su razón, que la red tiene que seguir viendo); al día con su razón verif_panel (una columna pasada a `_control_dias` también está usada) y verif_v725 (sin «⋯») · romper_v732 16/16 (en la 1ª tanda escaparon 2: «`_control_dias` ignora las columnas» —la sonda miraba el nombre `cols`, que también sale al reasignarlo: ahora se le pasan dos columnas falsas y se mira dónde caen los botones— y «Week | Day con un hueco de 74 px» —`calc(100% - 74px)` contiene «100%»: ahora la regla exacta) y las 4 afectadas, todas cazadas (v551 21, v695 28, v713 31, v725 23), 4852 anclas vivas (re-anclada romper_v551) · suite 341/341 |
| v731 | **Lo visto midiendo v730: el avance que aún redondeaba y los totales con céntimos** («Ok dale con todo y no dejes nada pendiente»): B2 de verdad en toda la app — la CABECERA de la obra seguía con «0% progress» (PRJ-0049, 0,5: la red de v730 solo veía `{avance:.0f}%` y ahí iba `int(round())` en una variable) y, con cinco redes nuevas (f-string, concatenación, `%`, `t()`/`.replace` y tablas), 13 sitios más pasan por `num.pct` («<1»/«99»): el aviso de archivar, las tarjetas de la cartera y de las agrupaciones, «too early to project», el Home (la lista, «what's next» y «Average progress» con la media SIN redondear, `_kpis.avg_x`), el título de la etapa, el punto de HOY de la curva S, el texto del asistente (`group_digest.avance_prom_x`), «Quoted vs. actual» y los botones de obras de la ficha del cliente; las TABLAS, por `num.pct_tabla` (1 y 99: una columna numérica no puede decir «<1»): la cartera, la agrupación, el presupuesto, las dos de Contacts y la del propietario por empresa; «Avance» → «Progress» en la cartera del propietario; y el «<1» ESCAPADO en el SVG del cronograma (`schedule._esc`: sin él, el SVG deja de ser XML). Exentos, con su razón: lo que va con un decimal (los avisos «at {pct}%» con `round(_av, 1)` y lo que lee el modelo), el editor de actividades del campo (paso 5) y las columnas crudas de los editores. A5 de verdad: con céntimos, «$81,061.20» no cabía en 152 px → `theme.ancho_cifras` (el ancho que pide la cifra más larga que SE VE; el guardián vio que contaba la barra del `\$` de `dinero`) y `kpi_row(minimo=)` en los totales de Quotes y en la fila del trabajo. `NEGOCIO.md`: nada que añadir (arreglos de lo que ya estaba). medido en producción como oficina (Bobo) en el navegador integrado, chip y pestaña «COPEX v731»: PRJ-0049 «<1% progress» y en el Gantt el punto de HOY «<1%» (las barras «23%» y «0%»); el Home «Average progress 19%» y «false car lololol <1%» (PRJ-0037, 0,3; los «0%» de la lista son 0,0 en la hoja); Projects → la tabla con 1 en PRJ-0037 y PRJ-0049 y las tarjetas con «<1%»; la cotización 0009 v2 ($81,061.20) con `--cpx-min: 164px` y cada cifra en una línea: a 700 px 3 + 1 de 205 (con v730, 4 de 152 y «$81,061.2 / 0»), a 375 2 + 2 de 171 sin desbordar, a 1024 4 de 230; y su «Quoted vs. actual» «with the project at 11%» · verif_v731 105/105 (las cinco redes con sondas validadas; la rejilla simulada de 300 a 1400 px: la base de 150 parte la cifra desde 310, la nueva nunca); al día con su razón verif_v730 (el «<1» escapado) · romper_v731 37/37 y las 18 afectadas, todas cazadas (v451b 5, v452 7, v547 6, v558 26, v561 15, v563 24, v568 24, v571 15, v577 35, v580 36, v602 36, v616 32, v697 15, v708 9, v713 31, v716 11, v727 40, v730 39), 4835 anclas vivas (re-ancladas romper_v451b y romper_v730) · suite 340/340 (en la 1ª tanda, 2 rojos: verif_v730 vio `{avance:.0f}%` en un comentario MÍO —la trampa 2— y un ancla muerta de romper_v451b) |
| v730 | **La 2ª tanda de los reportes de uso de Codex (ciclos A–K de v725)** («Ok dale con todo y no dejes nada pendiente»; la validación, en `C:\CopeX\reportes_codex\validacion_2026-12-07.md`): A1 Plumb line con un BS incoherente (A19: BS 1800, piezas 1924, BSR 1840): el diagrama y la ficha de replanteo decían en VERDE «= 1964.0 = BSR» → «= 1964.0 ≠ BSR 1840.0» y «+124.0 mm — does not add up» en rojo, la caja crece y la fila de la tabla en rojo (`plumb.cierre_cuadra`); el «⚠» del PDF salía como un CUADRO (no está en Helvetica, Symbol ni ZapfDingbats: un triángulo dibujado) y el rótulo «theoretical wall» entraba en la columna derecha; A2 Rails, caso 2 (B17): la matriz nacía en 0 y con RO y RB tecleados calculaba con los ceros de partida → nace VACÍA (celdas de TEXTO alineadas a la derecha: en 1.67 una celda numérica vacía pinta «None», lo cazó verif_v467), una vacía no calcula y lo dice por ascensor, un 0 tecleado vale, «12,5» se lee 12.5 y el texto que no es número se dice; A3 Timeclock: «Nothing clocked today yet. Last entry: <una de HOY>» (C09) → «No time on a site today yet»; A4 Quotes: con la GANANCIA tecleada la fila seguía con el % y el precio de antes (E05) → la tabla se renueva; A5 Quotes: totales con céntimos (K08, E11: $15 + $1.50 decía «$16», Python redondea al par); B1 el plano dice otras paradas que la obra (PRJ-0052: 4 y 2, A08): aviso al subirlo y en la ficha, botón «Set the stops in Data» (baja al campo) y el NS se corrige en Data (antes solo al crear; guardar no lo reescribe si nadie lo toca, v672); B2 el avance nunca redondea a 0 ni a 100 (`num.pct`: «<1» y «99»; PRJ-0049, 0,5 → «0 %», H10), también en el Gantt y lo que lee el asistente. medido en producción como oficina (Bobo) en el navegador integrado, chip «v730»: A1 con las entradas de A19, el diagrama «= 1964.0 ≠ BSR 1840.0 · +124.0 mm — does not add up · BS INCONSISTENT» y la ficha «CHECK — DOES NOT ADD UP · di + DBP + dd = 1964.0 ≠ BSR 1840.0 (+124.0)», los dos «theoretical wall» dentro del dibujo (72–119 y 441–488; la columna empieza en 492), y el caso de control coherente «= 1840.0 = BSR» sin aviso; A2 la matriz en blanco (sin «None» en el lienzo), B17 frenado por ascensor, con RZ y RF tecleados a 0 «1200 · 1000 · 1000 · 600», «12,5» → CutRO 1187.5, y el aviso de datos cambiados va y viene; A3 «No time on a site today yet. Last entry: 07/12 · 17:30 → in progress» (una jornada de prueba de Bobo sin obra, cerrada: 0 h); A4 en el borrador 0013, «Profit $» 2.5 → 5 rehízo la fila a 40 % · 17.5 y los totales a $17.50 · $1.75 · $19.25 · $5.00 (sin guardar); A5 0013 «$15.00 · $1.50 · $16.50 · $2.50» y a 375 px de dos en dos en una línea; B1 la ficha de PRJ-0052 con el aviso y el botón, que baja a Data (y = 68) con el NS editable. Visto al medir, arreglado en v731: la CABECERA de PRJ-0049 seguía con «0% progress» (la red de B2 solo veía `{avance:.0f}%` y ahí iba `int(round())` en una variable) y en 0009 v2 ($81,061.20) a 700 px las tarjetas de 152 px partían la cifra («$81,061.2 / 0»). Y un percance: un script mío falló a medias y vació `projects_ui.py`; rehecho con las 7 ediciones de la sesión sobre la versión del commit, con el mismo tamaño (480.111 bytes) y el mismo código compilado que el .pyc de las 15:50 · verif_v730 92/92; al día con su razón verif_v593 (lo conservado vuelve como texto, «300») y verif_v703 · romper_v730 39/39 y las 17 afectadas, todas cazadas (v441 9, v443 7, v444 7, v502 15, v505 12, v534 36, v563 24, v572 2, v592 21, v593 18, v616 32, v617 12, v625 63, v664 29, v673 27, v703 30, v710 23), 4796 anclas vivas (re-ancladas romper_v534, v616 y v710, y 3 propias) · suite 339/339 (en la 1ª, 2 rojos: un ancla muerta de romper_v534 y verif_v467, la matriz en NaN que pintaba «None») |
| v729 | **Lo visto midiendo v728: las cifras de Planning y la tabla de Chats** («Arreglalos»): Planning → Panel, las cinco cifras por el SITIO (`@container` en `pnl_kpis`): bajo 1000 px de tres en tres (3 + 2, la última fila sin estirar, como el Home y `theme.por_fila`), bajo 600 de dos en dos con «Projects with nobody» la ÚLTIMA, a lo ancho (`:has(.st-key-cpxkpi_pnl_sinnadie){order:9}`); lo del móvil de v725, detrás (gana su hueco de 8 px). Medido antes en producción con un estilo temporal: «PROJECTS WITH NOBODY» pide 152 px (184 con el relleno; las cinco en fila, ~985) y tenía 146 a 1024 —el nombre de v728: «Jobs with nobody» cabía—, a 800 se cortaban también «Assigned today» y «Clocked in now», y en el móvil (172 px) tampoco cabía. WhatsApp → Chats: anchos fijos, Kind 120 · Project 300 (era «large», 400) · Person 200. Y `NEGOCIO.md` al día DE VERDAD: desde el 30/09 (v531) ~170 commits solo subían su última línea —la trampa que su guardián avisa: mide la forma— y seguía diciendo que la capa con IA «aún no existe»; ahora con la capa con IA, WhatsApp, To-do, false car, los trabajos JOB-####, el dinero de los ciclos y el diseño, y la regla escrita en el brief y en «Deploy». medido en producción como oficina en el navegador integrado, chip «v729»: Planning → Panel a 1280 px las cinco en una fila (228 px), a 1024 y a 800 3 + 2 (306 y 231 px, la segunda fila sin estirar), a 375 de dos en dos con «Projects with nobody» abajo a lo ancho (353 px): los cinco títulos ENTEROS en los cuatro anchos, y tocar «Projects with nobody» abre «Needs attention»; Chats a 1024 sin desplazar (958 en 958) con «campo000 · hjg,ujgjg», «Project group» y «QA COPEX 2026-11-27 - Lift 4 - prueba integral» enteros; a 800, enteros, y la tabla se desplaza de lado (889 en 723) hasta «Assistant reads it». Revisado también lo que v728 alargó en otras cifras (Contacts «only from their projects», Locations «not on any project», la pestaña WhatsApp de una obra «proposals for this project»): enteros a 375, 800 y 1024 · verif_v729 16/16 (con las medidas de producción como constantes: si la regla cambia, recalcula si caben) · romper_v729 12/12 y las afectadas, cazadas (v723 24, v724 15) · al día con su razón verif_v724 y romper_v724 (la columna de la obra, 300 fijos y no «large») · suite 338/338 (en la 1ª, 3 rojos: los dos de v724 y `check_negocio_al_dia`, el brief 16 versiones atrás) |
| v728 | **«job» → «project» en lo que habla de una obra, y lo visto midiendo v727** («arreglalo y no dejes nada pendiente»): ~250 textos en 33 ficheros con la regla d8 (Project = PRJ-####, la instalación; Job = JOB-####): los partes, To-do, el tablero («Assigned today», «Projects with nobody · running, this week»), WhatsApp («Project group»), el Pre-Start, el asistente y el agente del parte («the project's stage plan»); el fichaje y el Pre-Start de un TRABAJO dicen «job» (`projects.es_trabajo`); sin tocar lo que SON trabajos («Standalone jobs», «New job here») ni el «job» de MYOB, y las claves internas siguen (la columna «Job» del editor de chats, rotulada `t("Project")`). H1 el ID del trabajo en «Earned, not invoiced» y «Contract still ahead» (`projects_ui._nom_trabajo`; una obra de nombre repetido, con `etiqueta_proyectos`); H2 los trabajos de prueba JOB-0004…0007 y JOB-0010 BORRADOS (sumaban $1,000 de mentira en «Work to bill»); H3 cotización → trabajo: el tipo sale de sus líneas (`quotes_ui._tipo_de_lineas`, el del servicio que más vale; nacía en el primero, Cages); H4 «Quoted vs. actual» de un trabajo (`quotes.comparacion` lo sabe: «Expected profit» con la regla de su ficha, hecho «Actual profit · the job is done», sin proyección ni «no progress», y el botón abre su ficha en Projects → Jobs); H5 JOB-0003 con su coste cotizado (2310.0, de COT-0005: ganancia 508.2; salía al 100 %) (`sueltos/datos_v728.py`, copia en `C:\CopeX\migraciones\v728`). Fuera de la app: la captura de WhatsApp en `C:\CopeX\whatsapp` (`whatsapp_puente.CARPETA`, o `COPEX_WHATSAPP`; la de D: parada y sin borrar); `exportar_hojas.py` (las hojas de Google a xlsx POR ID: el maestro y cada `Groups.SheetID`, en solo lectura); la copia de `copia_copex.ps1` programada (`\COPEX\COPEX copia` cada noche a las 02:30, y `backup_survey.ps1` la lanza tras cada despliegue; registro en `C:\CopeX\copias`). medido en producción como oficina (Bobo) en el navegador integrado, chip y pestaña «COPEX v728»: el Home «Work to bill $3,951 · 4» (era $4,951 · 6) → Summary «Earned, not invoiced — $3,951» y en «Contract still ahead» «Manly Pacific Hotel — Lift delivery (JOB-0003 · job) · $2,818»; Profitability JOB-0003 «price $2,818 · profit $508» y «Jobs' profit $1,069»; Quotes → 0011 v2 «Quoted vs. actual — … (JOB-0008)» con «Actual profit $561 · the job is done · you quoted $51», y «Open … (JOB-0008)» → su ficha (`&j=JOB-0008`); Planning «Assigned today» y «9 running projects with nobody this week»; WhatsApp «Project group», «0 with no project yet» y «last signal 07/12 09:49» (el puente, ya desde C:); H3 con los datos REALES en solo lectura (AppTest con el arnés): 0011 v2 (CAT-00008) → «Delivery». Visto al medir: la 1ª pasada de la tarea de la copia falló en los 7 pasos de Drive —Claude es una app MSIX y su %APPDATA% está VIRTUALIZADO: la config de rclone vive en el LocalCache del paquete y la tarea no la veía— (arreglado en el commit de documentación: `copia_copex.ps1` la busca allí y la pasa en `RCLONE_CONFIG`; la 2ª pasada, desde la tarea, a Drive); a 800 px se cortan 3 cabeceras de las cifras de Planning (también «Clocked in now», desde v725) y «Project gro…» en WhatsApp → Chats (a 1024 cabe; «Person» se corta a 1024) · verif_v728 65/65; al día con su razón verif_v501, v551, v565, v575, v607, v639, v644, v646, v647, v666, v670, v673, v676, v677, v690, v694, v695, v703, v706, v711, v718, v719, v723, v724 y v725 (textos re-apuntados al nombre nuevo) · romper_v728 27/27 (en la 1ª tanda escapó «Expected profit con la proyección de una obra»: la trampa 1, la ganancia del trabajo y la cotizada valían las dos $51; ahora se prueba también con 77) y las 63 afectadas, todas cazadas (v452 7, v453 6, v470 13, v501 11, v506 12, v507 12, v510 14, v514 15, v517 28, v519 13, v523 30, v524 19, v525 16, v547 6, v548 4, v551 21, v565 9, v568 24, v571 15, v572 2, v575 10, v576 5, v586 15, v589 19, v598 10, v607 37, v609 11, v623 30, v625 63, v636 104, v639 50, v641 50, v643 70, v644 71, v646 62, v647 41, v649 32, v665 32, v666 28, v669 25, v670 31, v673 27, v676 22, v677 51, v678 35, v683 10, v690 28, v691 40, v692 19, v694 31, v695 28, v697 15, v701 13, v703 30, v706 6, v710 23, v711 7, v718 25, v719 29, v722 38, v723 24, v724 15, v725 23), 4743 anclas vivas (re-ancladas al texto nuevo en romper_v470, v510, v565, v568, v571, v572, v586, v623, v636, v641, v643, v666, v670, v673, v677, v690, v703, v722, v723 y v724) · suite 337/337 (en la 1ª suite, 15 rojos: 13 caducados por el nombre nuevo —verif_v551, v607, v644, v647, v666, v670, v676, v677, v690, v694, v703, v723 y un ancla muerta de romper_v677— y 2 de verdad: verif_v572 —en la ficha del cliente, el pie «across its projects» pasaba de 15 caracteres: «of its projects», «clocked on them»— y verif_v722 —un `KeyError` en WhatsApp → Chats: el renombrado en masa cambió la clave `r["Job"]`, devuelta—) |
| v727 | **El dinero de los trabajos (JOB-####)**, con las maquetas E1–E3 aprobadas por el usuario (`C:\CopeX\diseno\trabajos_v727`): la ficha con «Money» (precio sin impuesto, coste = horas × tarifa + recibos, ganancia, facturado; `finance._revenue_trabajo`: un aislado vale su PRECIO y su ganancia resta el mayor entre lo gastado y el coste con que se valoró mientras no esté hecho —la regla de v701—; cancelado, lo facturado; el de una obra no vale nada por su cuenta, `trabajo_obra`), «Upload receipt» y «Close and invoice» (cierra y abre la factura con su cliente, su línea y su precio; E1: sin precio lo pide ahí, con su coste a la vista); los trabajos de una obra entran en el COSTE de su obra (`expenses.costo_trabajos`: Costs, Expenses, Profitability, el P&L) sin tocar su avance, «behind», curva S ni SPI (T5); Finance con trabajos (Summary: «Earned, not invoiced» cuenta un aislado desde Done, a su precio; Profitability «Standalone jobs» y el total obras + trabajos; Expenses «Standalone jobs»; Hours «charged to projects and jobs» y un día olvidado también en un trabajo; P&L, Accounting y el asistente); el Home (E3) con «Open jobs» y «Work to bill» con trabajos; aceptar una cotización → «A project / A job» (E2: el trabajo, siempre aislado, a su precio y con su coste y horas cotizados); el buscador encuentra un ID viejo («PRJ-0033» → JOB-0003 «was PRJ-0033», el alias `desde`); y «job» → «project» en el Home, el buscador y Finance (el resto, en v728). Fuera de la app: `copia_copex.ps1` (la copia de C:\CopeX en Drive, sin la llave de WhatsApp) y las rutas de los guardianes de D: a `C:\CopeX` («ya no vamos a usar más el disco D»). medido en producción como oficina (Bobo) en el navegador integrado, chip y pestaña «COPEX v727»: el Home con «Open jobs 1» → Projects → Jobs y «Work to bill $4,951 · 6» → Summary con la lista (Parramatta $3,661 y los trabajos con «· job»); JOB-0003 con «$2,818 · accepted quote 0002» y «$2,818 to invoice»; Profitability «Standalone jobs» (JOB-0001…0006) y «Projects' profit $22,199 · Jobs' profit $3,818 · Total $26,018»; Expenses «Standalone jobs» con su ID; Hours «charged to projects and jobs»; y lo que ESCRIBE, en producción con la cotización de prueba 0011 v2: aceptarla → «A job» (Delivery) → JOB-0008 ($561, coste cotizado $510, 6 h) → «Mark it done» desde la oficina → el Home a «Work to bill $5,512 · 7» → «Close and invoice» → factura No. 0016 ($561 + GST, la línea con `proyecto_id` JOB-0008, sin enviar a Xero) → la ficha «Invoiced $561 · 1 invoice(s)» → archivado, y el Home de vuelta a $4,951 · 6 (leído en la hoja en solo lectura); ejercicio contra la hoja real (`sueltos/ejercitar_trabajos_v727_real.py`, 22/22: E1 —sin precio, por facturar 0; hecho, el precio tecleado al cerrar, por facturar 300 y en la lista de lo ganado; un recibo de 25 en su coste y su ganancia 275—, T5 —un recibo de 40 en un trabajo de QA V725 A sube 40 el coste de la obra sin tocar su avance; el trabajo, `trabajo_obra` y nada por facturar— y limpieza: recibos borrados, el de la obra cancelado y archivado, el aislado borrado). Visto al medir: en «Earned, not invoiced» los trabajos van SIN su ID (dos líneas iguales «C8 — Test delivery (v726) · $500 · job»), y los dos de prueba de v726 (cerrados y archivados) cuentan $1,000 en «Work to bill»; el tipo del trabajo desde una cotización nace en el primero (Cages) aunque la línea sea de Delivery; el «Quoted vs. actual» de la cotización habla de avance con un trabajo; JOB-0003 (convertido en v726) sin el coste cotizado, con su ganancia al 100 % · verif_v727 111/111; al día con su razón verif_v310 y v313 (el nombre de un `except … as e` no es libre: trampa 3), v397, v469, v566, v567, v568, v569, v577, v579, v643, v673, v703, v707, v710 (y apretado: la cuenta exacta con trabajos, contada), v713, v716 y v726 · romper_v727 40/40 y las 39 afectadas, todas cazadas (v442 6, v446 7, v469 9, v483 15, v487, v522 17, v559 35, v564 38, v566 25, v567 9, v568 24, v569 18, v570 15, v577 35, v579 23, v587 8, v598 10, v600 41, v639 50, v643 70, v663 21, v664 29, v669 25, v673 27, v677 51, v681 36, v689 26, v692 19, v701 13, v702 16, v703 30, v707 19, v708 9, v710 23, v713 31, v716 11, v722 38, v725 23, v726 55), 4715 anclas vivas (re-ancladas romper_v566, v568, v569, v643, v664, v669, v689, v701, v707, v710 —y una nueva: la frase con trabajos—, v716 y v726) · suite 336/336 (en la 1ª tanda, 19 rojos: los caducados de arriba; en la 2ª, 2 roturas escapadas en romper_v664 y v669, la trampa 1: la rama nueva del trabajo repite el código y el `in` del guardián pasaba con la de la obra rota —verif_v664 mira ahora cada fila de la factura por AST, verif_v669 la rama de la obra entera—) |
| v726 | **Los trabajos que no son obra (JOB-####)**, con las decisiones del usuario (D1–D4, T1–T5: «que se gestionen de una manera completa, casi como un proyecto»): un trabajo es una fila de `Projects` con ID `JOB-####` (`core/jobs.py`, `projects.es_trabajo`) y reutiliza fichaje, documentos, tablero, ruta y credenciales; `list_projects` los oculta por defecto (`incluir_trabajos`), así que la cartera, el avance, «behind», la curva S y el SPI siguen siendo de obras (T5). Tipos por empresa en la hoja `JobTypes` (nombre, color, aislado o dentro de una obra, credencial, checklist, el servicio del catálogo que lo valora y si pide Pre-Start; «Add the usual ones»: Delivery sin Pre-Start, Cages y Scaffolding con él). El ciclo To schedule → Scheduled → In progress (al fichar) → Done (el campo, con una foto y una línea, D4/T4) → Closed (la oficina); On hold, Cancelled y Archived con «Restore» (lo archivado vuelve como estaba; lo cancelado, a To schedule: la regla de v340). Aislado o dentro de una obra (`ParentID`, D3); el precio del aislado, del servicio del catálogo (coste + margen, editable) o tecleado (T3). Pantallas: Projects → Jobs (`core/jobs_ui.py`: cifras que filtran, lista por estado, ficha, alta y tipos); en el tablero se elige un trabajo concreto o «New job here» en una línea (T2: el catálogo TRB, vacío en todos los libros, se retiró; copiar la semana no arrastra trabajos); el campo los ve en My projects → My jobs, ficha en ellos y su Pre-Start va según el tipo; el buscador los encuentra, `&j=` abre su ficha, un enlace a una PRJ convertida abre el trabajo y la guía del asistente los cuenta. «Delivery» y «Other» dejan de ser tipos de obra: la cotización solo crea obras, siempre con NS (aceptarla como trabajo, en v727). Conversión en cliente1 (T1, `sueltos/convertir_trabajos_v726.py`, tras desplegar): PRJ-0028 → JOB-0001 (Delivery, Closed), PRJ-0029 → JOB-0002 (tipo nuevo «Repair», On hold), PRJ-0033 → JOB-0003 (Delivery, To schedule, $2,818.20 de COT-0005, que apunta al trabajo), PRJ-0041 borrada, 13 celdas del tablero re-apuntadas (lo de una obra que se borra sale del tablero: `delete_project` no lo toca); copia en `D:\CopeX\migraciones\v726`; las PRJ viejas solo quedan en la historia (rastro de cambios, resúmenes del día). Visto en las tandas: «25:00» tumbaba la validación de horas y las buenas se guardaban como `time` (`_hhmm`); una acción diferida sin el cerrojo de empresa; un cliente o servicio inactivo se borraba al editar (`ui.opciones_con_actual`); el icono de Maps doble; claves de desplegable; lo archivado sin vuelta (v340); la guía sin Jobs; y en la cotización una rama muerta (la fecha de fin de un tipo sin plan, quitada). medido en producción como oficina (Bobo) en el navegador integrado, chip y pestaña «COPEX v726» (con el panel sin pintar, por el iframe de la app): Projects → Jobs con To schedule 1 · This week 0 · In progress 0 · Done 0 · Closed 1 («this month · 1 in all»), las cifras filtran la lista y JOB-0003/0002/0001 por estado; JOB-0003 (`&j=JOB-0003`) con la checklist de Delivery, «$2,818 · accepted quote 0002», 6 h estimadas y su historia («converted from the project PRJ-0033…»); el Home de 17 a 16 «Active jobs», Behind 17 → 16 y Overdue 5 → 4 (la entrega de Manly ya no cuenta, T5), y la cartera «20 of 20» sin ningún JOB; ejercicio contra la hoja real (`sueltos/ejercitar_trabajos_v726_real.py`, 24/24: con día y cuadrilla → el tablero con su franja, reprogramar lo mueve, el campo lo ve, Done sin su línea no, cerrar, archivar, «Restore», y cancelar → «Restore» → To schedule; la 1ª pasada dio 2 FALLOS en falso: la sonda buscaba el día por la fecha y el tablero lo guarda como «lun»…), los 4 de prueba archivados (JOB-0004…0007) con «Restore» en su ficha. Visto al medir: el buscador no encuentra un ID viejo («PRJ-0033», 0 resultados; el enlace sí lleva al trabajo) y el Home sigue llamando «jobs» a las obras («Active jobs», «jobs past their end date») · verif_v726 122/122; al día con su razón verif_v295, v306, v340, v465, v487, v512, v551, v558, v587, v653 y v713 · romper_v726 55/55 y las 24 afectadas, todas cazadas (v446 7, v451b 5, v469 9, v470 13, v487, v512 22, v551 21, v558 26, v564 38, v580 36, v587 8, v630 26, v641 50, v643 70, v646 62, v664 29, v667 33, v676 22, v713 31, v717 30, v722 38, v725 23), 4673 anclas vivas (re-ancladas romper_v487, v551, v676 y v713, que apuntaban al catálogo retirado o a llamadas que v726 cambió; retirada una de romper_v587, con su razón) · suite 335/335 (en la 1ª tanda, 19 rojos: los caducados de arriba y los de verdad, arreglados; en la 2ª, 1 rotura escapada en romper_v587: la rama muerta de la cotización) |

_(y 659 versiones anteriores en `HISTORIAL.md`)_
