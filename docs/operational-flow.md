# Operational flow

## Before a session

1. Ensure the shared folder is **fully synced** on the host machine.
2. Run `arkctl doctor` after changes to `.env` or game updates.
3. Confirm no **active** remote lock via `arkctl status` / `arkctl lock-info`.

## Starting

`arkctl start` performs: lock check → pull → integrity warnings → lock → launch server executable.

**Host must keep the machine awake** and allow the game process to run; the CLI does not daemonize the server in v1.

## During play

- **`arkctl save`**: prefer **RCON** (`ARK_SERVER__RCON__ENABLED=true` and password/port matching the server’s `RCONPort` / admin password). Alternatively, stdin save if you started the server via `arkctl` and enabled `ARK_SERVER__USE_STDIN_SAVE`.
- **`arkctl rcon "..."`**: run a single admin command (e.g. `ListPlayers`, custom cheats) over the same RCON settings.
- `arkctl checkpoint create` before risky actions (updates, big wipes); it performs a best-effort save first (RCON when configured).

## Ending

`arkctl stop`: best-effort save (RCON when enabled, else stdin save if configured) → graceful stop → local zip backup → push world + manifest → unlock.

If push fails, the lock is still released (next host can start); **manually reconcile** the shared folder if needed.

## If a host crashes

- Wait for lock **staleness** or coordinate `arkctl force-unlock`.
- Run `arkctl sync pull` on the next host before `start`.

## Logs

- Manager: `data/logs/ark-manager.log` (rotation configured via settings).
- Game: follow your server’s normal log locations outside this tool.
