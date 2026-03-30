# Backups and checkpoints

## Terminology

- **Save (in-game)**: flush running world to disk **without** stopping the server. Exposed as `arkctl save` when a control channel exists: **RCON** (recommended: `ARK_SERVER__RCON__*`) or **stdin** when the server was started under `arkctl` with `ARK_SERVER__USE_STDIN_SAVE`.
- **Backup (local)**: **zip** of the local `data/world` tree, indexed under `data/backups/.ark-backups-index.json`, retention via `ARK_BACKUP__LOCAL_RETENTION_COUNT`.
- **Checkpoint (remote)**: **zip** uploaded under `checkpoints/<id>/world.zip` plus `meta.json`. Does **not** overwrite the primary remote `world/` tree.

## When to use which

| Need | Command |
|------|---------|
| Safety net on this PC | `arkctl backup create` |
| Tagged milestone shareable to everyone | `arkctl checkpoint create --note "..."` |
| Restore old state locally | `arkctl backup restore <id>` or `arkctl checkpoint restore <id>` |

## Restore semantics

Both restore paths refuse to extract if `data/world` already exists—rename or move it aside first to avoid destructive surprises.

## Metadata

- Backups: `BackupMetadata` (id, path, size, note).
- Checkpoints: `CheckpointMetadata` (id, remote path, note, size).
