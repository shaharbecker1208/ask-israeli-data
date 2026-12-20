"""Stream CSV resources to data/raw/, normalising Hebrew text to UTF-8."""

import codecs
import sys
import time
from pathlib import Path

import requests

from ingest.ckan import Resource
from ingest.config import HTTP_HEADERS

CHUNK_SIZE = 1024 * 1024  # 1 MiB
# Bytes inspected to decide the encoding. Both source encodings agree on ASCII,
# so the sample must reach rows with Hebrew text; 1 MiB is plenty.
SNIFF_SIZE = CHUNK_SIZE
PROGRESS_EVERY = 20 * CHUNK_SIZE


def detect_encoding(sample: bytes) -> str:
    """Return 'utf-8-sig' or 'cp1255' (Windows Hebrew) for a sample of the file.

    data.gov.il publishes some files as UTF-8 and others as cp1255. Valid UTF-8
    is very unlikely to occur by chance in cp1255 Hebrew, so we try UTF-8 first.
    'utf-8-sig' also strips a BOM if the file has one.
    """
    decoder = codecs.getincrementaldecoder("utf-8")()
    try:
        # final=False: the sample may end in the middle of a multi-byte character.
        decoder.decode(sample, final=False)
        return "utf-8-sig"
    except UnicodeDecodeError:
        return "cp1255"


def _progress(done: int, total: int | None, started: float) -> None:
    mb = done / 1e6
    rate = mb / max(time.monotonic() - started, 1e-6)
    if total:
        sys.stdout.write(f"\r    {mb:,.0f} / {total / 1e6:,.0f} MB ({done / total:.0%}, {rate:.1f} MB/s)")
    else:
        sys.stdout.write(f"\r    {mb:,.0f} MB ({rate:.1f} MB/s)")
    sys.stdout.flush()


def download_resource(resource: Resource, dest: Path, force: bool = False) -> Path:
    """Download `resource` to `dest` as UTF-8. Skips the download if `dest` exists."""
    if dest.exists() and not force:
        print(f"    already downloaded: {dest.name} (use --force to refresh)")
        return dest

    dest.parent.mkdir(parents=True, exist_ok=True)
    # Write to a temp file first so an interrupted download never looks complete.
    tmp = dest.with_suffix(dest.suffix + ".part")

    with requests.get(
        resource.download_url, headers=HTTP_HEADERS, stream=True, timeout=60
    ) as response:
        response.raise_for_status()
        content_type = response.headers.get("Content-Type", "")
        if "html" in content_type:
            raise RuntimeError(
                f"Expected CSV but got {content_type!r} from {resource.download_url}"
            )
        total = int(response.headers.get("Content-Length", 0)) or resource.size
        chunks = response.iter_content(chunk_size=CHUNK_SIZE)

        # Buffer the start of the stream to sniff the encoding, then transcode
        # everything (including the buffer) to UTF-8 as it streams in.
        head = b""
        for chunk in chunks:
            head += chunk
            if len(head) >= SNIFF_SIZE:
                break
        encoding = detect_encoding(head)
        print(f"    source encoding: {encoding}")
        # errors="replace" so one stray byte cannot abort a ~1 GB download;
        # an unmappable byte becomes U+FFFD instead.
        decoder = codecs.getincrementaldecoder(encoding)(errors="replace")

        started = time.monotonic()
        done = shown = 0
        with open(tmp, "w", encoding="utf-8", newline="") as out:
            for chunk in _prepend(head, chunks):
                out.write(decoder.decode(chunk))
                done += len(chunk)
                if done - shown >= PROGRESS_EVERY:
                    _progress(done, total, started)
                    shown = done
            out.write(decoder.decode(b"", final=True))
        _progress(done, total, started)
        print()

    tmp.replace(dest)
    return dest


def _prepend(first: bytes, rest):
    yield first
    yield from rest
