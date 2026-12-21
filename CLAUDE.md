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
`PYTHONPATH=guardianes/arnes` no lo llevaba: desde v750 se relanza ella con él (abajo). Lo que imprime la suite al final (`Escriben en la hoja real`, `Salen a otros sitios`) se lee. Un rojo enseña su primer FALLO y su detalle (`ROJO ↳`, v658); el arnés reintenta 5 s el apunte de un intento (con el registro bloqueado un instante se perdía en silencio) y si no puede, el guardián sale en rojo.
⚠️ La suite corre en paralelo (`run_suite.py --procesos=1`, de uno en uno) con `cwd=survey_app` (lo
hace el runner), y pasarse de 50 lecturas/min es ROJO. ⚠️ **Nunca en paralelo con una batería** (v455):
las baterías modifican el árbol y lo restauran. La suite NO (v573: `run_suite.py` pone en rojo al
guardián que cambie un byte del código de la app; un guardián valida sus sondas EN MEMORIA).
`run_suite.py verif_v57` filtra por nombre; para desplegar, siempre entera. Lo que generan al correr
está en `.gitignore` — en especial las fotos de la hoja, que son **datos reales**.
⚠️ Las baterías viejas no llevan `if __name__`: **importarlas las EJECUTABA**, y cortar su
salida (`Select-Object -First`) puede dejar un fichero roto a medias (v569: se libró).
⚠️ Y una batería que no entiende `--anclas` se EJECUTABA entera con él: nunca con `timeout`
(v600: cortada, dejó dos roturas en catalogo_ui y projects_ui — vistas en el diff y restauradas; v749: una en
`ausencias.py`, y SIN el arnés).
⚠️ **Desde v750 cada batería se protege sola**: su PRIMERA sentencia (tras el docstring) es
`__import__("bateria_segura").proteger(__name__, __file__)`. Importada → `ImportError`; con una opción que su
texto no menciona → PARADA (sale con 2); lanzada sola → se RELANZA con el arnés y al acabar dice lo que intentó
escribir y si dejó el código cambiado; en la tanda no hace nada. Una batería NUEVA empieza por esa línea
(verif_v750 lo exige a todas, y no lanza nunca una que no la tenga). `baterias_afectadas` no cuenta un cambio
que sea SOLO esa línea. La guarda va SIN «_» delante: la huella de la tanda no mira los `_*.py`.
⚠️ `check_anclas_roturas` (con `anclas_lectura.py`, v575) sitúa el ANCLA de cada rotura por la
posición que le da su batería y exige CERO muertas, ilegibles o sin forma: una batería
nueva se escribe en una forma legible (o se le enseña la forma). Y una batería solo
restaura lo que RESPALDA: romper_v438 dejó `stages.py` roto al anclar fuera de su `F`.
⚠️ v752 · `anclas_lectura` lee el fuente TAL CUAL, como la batería (`newline=""`): con saltos universales, un `.py`
en CRLF daba por vivas anclas que la batería no encontraba (romper_v595, 3/20). El código va en LF (`.gitattributes`
`*.py text eol=lf`; verif_v752 exige 0 CRLF): un script que escriba un `.py` en Windows, con `newline=""`.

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
│   ├── estado_vivo.py      # pasada(): las entradas de las 5 herramientas sobreviven a cambiar de sección, mientras sea la MISMA obra (v534-v535); respetar(h, obra): lo cargado a propósito es de SU obra (v539); olvidar() ASIGNA el valor por defecto y vacía las tablas de lo medido con una tabla editable nueva (v540); al_pintar(): se olvida solo al pintarse con OTRA obra real, sin obra nunca (v541); tabla_nueva() al REEMPLAZAR una tabla editable, y el Survey empieza de cero de una obra a otra (cambio_de_obra) salvo lo duplicado (adoptar_siguiente) (v542); de_la_cuenta(): los datos de trabajo son de UNA cuenta (v535). Lista CERRADA; al_parar()/seguir(): tras un `st.stop()` (entrada, expulsión, contacto) suelta los controles (v764, trampa 63)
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
│   ├── ui_common.py        # elegir() sin preseleccion + confirmar_borrado() (v139) + etiquetas_al_dia() (v749)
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
│   ├── route_ui.py         # 🗺 Ruta del día (v270): obras ordenadas para ir a terreno + link a Google Maps; oficina rediseñada en v740 (dia_de_ruta, _estado_dia = la regla del Home, pin con estado, «Stops in travel order», tabla plegada; v741: la barra se compacta y mapa | paradas se apila por el ancho del PROPIO bloque, `@container`, también con el menú lateral abierto)
│   ├── location_ui.py      # location_picker: dirección→coordenadas (Google Geocoding + respaldo OSM) + pin en mapa (v193/v268)
│   ├── clientes.py/_ui     # 👥 Contactos = CRM de clientes (hoja Clientes, v254-256)
│   ├── invoices.py/_ui     # facturas: cobrar + PDF (v257-261)
│   ├── payroll.py/_ui      # nóminas y colillas: pagar + PDF (v257-261)
│   ├── inventory.py/_ui    # 📦 Inventario de activos con QR, movimientos y depreciación (v263-265)
│   ├── expenses.py         # costos: compras + mano de obra + presupuesto + P&L (v105+)
│   ├── orders.py           # órdenes de compra = dinero COMPROMETIDO (hoja Ordenes, v343)
│   ├── auditoria.py        # rastro de cambios: quién tocó margen/tarifa/fechas (hoja Auditoria, v342)
│   ├── tareas.py/_ui       # «To-do» de la obra (hoja Tasks, v615): UNA lista por obra; marca cualquiera; para quién (`#office` o uno de la cuadrilla) y para cuándo (v747);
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
    (lo vigila `verif_v617`); los de UN campo lo conservan (la caja de «To-do» lo perdió en v747: lleva «For» y «By»). ⚠️ Y al teclear desde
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
    ⚠️ Desde v750 la guarda lo impide (importarla da `ImportError`), y también lanzar una con una opción que no
    entiende o sin el arnés: lo que mordió en v600 y v749 con la regla escrita aquí delante.
    ⚠️ v767 · y una rotura no se pone «a mano» para probar un guardián: el `finally` que la quitaba falló en Windows
    (fichero abierto, Errno 22) y la dejó puesta en `prestart_ui.py`. Para eso está la batería, que restaura y lo dice.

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

62. ⚠️ **Un `selectbox` cuya ETIQUETA cambia con los datos guarda la vieja en la caja cerrada, y pierde lo elegido.** (v749)
    Con la clave fija, Streamlit 1.67 pinta tras la pasada que cambia el recuento la etiqueta de antes («All (18)» con
    19 archivos), y en el clic SIGUIENTE el navegador, que no la encuentra, vuelve a la PRIMERA opción (medido en una
    mini-app). AppTest no lo ve: manda la etiqueta con la `format_func` de ahora. → `ui.etiquetas_al_dia(clave,
    opciones, etiqueta)` JUSTO antes: si cambian las etiquetas, ASIGNA el valor que ya tenía (trampa 31) y el guardián
    mira `proto.set_value`. verif_v749 barre la app (un dato en la etiqueta → el ayudante o EXENTO con su razón).

63. ⚠️ **Una pasada PARADA (`st.stop()`) no limpia el estado de los controles que no pintó.** (v764) Streamlit 1.67 solo
    lo hace al acabar una pasada entera (`_on_script_finished`, `if not premature_stop`). Tras la entrada (o la expulsión,
    o la puerta del contacto) el navegador recrea los controles con su valor POR DEFECTO y el servidor sigue con el de
    antes; un «si no está, asígnalo» no manda nada (Codex W12/W15: «Tax 0» con el 7,5 % guardado). → `estado_vivo.al_parar`
    suelta los controles en la primera pasada de esa pantalla (los datos de trabajo y las herramientas se quedan) y
    `seguir` al dejarla; un `st.stop()` nuevo fuera de esas tres de app.py pone verif_v764 en rojo. AppTest lo ve en
    `proto.set_value`.
    ⚠️ v767 · el gemelo: en una pasada ENTERA Streamlit ya borra el estado de lo que no pintó, así que una guarda
    «solo en el cambio» es doble ahí y su rotura se escapa; es la única si la pasada del cambio se corta con un
    `st.rerun()` (un botón): por ese camino se prueba.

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
  ProyectoID·Nombre·Tipo·DriveID·SubidoPor·Fecha·HandoverItem·**DocID·Rev** (`add_document` escribe las 9;
  DocID y Rev vacías = un documento él solo, su Rev A). Tipos: plano/informe_cliente/informe_admin/matriz_survey/
  foto/certificado/otro.
- ⚠️ **Revisiones (v748, D2)**: solo los de subir a mano (`projects.REVISABLES`). Una revisión es una fila MÁS con
  `DocID` = el DriveID de la A y la letra siguiente (`add_revision`); `documentos(pid)` agrupa (una fila vieja solo
  se une si su DriveID es un DocID explícito) y la vigente es la de letra mayor. Lo que «usa» un documento
  (expediente de entrega, asistente) lee `documentos_vigentes`, nunca `list_documents`. «Make current» COPIA la
  fila vieja con la letra siguiente (no borra nada); Delete quita la vigente (`delete_document_record(…, rev=)`) y
  el archivo de Drive SOLO si ninguna otra fila lo usa. El campo ve solo la vigente.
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


## Últimas versiones desplegadas (v767 = actual)

Historial COMPLETO — las secciones detalladas y el índice de las 440 versiones — en
**`HISTORIAL.md`**. Abrilo solo para el detalle de una versión puntual; no lo cargues entero.

| Ver | Cambio principal |
|---|---|
| v767 | **Trabajos, clientes, To-do, partes y cotizaciones (A13); agrupaciones, localizaciones, inventario, Library y el expediente (A14); toda fecha de la hoja por `num.parse_date` (A15); el peso mínimo 0.1 (D1); y el redondeo de las colillas de antes de v766** (informes de Codex del 21/12, 7ª de v761–v769, `C:\CopeX\reportes_codex\validacion_2026-12-21.md`; «Dale con a / No dejes nada pendiente»): (A13) un trabajo con fotos y sin Drive no se marca hecho («Drive is not connected, so the photo could not be saved: nothing was marked.») y la tarjeta pregunta si enviarlo sin la foto (`_sin_foto_pendiente`, Yes/No); el precio de una línea conserva la cantidad; renombrar un cliente con el nombre de otro de la empresa se rechaza ANTES de guardar (`clientes.problema_nombre`; se guardaba y luego decía que no); un comentario de To-do igual del mismo autor no se repite (`comentar(…, unico=True)`; la nota de reabrir pasa `unico=False`); un parte IGUAL (autor, día y texto normalizado, `daily_log.igual`) pregunta antes de guardarse otra vez («You already saved this same daily log for that day (…). Save it again?»), y el asistente no lo duplica al confirmar («That daily log is already saved (…): nothing new was saved.»); la versión nueva de una cotización lleva el nombre de HOY del cliente si es de la empresa. (A14 + D1) `projects.PESO_MIN = 0.1`: un peso de 0 tecleado en una agrupación se rechaza con su mensaje (`problema_peso`; uno de 0 ya guardado no bloquea), y `set_grouping_members(…, antes=)` escribe SOLO las filas que la persona cambió (AGL04: guardar pisaba lo que otra sesión había añadido) y dice cuáles no pudo guardar; `nombre_de_respaldo` no casa por nombre cuando hay dos obras con ese nombre (horas, gastos, el expediente y `datos_asociados` iban a la equivocada); Locations avisa ANTES de las cifras si no pudo leer horas o costes; el Pre-Start usa la MISMA lista que Fichaje (`timeclock_ui._proyectos_para`): quien no tiene asignación ve las obras de la empresa, como al fichar (antes podía fichar en una obra y no hacer su Pre-Start, que v717 exige para salir); un activo con fecha de compra futura no se da de alta ni se guarda (`inventory.problema_compra`, antes de subir la foto), uno «en reparación» nace en mantenimiento y su valor no pasa del de compra ni baja de 0; Library sin Drive no borra la ficha; el expediente nombra a quien trabajó de verdad (`handover.quienes_trabajaron`) y una celda con muchos nombres largos dice cuántos y los lleva al índice («Files in this package»). (A15) `num.parse_date` (día primero; ISO, DD/MM/YYYY, DD-MM-YYYY, YYYY/MM/DD) en Invoices (días de retraso), el avance por etapa (y su tope de hoy), WhatsApp, Time fixes, credenciales, Finance, Payroll, el fichaje (`_to_date`, `proyectos_por_usuario_dia`, `jornadas_abiertas`), el Pre-Start (`de_hoy`, el orden de la lista por fecha, hora y alta, y `hoy_de_obra` prefiere el que firmó esa persona), los partes, las reclamaciones, el resumen del día y su envío; una red AST en verif_v767 (exentos con su razón). Pre-Start y False car se pasan el día pasado elegido entre ellos (solo oficina, solo al cambiar). (v766) «Hours clocked after their payslip was generated» ya no enseña el redondeo de las filas de una colilla de antes de v766 (`_segmentos_como_antes`, `guardadas`: Bobo +0.01 h). `NEGOCIO.md`: las agrupaciones (peso mínimo y solo lo cambiado), el parte repetido y el Pre-Start con las obras del fichaje y las fechas. Medido en producción como oficina (Bobo), pestaña cargada en v767: Payroll → «Hours clocked after their payslip was generated» ya no enseña a Bobo (+0.01 h, el redondeo); queda «hjg,ujgjg +0.23 h», que es REAL (en la hoja, solo lectura: NOM-0002 creada el 09/11 a las 10:53 y un fichaje de 14:48 a 15:02 ese día, 0.2311 h); Locations → «Alexandria Warehouse», sin aviso (las lecturas salieron bien); Groupings → AGR-0003 con los pesos 50/50 en la tabla y «Save the group's projects» sin cambios → «No changes to save.» sin escribir; Pre-Start de PRJ-0034 → 15/11, 22/10, 21/10 y «Latest 15/11/2026»; Inventory → alta con la compra el 15/01/2027 → «The purchase date cannot be in the future.» y siguen 6 activos. Sin medir en producción, a propósito, con AppTest: el campo sin asignación en el Pre-Start (no hay cuenta de campo), el parte repetido (escribe un parte), el trabajo sin Drive, el aviso de Locations (hace falta que una lectura falle) y el día entre Pre-Start y False car. verif_v767 115/115 · romper_v767 53/53 · tanda: 1ª, suite 360/377 con 17 rojos: dos míos (el tope de hoy del avance por etapa con `.date()`, que el reloj sustituto de 7 guardianes no tiene → `strftime` como antes; y «hours» comparado sin `t()` en Locations → un diccionario), seis al día con su razón (verif_v422 y v726: el Pre-Start = la lista de Fichaje; v516: el «No» del parte repetido también vacía la caja y «de hoy» por fecha; v525: «2026/09/29» ya se lee; v604: los cortes `[:10]` de Invoices y WhatsApp se fueron; v663: el rango trae `guardadas`) y los demás, caídas de la conexión con la hoja o arrastrados por los dos míos (verdes solos); 2ª, suite 376/376, 35 baterías viejas en verde y 5959 anclas vivas, y romper_v767 52/53: «el día se pide en CADA pasada» se escapaba CON razón (en una pasada entera Streamlit ya borra el estado del Pre-Start que no se pintó: la guarda es la única solo si la pasada del cambio se corta con un `st.rerun()`, trampas 55 y 63) → verif_v767 lo prueba por ese camino; romper_v767 sola: 53/53, sin dejar nada cambiado. Al comprobar esa rotura a mano (ponerla, correr el guardián, quitarla en un `finally`), Windows tenía el fichero abierto, la restauración falló y la rotura quedó puesta en `prestart_ui.py`: vista al momento y quitada antes de la batería y del despliegue (lo desplegado es lo de la tanda). Antes, al escribir: 18 anclas muertas re-ancladas con su razón en 16 baterías (la misma rotura cada una), una repetida en romper_v529 (la línea nueva del «No» lleva un comentario), y verif_v563 (su sustituto acepta `antes=`) y verif_v726 (el Pre-Start = la lista de Fichaje) al día con su razón. |
| v766 | **Nóminas, horas y previsión (A12) y D5, la regla del 10 % en todas partes: horas EXACTAS en la obra, Horas y la nómina; un pago tardío en un día de ausencia ya pagada no paga ese día dos veces; el super y la retención al % de la colilla (guardado; solo PAYG y Superannuation); el editor de conceptos conserva lo suyo; la conciliación con los demás devengos; Horas día a día; «% used» de las obras con presupuesto; el exceso de presupuesto sin tolerancia; y «Paid» no acusa** (informes de Codex del 21/12, 6ª de v761–v769, `C:\CopeX\reportes_codex\validacion_2026-12-21.md`; «Dale con a / No dejes nada pendiente»): (D5) `expenses.publica_prevision(av, total, pres)`, la regla ÚNICA: la cifra de cierre sale desde el 10 % de avance (`AVANCE_MIN_PROYECCION`) o con lo gastado ya por encima del presupuesto; `cost_projection` marca `prematuro` y entonces no publica proyectado, desvío ni método (la ficha y el asistente, `cost_at_completion_too_early`), y `group_expenses` lo aplica fila a fila (Expenses y el Home: con un 5 % salía «$1,700 at risk», AS12/AS18/ASL04); Expenses explica el «—» de Forecast con avance. (ASL02) «% used» = lo gastado por las obras CON presupuesto sobre su presupuesto (las compras sin obra y las obras sin presupuesto lo inflaban: 85 % en vez de 45 %). (ASL05) la ficha, con lo gastado por encima del presupuesto, «**$X over budget** already: **$G** spent of the $B budget.» en rojo, sin la tolerancia del 2 % (que es solo de la proyección), y «At this rate it will cost $P.». (AYL04) `group_hours` acumula por DÍA (`por_dia`): un día con más horas de obra que de jornada se marca aunque el periodo cuadre (`dias_indet`, `exceso_obra`), y Horas dice «+X h» con las fechas (« — DD/MM»); el pie ya no dice «Fixed from v150 onwards». (AYL05) `timeclock.horas_fila(r, abiertas=True)`: las horas de una fila salen de sus MARCAS sin redondear (`_row_segmentos` ya no usa las `Hours` guardadas en una fila de un día; si el Clock Out no se lee, sí); la usan el coste (`expenses._horas_de`), `project_hours` y `project_hours_bulk` (sin las abiertas); `horas_por_usuario_rango` da también `exactas` y `jornada_y_proyecto(exactas=True)` no redondea; `payroll.generar` multiplica las exactas y guarda `Hours` con 4 decimales: 451 min a 48 $/h = $360.80 en todas partes (era 7.52 h × 48 = $360.96). (ATL03) `horas_sin_pagar` mira la ausencia pagada de AHORA (`ausencias.horas_pagadas_grupo`, un día = una jornada) y da `aus_dif` (solo el recorte) y `dif_exactas`; `saldar_horas(…, aus_horas=)`: en una SIN pagar recorta la ausencia (`_recortar_ausencia`, desde la última, con sus horas y su etiqueta) y suma las horas (550 → 400 en el caso de Codex); en una PAGADA, el ajuste lleva un devengo negativo «Paid absence replaced by clocked hours — -X h» (net $0.00); la pantalla lo dice antes del botón («Their paid absence on those days goes down by X h (it was Y h)…»). (ATL04/ATL05) el % de PAYG y super se guarda en el concepto (`pct`) al generar y al saldar; en una colilla de antes, el de la empresa si cuadra, el de su LOTE (misma empresa, periodo y minuto de creación, sin ajustes) y si no el redondo más cercano (`_pct_de`: 0.07 de 0.90 cabe en 7.5 % y en 8 %); solo PAYG y «Superannuation» cuentan (un aporte fijo de 25 lo hacía 18.25 %); los importes con `_redondeo` (mitad hacia arriba); el mensaje dice los % usados. (ADL03) el editor de conceptos conserva `origen`, `pct` y `horas` por fila si el tipo no cambia; con otro importe quita el `pct` y escala las horas. (ADL04) `conciliacion_mo` cuenta los demás devengos (`otros_devengos`, línea «+ other earnings in payslips (bonuses, allowances)») y va con las horas exactas: «real cost of labour» = el coste de nóminas del P&L. (AT12) «Paid» mira quién tiene colilla en TODAS las del periodo, no en las del filtro. El PDF de la colilla lleva su ID en el nombre. `NEGOCIO.md`: la colilla con las horas exactas, el pago tardío y el % guardado; la cifra de cierre desde el 10 % en todas partes; la conciliación con los bonos y Horas día a día. Medido en producción como oficina (Bobo), pestaña cargada en v766: Finance → Expenses → $85,527, budget $655,245, «% used» 13 % (en local, con los motores y el arnés: $85,305.24 de las obras con presupuesto / $655,245), Forecast $63,943 (= la suma de los proyectados, $63,942.93) y la explicación del «—»; PRJ-0049 (0.5 %, $170 de $1,360) → Costs: «COST AT COMPLETION —» y «Too early to project the cost: $170 spent so far with <1% progress…» (antes $33,998 al ritmo); PRJ-0047 (4.1 %) también prematura en el motor; Hours «All» → 98.2 h de jornada y 85.2 de obra, ningún día con más obra que jornada (motor: `dias_indet` vacío en las 3 personas) y $4,564 = el Labour de Expenses; Payroll «Paid» + 10/11 → 16/11 → «No payslips in this filter.» sin acusar a nadie; Summary «All» → Reconciliation: $4,563.64 cargado, «real cost of labour» $1,658.72 = el coste de nóminas del P&L, sin línea de otros devengos (cliente1 no tiene bonos; motor: `otros_devengos` 0). Sin medir en producción, a propósito, con AppTest: el titular «over budget» (el presupuesto solo se cambia con «Save changes» de Data, que avisa a la cuadrilla asignada), el pago tardío y el ajuste (escriben colillas), el % ambiguo, el editor de conceptos y el nombre del PDF. Visto al medir → v767: «Hours clocked after their payslip was generated» enseña «Bobo · +0.01 h (NOM-0004: 0.02 h; clocked now: 0.03 h)»: no son horas fichadas después, es el redondeo de cada fila de una colilla de antes de v766 (0.0219 + 0.0044 h por las marcas, 0.02 + 0.00 guardadas). verif_v766 69/69 · romper_v766 44/44 · tanda: 1ª, suite 372/375, tres rojos A PROPÓSITO, al día con su razón: verif_v313 (su sustituto de `jornada_y_proyecto` sin `exactas`), verif_v663 (`horas_por_usuario_rango` devuelve también `exactas`) y verif_v671 (el ajuste guarda el `pct` del super y «Settle» pasa la ausencia, `aus_horas`); 2ª EN VERDE: 375/375, 15 baterías (romper_v766 44/44 y 14 viejas) y 5904 anclas vivas, en 43:54. Antes, al escribir: verif_v697 al día con su razón (su sustituto de `cost_projection` lleva `prematuro`); 11 anclas muertas re-ancladas con su razón en romper_v430 (4), v453 (2), v574, v671 (2) y v697 (2: la ficha lee `prematuro` y la excepción del presupuesto vive en `publica_prevision`), la misma rotura cada una. |
| v765 | **Cobros, facturas y exportes (A9): un cobro de 0, a una anulada o a una cobrada entera no se apunta y el saldo de antes sale de la lectura fresca; el alta no elige OTRO cliente; «Collected» = su tarjeta; un parte de horas incompleto no se descarga ni va a Xero; el exporte dice qué deja fuera y lo que no cuadra; reclamaciones (A10): con neto ≤ 0 o sin leer las facturas no se emite y el PDF de una vieja cuenta lo de su día; D4: el P&L con las compras SIN GST, como el exporte; y el aviso del emisor, solo con el PDF** (informes de Codex del 21/12, 5ª de v761–v769, `C:\CopeX\reportes_codex\validacion_2026-12-21.md`; «Dale con a / No dejes nada pendiente»): (A9 · cobros) `invoices.registrar_cobro`: un importe ≤ 0 (o que no es un número) → «A payment has to be more than 0: nothing was recorded.» (AB09: decía «Payment recorded»), una anulada → «This invoice is voided: it cannot take payments.» (ABL05), una cobrada entera → «…already fully collected: nothing was recorded.», y lo cobrado de antes sale de `_fila_fresca` (una lectura fresca de la hoja; ABL04: de la caché de 120 s, dos cobros seguidos partían del mismo saldo y el segundo pisaba al primero); si esa lectura falla, no escribe. (AK20/AK22) el alta de una factura con un cliente preseleccionado que no está entre los activos (venía de la ficha de un ARCHIVADO) ya no deja que Streamlit elija el primero: el selector queda vacío y lo dice («**X** is not one of this company's active clients…»); y la ficha de un archivado dice «Archived: restore this client to invoice them.» en vez de «New invoice for this client» (como «New quote», v690). (BBL05) la factura lleva a su cliente por el ID (el nombre, de respaldo). (BB02/BB11/BB16/BBL03) `invoices_ui.con_cobro` (no anulada y algo cobrado) decide la lista «Collected» y su tarjeta: la lista solo enseñaba las cobradas ENTERAS. (A9 · parte de horas) `contable.partes` apunta lo que no pudo leer (fichaje, ausencias, personas) en `fallidas` y devuelve `incompleto`: la pantalla no deja descargarlo («Something could not be read, so this timesheet is incomplete and is not exported…») y `xero_nomina.enviar` no lo manda (AML04: se exportaba a medias, 3 + 8 = 11 h); el aviso de los 62 días dice hasta qué día entra y el archivo lleva ese día en el nombre (AM15/AML05); dos personas con el mismo código de nómina se avisan (BFL05: el proveedor les suma las horas). (A9 · exporte de ventas) `contable.motivo_fuera`: una factura no anulada con las líneas ilegibles o sin líneas se dice («Invoice N is NOT in the file: …», AML03: salía en silencio), y un vencimiento que no es una fecha también; `documento_venta` lleva las líneas a céntimos y da la diferencia con el subtotal a la mayor (BFL02: 3 × 33.333 = 99.99 contra 100.00; lo avisa) y dice si lo exportado no suma el total de la factura (`descuadre`); el envío a Xero no manda ninguna de esas y dice por qué. (BFL04) `projects.etiqueta_proyectos`: si una etiqueta con el ID detrás choca con el nombre de otra obra («Muelle (PRJ-8001)»), o solo cambian mayúsculas o espacios, cada una lleva su ID: la contabilidad las juntaba en una opción. (A10) `claims.no_se_emite`: con el neto ≤ 0 tras la retención y el depósito, «This claim would be $X, and after retention … + deposit recovered … the net would be $Y: an invoice has to be for more than 0, so it is not issued…» (AF12: se emitía a −1.44), y sin leer las facturas, tampoco (`deposito_de` lanza; AFL04: el depósito contaba 0); la pantalla lo dice antes y apaga «Issue claim». El PDF de una reclamación vieja lista las variaciones aprobadas HASTA su fecha (`DecidedDate`) y, si no suman lo congelado, UNA línea con lo congelado (AF07); y el de una liberación, la retención de SU momento (`retenido(pid, hasta=Number)`, AFL07). (D4) `contable.criterio_compras` + `compra_sin_impuesto`, la definición ÚNICA del exporte y del P&L: `finance.pnl` cuenta las compras sin el GST de sus recibos (`compras`), con `compras_bruto`, `compras_gst` y `compras_sin_gst`; la tarjeta dice «payroll + purchases ex tax», el pie el GST que queda fuera y el desglose «Purchases / materials, ex tax»; el asistente lo sabe (`purchases_ex_tax`). (Visto al medir v764) «This PDF shows «cliente1» as the issuer…» va solo junto al PDF. `NEGOCIO.md`: cobros, facturas y certificaciones, y el P&L sin GST. Medido en producción como oficina (Bobo), pestaña cargada en v765: Invoices → «Collected» → 6 facturas (0015, 0014, 0012, 0007, 0002, 0001) que suman $27,668.80 = la tarjeta $27,669 (antes, 3); la 0014 con «Record payment» a 0 → «A payment has to be more than 0: nothing was recorded.» y sigue Outstanding $40.00; Summary (este mes) → pie «purchases ex tax: $22 of tax in the receipts is left out, as in the accounting export» y el desglose «All the cost in the period is Purchases / materials, ex tax ($216)», y en la hoja (solo lectura) $238.15 gastados en diciembre (G-00015..17), que sin el 10 % son $216.50 + $21.65; Contacts → el archivado «QA Q 1212 - Estación Álamo» → «Archived: restore this client to invoice them.» y sin «New invoice»; la cotización 0013 → con lo guardado, el PDF y el aviso del emisor; Tax 7.5 sin guardar → ni PDF ni aviso, «Save the changes to download the PDF…»; Discard → 10.00, el PDF y el aviso; Accounting con «All» → 10 facturas en el archivo y ningún aviso de descuadre ni de líneas (en la hoja: 10 emitidas y 7 anuladas); el parte de horas del 01/09 al 22/12 → «The period is longer than 62 days: only the first 62 are exported (up to 01/11/2026).». Visto al medir: la conexión con Xero ya no vale (la empresa demo de Xero se reinicia cada 28 días; conectada el 23/11): la app lo dice y ofrece «Reconnect to Xero», que hace el usuario. Sin medir en producción, a propósito: el parte incompleto (hace falta que una lectura falle), el código de nómina repetido, el cliente preseleccionado que falta, la reclamación con neto ≤ 0 (emitir escribe la reclamación y su factura) y el PDF de una reclamación vieja: con AppTest y los motores. verif_v765 66/66 · romper_v765 52/52 · tanda: 1ª, suite 369/374, cinco rojos A PROPÓSITO, al día con su razón: verif_v310 (el P&L con las compras sin GST: la misma definición de filas va en `compras_bruto`), verif_v488 (el CSV idéntico y 2 avisos más: la factura sin líneas y «fecha rara»), verif_v510 (su prueba tenía 6000 aprobados contra 8500 congelados → la aprobada de 2500 que faltaba), verif_v569 (la factura abre al cliente por su ID) y verif_v570 («Collected» enseña la cobrada en parte); 2ª EN VERDE: 374/374, 12 baterías (romper_v765 52/52 y 11 viejas) y 5858 anclas vivas, en 45:51. Antes, al escribir: 4 anclas muertas (romper_v449, v488, v510, v569) re-ancladas con su razón, la misma rotura cada una; y tres sondas de verif_v765 reforzadas para que la batería no se escapara (la ficha del archivado EVALÚA su condición, el envío a Xero se ejecuta sin red, y el pie del GST mira su condición). |
| v764 | **Cotizaciones (A6): el PDF solo de lo guardado, sin importe no se guarda ni se envía, el impuesto y la nota de un borrador no cambian solos, la ganancia por unidad y «Refresh» solo importes y horas; órdenes (A7): lo RECIBIDO y su propio gasto; D2: se pregunta ANTES de un pedido igual; y la trampa 63 (una pasada PARADA no limpia los controles)** (informes de Codex del 21/12, 4ª de v761–v769, `C:\CopeX\reportes_codex\validacion_2026-12-21.md`; «Dale con a / No dejes nada pendiente»): (A6a) con cambios sin guardar el borrador no ofrece el PDF («Save the changes to download the PDF: it is made from the saved quote, not from what is on the screen.»; el de Codex salió 61,21 por encima de la pantalla). (A6b) `quotes.sin_importe`: ni `crear`, ni `guardar_lineas`, ni pasar de borrador a enviada sin al menos una línea con importe (se guardaba y se enviaba a $0), y la pantalla lo avisa. (A6c) el impuesto y la nota sin guardar de un borrador viven también en `_cot_ed_<ID>` (como las líneas en `ed<ID>_lineas`) y se ASIGNAN solo si el control no está: al ir a otra sección y volver ya no vuelven a lo guardado (W12/W15); en el alta el impuesto entra en el borrador y va sin `value=` (BE15: el 0 % volvía a 10 tras el catálogo). Va más allá de lo aprobado («al abrir, asignar lo guardado»): lo sin guardar del impuesto y la nota se conserva como las líneas. (A6d) `linea_de` guarda costo, horas y ganancia POR UNIDAD sin redondear y `escalar` trabaja desde ellos: 33.33 → 0.25 → 1 vuelve a 33.33 (era 33.32) y ×100 da 3,333 (era 3,332); el editor escala solo la fila cuya cantidad cambió y respeta la ganancia tecleada. (A6e) «Refresh prices from the catalogue» solo trae importes y horas: concepto, descripción, tipo y unidad se quedan (BEL04), una línea que cambió de tipo no se toca y se dice, y con cambios sin guardar el botón está desactivado (BEL05). (A6f) `desactualizadas` mira también las HORAS («the catalogue now takes 5.40 h for these 3»). (A7) columna `PurchaseOrders.ReceivedAmount` (adelantada en el maestro y en cliente1, `sueltos/migrar_v764_recibido.py`): recibir la escribe, «Record the cost now» usa lo recibido (YL04: registraba lo pedido) y el gasto se busca con `gasto_de_la_orden` (YL05: tomaba el mayor `G-` de todos); si el gasto aún no está enlazado lo dice y pide reintentar en un minuto; deshacer la recepción la limpia; `crear` valida antes de abrir la hoja. (D2) «An identical order was recorded N min ago (ORD-…). Create another?» ANTES de crear, con Yes/No (el aviso de después se fue). (Trampa 63) Streamlit 1.67 no limpia el estado de los controles tras un `st.stop()`: tras la entrada, la expulsión o la puerta del contacto el navegador los recreaba con su valor por defecto y el servidor seguía con el de antes («Tax 0» con el 7,5 % guardado). `estado_vivo.al_parar(donde)` los suelta en la primera pasada de esa pantalla (los datos de trabajo y las herramientas se quedan) y `seguir` al dejarla; el Survey ya no usa `st.stop()` (`_do_calculo` devuelve False) y verif_v764 pone en rojo cualquier `st.stop()` fuera de los tres de `app.py`. `NEGOCIO.md`: la cotización y el pedido. Medido en producción como oficina (Bobo), pestaña cargada en v764 tras restaurar la sesión: alta con Tax 0 y una nota → Catalogue → Quotes: 0.00 y la nota siguen (antes 10); Cancel → la siguiente nace con 10.00 y sin nota; una línea «Delivery & transport» con ganancia 33.33 y la cantidad 0.25 → 1 → 100: $8.33, $33.33 y $3,333.00; el borrador 0013 con 7.5 sin guardar → sin «Download quote (PDF)» y con su explicación; Catalogue y vuelta: 7.50 y el PDF oculto; Discard → lo guardado y el PDF otra vez; la cantidad a 0 → el aviso, y «Save changes» y «Save and mark as sent» rechazados («A quote needs at least one line with an amount.»), sigue Draft; PRJ-0034 → ORD-00018 (v764 test supplier, $83.47) → la misma otra vez → «An identical order was recorded 1 min ago (ORD-00018). Create another?» → No → sigue una; Receive por $80 → «Order received and charged to the project ($80.00).», «received $80.00 (−$3.47 vs ordered)», Purchases $80, y en la hoja (solo lectura) ReceivedAmount 80.0 y ExpenseID G-00018, su propio gasto de $80; recepción deshecha y orden cancelada (sin gasto ni recibido). Al medir, un clic mío fue a «Save changes» en vez de a «Discard» y 0013 se guardó con 7,5 %: devuelta a 10 % («Quote updated.», $16.50). Visto al medir → v765: con cambios sin guardar sigue saliendo «This PDF shows «cliente1» as the issuer…» sin un PDF a la vista. Sin medir en producción, a propósito: «Record the cost now» sin gasto enlazado y la salida y entrada de la trampa 63 (volver a entrar pide la contraseña, que no tecleo): con AppTest. verif_v764 81/81 · romper_v764 48/48 · tanda: 1ª, suite 372/373 (verif_v581 creaba una cotización a $0, ahora rechazada a propósito → al día con su razón); 2ª, suite 373/373, romper_v764 48/49 y romper_v583 5/6: «Cancel no olvida el impuesto» se escapaba CON razón (tras Cancel el alta no se pinta y Streamlit borra el control solo; lo que protege es tirar `_cot_borrador`, como la nota en v583) → la nota y el impuesto fuera de esa lista y la rotura retirada con su razón; y la de romper_v583 «el impuesto entra en el borrador» había caducado (ahora entra a propósito) → re-anclada a volver a darle `value=`, la misma rotura; 3ª EN VERDE: 373/373, 48/48, 6/6 y 5805 anclas vivas, en 18:32. Antes, al escribir: verif_v764 con 4 rojos de sus propias sondas (`_CTL` leído antes de los controles, `_cot_open` puesto en cada pasada, nodos de dos árboles AST); 6 guardianes al día con su razón (v580, v583, v703, v757, v505, v581) y verif_v570, cuya red no veía el `st.rerun()` dentro de `if _do_calculo():` → `_calc_ok = _do_calculo()`; el pie del PDF chocaba con un texto de verif_v689 → otra redacción; 10 anclas re-ancladas en 7 baterías, la misma rotura cada una. |
| v763 | **Los RESULTADOS a la centésima, no solo las cotas: las tablas de las herramientas dicen lo mismo que su PDF y lo guardado, el Survey y sus dos informes sin `.1f`, los textos que escribe la app para el cliente y la ficha «DOES NOT FIT» a 14** (lo visto al medir v762; informes de Codex del 21/12, 3ª de v761–v769, `C:\CopeX\reportes_codex\validacion_2026-12-21.md`; «Dale con a / No dejes nada pendiente»): v762 escribió las cotas con `num.cota`, pero los CÁLCULOS seguían redondeando su resultado a 1 decimal (Buffers 440 − 420.25 salía «19.8» al lado de un «420.25»). Ahora a la centésima: `buffer_cut.compute_buffer_cut` (`round(…, 2)` y el umbral de «a nivel» `_TOL` = 0.005, antes 0.05: un «-0.04» salía junto a «ok»), `belting.compute_belting` (DSTS) y `compute_caso2` (B, A, DTFFLCWS), `plumb.plumb_table` y `plumb_checks` (el texto de `cota(v, 1)`), los umbrales de los dibujos (belting, rail_cut) y `belting_ui._posicion` a 0.005 (lo que se ve distinto de 0, cuenta), y el pie del dibujo del caso II con HQ en metros con 3 decimales, como la pantalla («101.325 m»; decía «101.3»). `tabla.mm1` pasa de `NumberColumn("%.1f")` a una columna de TEXTO a la derecha: un formato es uno por COLUMNA y no puede decir «20.0» y «19.75» a la vez, así que las celdas llegan escritas con `cota(v, 1)` (Buffers, Belting I y II, Rails 1 y 2, Plumb), lo mismo que el resumen guardado y el PDF; y `tool_pdf._tabla` escribe con `cota(v, 1)` todo float que le llegue (un «1512.4999999» ya no puede salir). El Survey: sus tres matrices con `Styler.format(_cota1)` (con `precision=1` un WR de 31.25 salía «31.2»), RL/FB, el selector de soluciones, CUT OR/OL, DBP/DBPW/RW, «Shift applied», el paso BSR vs BS y lo guardado con `cota`; el informe del cliente (`user_report`: tarjetas, «Main action», la matriz, las conclusiones) y el de la oficina (`report.py`: el título de cada solución en bruto decía «RL = -0.020000000000000018 mm»; el paso BSR vs BS decía «Rango / Zona / Paso» en español → «Range / Zone / Step»), el dibujo de planta (`diagrams`, la caja SHIFT), las razones del optimizador (`|RL|=3.25 > LIMIT R=3.2`; con `.1f`, «3.2 > 3.2») y `bs_logic` (el rango salía «[0, 15.299999999999999]»). Los textos que escribe la app para el cliente (`interpretation`): los sentidos a 0.005, `_txt_lateral`/`_txt_frontal`, los cortes, `hechos`, `cortes_por_piso`, `empuje_extra`, la nota del muro y `revisar` a la centésima (la tolerancia de ±0.051 al comparar sigue: «3.3» del modelo vale para 3.25); `solucion_de` se queda a 1 decimal A PROPÓSITO (es la identidad guardada en `_sol`, no una cota; exenta en la red con su razón). La ficha de Plumb que no encaja: el título «DOES NOT FIT — DO NOT SET OUT» a 14 (iba a 9.5, más pequeño que su propia explicación), ajustado al ancho, y el bloque rojo más alto. verif_v763 con dos redes por FORMA en 19 módulos: ni `.0f`/`.1f` de texto, ni `%.1f`, ni `round(…, 0|1)`, ni `precision=` (exentos con su razón: el `×{z}` del zoom, los `points` de dos polígonos y `solucion_de`), y ninguna cifra del cálculo que llegue a un texto en bruto (`t(…, s=bs_result['step'])`, `f"{r['dsts']}"`), las dos validadas con sondas. `NEGOCIO.md`: los resultados a la centésima. Al día con su razón: verif_v534/v537 (el `_cota1` del Survey y el CUT con `cota`), v596/v739 (DSTS y «HGP −30» son texto a la derecha), v597 (`_mm1`, los 2 decimales, `plumb_table` en texto y una comprobación NUEVA: las celdas de la tabla son `str`, porque `tool_pdf` ya esconde un float en bruto en el PDF y romper_v597 se escapaba: trampa 55) y v738 («HQ 101.325 m», '422.0'); 17 anclas re-ancladas en 10 baterías, la misma rotura cada una. Un `_c1, _c2 = st.columns(…)` dentro de `render_survey_tab` tapaba el helper `_c1` (9 guardianes en rojo, «cannot access free variable»): se llama `_cota1`. Tanda 1 (64:28): suite 372/372, romper_v763 44/45 (el paso BSR vs BS en bruto se escapaba: nació la 2ª red) y romper_v597 21/22 (lo de arriba); tanda 2 (20:41) EN VERDE: 372/372, 45/45, 22/22 y 5756 anclas vivas. MEDIDO en producción (v763): Buffers HKP 440 con HKPR 420.25 y 420 → la tabla «19.75» y «20.0» a la derecha y el dibujo «cut 19.75»; Belting I HQ 14045, HGP 85, HGPR 120 → DSTS «20.95» (tabla y dibujo) y la fórmula «HGPR − 99.05 mm»; Plumb con BSR 1700 → «DOES NOT FIT — DO NOT SET OUT» a 14 en negrita en la ficha y su explicación a 10; Rails LFKK 1200.25 → CutRC «500.25» y CutRCW «300.0» a la derecha, igual en el dibujo. |
| v762 | **Las cotas con los decimales que tienen en las cinco herramientas (A4), un número que no es finito no pasa (A5) y lo de cada herramienta (A11): el sentido de Plumb y su ficha «DOES NOT FIT», el hidráulico de Buffers y su «(drawing)»/«(by hand)», el lector de «435.5 −5/0», Belting y Rails caso 1** (informes de Codex del 21/12, 2ª de v761–v768, `C:\CopeX\reportes_codex\validacion_2026-12-21.md`; «Dale con a / No dejes nada pendiente»): (A4) `num.cota(v, minimo=0, signo=False, miles=False)`, UNA forma de escribir una cota: hasta 2 decimales, los que tenga (`minimo` = los que lleva siempre: 1 en Plumb, Rails y Belting), «—» con un no finito; la usan los formateadores de Buffers, Rails, Plumb, los diagramas y Belting (`_mm`, `_m1`, `_n`, `_n0`, `mm_txt`), las etiquetas de los dibujos (BKS+2·RAIL, BT OPENING, Shaft width, Depth, Car block, DSTS, HGPR, HQ con miles) y ~115 cotas de las pantallas y del informe del Survey (plumb_ui 35, rail_cut_ui 16, belting_ui 15, buffer_cut_ui 4, report.py 45); la tabla por ascensor de Plumb con centésimas (la suma impresa cuadra) y el aviso «BS does not add up» del Survey (con BS 2000.5 decía «2000 vs 2000, +0 mm»); una red en verif_v762: ningún `:.0f` de texto en las nueve herramientas ni en report.py (fuera los atributos del SVG y el `×{z}` exento con su razón). (A5) `num()` devuelve el valor por defecto con NaN e ±inf (salían «$nan» en cotizaciones, facturas y reclamaciones); `num.finito` y `num.no_finitos(obj)` (las rutas de lo que no es finito); Rails caso 2 dice «Not a number: {r} of {x}» (un error, antes de «Fill in») con «inf», «1e309» o «abc», y `tool_save_ui.render_guardar` no ofrece PDF ni guardado si el resultado trae un no finito («The result has a value that is not a number (…)»). (A11) Plumb: el sentido del movimiento sale del SIGNO de `desp_conjunto` (`_sentido`: iba siempre hacia el lado Z; +5 se decía «left»), con 0 «the assembly stays where it is» (decía «move 0.0 mm left»), y la ficha, con `fuera_rango`, «DOES NOT FIT — DO NOT SET OUT» en rojo con cuánto más estrecho es el hueco y cuánto falta del lado Omega (decía «CHECK»); Buffers: «(drawing)» solo si el HKP es el del plano (de la obra o el PDF suelto leído, `_es_del_plano`), si no «(by hand)», y el hidráulico, «Shims diagram», «Buffer shims» en el PDF y `Buffer_shims_…`; `schindler._VAL_TOL` lee «435.5 −5/0» como 435.5 (era 5) y acepta el «−» y la «–» del CAD; Belting caso I avisa de HQ en metros (< 1000), caso II no calcula con una tolerancia del HGP mayor o igual que el HGP (el mínimo salía negativo) y el aviso de los ascensores en negativo va también al PDF; Rails caso 1 pide L en mm si viene en metros, avisa si un corte pasa de un riel entero (`_corte_de_mas`, también en el PDF) y lo guardado lleva la composición de A («A 20000 (2×2500 + 3×5000)», AZL05: dos pilas con la misma A se guardaban igual). `NEGOCIO.md`: las cotas con sus decimales, lo que no es un número no llega al PDF y las plomadas con su sentido y «DOES NOT FIT». Medido en producción como oficina (Bobo), pestaña nueva cargada en v762: Buffers sin obra con un PDF sintético «HKP/HGP [mm] 435.5 -5/0 85 -20/0» → «HKP found in the PDF: 435.5 mm» (antes 5) y el campo en 435.50; HKPR 420.25 → «HKP (DRAWING) 435.5 mm» (antes «436»); el HKP tecleado a 440 → «HKP (BY HAND) 440 mm»; «Hydraulic» → «Calculate the shims», «Shims diagram», «Download buffer shims (PDF)» y el dibujo «CAR HYDRAULIC BUFFERS · SHIMS»; Plumb sin obra con un PDF sintético (BKS 1676, TKSW 965, SF1/SF2 100, BS 2000, SG 300, TG 100, RAIL 62), LengthTemplate 500, Omega a la derecha y BSR 1930 → «Lift 1: BSR < BS → move the assembly 5.0 mm towards the right (the Omega is on the right).» (antes «left»), y la ficha «di + DBP + dd = 1930.0 = BSR»; BSR 1700 → «DOES NOT FIT. The shaft is 300.0 mm narrower than the drawing… 195.0 mm short» y en la ficha, en rojo, «DOES NOT FIT — DO NOT SET OUT» con «The shaft is 300.0 mm narrower than the drawing: 195.0 mm short on the Omega side.» (ningún texto fuera del dibujo); Rails caso 2 con «inf» en RZ → «Not a number: RZ of lift 1. Type the reading in mm.» y nada calculado; Belting caso I con HQ 14.045 → «Fill in before calculating: HQ in mm, not in metres (14.04 mm is a travel of 0.014 m).». Visto al medir → v763: (1) los CÁLCULOS siguen redondeando su resultado a 1 decimal (`buffer_cut.compute_buffer_cut`: 440 − 420.25 sale «19.8», junto a un HKPR 420.25; el DSTS y el caso II de Belting; las tablas de Plumb) y quedan cifras con `.1f` en el Survey (RL/FB, DBP/DBPW/RW, los cortes) y en el informe del cliente: la red de verif_v762 miraba `:.0f`, no `.1f` ni `round(…, 1)` (trampa 30); (2) en la ficha de Plumb el título «DOES NOT FIT — DO NOT SET OUT» va a 9.5, más pequeño que su propia explicación, y es el aviso que PARA el replanteo. verif_v762 65/65 · romper_v762 32/32 · tanda: suite 371/371, 18 baterías en la 2ª (las 17 viejas en verde) y en la 3ª solo romper_v753 26/26 (las otras 17 con `--sin`: ni ellas, ni sus guardianes, ni el código de la app cambiaron), 5710 anclas vivas, en 12:27. En la 1ª, la suite 367/370: 14 anclas muertas en romper_v592/v593/v594/v595/v596/v597/v730 (las líneas pasaron a `cota`) → re-ancladas con su razón, la misma rotura, y la de romper_v592 [2] intacta (el comentario nuevo, encima del `else:`); verif_v593 y verif_v597 al día con su razón (el resumen de Rails lleva la composición de A) y verif_v730 (lo escrito que no es un número es un error «Not a number», no un «Fill in»). En la 2ª, romper_v753 25/26: escapaba «`medida` deja pasar el NaN», porque `num()` ya filtra el NaN y el infinito y la guarda de `medida` quedó DOBLE (trampa 55) → la rotura la deja pasar por su propio camino, la misma rotura |
| v761 | **Lo preparado avisa si cambió (A1), un plano o un Excel se reconoce por su CONTENIDO (A2), lo que puso el plano anterior se suelta al llegar otro (A3), el Survey no guarda ni saca PDF con el cálculo desactualizado (A8) y un RAIL de otro plano se vacía (D6)** (informes de Codex del 21/12, 1ª de v761–v768, `C:\CopeX\reportes_codex\validacion_2026-12-21.md`; «Dale con a / No dejes nada pendiente»): (A1) `core/preparado.py` (`huella` / `guardar` / `vigente`): junto a lo preparado va la huella de lo que entró, y en cada pasada se recalcula; si no coincide, el botón de descarga se va y sale «The package changed since you prepared it at HH:MM: prepare it again.». Lo usan el ZIP del expediente (`handover_pack.huella_obra` / `huella_agrupacion`: documentos vigentes con su revisión, obras y pesos, actas y credenciales; la huella se toma ANTES de empaquetar), el lote de etiquetas de Inventory (ID, nombre, categoría, marca, modelo, serie y razón social: si cambió, se rehace) y el PDF de diagramas del Survey. (A2) `plan_store.huella(archivo)` = nombre + sha1 del contenido (era `pdf.name` o nombre:tamaño): Plumb, Rails, Buffers, Belting, el Survey (PDF y Excel), New project, el plano de la obra y `plan_ui.ascensores_pdf`; una red AST en verif_v761 (ningún `.name` de un archivo subido como identidad en `core/`). (A3) `plan_store.soltar`: lo que puso el plano anterior (o se tecleó para él) y el nuevo no trae, a 0, y «Fill in» lo pide (Rails LFGK, Buffers HKP/HGP, Belting HQ/HGP/HSG…, Plumb BKS, TKSW, SF1/SF2, BS, SG, TG); New project suelta lo que puso A antes de aplicar B; Plumb lleva cada BSR con el NOMBRE de su ascensor (`bsr_por_ascensor`) y, si ningún nombre casa y había algo medido, pide «The BSR are on the right lifts» antes de calcular. (A8) el cargador del Excel con generación («Clear all» lo volvía a cargar), «Import the Excel again» solo con un archivo, el informe del cliente, «Save» y el PDF de diagramas desactivados con el cálculo desactualizado, el filtro de plantas con el límite EFECTIVO del controlador (`floors_with_issues`: OL 175 > 170, no > 240) y en el PDF de diagramas cada título JUNTO a su planta (`KeepTogether`); AVL04: el radio del barrido del optimizador es `abs()` (con un radio negativo salía vacío; con los datos de Codex, ahora (−1, 3) sin nada fuera; con uno positivo, el mismo rango de siempre). (D6) un RAIL que vino de otro plano (leído o tecleado para él) se vacía y se pide. `NEGOCIO.md`: la revisión del plano con el mismo nombre y lo preparado que avisa. Medido en producción como oficina (Bobo), pestaña nueva cargada en v761: Plumb sin obra con dos PDF sintéticos del MISMO nombre y tamaño (1460 bytes): A → BKS 1100, TKSW 965, SF1/SF2 51, BS 1300, RAIL 62 (T75-3/B); «Load another drawing» con B → BKS 1200, SF1/SF2 60, BS 1420, TKSW 0 (el de A, suelto), RAIL 0 con el lápiz y «The drawing does not give the car guide rail: type RAIL by hand.», y Calculate → «Fill in before calculating: RAIL, TKSW, LengthTemplate, the BSR measured on lift 1.»; Survey sin obra con un Excel sintético de 3 paradas → «Matrix loaded…», NS 3 y «Import the Excel again»; «Clear everything and start over» → el cargador nace vacío (`excel_uploader_1`), NS 2, la matriz no se recarga y sin «Import again»; PRJ-0034 → Files → «Prepare the handover package» → «Download Handover PRJ-0034 2026-12-21.zip» (7 documentos); adjuntar un PDF de prueba al ítem O&M → el botón de descarga se va, «The package changed since you prepared it at 13:27: prepare it again.» y 3 de 13; el PDF de prueba, borrado después («deleted», 2 de 13 y Files con 6). Sin medir en producción, a propósito: «Save» y el informe del cliente con el cálculo desactualizado (Calculate llama a la IA de pago y manda el correo interno; lo prueba verif_v761 con AppTest) y las etiquetas de Inventory (AppTest). Al medir no salió nada nuevo. verif_v761 64/64 · romper_v761 29/29 · tanda: suite 370/370, 18 baterías en la 2ª (las 17 viejas en verde) y en la 3ª solo romper_v761 (las otras 17 con `--sin`: ni ellas, ni sus guardianes, ni el código de la app cambiaron), 5677 anclas vivas, en 13:46. En la 1ª, la suite 367/370: `bsr_por_ascensor` leía con `float(x or 0)` (verif_v753) → `medida`; verif_v756 esperaba `(pdf.name, …)` → al día con su razón (A2, a propósito); 3 anclas muertas (romper_v593 [17], romper_v625 [19], romper_v755 [32]) y 2 repetidas (romper_v754 [1] y [3]) → las líneas ancladas, intactas, y las nuevas con un comentario al final. En la 2ª, romper_v761 28/29: escapaba «New project: lo que puso A se queda», porque verif_v761 solo miraba el TEXTO → ahora EJECUTA ese bloque con un estado de sesión de prueba (A sin tocar → 2 y «»; lo cambiado se queda; sin A, nada cambia) |
| v760 | **Los controles segmentados (`cpxseg_*`) en filas REPARTIDAS cuando no caben, y en el teléfono de 44 px y 8 a cada lado: las pestañas de la obra en una línea** (lo visto al medir v759; maqueta en C:\CopeX\diseno\segmentado_movil, «Me gusta mas las filas repartidas / Dale con esa»): medidos los 13 segmentados de producción a 375 px y los del campo y la ficha de Workers en una mini-app con el tema real, se partían SEIS, siempre con una o dos opciones sueltas abajo («To-do» sola). `theme.py`: la raya entre opciones es un hueco de 1 px sobre el fondo del color del borde (separa también una fila de otra), `flex-wrap`, cada fila se llena, `align-items: stretch` (sin él salía una franja gris de ~3 px arriba y abajo), el texto centrado SOLO en los horizontales (`aria-orientation`: el vertical de Xero sigue a la izquierda) y, en el teléfono (≤ 640 px), 8 px a cada lado y 44 de alto; el bloque toma todo el ancho y es un contenedor. `core/segmentado.py` (instalado por `botones.instalar()`, envolviendo `radio` como `dataframe` o `chat_input`: ninguna de las 23 llamadas cambia, 2 de ellas por `invoices_ui.filtrar`): por cada `cpxseg_*` horizontal, un `st.html` de solo estilo (va al contenedor de eventos, no ocupa sitio) con `@container` por SU hueco: por debajo del ancho de UNA línea, celdas iguales (6 → 3 + 3, 7 → 4 + 3, 4 → 2 + 2, 5 → 3 + 2), y por debajo de donde la opción más ancha (en negrita) ya no cabe, menos por fila; umbrales del teléfono (8 px) y de lo demás (14 px), la clase dos veces (`.st-key-X.st-key-X`) y la clave pasada a clase como el navegador. El ancho de cada texto sale de una tabla de «Source Sans» a 14 px (normal y negrita, medida con `measureText` en el navegador) + 14 por icono: en 36 textos reales nunca se queda corta y se pasa como mucho 1,4 px; la negrita que cuenta es la de la opción más ancha (no salta de una línea a dos al cambiar de pestaña). Un generador se lee una vez y Streamlit recibe la lista; si algo falla, el control se pinta igual. Probado en local con el código real: 375 px como la maqueta; 320 px Quotes 4 + 3 y la ficha 2 + 2 + 1 (sus tres opciones anchas no caben en tercios); escritorio sin cambios. `IDENTIDAD_VISUAL.md` (la pieza) y `NEGOCIO.md` (diseño propio). Medido en producción como oficina (Bobo), pestaña nueva cargada en v760: PRJ-0034 a 375 px → Status · Data · Costs · Files · To-do en UNA línea (328 de 353, 72/60/64/60/67, 44 de alto, nada cortado: antes «To-do» bajaba sola); Projects → WhatsApp → 2 + 2 de 175; Quotes → 4 + 3 (87 y 116); Invoices → una línea (319); Accounting → período y perfil en una línea y el vertical de Xero con la frase corta a la izquierda (8 y 15 px); Planning → Panel → la vista y los días en una línea (281: antes 339 de 341); a 1024 con el menú (bloque de 650) la cartera y las pestañas de la obra con los anchos de antes (84/72/76/72/79); a 796 con el menú (bloque de 422) PRJ-0034 en una línea (388) y WhatsApp 2 + 2 de 210 (en una línea pide 424). Al medir no salió nada nuevo. verif_v760 65/65 · romper_v760 30/30 · tanda: suite 369/369, 2 baterías (v760 30/30, v551 21/21), 5646 anclas vivas, en 13:00, a la primera. Antes, al escribir: el servidor local no recargaba `core/` (fuera de la carpeta del guion) → reiniciado; con 2 px de holgura también en las celdas, a 320 px Quotes iba 3 + 3 + 1 cabiendo «Accepted» (73) en celdas de 73,25 → la holgura solo para la línea única; romper_v760 suelta 28/29: escapaba «la negrita no cuenta» porque verif_v760 emparejaba cada umbral con la `k` NUEVA (siempre holgada) → con la anterior; y el barrido de los segmentados no veía los de `filtrar` (clave en variable) → también las llamadas que pasan una clave `cpxseg_`, sin contar `session_state.get` |
| v759 | **Lo visto al medir v758: las cuatro cifras de la barra de dinero sin céntimos y 2 por fila cuando no caben, y una obra a costo facturada por delante de lo trabajado dice «Invoiced ahead of the work»** (tracker de pendientes, cierre; «Correcto / Ya puedes continuar con todo y no dejes nada pendiente»): (1) con el menú abierto a 796 px la barra mide 422 px, cada cifra 93 con 62 de texto y «$3,660.80» pide 112: salían «NOT INV…» y «$3,660.8». Ahora sin céntimos (`_T.dinero(v, 0)`, como las cifras de Invoices; la leyenda y el chip los conservan) y, por el ancho del BLOQUE (`st.container(key="cpx_money_kpis_…")` con `container-type:inline-size` y `@container`, el reparto de Invoices y Gastos, v568), 2 por fila cuando las cifras de ESA obra no caben en cuatro: `projects_ui.umbral_cuatro_cifras` estima el ancho de la mayor (~14 px por dígito, ~7 por coma o punto, ~15 el resto; la barra del «\$» de markdown no cuenta) + 34 de relleno, ×4 + 52, nunca menos de 600 (las etiquetas); las cuatro etiquetas usan esas mismas cifras (`_cifras`). (2) `invoices.barra_dinero`: a costo (no `cerrado`, con precio) el «total» es lo trabajado, así que facturar por encima es ir POR DELANTE: el caso «adelantado» va antes que «entera»; con precio cerrado, el contrato entero facturado sigue siendo «entera» aunque la obra vaya por detrás, y un trabajo sin precio (sin valor con que compararse) sigue como antes. `NEGOCIO.md`: la barra avisa del adelanto a costo. Medido en producción como oficina (Bobo), pestaña nueva cargada en v759: PRJ-0034 a 796 px con el menú abierto (bloque de 422, umbral 600) → 2×2, cada cifra de 203 px con 172 de texto y nada desborda: «$0», «$3,661», «$3,661», «$95,000» (el chip sigue «Ready to invoice · $3,660.80»); a 1024 (bloque de 650) → cuatro en fila de 150 con 119 de texto, «$3,661» mide 76 px y «$95,000» 90 (la regla estima 78 y 92); PRJ-0040 → «Invoiced ahead of the work · $186.85» (antes «Fully invoiced»), «$250 · Its invoices (2)», «$0 · Nothing left» apagada, «$63 · So far, at its price», «$9,000 · Costs»; y en el móvil (375 px, bloque de 353) → 2×2 de 168 px con 137 de texto, todo entero. Visto al medir: en el móvil las pestañas de la obra (Status · Data · Costs · Files · To-do) parten «To-do» a una segunda línea (de antes, desde v615; un salto, no un corte). verif_v759 27/27 · romper_v759 15/15 · tanda: suite 368/368, 2 baterías (v759 15/15, v758 30/30), 5615 anclas vivas, en 11:58, a la primera. Antes, al escribir verif_v759: `dinero()` escapa el «$» como «\$» (la etiqueta es markdown) y la regla contaba esa barra (umbral 616 en vez de 600) → no cuenta; un caso del guardián usaba el TOTAL del contrato, que no es una de las cuatro cifras (mío) → un «Not invoiced» de un millón; verif_v758 pedía el literal «(v532-v758)» de NEGOCIO.md, que sube con cada versión a propósito (trampa 16) → «al menos v758», con su razón; y romper_v758 [8] y [19], re-ancladas con su razón, la misma rotura |
| v758 | **La BARRA de dinero en la cabecera de cada obra (#58, maqueta D11) sin GST (M2) y sin total a costo (M3), la columna «Invoiced» de la cartera; lo visto al medir v757 (`_por_oficio` con «Group», el historial del MARCO en el Cloud)** (tracker de pendientes, 8ª y última tanda del plan, `C:\CopeX\tracker\validacion_2026-12-14.md`; «Correcto / Ya puedes continuar con todo y no dejes nada pendiente»): (#58) `invoices.barra_dinero(pid, grupo, prj)` da modelo, `cerrado` (`precio_cerrado`: con cotización, o un trabajo con precio), total (None a costo), facturado (importes de LÍNEA, sin GST), pendiente, ganado (`ganado_de`, la MISMA regla que `por_certificar`, que ahora la llama), certificable, adelantado, caso («adelantado», «listo», «entera», «nada») y los anchos; {} para un trabajo DE una obra o una cancelada. `projects_ui._barra_dinero` la pinta bajo la cabecera (sustituye «Not invoiced: $X | Invoice»): «Invoicing», «Contract $X ex GST» o «Cost plus · no fixed price · ex GST», la barra (azul facturado, ámbar hecho sin facturar, gris el resto, la marca negra = cuánto va hecho, solo con precio cerrado), la leyenda, «All amounts ex GST, the same as on the invoices.», el caso en un chip y cuatro cifras que se pulsan: Invoiced → la tabla de SUS facturas (`facturas_de_proyecto`, anuladas incluidas; la de Finance, `tabla_facturas`, con su generación) y tocar una la abre en Finance → Invoices; Not invoiced → «Invoice» con la obra y su cliente; Work done → Status; Budget (cost) → Costs (o Data, sin presupuesto). En la cartera, la columna «Invoiced» (% de lo facturado sobre el precio, `_pct_facturado`: nunca 0 con algo facturado ni 100 sin todo, vacía sin nada) junto a «Progress», «Not invoiced · ex GST» y el total de abajo «(ex GST)». (Lo visto al medir v757) (1) `_por_oficio` lee «Group» y verif_v757 pasa una obra con `PROJECTS_HEADERS` (trampa 42); (2) `home_ui._mobile_back_trap`: en el Cloud (`window.top !== P`) el `pushState` del marco es un `replaceState`, y la trampa de v205 apunta su `{c:1}` con el `pushState` ORIGINAL (`oPush`); verif_v758 lo prueba en node con un historial COMPARTIDO de dos ventanas (normal, fondo y local). `NEGOCIO.md`: la barra de dinero y la columna «Invoiced». Medido en producción como oficina (Bobo): PRJ-0034 (a costo) a 796 px con el menú abierto → «Invoicing · Cost plus · no fixed price · ex GST», la barra entera en ámbar, «Work done, not invoiced $3,660.80 ■ Invoiced $0», la nota ex GST y «Ready to invoice · $3,660.80»; «Budget (cost)» → Costs: «Their trades sell at: hjg,ujgjg $95/h (v757 test - Installer (trade))» (el arreglo de «Group» funciona) y «Use their trade prices» → «Project updated.», 66.56 h @ $55 → la barra en «$6,323.20» (= 66.56 × 95); «Not invoiced» → Finance › Invoices › New con Subtotal $6,323.20 (ex GST) · Tax $632.32 · Total $6,955.52 (cancelada, sin guardar); PRJ-0040 (a costo) → «Invoiced $250», «Its invoices (2)» → la tabla con 0006 (Overdue) y 0004 (Voided), tocar 0006 → «Invoice No. 0006» en Finance, y el atrás del navegador vuelve a PRJ-0040 con la tabla en otra clave (`_1`) sin reabrirla; PRJ-0046 (con cotización) → «Contract $11,064 ex GST», «Invoiced $0 · 0%», «Not invoiced $11,064», «Work done 0%», la marca en 0 % y «Nothing to invoice yet»; la cartera a 1024 px con el menú (rejilla de 650): «Invoiced» 0 % / 100 % / vacía y «$228,854 not invoiced (ex GST) in 11 of the projects shown.»; el historial en el Cloud con una pestaña cargada en v758: una entrada por pantalla (4 → 5 → 6), atrás ×2 y adelante ×2 = Library → Contacts → Home → Contacts → Library con `history.length` fijo en 6 y el «→» de la app bien, y atrás pasado el principio se queda en la app (Home). Los datos de prueba, de vuelta: PRJ-0034 sin ganancia por hora («Clear the hourly profits» → «Project updated.», la barra otra vez en $3,660.80), los oficios de installer leader y campo000 a «— no trade —» («Trade removed.») y CAT-00015 desactivado («Item deactivated.», no lo usa ninguna cotización). Visto al medir → v759: (1) las cuatro cifras CORTADAS con el menú abierto (bloque de 422 px, cada botón 93 con 62 de texto; «$3,660.80» pide 112: «NOT INV…», «$3,660.8»); (2) PRJ-0040, a costo, con $250 facturados y $63.15 trabajados dice «Fully invoiced»: debería ser «Invoiced ahead of the work · $186.85»; la columna «Invoiced» a medias en el borde derecho de la tabla a 1024 px se queda (una columna que asoma es lo propio de una tabla con desplazamiento; antes era «Alerts», y ID y Project van fijas, v408). verif_v758 52/52 · romper_v758 30/30 · tanda: suite 367/367, 11 baterías (v758, v469, v487, v559, v598, v664, v669, v727, v731, v756, v757), 5599 anclas vivas, en 44:40. En la 1ª, la suite 361/367: la lambda del dinero se llamaba `_d`, nombre del motor de idioma (check_nombres_v443, verif_v439/v443/v447) → `_dh`; verif_v469 vio «cancelada» en `barra_dinero` → exenta con su razón (es el modelo de ingreso, como v727); verif_v559 buscaba el markdown viejo «Not invoiced» de la cabecera → ahora el botón `cpxkpi_money_pend_PRJ-0015`, con su razón; y `tabla_facturas` ya pone su generación (fuera la mía, doble) |
| v757 | **El oficio de cada persona con su precio de VENTA por hora (D7) y la IA lee la foto de la credencial (D9); lo visto al medir v756 (el adelante del navegador en el Cloud, «Clear» sin partir)** (tracker de pendientes, 7ª tanda, `C:\CopeX\tracker\validacion_2026-12-14.md`; «Correcto / Ya puedes continuar con todo y no dejes nada pendiente»): (D7) un servicio de mano de obra del Catalogue lleva «Sell price/hour (optional)» (`Catalogue.SellRate`, columna «Sell/h»; `catalogo.tarifa_venta`, `precio_venta_de`, `oficios`) y cada persona de campo, su «Trade» (Workers → Access → «Save trade»; `Login.Trade`, `auth.set_trade` / `trade_map`, por el usuario; solo servicios con precio de venta); «Hourly rate» sigue siendo lo que CUESTA. Con eso: una línea de cotización de ese servicio se pone a horas × precio de venta («Priced at the sell price per hour of the catalogue…», `quotes.linea_de`); un trabajo sin precio propone en «Close and invoice» sus horas del fichaje × el precio del oficio de cada uno + los recibos a costo («From their trades: …», y quién no tiene oficio con precio, «set it in Planning → Workers»; `finance.precio_por_oficios`); y en una obra por administración, «How much you make» dice a cuánto vende el oficio de cada uno y «Use their trade prices» pone la ganancia por hora de cada persona para que su precio por hora sea el de su oficio (un oficio que vende por debajo de lo que cuesta la persona se dice y no se usa). Migración de las dos columnas adelantada con el `get_sheet` de la app (`sueltos/migrar_v757_oficio.py`, trampa 59). (D9) `core/credencial_lectura.py`: Sonnet 5.5 (esfuerzo bajo, salida con esquema, ~1 centavo por foto, aprobado) lee la foto o el PDF de la tarjeta UNA vez por archivo (por su huella); `validar` deja solo lo que cuadra (fechas de 1990 a 2100, tipo del catálogo o «Other» con su nombre) y dice lo descartado. En «Add credential», la foto va arriba y rellena tipo, número, clase y fechas ASIGNADOS antes de pintarse (trampa 31): «Check it below and press Add», nada se guarda solo; dice el nombre de la tarjeta y si trae más clases («add each one as its own credential»). En «Renew» (Home → Needs you today), la tarjeta nueva pone la caducidad si es posterior a hoy («not a renewal» si no) y avisa si parece de otro tipo o de otra persona. Sin clave o con la foto ilegible, se rellena a mano y se dice. (Lo visto al medir v756) (1) `home_ui._TRAMPA_ARRIBA`: durante 4 s tras un atrás/adelante del navegador, lo que el envoltorio apunta arriba con `pushState` va con `replaceState`, y cada entrada lleva NUESTRA posición (`__cpx`); (2) «Clear» de los resultados del buscador, a su ancho y sin partir, en una fila flexible con el título (`cpx_busq_cab`). `NEGOCIO.md`: el oficio y la credencial leída. Medido en producción como oficina (Bobo): Catalogue → un servicio de prueba «v757 test - Installer (trade)» (8 h, 60/h de costo, 95/h de venta) → «Item … created.», la tabla con Cost 480, Hours 8.00 y «Sell/h $95/h» (CAT-00015); Workers → installer leader → Access → «Trade» con «— no trade —» y «v757 test - Installer (trade) · $95/h sell» → «Trade saved.» (en la hoja, CAT-00015) y lo mismo para campo000; una cotización nueva con ese servicio → Price 760 (8 h × 95), Profit 280, Markup 58.33 y la nota «Priced at the sell price per hour…», cancelada sin guardar (siguen 22); Credentials → Add credential con una tarjeta SINTÉTICA de prueba (High Risk Work, «TEST CARD - NOT VALID - COPEX SAMPLE», DG y RB) → «Read from the card: Dogging (DG) · No. HRW-TEST-0757 · issued 20/12/2025 · expires 20/12/2030. Check it below and press Add.», «Name on the card: INSTALLER LEADER CI.», «The same card also shows Rigging Basic (RB)…» y los cuatro campos puestos; «Add» → «Credential «Dogging (DG)» added.» y borrada después («Credential deleted.»); un JPEG estropeado (mal copiado) → «That photo could not be opened: try a JPG or PNG, or fill it in by hand.»; Home → «Renew» de la Working at Heights vencida de hjg,ujgjg con una tarjeta sintética de First Aid → «Read from the card: expires 15/12/2029. Check it and save.» con la fecha puesta, «This card looks like a First Aid, not a Working at Heights.» y «The name on the card is INSTALLER LEADER CI, not hjg,ujgjg: is it this person's card?» (sin guardar); «Clear» a 796 px con el menú abierto, en UNA línea (19,2 px de texto en un botón de 38). Visto al medir → v758: (1) en PRJ-0034 (por administración, con las horas de campo000) «How much you make» no decía nada de oficios: `_por_oficio` buscaba la columna «Grupo» y la hoja dice «Group», y verif_v757 le pasaba una obra falsa con «Grupo» escrita a mano (trampa 42); (2) el ADELANTE del navegador sigue sin llegar: `history.back()` → la app vuelve bien, pero `history.length` crece y desaparece lo de adelante, porque el MARCO de la app también apunta entradas en el historial compartido (Streamlit, `pushState` de «/~/+/?s=…», sin pasar por la trampa de arriba) y, cuando el atrás cae en una de ellas, la trampa de v205 vuelve a apuntar `{c:1}`; probado en vivo con un parche temporal (el marco reemplaza en vez de apuntar): atrás ×2 y adelante ×2 = Library → Inventory → Contacts → Inventory → Library con `history.length` fijo en 41. verif_v757 78/78 · romper_v757 46/46 · tanda: suite 366/366, 16 baterías (v757, v445, v471, v484, v486, v498, v509, v510, v559, v581, v582, v671, v726, v733, v744, v756), 5568 anclas vivas. En la 1ª, la suite 358/366: 7 anclas muertas, re-ancladas con su razón, la misma rotura; los nombres del JavaScript de la trampa, que las redes de idioma leían como español («con», «po»: trampa 61) → `withPos`, `posOf`; una frase fuera de `t()` en jobs_ui, un `.index` con respaldo, un import sin usar y verif_v582 al día con su razón (la columna de venta del catálogo). En la 2ª, romper_v757 44/46: escapaban «la ficha no enseña el oficio» (verif_v757 miraba el texto aunque la llamada estuviera comentada → ahora por AST, una llamada real dentro de `_ficha_usuario`) y «una fecha imposible pasa» (→ una fecha válida fuera de 1990–2100 se descarta y se dice); suelta, 46/46 y el árbol limpio |
| v756 | **La gente: desmarcar cierra la ficha (#10), la terminación del correo (#21), el nombre en la ficha (#22), «Crew» (#24), credenciales en dos niveles «Important»/«Low» (#16) y «Users» → «Workers» (D8); lo visto al medir v755 (migas alineadas, la miga de Workers a tiempo, el icono de RAIL, el atrás del navegador en el Cloud); y la tanda devuelve a LF lo que una batería deja en CRLF** (tracker de pendientes, 6ª tanda, `C:\CopeX\tracker\validacion_2026-12-14.md`; «Correcto / Ya puedes continuar con todo y no dejes nada pendiente»; el plan se repartió de nuevo: v757 = D7 + D9, v758 = #58 + M2 + M3): (#10) el toque en la tabla de Workers va a un CALLBACK de `on_select` (`auth_ui._gu_al_tocar`, corre ANTES de la pasada): sin fila → la ficha se cierra; volver a la pantalla no cambia la selección y la deja como estaba (v634, ahora mirado SOLO en `_grupo_usuarios`); de paso, la miga sale con la persona en la MISMA pasada. (#21) `auth.revisar_email` pregunta también por una errata de la TERMINACIÓN («.commom», «.cmo», «.comm.au»: `_errata_terminacion`), como la del proveedor. (#22) el nombre se cambia en la ficha (Access → Name / «Save name»; el usuario no cambia y todo va por él), con aviso si otro de la empresa se llama igual (se permite). (#24) la cuadrilla de la obra es «Crew» («Workers of this company», «N of the crew notified»), sin «user». (#16) `credentials.nivel`: «Important» = vencida o a ≤ 30 días (`DIAS_AVISO`; también por correo/Telegram), «Low» = de 31 días a 2 meses (`DIAS_AVISO_BAJO` = 60, para planificar); la campana mira a 60 días, pone primero las Important y nombra a la persona por su NOMBRE; el Home tiene una fila nueva en «Needs you today» (`vencen_pronto`, gris, la última, «· Low», con su panel «Renew» / «Open Workers») y la de las vencidas dice «· Important»; la ficha, las cifras «Expiring · Important» y «Soon · Low», el filtro «Soon» y la columna «Alert»; el resumen del día separa `cred_venc` / `cred_pronto`. (D8) Planning → «Workers» (la pantalla lista solo a la gente de campo) en el menú, las migas, los «Go to Workers» y los textos que la nombran. (Lo visto al medir v755) (1) el texto de la miga ya no baja 8 px (`margin-bottom:0`); (2) la miga a tiempo (el callback de #10); (3) en Plumb, RAIL lleva `:material/edit:` cuando hay que teclearlo (`plumb_ui._rail_a_mano`: riel fuera del catálogo, altura puesta a mano o PDF sin riel) y `:material/description:` cuando sale del plano; (4) `home_ui._TRAMPA_ARRIBA`: en el Cloud la trampa escucha también la ventana de arriba (el envoltorio de streamlit.app, mismo origen): atrás → «←» de la app, adelante → «→» (por el `idx` que el envoltorio pone en cada entrada). Y los guardianes: romper_v459 restauraba con `write_text`, que en Windows guarda en CRLF: dejó `survey_ui.py` y `email_notify.py` en CRLF con el contenido igual (la huella no cuenta los finales de línea) y en la tanda salieron 82 anclas muertas y romper_v753 «no verde de base»; los dos ficheros, de vuelta a LF, romper_v459 lee y escribe con `newline=""`, y `bateria_segura.con_crlf` / `devolver_lf` (con `tanda.py` y el relanzado de una batería suelta) devuelven a LF lo que una batería deje en CRLF y lo dicen. `NEGOCIO.md`: las credenciales en dos niveles y «Workers». Medido en producción como oficina (Bobo): Planning → Workers, la miga «Planning › Workers» con el botón y el texto centrados a la misma altura (100 px); tocar la fila de installer leader → la ficha abierta y bajada a ella con «Planning › Workers › installer leader CI» en la misma pasada; la «✕» de la tabla desmarca → la ficha se cierra y la miga vuelve a «Planning › Workers»; Access → Name: «installer leader CI v756» → «Name saved…», «installer CI 1» → «Someone else in this company is also called installer CI 1 (installer). That is allowed…», y de vuelta al suyo; una credencial de prueba (White Card, TEST-V756, a 45 días, por el calendario) → «Expiring 0 · Important», «Soon 1 · Low», Alert Low y el filtro «Soon»; la campana de 26 a 27 con «Working at Heights · hjg,ujgjg — expired · Important» (rojo) antes de «White Card · installer leader CI — expires in 45 d · Low» (azul), y ese aviso abre su ficha; el Home «3 urgent · 11 in all» y en «Show all 11», la última y en gris, «1 credential expiring within 2 months · Low · White Card · installer leader CI (in 45 d)» con su «Renew» (la nueva fecha y la tarjeta); Contact → «…@hotmail.commom» → «Did you mean …@hotmail.com?», «…@acmelifts.comm.au» → «…@acmelifts.com.au?», «…@acmelifts.cl» sin aviso (sin guardar nada); PRJ-0026 → Data → «Crew»; Plumb sin obra con tres PDF sintéticos subidos a mano: T75-3/B → RAIL 62 con `description`, T98-7/Z → 0 con `edit` y el aviso, sin riel → el 22 tecleado se queda con `edit` y «The drawing does not give the car guide rail…»; `history.back()` en la ventana de arriba → la app va a la pantalla anterior (Contacts) con «→», y otra vez → Workers con la ficha de installer leader abierta; la credencial de prueba borrada («Credential deleted.») y la campana en 25: sin ella y sin el aviso de WhatsApp (el puente, pausado durante la tanda, otra vez en marcha). Visto al medir → v757: (1) el ADELANTE del navegador no llega: la navegación que la app hace al volver apunta entradas NUEVAS arriba (`history.length` de 24 a 27, y luego 30: hasta 3 por pantalla, con URL intermedias como «?s=contactos&t=plomada») y borra lo que había hacia adelante, así que el navegador no tiene adelante (el «→» de la app sí va); (2) el botón «Clear» de los resultados del buscador se parte en «Clea / r» con el menú abierto (796 px). verif_v756 74/74 · romper_v756 48/48 · tanda: suite 365/365, 9 baterías (v756 48/48, arnes 36/36, v444 7/7, v459 8/8, v471 5/5, v633 54/54, v718 25/25, v750 15/15, v753 26/26), 5521 anclas vivas, en 49:19 (la 4ª). Las 25 baterías que en la 2ª salieron en verde se saltaron en la 4ª con `--sin` (ni ellas, ni sus guardianes, ni el código de la app cambiaron después): v461 v544 v548 v557 v559 v577 v598 v627 v630 v641 v643 v644 v646 v648 v667 v671 v672 v703 v708 v713 v714 v722 v733 v734 v755. En la 1ª, 5 rojos: el slug `credenciales_pronto` era prefijo de `credenciales` (`opsn_<slug>_`, verif_v734) → `vencen_pronto`; «v756» en la guía del asistente (verif_v630) → fuera; verif_v478 y verif_v544 al día con su razón (la columna «Alert» y la fila nueva del Home); y 13 anclas muertas + 1 repetida, re-ancladas con su razón, la misma rotura. En la 2ª, la suite 365/365 y 5 baterías MAL + 82 anclas muertas: el CRLF de romper_v459 (arriba); romper_v756, una rotura EQUIVALENTE («una vencida cae a Low»: no cambiaba nada) → cambiada por una de verdad; romper_v444, verif_v444 buscaba `t("Renew"), "` en el fichero y la fila nueva la repite → ahora por AST (cada `_tipo` lleva su verbo con `t()`); romper_v633, el `pop("_gu_tocado")` de v634 está también en mi callback → mirado solo en `_grupo_usuarios`; romper_v718, una debilidad de v730 (el botón «Set the stops in Data» también pone Datos) → mirado solo en el cuerpo de «Choose the head installer»; y un ancla repetida en romper_v750 [10] por mi `con_crlf`, que repetía la lista de ficheros → `_ficheros()`. En la 3ª, 364/365: verif_v573 no deja a un guardián escribir en una ruta que diga «core» y verif_v756 probaba `devolver_lf` en `…/core/…` → la carpeta temporal se llama «mod» |
| v755 | **«←» vuelve a lo que estaba ABIERTO (#42), «→» al lado (#2/D12) y las migas que se pulsan (#5); en Plumb, RAIL sale del código del riel también con el PDF subido a mano** (tracker de pendientes, 5ª tanda, `C:\CopeX\tracker\validacion_2026-12-14.md`; «Correcto / Ya puedes continuar con todo y no dejes nada pendiente»): (#42) el historial guardaba la sección y la sub-pestaña, y «←» volvía a la LISTA aunque vinieras de una obra. Ahora una pantalla es (sección, sub-pestaña[, lo abierto]) —las claves de `_RE_ABIERTO`, menos la foto de Library, que tiene su «←» (v629)— y volver la reabre y cierra lo demás (`_ir_a_pantalla`, `_poner_abiertos`); se apunta al FINAL de cada pasada completa (`home_ui.anotar_pantalla`, desde app.py, ya no desde el menú): una pantalla que redirige a medias (un PRJ viejo → su JOB) no entra, y una ficha que la pantalla abre en la misma pasada sí; una sesión de antes de v755 no apila un falso cambio al desplegar. Cerrar la ficha de Users SUELTA su tabla (otra generación en la clave, `home_ui.soltar_tabla`, trampa 31): si no, la selección la volvía a abrir. (#2/D12) «→» pequeño junto a «←», solo con algo hacia adelante; ir a una pantalla NUEVA lo vacía, como el navegador (`puede_adelante`, `ir_adelante`, `_cambia_ahora`; «←» ya sale activo en la primera navegación). (#5) la cabecera «## Sección · Sub» es ahora una miga: la sección se pulsa (va a su primera sub-pestaña y cierra lo abierto en TODAS las suyas), la sub-pestaña también cuando hay algo abierto (lo cierra), y lo abierto va al final con el nombre que le da la app —la persona por su NOMBRE, nunca el login; una factura o cotización por su número; mirando antes la empresa (`get_factura` y compañía buscan en toda la hoja, v351)—; «Projects › Projects» no se repite; 21 px, negrita, el azul de la marca. Users, Invoices y Payroll se cierran también desde el menú (`_ABIERTO_EN_SUB`). (Lo visto al medir v754) en Plumb, un PDF subido A MANO lee el código del riel y lo busca en el catálogo, como el Survey (`plan_ui.riel_de_pdf`): del catálogo → RAIL y «RAIL (T75-3/B)» en el aviso; fuera → RAIL 0 (no el del plano de antes) y «Rail X is not in the rail catalogue: type RAIL…»; sin riel → RAIL se queda y «The drawing does not give the car guide rail: type RAIL by hand.»; el aviso ya no dice «RAIL comes from the rail code». `NEGOCIO.md`: la navegación. Medido en producción como oficina (Bobo): Projects › PRJ-0045 (abierta desde el buscador) → Finance → Invoices → «←» vuelve a PRJ-0045 ABIERTA con «→» al lado (columna de 96 px) → «→» a Invoices → «←» a PRJ-0045 → «←» a la cartera ya cerrada → «→» reabre la obra; el menú a Contacts vacía el «→»; la miga «Projects» cierra la obra y lleva a la cartera (21 px, 700, #2e6da4); Planning → Users, tocar una fila → ficha; «←» la cierra y la tabla pasa a `gu_tbl_todos_1`, «→» la reabre con «Planning › Users › installer leader CI» (el nombre, no el login), la miga «Users» la cierra y en las pasadas siguientes sigue cerrada, tocar la fila otra vez la abre; a 375 px las dos flechas de 44 px en una fila, sin desbordar; Plumb sin obra con tres PDF sintéticos subidos a mano: T75-3/B → RAIL 62, T98-7/Z → de 22 a 0 con el aviso, sin riel → 22 se queda con el suyo. Visto al medir → v756: (1) los textos de la miga van 8 px más bajos que el botón (el `margin-bottom:-16px` de `stMarkdownContainer`; probado en vivo con un estilo temporal: con 0 quedan alineados); (2) al abrir una ficha desde la tabla de Users la miga va una pasada por detrás (la tabla la abre después de pintarse la miga); (3) en Plumb el icono de RAIL es fijo («del plano») también cuando hay que teclearlo; (4) en el Cloud el atrás del NAVEGADOR no llega a la app: va en el marco del envoltorio, que apunta cada URL en su propio historial (`{usr,key,idx}`), el `popstate` le llega solo a él y la URL de arriba queda desfasada (la trampa de v205 vive en el marco de la app y no salta; de antes). verif_v755 55/55 · romper_v755 36/36 · tanda: suite 364/364, 12 baterías, 5472 anclas vivas (en la 1ª, 2 rojos: verif_v603, mío —mis literales «"_nuevo"»/«"_nueva"» de un `endswith` le parecían claves abiertas: ahora una expresión regular—, y `check_anclas_roturas` con 4 anclas muertas —romper_v551 [15], [17] y [18], y romper_v582 [21]—, re-ancladas con su razón, la misma rotura) |
| v754 | **Quitar el PDF al crear la obra suelta lo leído (#8), «All 17 dimensions read» con el riel fuera del catálogo (#9), su altura escrita a mano para ESA obra (D6) con aviso al propietario, y los ascensores con nombre también con el PDF subido a mano** (tracker de pendientes, 4ª tanda, `C:\CopeX\tracker\validacion_2026-12-14.md`; «Correcto / Ya puedes continuar con todo y no dejes nada pendiente»): (#8) en New project, la ✕ del PDF no soltaba lo leído: «Drawing read» seguía y la obra se habría creado con los datos de un plano que ya no estaba. Ahora se suelta («Drawing removed: the project will not use what was read from it. What you typed stays.»), y lo que el plano PUSO en las paradas y el modelo vuelve a 2 y vacío, ASIGNADO (trampa 31), salvo lo que tú cambiaste después (`np_plano_*_puso`). (#9) un plano con las 17 cotas y el riel fuera del catálogo decía «Drawing partly read (17 of 17 dimensions)»: ahora «All 17 dimensions read. Rail X is not in the rail catalogue, so RAIL (its tooth height) is missing: type it for this project below.» (`plan_data.aviso_lectura`, `riel_sin_catalogo`). (D6) el catálogo solo lo edita el propietario: la oficina escribe la altura del diente de ESE riel para ESA obra («RAIL for X · not in the rail catalogue», «Tooth height from the back (mm)», «Use for this project»), en New project y en Files → Drawing data; va al DrawingJSON (`poner_altura_riel`, `rail_mano` con quién y cuándo), el plano queda entero y la lista de herramientas dice «RAIL 16 (typed by hand)»; subir otro plano con el MISMO riel la conserva (`conservar_altura_riel`, antes de medir cuánto se leyó); al propietario, su campana («Rail X is not in the rail catalogue: RAIL N mm typed by hand on PRJ-…. Add it to the catalogue», `plan_data.rieles_a_mano`) lleva a Administration → Rails con «Add rail» abierto y rellenado, y al añadirlo se va sola. (Lo visto al medir v753) un PDF subido A MANO en Plumb, Rails o Belting también nombra los ascensores (`plan_ui.ascensores_pdf`), y el desplegable de las cotas dice «See the 17 drawing parameters». `NEGOCIO.md`: el riel a mano por obra y quitar el PDF. Medido en producción como oficina (Bobo), pestaña «COPEX v754», con un plano sintético DUPLEX (17 cotas, «Lift 1B.1 / Lift 1B.2», riel T98-7/Z fuera del catálogo): New project → «All 17 dimensions read. Rail T98-7/Z is not in the rail catalogue…» con NS 10 y el modelo ES1_R2 del plano; «Tooth height» 16 → «RAIL 16 mm for T98-7/Z: the project will be created with it.», «Drawing read — it feeds your 5 technical tools» y «RAIL 16 (typed by hand)»; la ✕ del PDF → «Drawing removed…», NS 2 y el modelo vacío; otra vez con NS cambiado a 12 → la ✕ deja NS 12 y vacía solo el modelo; creada la obra de prueba PRJ-0053 con el plano y el 16 → Files → Drawing data «RAIL 16 (typed by hand)» y «The drawing gave everything the tools need»; «Upload / update the project drawing» con el mismo PDF → «Drawing uploaded — it feeds your 5 technical tools.» y el 16 SIGUE; Rails con PRJ-0053 → 2 ascensores «From the drawing (LIFT NUMBER (S)): Lift 1B.1 · Lift 1B.2»; SIN obra y el PDF subido a mano → la tabla de L con las filas «Lift 1B.1» y «Lift 1B.2», y Belting y Plumb sin obra (el plano de la sesión) con sus nombres; Plumb y Survey con PRJ-0053 → RAIL 16; la obra borrada después por las funciones de la app (2 archivos de Drive con sus filas, la obra y sus actividades: `existe: False · documentos: 0`). La campana y Rails del propietario no se ven con Bobo: los prueba verif_v754 con AppTest. Visto al medir → v755: en Plumb, un PDF subido A MANO con el riel fuera del catálogo deja RAIL en 0 con el icono de «del plano» y el aviso dice «RAIL comes from the rail code» (de antes: ese camino no lee el código del riel; el Survey sí). verif_v754 66/66 · romper_v754 26/26 · tanda: suite 363/363, 16 baterías, 5435 anclas vivas (en la 1ª, 5 rojos: verif_v710 y el ancla [3] de romper_v710, mío —había metido `conservar_altura_riel` DENTRO del `if _cal != "nada"`: va antes de `calidad`, que es donde tiene sentido (con la altura, el plano queda entero) y la forma vuelve a ser la de v710—; verif_v440 CADUCADO con su razón —su umbral contaba literales por la forma— → una sonda con un caso conocido; verif_v547 y v548: el `expanded` de «Add rail» depende de los datos y no iba en la clave → `_exp_add` en la clave; y anclas re-ancladas con su razón, la misma rotura: romper_v753 [7], porque `ascensores_pdf` repite sus dos líneas; en la 2ª, romper_v754 24/26: escapaban «las paradas se BORRAN en vez de asignarse», que no era una rotura —el `setdefault(np_ns, 2)` del formulario vuelve a ASIGNAR el 2—, retirada y cambiada por la del MODELO, que va sin `setdefault`, y «lo que puso el plano no se apunta», porque verif_v754 preparaba ese apunte a mano: ahora sube y quita el PDF por el camino de la app, con el lector sustituido; suelta, 26/26 y 0 anclas muertas) |
| v753 | **Un glosario ÚNICO de las siglas (el (?) de cada campo, la guía del asistente y la tabla «Abbreviations» de los PDF), los ascensores con el nombre del plano (LIFT NUMBER (S)), Survey → «Where is it measured?» (maqueta M1) y lo visto al medir v752** (tracker de pendientes, 3ª tanda, `C:\CopeX\tracker\validacion_2026-12-14.md`; «Correcto / Ya puedes continuar con todo y no dejes nada pendiente»): (#34/#37/#39/#44) `core/glosario.py` define cada sigla UNA vez (qué es, de dónde sale: plano, obra o catálogo, y la leyenda del plano cuando la trae, p. ej. TSW «HOISTWAY FRONT WALL TO LANDING SILL»): de ahí salen el (?) de cada campo con sigla en las cinco herramientas (`glosario.ayuda`), la guía del asistente y la tabla «Abbreviations» de los PDF de las herramientas; fuera `schindler.PARAM_DESCRIPTIONS` (en español, con BT como «ancho del contrapeso») y las descripciones de `USER_ONLY` que contradecían a la app (RAIL = altura del diente desde la espalda, FS = marco + sill como una unidad, D3 = CAR STRIKER); las pantallas dicen lo mismo que el glosario (verif_v631). (#36/#40) `schindler.extract_lift_numbers` lee «LIFT NUMBER (S)» (medido antes en los 451 planos de la oficina: 28 la traen, 27 dan nombre —23 uno, 4 dos, formas «Lift 2», «Lift 1A.1», «Lift E3», «L12», «Lift 2 (West)»— y ninguno sin ella, `guardianes/sueltos/corpus_lift_numbers.py`, solo recuentos); Plumb, Rails y Belting ponen ese número de ascensores una vez por obra (`plan_ui.ascensores`) y los llaman así en pantalla, tablas, dibujos, PDF y resumen (`nombre_ascensor`; sin nombres, como siempre). (#29, M1) Survey → «Where is it measured?»: BSR, FS y LengthTemplate dibujados con los valores de la obra (`core/donde_se_mide.py`, módulo sin pantalla por las redes de idioma; FS = marco y sill como una unidad, y si FS > TSW «sticks out» FS − TSW). (Lo visto al medir v752) una celda VACÍA llega como NaN y `float(x or 0)` la dejaba pasar → `num.medida` en Buffers, Belting, Plumb y Rails; el hidráulico «Result — shims»; una cota sola, «enter it by hand». `NEGOCIO.md`: los ascensores del plano, el glosario y «dónde se mide». Medido en producción como oficina (Bobo), pestaña «COPEX v753»: Survey con PRJ-0026 (TSW 100 de su plano) y FS 140 → «Where is it measured? · FS»: «Frame + sill / one unit», «TSW 100 (drawing)», «FS 140», «Sticks out 40 (FS − TSW)» y «TSW 100 → FS 140: the frame sticks out of the shaft 40 mm, in the opening»; BSR 1985 → «Drawing BS 1998 → measured 1985 (−13 mm): narrower than designed», con la planta (TKSW 965 del plano, LT 300); LengthTemplate 300 → «the tip of the template is 300 mm from the plumb line»; los (?) de FS, BSR, TSW (con su leyenda del plano), BT («Not the car width») y RAIL («Not the head width», del catálogo) = el glosario; Plumb con PRJ-0026 → «Download plumb setting-out (PDF)» leído EN la página sin guardarlo (8454 bytes, flujos descomprimidos): la tabla «Abbreviations» con BKS, RAIL, TKSW, LengthTemplate, SF1, SF2, BS, BSR, DBP, DBPW, RW, d1, d2, di y dd; Rails con un PDF sintético subido a mano (LFKK 1250 / LFGK 1180), 4×5000 y la L vacía → «Fill in before calculating: L for lift 1.»; New project con un plano sintético DUPLEX (17 cotas, «Lift 1B.1 / Lift 1B.2», riel T98-7/Z fuera del catálogo; sin crear la obra) → en la lista de herramientas «Lifts: Lift 1B.1 · Lift 1B.2» en Plumb, Rails y Belting. Visto al medir → v754: con ese plano el aviso dice «Drawing partly read (17 of 17 dimensions)» (el #9 del tracker, ya previsto) y un PDF subido A MANO en Plumb, Rails o Belting no nombra los ascensores (solo el de la obra), aunque el lado del contrapeso sí se toma así desde v751. verif_v753 79/79 · romper_v753 26/26 · tanda: suite 362/362, 31 baterías, 5408 anclas vivas (en la 1ª, 2 rojos: `check_anclas_roturas` con 40 anclas muertas —el nombre de los ascensores, la ayuda por el glosario y los textos que salieron de `rail_cut_ui`, `plumb_ui`, `belting_ui`, `buffer_cut_ui` y `survey_ui`—, re-ancladas con su razón, la misma rotura, y verif_v448 leía como español los atributos del SVG de «dónde se mide» (`" x2="412" y2="` sale como «y») → el dibujo pasa a `core/donde_se_mide.py`, excluido como los otros módulos de SVG en verif_v448 y verif_v449; en la 2ª, romper_v753 24/26 y romper_v631 19/22: guardianes REFORZADOS, no relajados —escapaban «un campo de Plumb con el (?) de OTRA sigla» y «los campos de obra del Survey vuelven a su descripción a mano», y verif_v753 exige ahora que el (?) de cada campo sea el de SU sigla y lo mira en el Survey con AppTest; escapaban los textos de RZ/RO en Rails, HGP en Belting y HKP en Buffers, y verif_v631 exige ahora que cada pantalla diga de su sigla lo mismo que el glosario—, y luego las dos sueltas en verde: 26/26 y 22/22, con 0 anclas muertas) |

_(y 679 versiones anteriores en `HISTORIAL.md`)_
