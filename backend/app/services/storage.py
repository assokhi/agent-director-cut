"""
Cloud Storage Service — GCS upload/download with signed URLs.

Handles asset persistence organized by session.
"""

from __future__ import annotations

import asyncio
import logging
import os
import uuid
from datetime import timedelta
from typing import Optional

from app.core.errors import StorageError

logger = logging.getLogger(__name__)


class StorageService:
    """Google Cloud Storage service for asset management."""

    def __init__(self, bucket_name: str = "", project_id: str = ""):
        self._bucket_name = bucket_name
        self._project_id = project_id
        self._client = None
        self._bucket = None
        self._local_fallback = not bucket_name  # Use local filesystem if no bucket

    def _ensure_client(self):
        """Lazy-initialize the GCS client."""
        if self._client is None and not self._local_fallback:
            try:
                from google.cloud import storage
                self._client = storage.Client(project=self._project_id)
                self._bucket = self._client.bucket(self._bucket_name)
            except ImportError:
                logger.warning("google-cloud-storage not installed, using local storage fallback")
                self._local_fallback = True
            except Exception as e:
                logger.warning("GCS init failed (%s), using local storage fallback", e)
                self._local_fallback = True

    def _get_local_path(self, blob_path: str) -> str:
        """Get local filesystem path for fallback storage."""
        base_dir = os.path.join("/tmp", "creative-director", "assets")
        full_path = os.path.join(base_dir, blob_path)
        os.makedirs(os.path.dirname(full_path), exist_ok=True)
        return full_path

    async def upload(
        self,
        data: bytes,
        filename: str,
        session_id: Optional[str] = None,
        content_type: str = "application/octet-stream",
    ) -> str:
        """Upload data to storage. Returns URL (signed for GCS, file:// for local)."""
        blob_path = f"sessions/{session_id}/{filename}" if session_id else f"uploads/{filename}"

        self._ensure_client()

        if self._local_fallback:
            return await self._upload_local(data, blob_path)

        try:
            blob = self._bucket.blob(blob_path)
            await asyncio.to_thread(
                blob.upload_from_string,
                data,
                content_type=content_type,
            )
            # Generate signed URL (24h expiry)
            url = await asyncio.to_thread(
                blob.generate_signed_url,
                expiration=timedelta(hours=24),
                method="GET",
            )
            logger.info("Uploaded %d bytes to gs://%s/%s", len(data), self._bucket_name, blob_path)
            return url
        except Exception as e:
            raise StorageError(f"GCS upload failed: {e}")

    async def _upload_local(self, data: bytes, blob_path: str) -> str:
        """Fallback: save to local filesystem."""
        local_path = self._get_local_path(blob_path)
        await asyncio.to_thread(self._write_file, local_path, data)
        logger.info("Saved %d bytes locally to %s", len(data), local_path)
        return f"file://{local_path}"

    @staticmethod
    def _write_file(path: str, data: bytes) -> None:
        with open(path, "wb") as f:
            f.write(data)

    async def download(self, url_or_path: str) -> bytes:
        """Download data from storage (GCS URL or local path)."""
        if url_or_path.startswith("file://"):
            local_path = url_or_path.removeprefix("file://")
            return await asyncio.to_thread(self._read_file, local_path)

        self._ensure_client()
        if self._local_fallback:
            raise StorageError("Cannot download GCS URL in local-only mode")

        try:
            # Extract blob path from signed URL or gs:// URL
            blob_path = self._extract_blob_path(url_or_path)
            blob = self._bucket.blob(blob_path)
            data = await asyncio.to_thread(blob.download_as_bytes)
            return data
        except Exception as e:
            raise StorageError(f"GCS download failed: {e}")

    @staticmethod
    def _read_file(path: str) -> bytes:
        with open(path, "rb") as f:
            return f.read()

    def _extract_blob_path(self, url: str) -> str:
        """Extract GCS blob path from various URL formats."""
        if url.startswith("gs://"):
            return url.split("/", 3)[-1]
        # Signed URL — extract path component
        from urllib.parse import urlparse
        parsed = urlparse(url)
        path = parsed.path.lstrip("/")
        if path.startswith(self._bucket_name):
            path = path[len(self._bucket_name):].lstrip("/")
        return path

    async def delete(self, blob_path: str) -> None:
        """Delete a blob from storage."""
        self._ensure_client()
        if self._local_fallback:
            local_path = self._get_local_path(blob_path)
            if os.path.exists(local_path):
                os.remove(local_path)
            return

        try:
            blob = self._bucket.blob(blob_path)
            await asyncio.to_thread(blob.delete)
        except Exception as e:
            logger.warning("Failed to delete blob %s: %s", blob_path, e)

    @staticmethod
    def generate_filename(extension: str, prefix: str = "") -> str:
        """Generate a unique filename."""
        uid = uuid.uuid4().hex[:12]
        return f"{prefix}_{uid}.{extension}" if prefix else f"{uid}.{extension}"
