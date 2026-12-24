"""Integrasi CDN termai.cc: upload hasil render & unduh input dari URL.

Ekuivalen Python dari klien Node.js. Endpoint:
    POST {domain}/api/upload?key=<key>  (multipart field 'file')
Respons: {"status": true, "path": "<url>", "mimetype": "...", "size": N}
"""
from __future__ import annotations

import mimetypes
import tempfile
from dataclasses import dataclass
from pathlib import Path

import requests

CDN_DOMAIN = "https://c.termai.cc"
# Key default untuk upload. Jangan diganti kecuali diminta eksplisit.
CDN_KEY = "AIzaBj7z2z3xBjsk"
UPLOAD_TIMEOUT = 120
DOWNLOAD_TIMEOUT = 120


class CDNError(RuntimeError):
    pass


@dataclass
class UploadResult:
    status: bool
    path: str
    mimetype: str = ""
    size: int = 0


def _guess_mime(path: Path) -> str:
    mime, _ = mimetypes.guess_type(path.name)
    return mime or "application/octet-stream"


def upload_file(file: str | Path, key: str = CDN_KEY,
                domain: str = CDN_DOMAIN) -> UploadResult:
    """Upload file lokal ke CDN, kembalikan URL publiknya."""
    path = Path(file)
    if not path.exists():
        raise CDNError(f"File untuk upload tidak ditemukan: {path}")
    mime = _guess_mime(path)
    try:
        with path.open("rb") as fh:
            files = {"file": (path.name, fh, mime)}
            resp = requests.post(
                f"{domain}/api/upload?key={key}",
                files=files,
                timeout=UPLOAD_TIMEOUT,
            )
    except requests.RequestException as exc:
        raise CDNError(f"Upload CDN gagal: {exc}") from exc

    if resp.status_code != 200:
        raise CDNError(f"Upload CDN HTTP {resp.status_code}: {resp.text[:300]}")
    try:
        data = resp.json()
    except ValueError as exc:
        raise CDNError(f"Respons CDN bukan JSON: {resp.text[:300]}") from exc

    if not data.get("status") or not data.get("path"):
        raise CDNError(f"Upload CDN ditolak: {data}")
    return UploadResult(
        status=bool(data.get("status")),
        path=str(data["path"]),
        mimetype=str(data.get("mimetype", mime)),
        size=int(data.get("size", path.stat().st_size)),
    )


def is_url(value: str) -> bool:
    return isinstance(value, str) and value.startswith(("http://", "https://"))


def download_to_temp(url: str, suffix: str | None = None) -> Path:
    """Unduh URL ke file sementara, kembalikan path-nya."""
    try:
        resp = requests.get(url, timeout=DOWNLOAD_TIMEOUT, stream=True)
    except requests.RequestException as exc:
        raise CDNError(f"Unduh CDN gagal: {exc}") from exc
    if resp.status_code != 200:
        raise CDNError(f"Unduh CDN HTTP {resp.status_code}: {url}")

    if suffix is None:
        # ambil ekstensi dari URL atau content-type
        url_path = url.split("?")[0]
        suffix = Path(url_path).suffix
        if not suffix:
            ctype = resp.headers.get("Content-Type", "").split(";")[0].strip()
            suffix = mimetypes.guess_extension(ctype) or ".bin"

    tmp = tempfile.NamedTemporaryFile(suffix=suffix, delete=False)
    with tmp as fh:
        for chunk in resp.iter_content(chunk_size=1 << 16):
            if chunk:
                fh.write(chunk)
    return Path(tmp.name)


def resolve_input(value: str) -> tuple[Path, bool]:
    """Terima path lokal atau URL CDN.

    Kembalikan (path_lokal, is_temp). is_temp=True berarti file diunduh
    dan harus dibersihkan pemanggil setelah dipakai.
    """
    if is_url(value):
        return download_to_temp(value), True
    return Path(value), False
