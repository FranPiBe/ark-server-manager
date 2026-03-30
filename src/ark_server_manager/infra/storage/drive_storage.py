"""Google Drive storage backend (Drive API v3 + OAuth desktop)."""

from __future__ import annotations

import contextlib
import io
import logging
import shutil
from pathlib import Path
from typing import Any

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaIoBaseDownload, MediaIoBaseUpload

from ark_server_manager.domain.errors import StorageError

logger = logging.getLogger(__name__)

# Read/write under the configured folder only; paths in code stay relative to that root.
DRIVE_SCOPES = ["https://www.googleapis.com/auth/drive"]
_FOLDER_MIME = "application/vnd.google-apps.folder"


def _norm_rel(relative_path: str) -> list[str]:
    rel = relative_path.strip().replace("\\", "/").lstrip("/")
    return [p for p in rel.split("/") if p and p != "."]


def _escape_query_name(name: str) -> str:
    return name.replace("\\", "\\\\").replace("'", "\\'")


def _drive_scopes_sufficient(creds: Credentials) -> bool:
    """True if token includes all scopes needed for read/write (not metadata.readonly-only)."""
    need = frozenset(DRIVE_SCOPES)
    have = frozenset(creds.scopes or ())
    return need <= have


def _storage_error_from_drive_http(
    *, relative_path: str, operation: str, err: HttpError
) -> StorageError:
    msg = f"Drive {operation} failed for {relative_path}: {err}"
    text = str(err).lower()
    if err.resp.status == 403 and (
        "insufficient authentication scopes" in text or "insufficient permission" in text
    ):
        return StorageError(
            msg,
            hint=(
                "OAuth token lacks write scope. Delete your token file "
                "(default: data/.ark-drive-token.json) and run again to consent to "
                "https://www.googleapis.com/auth/drive. A token from drive.metadata.readonly "
                "(e.g. the explore notebook) cannot upload files."
            ),
        )
    return StorageError(msg)


class GoogleDriveStorage:
    """Maps StorageBackend operations to a single Drive folder (by ID) and its subtree."""

    def __init__(
        self,
        *,
        root_folder_id: str,
        credentials_path: Path,
        token_path: Path,
    ) -> None:
        self._root_id = root_folder_id.strip()
        self._credentials_path = credentials_path
        self._token_path = token_path
        self._svc = None

    def _service(self) -> Any:
        if self._svc is not None:
            return self._svc
        if not self._credentials_path.is_file():
            raise StorageError(
                f"Google OAuth client secrets missing: {self._credentials_path}",
                hint="Download OAuth Desktop credentials from Google Cloud Console as JSON.",
            )
        creds: Credentials | None = None
        if self._token_path.is_file():
            try:
                loaded = Credentials.from_authorized_user_file(
                    str(self._token_path), DRIVE_SCOPES
                )
            except (ValueError, OSError):
                loaded = None
            else:
                if loaded is not None and not _drive_scopes_sufficient(loaded):
                    logger.warning(
                        "Drive OAuth token missing required scopes; removing %s. "
                        "Complete the browser consent for full Drive access.",
                        self._token_path,
                    )
                    with contextlib.suppress(OSError):
                        self._token_path.unlink()
                    loaded = None
            creds = loaded

        if not creds or not creds.valid:
            if creds and creds.expired and creds.refresh_token:
                creds.refresh(Request())
            else:
                flow = InstalledAppFlow.from_client_secrets_file(
                    str(self._credentials_path), DRIVE_SCOPES
                )
                creds = flow.run_local_server(port=0)
            self._token_path.parent.mkdir(parents=True, exist_ok=True)
            self._token_path.write_text(creds.to_json(), encoding="utf-8")
        self._svc = build("drive", "v3", credentials=creds, cache_discovery=False)
        return self._svc

    def remote_root(self) -> Path:
        return Path(f"gdrive://{self._root_id}")

    def is_reachable(self) -> bool:
        try:
            self._service().files().get(
                fileId=self._root_id, fields="id", supportsAllDrives=True
            ).execute()
            return True
        except (HttpError, OSError, StorageError) as e:
            logger.debug("Drive not reachable: %s", e)
            return False

    def _find_child(
        self, parent_id: str, name: str, *, want_folder: bool | None
    ) -> str | None:
        qname = _escape_query_name(name)
        q = (
            f"name = '{qname}' and '{parent_id}' in parents and trashed = false"
        )
        if want_folder is True:
            q += f" and mimeType = '{_FOLDER_MIME}'"
        elif want_folder is False:
            q += f" and mimeType != '{_FOLDER_MIME}'"
        svc = self._service()
        res = (
            svc.files()
            .list(
                q=q,
                spaces="drive",
                fields="files(id,name,mimeType)",
                pageSize=10,
                supportsAllDrives=True,
                includeItemsFromAllDrives=True,
            )
            .execute()
        )
        files = res.get("files", [])
        if len(files) > 1:
            logger.warning(
                "Multiple Drive items named %r in folder %s; using first id=%s",
                name,
                parent_id,
                files[0]["id"],
            )
        if not files:
            return None
        return str(files[0]["id"])

    def _folder_id_for_parts(self, parts: list[str], *, create: bool) -> str:
        current = self._root_id
        for part in parts:
            found = self._find_child(current, part, want_folder=True)
            if found is None:
                if create:
                    current = self._mkdir(current, part)
                else:
                    raise StorageError(f"Drive folder missing along path: {part!r}")
            else:
                current = found
        return current

    def _mkdir(self, parent_id: str, name: str) -> str:
        body = {"name": name, "mimeType": _FOLDER_MIME, "parents": [parent_id]}
        created = (
            self._service()
            .files()
            .create(
                body=body,
                fields="id",
                supportsAllDrives=True,
            )
            .execute()
        )
        return str(created["id"])

    def _resolve_existing_id(self, parts: list[str]) -> str | None:
        if not parts:
            return self._root_id
        parent = self._folder_id_for_parts(parts[:-1], create=False)
        return self._find_child(parent, parts[-1], want_folder=None)

    def exists(self, relative_path: str) -> bool:
        parts = _norm_rel(relative_path)
        if not parts:
            return self.is_reachable()
        try:
            return self._resolve_existing_id(parts) is not None
        except StorageError:
            return False

    def read_bytes(self, relative_path: str) -> bytes:
        parts = _norm_rel(relative_path)
        if not parts:
            raise StorageError("Cannot read_bytes of storage root")
        fid = self._resolve_existing_id(parts)
        if fid is None:
            raise StorageError(f"Not found in Drive: {relative_path}")
        meta = (
            self._service()
            .files()
            .get(fileId=fid, fields="mimeType", supportsAllDrives=True)
            .execute()
        )
        if meta.get("mimeType") == _FOLDER_MIME:
            raise StorageError(f"Path is a folder, not a file: {relative_path}")
        request = self._service().files().get_media(fileId=fid, supportsAllDrives=True)
        buf = io.BytesIO()
        downloader = MediaIoBaseDownload(buf, request)
        done = False
        try:
            while not done:
                _, done = downloader.next_chunk()
        except HttpError as e:
            raise _storage_error_from_drive_http(
                relative_path=relative_path, operation="download", err=e
            ) from e
        return buf.getvalue()

    def write_bytes(self, relative_path: str, data: bytes) -> None:
        parts = _norm_rel(relative_path)
        if not parts:
            raise StorageError("Cannot write_bytes to storage root")
        parent_id = self._folder_id_for_parts(parts[:-1], create=True)
        name = parts[-1]
        media = MediaIoBaseUpload(
            io.BytesIO(data),
            mimetype="application/octet-stream",
            resumable=len(data) > 8 * 1024 * 1024,
        )
        svc = self._service()
        existing = self._find_child(parent_id, name, want_folder=False)
        try:
            if existing is not None:
                svc.files().update(
                    fileId=existing,
                    media_body=media,
                    fields="id",
                    supportsAllDrives=True,
                ).execute()
            else:
                svc.files().create(
                    body={"name": name, "parents": [parent_id]},
                    media_body=media,
                    fields="id",
                    supportsAllDrives=True,
                ).execute()
        except HttpError as e:
            raise _storage_error_from_drive_http(
                relative_path=relative_path, operation="upload", err=e
            ) from e

    def delete(self, relative_path: str) -> None:
        parts = _norm_rel(relative_path)
        if not parts:
            raise StorageError("Refusing to delete configured Drive root folder via API.")
        fid = self._resolve_existing_id(parts)
        if fid is None:
            raise StorageError(f"Cannot delete missing path: {relative_path}")
        try:
            self._service().files().delete(fileId=fid, supportsAllDrives=True).execute()
        except HttpError as e:
            raise _storage_error_from_drive_http(
                relative_path=relative_path, operation="delete", err=e
            ) from e

    def ensure_dir(self, relative_path: str) -> None:
        parts = _norm_rel(relative_path)
        if not parts:
            return
        self._folder_id_for_parts(parts, create=True)

    def list_children(self, relative_path: str) -> list[str]:
        parts = _norm_rel(relative_path)
        try:
            folder_id = self._folder_id_for_parts(parts, create=False)
        except StorageError:
            return []
        q = f"'{folder_id}' in parents and trashed = false"
        names: list[str] = []
        svc = self._service()
        page_token: str | None = None
        try:
            while True:
                req_kwargs: dict[str, object] = {
                    "q": q,
                    "spaces": "drive",
                    "fields": "nextPageToken, files(name)",
                    "pageSize": 1000,
                    "supportsAllDrives": True,
                    "includeItemsFromAllDrives": True,
                }
                if page_token:
                    req_kwargs["pageToken"] = page_token
                res = svc.files().list(**req_kwargs).execute()
                for f in res.get("files", []):
                    names.append(str(f["name"]))
                page_token = res.get("nextPageToken")
                if not page_token:
                    break
        except HttpError as e:
            raise _storage_error_from_drive_http(
                relative_path=relative_path, operation="list", err=e
            ) from e
        return sorted(names)

    def copy_tree_to_local(self, remote_subdir: str, local_dir: Path) -> None:
        parts = _norm_rel(remote_subdir)
        try:
            folder_id = self._folder_id_for_parts(parts, create=False)
        except StorageError:
            logger.info("Remote Drive subdir missing; creating empty local: %s", remote_subdir)
            local_dir.mkdir(parents=True, exist_ok=True)
            return
        meta = (
            self._service()
            .files()
            .get(fileId=folder_id, fields="mimeType", supportsAllDrives=True)
            .execute()
        )
        if meta.get("mimeType") != _FOLDER_MIME:
            raise StorageError(f"Remote path is not a folder: {remote_subdir}")
        local_dir.parent.mkdir(parents=True, exist_ok=True)
        if local_dir.exists():
            shutil.rmtree(local_dir)
        local_dir.mkdir(parents=True, exist_ok=True)
        self._download_tree(folder_id, local_dir)

    def _download_tree(self, folder_id: str, dest: Path) -> None:
        q = f"'{folder_id}' in parents and trashed = false"
        svc = self._service()
        page_token: str | None = None
        while True:
            req_kwargs: dict[str, object] = {
                "q": q,
                "spaces": "drive",
                "fields": "nextPageToken, files(id, name, mimeType)",
                "pageSize": 1000,
                "supportsAllDrives": True,
                "includeItemsFromAllDrives": True,
            }
            if page_token:
                req_kwargs["pageToken"] = page_token
            res = svc.files().list(**req_kwargs).execute()
            for f in res.get("files", []):
                name = str(f["name"])
                fid = str(f["id"])
                path = dest / name
                if f.get("mimeType") == _FOLDER_MIME:
                    path.mkdir(parents=True, exist_ok=True)
                    self._download_tree(fid, path)
                else:
                    path.write_bytes(self._read_bytes_by_id(fid))
            page_token = res.get("nextPageToken")
            if not page_token:
                break

    def _read_bytes_by_id(self, file_id: str) -> bytes:
        request = self._service().files().get_media(fileId=file_id)
        buf = io.BytesIO()
        downloader = MediaIoBaseDownload(buf, request)
        done = False
        while not done:
            _, done = downloader.next_chunk()
        return buf.getvalue()

    def copy_tree_to_remote(self, local_dir: Path, remote_subdir: str) -> None:
        if not local_dir.is_dir():
            raise StorageError(f"Local world is not a directory: {local_dir}")
        rel = "/".join(_norm_rel(remote_subdir))
        if self.exists(rel):
            self.delete(rel)
        self.ensure_dir(rel)
        base_parts = _norm_rel(remote_subdir)
        for path in local_dir.rglob("*"):
            rel_parts = base_parts + [str(p) for p in path.relative_to(local_dir).parts]
            rel_key = "/".join(rel_parts)
            if path.is_dir():
                self.ensure_dir(rel_key)
            else:
                self.write_bytes(rel_key, path.read_bytes())
