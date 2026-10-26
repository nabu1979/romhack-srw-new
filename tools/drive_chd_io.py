#!/usr/bin/env python3
"""Owner-private single-CHD I/O via Google Drive API; no Colab dependency.

Required: google-api-python-client, google-auth, and Drive-scoped ADC credentials.
The authorized account must be able to read the source folder and write agent-work.
Never stores credentials, input CHDs, or extracted game data in the repository.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import shutil
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Any

SOURCE_FOLDER = "1NEoXeO4FuLSEcWD8dVgv7va5hpcjXcP2"  # game-images
TARGET_FOLDER = "16Yvum-_8-d_QGkbUGwy_GjLzXqJDLNQB"  # agent-work
GOOGLE_DRIVE_SCOPE = "https://www.googleapis.com/auth/drive"
CHUNK = 8 * 1024 * 1024


@dataclass(frozen=True)
class Disc:
    file_id: str
    filename: str
    size: int


DISCS = {
    "main": Disc(
        "13EUUDyqJqI-bWUStel9rpH-zDmUitwOh",
        "Shin Super Robot Taisen (JP).chd",
        297_583_058,
    ),
    "special": Disc(
        "1QmO_wuxQWFc2CcKGiLU6dQSGXnHb4Hwx",
        "Shin Super Robot Taisen - Special Disc (JP).chd",
        318_490_244,
    ),
}


def make_service():
    try:
        import google.auth
        from googleapiclient.discovery import build
    except ImportError as exc:
        raise RuntimeError(
            "Missing Python dependencies. Install: python -m pip install "
            "google-api-python-client google-auth. No Drive request was made; "
            "installing packages does not authorize this runtime. "
            "Owner-approved Drive-scoped ADC is still required."
        ) from exc
    try:
        credentials, _ = google.auth.default(scopes=[GOOGLE_DRIVE_SCOPE])
    except google.auth.exceptions.DefaultCredentialsError as exc:
        raise RuntimeError(
            "No Drive-scoped Google ADC credentials in this Python runtime. "
            "The connected ChatGPT Drive plugin does not supply ADC to this process. "
            "Authorize the runtime with the owner-approved identity before retrying."
        ) from exc
    return build("drive", "v3", credentials=credentials, cache_discovery=False)


def meta(service, file_id: str) -> dict[str, Any]:
    return (
        service.files()
        .get(
            fileId=file_id,
            fields=(
                "id,name,size,mimeType,parents,md5Checksum,sha256Checksum,shared,trashed,"
                "capabilities(canDownload,canAddChildren),webViewLink"
            ),
        )
        .execute(num_retries=5)
    )


def assert_private_folder(service, folder_id: str, *, writable: bool = False) -> None:
    item = meta(service, folder_id)
    if item.get("id") != folder_id or item.get("mimeType") != "application/vnd.google-apps.folder":
        raise RuntimeError("Folder ID no longer points to a folder")
    if item.get("shared") is not False or item.get("trashed") is not False:
        raise RuntimeError("Folder privacy/trash state unverified; refuse operation")
    if writable and item.get("capabilities", {}).get("canAddChildren") is not True:
        raise RuntimeError("Cannot confirm permission to create files in agent-work")


def validate_remote_checksums(remote: dict[str, Any], local_hashes: dict[str, Any]) -> list[str]:
    """Compare every available Drive content checksum; never infer success from size alone."""
    used = []
    for remote_field, local_field in (
        ("sha256Checksum", "sha256"),
        ("md5Checksum", "md5"),
    ):
        claimed = remote.get(remote_field)
        if claimed:
            used.append(local_field)
            if claimed.lower() != local_hashes[local_field].lower():
                raise RuntimeError(f"Google Drive {local_field.upper()} mismatch")
    if not used:
        raise RuntimeError("Google Drive returned no content checksum; cannot validate")
    return used


def checked_disc_meta(service, key: str) -> dict[str, Any]:
    disc = DISCS[key]
    item = meta(service, disc.file_id)
    if (item.get("id") != disc.file_id or
        item.get("name") != disc.filename or
        int(item.get("size", -1)) != disc.size or
        SOURCE_FOLDER not in item.get("parents", []) or
        item.get("mimeType") != "application/octet-stream" or
        not (item.get("md5Checksum") or item.get("sha256Checksum")) or
        item.get("shared") is not False or
        item.get("trashed") is not False or
        item.get("capabilities", {}).get("canDownload") is not True):
        raise RuntimeError(f"Source file identity/access changed: {key}: {item}")
    return item


def hashes(path: Path) -> dict[str, Any]:
    sha256 = hashlib.sha256()
    md5 = hashlib.md5()
    size = 0
    with path.open("rb") as src:
        for chunk in iter(lambda: src.read(CHUNK), b""):
            sha256.update(chunk)
            md5.update(chunk)
            size += len(chunk)
    return {"bytes": size, "sha256": sha256.hexdigest(), "md5": md5.hexdigest()}


def verify_chd_file(path: Path) -> None:
    with path.open("rb") as f:
        header = f.read(8)
    if header != b"MComprHD":
        raise RuntimeError(f"Invalid CHD header: {path}")


def download(service, file_id: str, local: Path, expected: dict | None = None):
    from googleapiclient.http import MediaIoBaseDownload

    if local.exists():
        raise FileExistsError(f"Refusing to overwrite local file: {local}")
    local.parent.mkdir(parents=True, exist_ok=True)
    created_local = False
    try:
        with local.open("xb") as out:
            created_local = True
            request = service.files().get_media(fileId=file_id)
            downloader = MediaIoBaseDownload(out, request, chunksize=CHUNK)
            done = False
            last_bucket = -1
            while not done:
                status, done = downloader.next_chunk(num_retries=5)
                if status is not None:
                    bucket = int(status.progress() * 10)
                    if bucket > last_bucket:
                        last_bucket = bucket
                        print(f"  {local.name}: {status.progress():.0%}", flush=True)
        result = hashes(local)
        if expected:
            if "size" in expected and int(expected["size"]) != result["bytes"]:
                raise RuntimeError(f"Size mismatch: {local}")
            validate_remote_checksums(expected, result)
        verify_chd_file(local)
        return result
    except Exception:
        # Keep partial or invalid file for diagnosis, never re-use silently.
        if created_local and local.exists():
            damaged = local.with_suffix(local.suffix + ".UNVERIFIED")
            if not damaged.exists():
                local.rename(damaged)
        raise


def matching_remote_file(service, name: str):
    safe_name = name.replace("\\", "\\\\").replace("'", "\\'")
    q = f"'{TARGET_FOLDER}' in parents and name = '{safe_name}' and trashed = false"
    resp = (
        service.files()
        .list(q=q, fields="nextPageToken,files(id,name,size,mimeType,md5Checksum,sha256Checksum,shared,trashed,parents)", pageSize=100)
        .execute(num_retries=5)
    )
    if resp.get("nextPageToken") or len(resp.get("files", [])) > 1:
        raise RuntimeError("Ambiguous output filename in agent-work: " + name)
    return (resp.get("files") or [None])[0]


def upload(service, path: Path, name: str, known_hash: dict | None = None) -> dict[str, Any]:
    from googleapiclient.http import MediaFileUpload

    if not name.endswith(".chd") or Path(name).name != name or "\\" in name or not name.strip():
        raise ValueError("Output must be a plain .chd filename, not a path")
    if not path.is_file():
        raise FileNotFoundError(path)
    verify_chd_file(path)
    h = known_hash or hashes(path)
    existing = matching_remote_file(service, name)
    if existing:
        if int(existing.get("size", -1)) != h["bytes"]:
            raise FileExistsError("Different output exists; no overwrite: " + name)
        try:
            validate_remote_checksums(existing, h)
        except RuntimeError as exc:
            raise FileExistsError("Different or unverified output exists; no overwrite: " + name) from exc
        if (existing.get("shared") is not False or
            existing.get("trashed") is not False or
            existing.get("mimeType") != "application/octet-stream" or
            TARGET_FOLDER not in existing.get("parents", [])):
            raise RuntimeError("Existing output is not the intended private CHD")
        print("Reusing identical Drive output:", existing["id"])
        return existing

    media = MediaFileUpload(
        str(path), mimetype="application/octet-stream", chunksize=CHUNK, resumable=True
    )
    req = service.files().create(
        body={"name": name, "parents": [TARGET_FOLDER]},
        media_body=media,
        fields="id,name,size,mimeType,md5Checksum,sha256Checksum,shared,trashed,parents",
    )
    done = None
    last_bucket = -1
    while done is None:
        status, done = req.next_chunk(num_retries=5)
        if status is not None:
            bucket = int(status.progress() * 10)
            if bucket > last_bucket:
                last_bucket = bucket
                print(f"  uploading {name}: {status.progress():.0%}", flush=True)
    result = meta(service, done["id"])
    if (result.get("name") != name or
        TARGET_FOLDER not in result.get("parents", []) or
        result.get("id") != done["id"] or
        result.get("shared") is not False or
        result.get("trashed") is not False or
        result.get("mimeType") != "application/octet-stream" or
        int(result.get("size", -1)) != h["bytes"]):
        raise RuntimeError(f"Uploaded output metadata mismatch: {result}")
    validate_remote_checksums(result, h)
    return result


def print_json(value):
    print(json.dumps(value, ensure_ascii=False, indent=2, sort_keys=True))


def main(argv=None):
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("inspect", help="Inspect source CHDs and private folders without downloading")

    pull = sub.add_parser("pull", help="Download one/both original CHDs without splitting")
    pull.add_argument("--disc", choices=(*DISCS, "both"), required=True)
    pull.add_argument("--workdir", type=Path, required=True)

    test = sub.add_parser("roundtrip", help="Download and upload single CHD; verify Drive checksums and size without re-downloading")
    test.add_argument("--disc", choices=tuple(DISCS), required=True)
    test.add_argument("--workdir", type=Path, required=True)
    test.add_argument("--output-name", help="Unique output filename in agent-work")

    push = sub.add_parser("push", help="Upload an independently generated CHD to agent-work, never overwrite")
    push.add_argument("--input", type=Path, required=True)
    push.add_argument("--output-name", required=True)

    args = parser.parse_args(argv)
    service = make_service()
    assert_private_folder(service, SOURCE_FOLDER)
    assert_private_folder(service, TARGET_FOLDER, writable=True)
    sources = {key: checked_disc_meta(service, key) for key in DISCS}

    if args.command == "inspect":
        print_json({key: {"id": v["id"], "name": v["name"], "bytes": int(v["size"]),
                         "md5": v.get("md5Checksum"), "sha256": v.get("sha256Checksum"),
                         "shared": v.get("shared")}
                    for key, v in sources.items()})
        return 0

    if args.command == "push":
        if not args.output_name.lower().endswith(".chd"):
            raise ValueError("Output filename must end in .chd")
        h = hashes(args.input)
        remote = upload(service, args.input, args.output_name, h)
        print_json({"status": "uploaded_and_server_checksum_verified", "remote_id": remote["id"],
                    "filename": args.output_name, "sha256_local": h["sha256"],
                    "sha256_drive": remote.get("sha256Checksum"),
                    "md5_drive": remote.get("md5Checksum"), "bytes": h["bytes"],
                    "no_full_redownload": True})
        return 0

    workdir = args.workdir.expanduser().resolve()
    selection = tuple(DISCS) if args.disc == "both" else (args.disc,)
    if args.command == "roundtrip":
        # A full re-download is not required: compare Google Drive's server checksum.
        reserve = DISCS[args.disc].size + 512 * 1024 * 1024
    else:
        reserve = sum(DISCS[k].size for k in selection) + 512 * 1024 * 1024
    workdir.mkdir(parents=True, exist_ok=True)
    if shutil.disk_usage(workdir).free < reserve:
        raise RuntimeError("Not enough local scratch disk; allocate at least " + str(reserve))

    result = {}
    for key in selection:
        disc = DISCS[key]
        local = workdir / f"original_{key}.chd"
        if local.exists():
            known = hashes(local)
            verify_chd_file(local)
            if known["bytes"] != disc.size or (
                sources[key].get("md5Checksum") and sources[key]["md5Checksum"].lower() != known["md5"]
            ):
                raise RuntimeError("Existing local original does not match Drive metadata")
            validate_remote_checksums(sources[key], known)
        else:
            known = download(service, disc.file_id, local, sources[key])
        result[key] = {"file": str(local), **known}

    if args.command == "pull":
        print_json({"status": "source_download_verified", "discs": result})
        return 0

    key = args.disc
    name = args.output_name or f"IO_TEST_ROUNDTRIP_{key.upper()}_20261026.chd"
    if not name.lower().endswith(".chd"):
        raise ValueError("Output filename must end in .chd")
    remote = upload(service, workdir / f"original_{key}.chd", name, result[key])
    # Upload re-reads metadata (not contents) to compare size and every available
    # Google-generated checksum to local hashes; no output CHD re-download needed.
    proof = {"status": "PASS_single_CHD_upload_verified_by_drive_checksum", "disc": key,
             "source_id": DISCS[key].file_id, "output_id": remote["id"],
             "output_name": name, "bytes": result[key]["bytes"],
             "sha256_local": result[key]["sha256"], "md5_local": result[key]["md5"],
             "md5_drive": remote.get("md5Checksum"),
             "sha256_drive": remote.get("sha256Checksum"),
             "checks": ["source metadata checksum(s) and length", "CHD signature",
                        "upload API success", "Drive destination size and checksum(s)",
                        "private destination", "no whole-file redownload"],
             "scope": "transport integrity only; no CHD internal verify or gameplay test"}
    (workdir / f"roundtrip_{key}_proof.json").write_text(
        json.dumps(proof, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    print_json(proof)
    return 0


if __name__ == "__main__":
    try:
        sys.exit(main())
    except Exception as exc:
        print(f"FAILED: {exc}", file=sys.stderr)
        sys.exit(1)

