# Storage backends

## `local_folder` (default)

Maps logical operations to a **single directory** on disk (`ARK_STORAGE__SHARED_ROOT`). The folder is expected to be kept in sync by an external tool (Google Drive for desktop, OneDrive, etc.).

**Constraints**

- No transactional semantics: concurrent writers outside this tool can corrupt state.
- Latency and partial sync are invisible to the manager; `doctor` only checks path reachability.

**Security**

- ACLs of the shared folder are your access control; the app does not encrypt at rest.

## `UnconfiguredStorage`

When `backend=local_folder` but `shared_root` is unset, the factory returns `UnconfiguredStorage` so `arkctl init` and `arkctl doctor` can run and report configuration gaps without raising at import time.

The same `UnconfiguredStorage` is used when `backend=google_drive` but `google_drive_folder_id` is unset.

## `google_drive`

Uses the **Google Drive API v3** with **OAuth desktop** credentials (`credentials.json`) and a saved refresh token (default: under the resolved data directory — `ARK_DATA_DIR` or `ARK_PATHS__DATA_DIR` — as `.ark-drive-token.json`). All world data, lock, manifest, and checkpoints live **under one folder** whose id you set in `ARK_STORAGE__GOOGLE_DRIVE_FOLDER_ID` (the id from the Drive URL when that folder is open).

**Setup**

1. Google Cloud Console: enable **Drive API**, create OAuth **Desktop** client, download JSON as `credentials.json` (path configurable via `ARK_STORAGE__GOOGLE_DRIVE_CREDENTIALS_PATH`).
2. First run that touches storage opens a browser for consent (scope includes full Drive read/write so the app can manage files under your chosen folder; restrict access by using a dedicated folder and account).
3. Same layout as `local_folder`: `world/`, `checkpoints/…`, lock and manifest at the root of that folder.

**Read-only OAuth from elsewhere**

If you previously authorized the same OAuth client with **`drive.metadata.readonly`** (for example the explore notebook), the saved token cannot upload. Delete the token file (`data/.ark-drive-token.json` by default, or `ARK_STORAGE__GOOGLE_DRIVE_TOKEN_PATH`) and run `arkctl` again; accept consent for the full `drive` scope. The app also detects mismatched scopes on startup and removes the token automatically.

**Trade-offs**

- No dependency on the Drive desktop sync client; works from any machine with OAuth.
- Many API calls for large trees; uploads use resumable media when files exceed 8 MiB.
- Drive allows duplicate names in one folder; the backend picks one match and logs a warning if several exist.

**ARK save path (`ARK_PATHS__WORLD_RUNTIME_PATH`)**

The manager keeps a **staging** copy under `./data/world` for sync. The dedicated server writes under `ShooterGame/Saved/SavedArks/`, but layout differs by edition:

- **ASE (Evolved):** world files are often **`SavedArks/` itself** (`CrystalIsles.ark`, `TheIsland.ark`, `.arkprofile`, etc.). A subfolder named after the map may exist but be empty; pointing `world_runtime_path` only at that subfolder yields **0 files** on push.
- **ASA:** may use a map subfolder; use the directory that actually contains your save files in Explorer.

If `world_runtime_path` is unset or wrong, push uploads an empty or stale `./data/world` while lock and manifest still update. Set it to the folder that **contains the `.ark` files you care about**. `stop` / `sync push` copy that tree into staging before upload; `pull` / `start` deploy staging back there after download.

Implementation: `infra/storage/drive_storage.py`.

## S3 (stub)

`S3StorageStub` in `infra/storage/s3_stub.py` documents the intended integration:

- Keys: `world/…`, `checkpoints/…`, lock and manifest as objects.
- Client: `boto3` with IAM roles or environment credentials (never commit secrets).
- Consistency: use multipart upload, verify ETag, optional server-side encryption.

The stub **fails fast** on operations until a real implementation is added. The orchestration code should keep using the `StorageBackend` protocol so swapping implementations does not touch `core/` logic beyond factory wiring.

## Factory

`infra/storage/factory.py:create_storage_backend` selects the implementation from `AppSettings.storage`.
