# ark-server-manager

CLI para administrar un servidor dedicado de **ARK: Survival Evolved** de forma **portable**: varios anfitriones rotativos, estado del mundo en un **almacén compartido** (p. ej. carpeta sincronizada con Google Drive), **bloqueo remoto** para evitar dos sesiones simultáneas, **backups** locales y **checkpoints** remotos versionados.

## Problema que resuelve

No hay un host 24/7 fijo. El grupo comparte un “mundo” a través de una carpeta sincronizada; quien arranca la sesión debe **bajar** el estado, **bloquear** el uso concurrente, **subir** al terminar y dejar trazabilidad razonable (locks, manifiestos, logs).

## Cómo funciona (resumen)

1. **Configuras** rutas locales, la carpeta compartida y el ejecutable del servidor.
2. **`arkctl start`**: comprueba lock remoto, hace **pull** del mundo, validación básica, crea **lock**, arranca el proceso del servidor.
3. Durante la partida: **`arkctl save`** (RCON recomendado; alternativa stdin si arrancaste con `arkctl start` y `ARK_SERVER__USE_STDIN_SAVE`), **`arkctl rcon`** para un comando admin puntual, **`arkctl checkpoint create`** para snapshots en subcarpeta remota sin pisar el mundo principal.
4. **`arkctl stop`**: intenta guardar, detiene el proceso, backup local de salida, **push** del mundo, libera **lock**.

## Arquitectura (resumen)

- `cli/`: Typer (`arkctl`).
- `core/`: orquestación (arranque/parada).
- `domain/`: modelos Pydantic y protocols.
- `infra/`: storage (carpeta local, Google Drive API, stub S3), lock en archivo, proceso, cliente RCON (protocolo Source/Valve, TCP), logging.
- `services/`: sync, integridad, backups, checkpoints.
- `config/`: `pydantic-settings` + YAML opcional.

Detalle en [docs/architecture.md](docs/architecture.md).

## Requisitos

- Python **3.11+**
- Windows primero (también se contempla Linux en rutas y proceso).
- **O bien** carpeta compartida por ruta (Drive Desktop, OneDrive, NAS montado), **o bien** Google Drive vía API (OAuth; ver [docs/storage-backends.md](docs/storage-backends.md)).

## Instalación

```bash
cd ark-server-manager
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"
arkctl --help
```

## Configuración

1. Copia `.env.example` a `.env`.
2. Ajusta al menos:
   - Storage: `ARK_STORAGE__BACKEND=local_folder` y `ARK_STORAGE__SHARED_ROOT`, **o** `ARK_STORAGE__BACKEND=google_drive` y `ARK_STORAGE__GOOGLE_DRIVE_FOLDER_ID` (más `credentials.json`; ver `.env.example`).
   - `ARK_SERVER__EXECUTABLE` y `ARK_SERVER__START_ARGS` (en la URL del mapa, `?RCONEnabled=True?RCONPort=...` alineado con `ARK_SERVER__RCON__*`).
   - RCON: `ARK_SERVER__RCON__ENABLED`, `ARK_SERVER__RCON__HOST`, `ARK_SERVER__RCON__PORT`, `ARK_SERVER__RCON__PASSWORD` (y opcionalmente `ARK_SERVER__RCON__TIMEOUT_SECONDS`, `ARK_SERVER__RCON__SAVE_COMMAND`). Ver `.env.example`.
   - `ARK_DATA_DIR`: raíz local del manager (mundos en staging, backups, logs, token de Drive por defecto). En `.env.example` viene como `./data`. Equivalente anidado de pydantic-settings: `ARK_PATHS__DATA_DIR` (`paths.data_dir`). Si defines **ambas**, prevalece `ARK_PATHS__DATA_DIR`.
3. Opcional: YAML vía `ARK_YAML_CONFIG=./arkctl.yaml` (ver `config/examples/arkctl.yaml`). **Las variables de entorno tienen prioridad sobre el YAML.**

Identidad en locks y manifiestos: `ARK_HOST_ALIAS` (opcional; si no, se usa hostname).

## Comandos CLI

| Comando | Descripción |
|--------|-------------|
| `arkctl init` | Crea árbol local (`data/world`, logs, backups) y un `.env.example` mínimo. |
| `arkctl doctor` | Python, rutas, ejecutable, espacio en disco, storage alcanzable. |
| `arkctl start` | Pull, lock, arranque del servidor. |
| `arkctl stop` | Parada, backup local, push, unlock. |
| `arkctl save` | Guardado en vivo vía RCON (`ARK_SERVER__RCON__*`) o stdin si aplica. |
| `arkctl rcon` | Ejecuta un comando admin una vez por RCON (misma config que `save`). |
| `arkctl checkpoint create` | Snapshot zip subido a `checkpoints/` en el storage remoto. |
| `arkctl checkpoint list` | Lista checkpoints remotos. |
| `arkctl checkpoint restore <id>` | Restaura un checkpoint en `./data/world`. |
| `arkctl status` | Proceso local, lock, manifiesto, rutas. |
| `arkctl lock-info` | JSON del lock remoto. |
| `arkctl force-unlock` | Borra lock (con confirmación). |
| `arkctl sync pull` / `push` | Solo sincronización. |
| `arkctl backup create` / `list` / `restore` | Backups locales versionados (zip). |
| `arkctl logs tail` | Últimas líneas del log del manager. |

## Flujo típico

1. Un miembro configura `.env` y ejecuta `arkctl doctor`.
2. `arkctl start` → juegan.
3. Puntos intermedios: `arkctl checkpoint create --note "pre-boss"`.
4. `arkctl stop` → el mundo queda en el storage compartido para el siguiente anfitrión.

## Backups, checkpoints y restore

- **Backup**: copia local versionada en `data/backups/` (índice JSON). No sustituye el mundo remoto principal.
- **Checkpoint**: artefacto bajo `checkpoints/<id>/` en el storage compartido; **no** reemplaza el árbol `world/` principal hasta que hagas un restore explícito en local.

Ver [docs/backup-and-checkpoints.md](docs/backup-and-checkpoints.md).

## Locking

Lock remoto en JSON (`ARK_LOCK__FILENAME`) con alias, hostname, sesión, versión de app. **Evita accidentes**, no reemplaza la coordinación humana. Los locks **caducan** tras `ARK_LOCK__STALE_AFTER_SECONDS` (p. ej. crash del anfitrión).

Detalle y límites: [docs/locking.md](docs/locking.md).

## Limitaciones

- Grupo pequeño; **no** hay consistencia distribuida fuerte ni multi-host concurrente real.
- El backend **local_folder** depende del cliente de sincronización (retrasos, conflictos de archivos). **google_drive** depende de cuotas y latencia de la API.
- **S3** sigue como **contrato + stub**; el backend recomendado sin cliente de escritorio es **google_drive** (ver [docs/storage-backends.md](docs/storage-backends.md)).
- **Save en vivo** sin RCON habilitado (o sin stdin save) puede fallar: configura RCON en el servidor y en `.env` para `save` / `stop` / checkpoints.

## Desarrollo local

Ver [docs/development.md](docs/development.md).

```bash
ruff check src tests
black src tests
mypy src
pytest
```

## Operación

Ver [docs/operational-flow.md](docs/operational-flow.md).

## Roadmap técnico

- Implementación S3 real (boto3) si alguien la necesita además de Drive.
- Modo “detached” multiplataforma con supervisión del PID.
- Tests de integración end-to-end con ejecutable fake.

## Nombre del repositorio

El paquete PyPI/proyecto se llama **ark-server-manager**. Si tu carpeta sigue llamándose `ark-portable`, puedes renombrarla a `ark-server-manager` para alinear con el nombre publicado; no es obligatorio para ejecutar el código.

## Licencia

MIT (ajusta según tu preferencia).
