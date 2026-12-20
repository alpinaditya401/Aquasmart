"""Validasi input OTA dan tetapkan FW_VERSION hanya di workspace build."""
import argparse
import json
from pathlib import Path
import re

SKETCH = Path("aquasmart_esp32")
VERSION = re.compile(r'^(constexpr char FW_VERSION\[\] = ")([^"]+)(";)', re.M)
SLOT = 1310720


def semver(value):
    if not isinstance(value, str) or not re.fullmatch(r"\d{1,9}\.\d{1,9}\.\d{1,9}", value, re.ASCII):
        raise ValueError("Versi harus X.Y.Z")
    parts = tuple(map(int, value.split(".")))
    if ".".join(map(str, parts)) != value:
        raise ValueError("Versi tidak kanonik")
    return parts


def check_config(text):
    for key in ("WIFI_SSID", "WIFI_PASSWORD", "DEVICE_KEY"):
        definitions = re.findall(rf"^.*\b{key}\s*\[.*$", text, re.M)
        if definitions != [f'constexpr char {key}[] = "GANTI_SEBELUM_UPLOAD";']:
            raise ValueError(f"{key} wajib placeholder. Gunakan NVS.")
    if not re.search(r"^constexpr bool DEVELOPMENT_INSECURE_TLS = false;", text, re.M):
        raise ValueError("Verifikasi TLS harus aktif")
    if not re.search(r'^constexpr char API_BASE\[\] = "https://', text, re.M):
        raise ValueError("API_BASE wajib HTTPS")


def check_manifest(data, tag):
    if data.get("board") != "esp32":
        raise ValueError("Board manifest lama salah")
    for key in ("latest", "stable"):
        entry = data[key]
        semver(entry["version"])
        if not (type(entry["size"]) is int and 0 < entry["size"] <= SLOT
                and re.fullmatch("[a-fA-F0-9]{32}", entry["md5"])
                and re.fullmatch("[a-fA-F0-9]{64}", entry["sha256"])):
            raise ValueError(f"Metadata {key} rusak")
    latest = data["latest"]["version"]
    if tag != "v" + latest or semver(data["stable"]["version"]) > semver(latest):
        raise ValueError("Tag atau versi stable tidak konsisten")


def prepare(header, previous=None, bootstrap=False):
    matches = VERSION.findall(header)
    if len(matches) != 1:
        raise ValueError("Harus ada satu FW_VERSION")
    version = matches[0][1]
    base = semver(version)
    if previous or bootstrap:
        # Perangkat yang di-flash manual bisa sudah menjalankan versi di sumber.
        major, minor, patch = max(base, semver(previous["latest"]["version"])) if previous else base
        version = f"{major}.{minor}.{patch + 1}"
        semver(version)
    return VERSION.sub(lambda m: m[1] + version + m[3], header), version


def main():
    parser = argparse.ArgumentParser()
    mode = parser.add_mutually_exclusive_group()
    mode.add_argument("--previous", type=Path)
    mode.add_argument("--bootstrap", action="store_true")
    parser.add_argument("--tag")
    parser.add_argument("--tree")
    args = parser.parse_args()
    if (SKETCH / "config.local.h").exists():
        raise ValueError("Build publik tidak boleh memakai config.local.h")
    check_config((SKETCH / "config.example.h").read_text(encoding="utf8"))
    path = SKETCH / "version.h"
    previous = None
    if args.bootstrap:
        print("publish=true")
    elif args.previous:
        previous = json.loads(args.previous.read_text(encoding="utf8"))
        check_manifest(previous, args.tag)
        if not re.fullmatch(r"[0-9a-f]{40}|[0-9a-f]{64}", args.tree or ""):
            raise ValueError("SHA tree firmware tidak valid")
        if previous["latest"].get("source_tree") == args.tree:
            print("publish=false")
            previous = None
        else:
            print("publish=true")
    else:
        print("publish=false")
    header, version = prepare(path.read_text(encoding="utf8"), previous, args.bootstrap)
    if previous or args.bootstrap:
        path.write_text(header, encoding="utf8")
    print(f"version={version}")


if __name__ == "__main__":
    main()
