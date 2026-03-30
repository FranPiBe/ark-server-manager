# Locking

## Purpose

Prevent **accidental double hosting** when two friends run `arkctl start` against the same shared folder. The lock is **advisory**: it helps a small trusted group, not hostile multi-tenant isolation.

## Representation

A JSON object stored at `lock.filename` (default `.ark-lock.json`) **relative to the storage root** (shared folder path for `local_folder`, configured Drive folder for `google_drive`), containing a `LockRecord`:

- `user_alias`, `hostname`, `created_at`, `app_version`, `session_id`, optional `extra`.

## Algorithm (high level)

1. Before `start`, `active_lock()` reads the file. If present and **not stale**, abort.
2. After pull + integrity checks, `acquire()` writes the lock (overwrites **stale** locks with a warning).
3. `stop` releases the lock in a `finally` after push (so a failed upload still releases—documented trade-off for liveness).

## Staleness

If `now - created_at > stale_after_seconds`, the lock is ignored for gating and can be replaced. Tune `ARK_LOCK__STALE_AFTER_SECONDS` to your group’s session length and crash recovery tolerance.

## Race conditions

Two hosts starting within seconds can still race on a non-transactional filesystem. The design assumes **low concurrency** and friendly operators. For stronger guarantees you would need a lease service (Redis, DynamoDB, etc.)—out of scope for v1.

## Manual break-glass

`arkctl force-unlock` deletes the remote lock file after interactive confirmation (`--yes` for automation with care).
