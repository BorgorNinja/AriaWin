"""Tests for ChunkUploader parallel chunked uploads and server reassembly."""

from __future__ import annotations

import hashlib
import os
from pathlib import Path

import aiohttp
import pytest

from ariawin.chunk_uploader import ChunkUploader
from ariawin.http_server import AriaHttpServer


@pytest.mark.asyncio
@pytest.mark.parametrize("parallel_chunks", [4, 8])
async def test_parallel_chunk_upload_reassembly(tmp_path: Path, parallel_chunks: int) -> None:
    raw = os.urandom(512 * 1024 + 999)
    expected_sha = hashlib.sha256(raw).hexdigest()
    src = tmp_path / f"upload_{parallel_chunks}.dat"
    src.write_bytes(raw)

    download_dir = tmp_path / "recv"
    token = "abcdef0123456789abcdef0123456789"
    completed_events: list[tuple[Path, str, int]] = []

    async def on_complete(dest: Path, sha: str, size: int) -> None:
        completed_events.append((dest, sha, size))

    server = AriaHttpServer(
        device_id="win-recv",
        device_name="RecvPC",
        download_dir=download_dir,
        token=token,
        port=0,
        on_upload_complete=on_complete,
    )
    port = await server.start(host="127.0.0.1")
    progress_updates: list[tuple[int, int]] = []

    try:
        uploader = ChunkUploader(parallel_chunks=parallel_chunks)
        result = await uploader.upload_file(
            src,
            base_url=f"http://127.0.0.1:{port}",
            token=token,
            parallel_chunks=parallel_chunks,
            on_progress=lambda sent, total, _w: progress_updates.append((sent, total)),
        )
        assert result["status"] == "completed"
        assert result["size"] == len(raw)
        assert result["sha256"] == expected_sha

        dest_path = Path(str(result["path"]))
        assert dest_path.is_file()
        assert hashlib.sha256(dest_path.read_bytes()).hexdigest() == expected_sha
        assert len(completed_events) == 1
        assert len(progress_updates) == parallel_chunks
        assert max(s for s, _ in progress_updates) == len(raw)
    finally:
        await server.stop()


@pytest.mark.asyncio
async def test_empty_file_and_auth_rejection(tmp_path: Path) -> None:
    empty_file = tmp_path / "empty.txt"
    empty_file.write_bytes(b"")

    token = "11112222333344445555666677778888"
    server = AriaHttpServer(
        device_id="win-recv",
        device_name="RecvPC",
        download_dir=tmp_path / "recv",
        token=token,
        port=0,
    )
    port = await server.start(host="127.0.0.1")

    try:
        uploader = ChunkUploader(parallel_chunks=4)
        res = await uploader.upload_file(empty_file, f"http://127.0.0.1:{port}", token=token)
        assert res["size"] == 0
        assert Path(str(res["path"])).read_bytes() == b""

        with pytest.raises(aiohttp.ClientResponseError) as exc_info:
            await uploader.upload_file(empty_file, f"http://127.0.0.1:{port}", token="wrong" * 8)
        assert exc_info.value.status == 401
    finally:
        await server.stop()
