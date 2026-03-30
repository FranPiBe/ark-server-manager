# Architecture

## Goals

- **Portable hosting**: one friend runs the binary world + game server; state of truth lives in **shared storage**.
- **Explicit operations**: pull/push, lock, backup, checkpoint are first-class commands, not side effects.
- **Pluggable storage**: **local synced folder**, **Google Drive API**, and an **S3 stub** without rewriting orchestration.

## Layers

1. **CLI (`cli/`)**  
   Typer commands, user messaging, exit codes. No business rules beyond argument handling.

2. **Core (`core/`)**  
   Use-case orchestration: `start_session`, `stop_session`, `doctor` aggregation.

3. **Services (`services/`)**  
   Application services: sync, integrity scan, local backups, remote checkpoints.

4. **Domain (`domain/`)**  
   Pydantic models for lock, session, manifest, backup, checkpoint metadata; **protocols** describing storage, lock, process, backup/checkpoint contracts.

5. **Infrastructure (`infra/`)**  
   Concrete adapters: `LocalSharedFolderStorage`, `GoogleDriveStorage`, `UnconfiguredStorage`, `S3StorageStub`, `FileLockManager`, `SubprocessServerProcess`, **RCON client** (`infra/rcon`, Source/Valve wire format over TCP — compatible with ARK dedicated server), logging setup, JSON manifest store.

6. **Config (`config/`)**  
   `AppSettings` via `pydantic-settings` with optional YAML source (`YamlSettingsSource`). Merge order: defaults → YAML → `.env` → process environment.

## Remote layout (convention)

Under `storage.shared_root`:

- `world/` — primary synced world tree (pushed on stop / manual push).
- `<lock.filename>` — JSON `LockRecord`.
- `<sync.manifest_name>` — `WorldManifest` for last successful world sync metadata.
- `checkpoints/<id>/` — checkpoint bundle (`world.zip`, `meta.json`).

This layout is **conventional**, not enforced by a schema on the storage root beyond what the code reads/writes.

## Process model

`SubprocessServerProcess` launches the configured executable with arguments. **Live save and admin commands** use **RCON** when `server.rcon` is enabled (`ARK_SERVER__RCON__*`: host, port, password, timeout, `save_command` for `saveworld`-style flushes). **stdin-based save** remains optional (`ARK_SERVER__USE_STDIN_SAVE`) when the server was started under `arkctl` with an open pipe. Stop and checkpoint flows also use RCON for best-effort world flush when enabled. Status uses a PID file plus OS-specific liveness checks (`tasklist` on Windows, `os.kill(pid, 0)` on Unix).

## Extension points

- Implement `StorageBackend` (see `domain/protocols.py`) for new backends.
- Process control stays **subprocess + optional RCON**; new game integrations would extend the server adapter (e.g. alternate control channels) without replacing the whole orchestration layer.
