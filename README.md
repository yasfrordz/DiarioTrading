# YasFroRdz v0.19.7

## Novedades v0.18.1 – v0.19.7
- **v0.18.1**: aliases en `update_trade`, defer de cierres parciales MT5 hasta cierre total, `lookback_days=120`, respaldo pre-migración automático, restauración de backups desde UI y bloqueo `Host`/`Origin` no locales.
- **v0.18.2**: eliminado el apagado accidental en recarga (F5 / `beforeunload`) y heartbeat agresivo, signo consistente de `fee` igual a MT5, `non_trade_summary` filtrado al rango real, exclusión total de trades MT5 sin evaluar en Psicología (`avg_intensity` y `by_emotion`), diagnóstico `skipped_missing_entry` y fix de `trade_date` parcial en `update_trade`.
- **v0.18.3**: controles de ventana en barra superior (**Pantalla completa**, **Modo compacto / flotante Document PiP** siempre encima de MT5/TradingView) y diseño responsive para esquina (`.compact-window`, `<= 900px`, `<= 620px`).
- **v0.19.7**: `ABRIR_YASFRODZ.bat` y `COMPILAR_EXE.bat` detectan y prefieren automáticamente Python compatible con `MetaTrader5` (`py -3.13`, `py -3.12`, `py -3.14`, `py -3.11`, `py -3.10`, `py -3`, `python`), priorizando el primero que tenga `MetaTrader5` importable.
- **v0.19.3**: fix de `P/L de hoy` en HUD PiP (`pnl_net ?? net`), aviso si PiP no está disponible, 4 contadores MT5 + selector `lookback_days` + nota UTC `+1 día`, etiqueta clara de `Fee / ajuste USD`, botón **Marcar como sin evaluar** en Operaciones, exportación CSV con filtros activos, vista previa de número de operaciones en respaldos, rotación de `yasfrordz_error.log` (1 MB), aviso suave para `USD/punto` extremo, contraste mejorado en piel **Blanco** y fix del alias `esc = escapeHtml`.


Diario de trading **ultra ligero y 100% offline** para escritorio en **Windows 11**, diseñado con interfaz neón moderna (5 pieles seleccionables), gráficos SVG interactivos y arquitectura sin frameworks pesados (solo **Python stdlib + SQLite + HTML/CSS/JS local**).

## Cómo abrir en Windows 11
1. Descomprime `YasFroRdz_v0_19_4.zip`.
2. Haz doble clic en **`ABRIR_YASFRODZ.bat`**.
3. La app se abrirá automáticamente en ventana de escritorio usando:
   - **`pywebview`** (si está instalado en tu Python), o
   - **Microsoft Edge en modo app** (`msedge --app=...`, preinstalado en Windows 11, cero instalaciones extra).

> **Modo servidor manual (opcional):** `python server.py --port=8765 --no-browser`

## Datos y compatibilidad (v0.13 / v0.14)
- Base SQLite local: `%LOCALAPPDATA%\TradingJournalYAS\trading_journal_yas.db`
- Preferencias de interfaz y tema: `%LOCALAPPDATA%\TradingJournalYAS\ui_prefs.json` (con migración automática de nombres de temas antiguos).
- Migraciones **no destructivas** al iniciar.
- Exportación directa de **CSV** y **copia de seguridad `.db`** desde la barra superior, Operaciones y Configuración.

## Pieles / Temas incluidos
1. **Violeta** (principal: dual teal `#2DD4BF` + violeta `#8B5CF6`)
2. **Grisáceo** (plata-acero elegante `#CBD5E1` / `#64748B`)
3. **Negro** (OLED `#050507` con acento blanco-plata `#F1F5F9` / `#2DD4BF`)
4. **Blanco** (modo claro `#F3F5F9` / `#FFFFFF` con índigo-violeta `#6366F1` / `#0D9488`)
5. **Obsidiana Violeta** (negro puro `#060608`, sidebar `#040406`, tarjetas gris mate `#1F2026`/`#24262E`, bordes `#363844` y acentos violeta vibrante `#A855F7` / `#9333EA`; si `ui_prefs.json` tenía `Dorado` o `gold`, migra automáticamente sin errores)

## Cambios v0.15.1
- Corregida la ventana blanca en Windows 11 cuando Edge ya estaba ejecutandose en segundo plano (el servidor ya no se cierra al retornar el proceso lanzador de `msedge.exe`).
- El servidor local ahora valida `200 OK` antes de abrir la ventana y registra cualquier error en `yasfrordz_error.log`.
- `ABRIR_YASFRODZ.bat` reescrito en ASCII puro con saltos de linea CRLF (`\r\n`).
- `pywebview` queda como opcion explicita (`python server.py --native`).

## Cambios v0.15.2
- `ThreadingHTTPServer` con `daemon_threads=True`, `allow_reuse_address=True` y `Connection: close` para evitar bloqueos de keep-alive en Edge.
- `sqlite3.connect(..., check_same_thread=False)` y `threading.Lock()` en todas las lecturas y escrituras.
- Respuesta `204` para `/favicon.ico` y peticiones `OPTIONS`.
- Reintento automatico (2 intentos) y diagnostico HTTP detallado en `web/app.js`.
- Alias `/api/dashboard` compatible con `/api/bootstrap`.

## Cambios v0.15.3
- Esquema SQL 100% alineado con **TRADING JOURNAL YAS v0.13** (`t.net`, `t.gross`, `t.asset`, `t.entry`, `t.exit`, `t.pnl_source`, `t.trade_date`, `t.trade_time`, `t.risk_respected`, `t.impulsive`, `t.revenge`, `t.notes`, `assets.value_per_point`, `daily_journal`).
- Corregido el error `no such column: t.pnl_net` y manejo seguro de valores `NULL` (`risk_respected=NULL`, `pnl_source='NO IDENTIFICADO'`).
- El panel de diagnostico ahora distingue entre **Error interno en la app** (HTTP 4xx/5xx) y fallo de conexion.

## Cambios v0.15.4
- En la piel **Grisáceo**, se mantienen intactos los fondos, sidebar, tarjetas, bordes normales y textos grises, mientras que los elementos resaltados (bordes degradados neón, botón activo, anillo donut de Win Rate, curva de equity, sparklines, glows hover, slider y botón principal) usan el degradado tornasolado violeta + verdeazul neón (`#8B5CF6` / `#A78BFA` <-> `#2DD4BF` / `#5EEAD4`).

## Cambios v0.16
- Nuevo **Calendario de Trading** interactivo estilo TradeZella (`GET /api/calendar`), con cuadricula mensual Lun-Dom, columna de totales semanales, KPIs mensuales, filtros por cuenta y activo, indicador de reflexiones en `daily_journal`, y modal de detalle diario con acceso rapido a Psicologia/Diario.

## Cambios v0.16.1
- Piel **Grisáceo** oscurecida a grafito neutro profundo (`#101114` fondo, `#0B0C0F` sidebar, `#16181D`/`#1D2026` tarjetas, `#282C35` bordes, `#121419` inputs) con brillos tornasolados violeta + verdeazul neón (`#8B5CF6` <-> `#2DD4BF`) ligeramente más intensos.

## Cambios v0.16.2
- Corregida la casilla desplegable de **Activos** en *Panel* y *Operaciones*: reemplazada la lista `<datalist>` (que Edge en Windows 11 pintaba con fondo blanco) por `<select>` estilizado con `color-scheme: dark` (y `light` en `Blanco`) y `select option` acorde al tema activo.
- Añadida `ensureSelectOption()` y union de activos configurados + historicos en `web/app.js` para que seleccionar cualquier activo (`GOLD`, `NASD`, `ES`, `DNY`, `RUSSELL` o personalizados) no arroje errores ni pierda el valor al editar.

## Cambios v0.16.3
- Renombrada la sección **Activos** (eliminado `CFD` en sidebar, títulos, etiquetas y mensajes).
- Aviso claro sobre **USD por punto y lote (`size`)**: varía según el broker, el `1.00` inicial es solo neutro, el valor manual prevalece sin límite superior (ej. `10`, `50`, `100`, `1000` o decimales) y el **P/L neto real** de cada operación siempre tiene prioridad absoluta sobre el estimado.

## Cambios v0.16.4
- Filtros de **Cuenta** y **Activo** en la cabecera de **Panel** con botón rápido **Ver todo**.
- Nuevo bloque **Desglose manual** (`Por cuenta` | `Por activo`) interactivo en **Panel**: hacer clic en cualquier fila filtra el Panel y resalta la selección.
- `GET /api/dashboard` y `GET /api/analysis` ahora devuelven `by_account` y `by_asset` coherentes con los mismos cálculos (`net`, `trades`, `wins`, `losses`, `be`, `win_rate`, `profit_factor`, `max_drawdown`, `avg_net`, `balance`).

## Cambios v0.16.5 (endurecimiento de auditoria)
- `safe_float` normaliza coma decimal (`12,5`, `1.250,50`, `1,250.50`) y rechaza `NaN`/`Infinity`.
- Comisiones negativas normalizadas con `abs()` para que nunca se sumen como ganancia.
- Backup en caliente con **`sqlite3.Connection.backup()`** hacia archivo temporal seguro.
- Bloqueo contra doble clic en todos los formularios (`withSubmitLock`).
- `profit_factor` sin perdidas se muestra como **`∞`** (`null` en JSON).
- Cuentas archivadas excluidas de forma consistente en `/api/bootstrap`, `/api/dashboard`, `GET /api/trades` y `export_trades_csv()`.
- Validacion estricta de fechas (`31/02/2026` -> HTTP `400`).
- `file_path.is_relative_to(WEB_DIR.resolve())`, limite de 2 MB y `400` para JSON invalido.
- Indices SQLite no destructivos (`trades(account_id, trade_date)`, `trades(asset, trade_date)`, `daily_journal(journal_date)`), control de instancia unica (`yasfrordz.port`) y cierre del modal de Calendario con tecla `Escape`.

## Cambios v0.19.7 (sobre v0.16.5 — Analisis y Psicologia SEPARADOS)
- Nuevo selector desplegable **Activo (`Símbolo — Nombre`)** en la vista **Activos** (estilizado con `color-scheme: dark` / `light` en `Blanco`).
- Prioriza `GOLD`, `NASD`, `ES`, `DNY`, `RUSSELL` y cualquier activo guardado o presente en `trades`, más la opción final **`Otro (agregar o editar personalizado)...`**.
- Al seleccionar un activo rellena automáticamente **Símbolo**, **Nombre**, **USD por punto y lote (`size`)**, **Volumen mínimo**, **Paso de volumen** y **Comisión USD/lote**; al elegir `Otro...` limpia los campos y enfoca `Símbolo`.

## Sincronización local con MetaTrader 5 (v0.19.7, opcional y solo lectura)

YasFroRdz sigue funcionando 100% offline sin dependencias obligatorias. Si quieres importar tus operaciones cerradas desde MetaTrader 5 en Windows:

1. **Instala la librería opcional**: abre CMD/PowerShell y ejecuta `pip install MetaTrader5`.
2. **Abre MetaTrader 5 e inicia sesión** en tu cuenta del broker (YasFroRdz nunca guarda tu contraseña ni envía, modifica o cierra órdenes).
3. **Pulsa `Sincronizar MT5`** en **Operaciones** (o **Cuentas**), verifica la conexión, elige tu cuenta destino y rango, revisa la **Vista previa** y pulsa **Sincronizar operaciones**.

La app evita duplicados automáticamente mediante `MT5:<login>:<position_id>`, respeta cierres parciales y usa el cálculo exacto del broker (`net = profit + commission + swap`).

## Identidad visual oficial (v0.19.7)

- Logo transparente oficial integrado en sidebar, Configuración y favicon (`web/assets/yasfrordz_logo.png` y `web/assets/favicon.png`).
- Icono multi-tamaño Windows (`YasFroRdz.ico`, 16/32/48/64/128/256) incluido en la raíz para accesos directos o futuro empaquetado `.exe`.

- En **v0.19.7**, el **serafín vertical de 6 alas** se anima en CSS puro acelerado por GPU al pasar el cursor (desplegando sus alas superiores, centrales e inferiores en abanico alrededor de las 2 velas neón, respetando `prefers-reduced-motion`). También se actualizaron `yasfrordz_logo.png`, `favicon.png` y `YasFroRdz.ico` con el serafín vertical.
- En **v0.19.7**, el serafín animado tiene mayor protagonismo (**92px** centrado en la sidebar y **170px** en **Configuración**), `viewBox` amplio con `overflow: visible` y bisagras fijadas en coordenadas SVG para una apertura majestuosa de las 6 alas (`-30°/30°`, `-28°/28°`, `26°/-26°`) sin recortes.
- En **v0.19.7**, el logo SVG vectorial se reemplaza por las **2 imágenes reales WebP transparentes** alineadas mecha-a-mecha sobre las 2 velas centrales (`seraph_closed.webp` + `seraph_open.webp`, ~125 KB combinados), con transición GPU fluida en `:hover` y cápsula oscura de alto contraste en la piel **Blanco**.
- En **v0.19.7**, se limpia el encabezado del **Panel** (se elimina la repetición `YASFRODZ` con falta de ortografía y queda `Panel`), se agrega el **Versículo del día** 100% offline (31 versículos con rotación diaria y preferencias en **Configuración** guardadas en `ui_prefs.json`) y se añade el **Momento de oración** en **Psicología** persistido por fecha en la tabla no destructiva `daily_prayer`.
- En **v0.19.7**, el **Versículo del día** pasa a lo más alto con etiqueta en el color de acento de cada piel y un icono animado de **Biblia abierta** de 2 frames WebP (`bible_idle.webp` + `bible_glow.webp`) que despliega luz dorada al pasar el cursor. Los encabezados de vista quedan justo debajo en blanco nítido (oscuro en la piel **Blanco**) y sin hueco vacío si se oculta el versículo.
- En **v0.19.7**, **Análisis** incorpora rangos cortos rápidos (**1d, 2d, 3d, 5d, Semanal 7d, 10d, Mensual 30d, Todo**), rango personalizado (`Desde`/`Hasta`) con desglose día a día (incluyendo días sin operaciones) y un selector simplificado **Comparar con** (**Sin comparar**, **Periodo anterior equivalente**, **Rango personalizado**) con tabla **A vs B** y flechas de variación.

## Endurecimiento contable y fiabilidad a largo plazo (v0.19.7)

- Exactitud contable con `commission`, `swap` y `fee` conectados en `calculate_pnl`, `_prepare_trade_fields`, MT5 y el formulario de **Operaciones**.
- `mt5_sync.py` usa timestamps UTC (convención MetaQuotes), maneja reversiones `DEAL_ENTRY_INOUT` sin mezclar volúmenes, suma `fee`, resume movimientos no comerciales (`BALANCE`/`CREDIT`/`BONUS`) y protege contra mezcla de cuentas (`mt5_login`).
- Respaldo automático diario caliente (`backups/trading_journal_YYYY-MM-DD.db`, rotación de los últimos 14 días), `PRAGMA busy_timeout = 5000`, `PRAGMA quick_check` al iniciar y tabla `schema_migrations`.


## Nota sobre textos bíblicos (RV1960)
Las citas incluidas en el bloque *Versículo del día* son para uso personal offline. Si en algún momento distribuyes públicamente la aplicación, verifica la atribución y permisos de uso vigentes de la traducción Reina-Valera 1960 (Sociedades Bíblicas Unidas) o sustitúyelas por una traducción de dominio público.


## Compilar a .exe en Windows 11
1. Descomprime `YasFroRdz_v0_19_4.zip` en una carpeta sin permisos restringidos (por ejemplo `C:\YasFroRdz_v0_19_4`).
2. *(Opcional)* Instala dependencias opcionales antes de compilar:
   - Para ventana nativa sin proceso Edge (cierre ordenado al pulsar `✕`): `pip install pywebview`
   - Para sincronización local de solo lectura con MetaTrader 5 desde el `.exe`: `pip install MetaTrader5`
3. Haz doble clic en **`COMPILAR_EXE.bat`** (comprueba Python, instala `pyinstaller` si falta y ejecuta `pyinstaller --clean --noconfirm YasFroRdz.spec`).
4. El ejecutable quedará listo en **`dist\YasFroRdz.exe`**.
5. **Tus datos siempre están seguros**: la base de datos SQLite, los respaldos diarios (`backups/`), `ui_prefs.json`, `yasfrordz_error.log` y `yasfrordz.port` se guardan exclusivamente en **`%LOCALAPPDATA%\TradingJournalYAS\`**, fuera del `.exe`.
