#!/usr/bin/env python3
"""Buat manifest.json OTA AquaSmart dari file .bin hasil compile.

Dipakai workflow .github/workflows/firmware.yml saat rilis otomatis dari main.
- Hitung md5/sha256/size dari firmware.bin.
- Aturan "stable":
  * Tanpa --stable/--promote-stable: stable diambil dari manifest release
    sebelumnya — stable-nya dulu kalau ada, kalau tidak ada baru latest-nya.
    Kalau ini release OTA pertama (tidak ada manifest lama), stable = latest.
    Stable TIDAK naik otomatis mengikuti latest sebelumnya.
  * Dengan --stable <versi> / --promote-stable <versi>: stable = entri
    dengan versi itu. Kalau versi itu == versi yang sedang dibuat,
    stable = latest. Kalau versi itu ada di manifest lama (sebagai latest
    atau stable-nya), pakai entri manifest lama itu. Kalau versi itu tidak
    ditemukan di mana pun, keluar dengan error (non-zero) — jangan diam-diam
    fallback ke versi lain.
- URL .bin mengarah ke asset release GitHub (backend mengambilnya dari sini
  dan menyajikannya ulang ke perangkat — perangkat tidak pernah kena redirect
  GitHub secara langsung).

Pakai: python3 tools/make_manifest.py --bin firmware.bin --version 1.1.0 \
         --repo alpinaditya401/Aquasmart --prev-manifest manifest-lama.json \
         --out manifest.json
Promosi setelah soak: python3 tools/make_manifest.py --bin firmware.bin \
         --version 1.1.1 --repo alpinaditya401/Aquasmart \
         --prev-manifest manifest-lama.json --stable 1.1.0 --out manifest.json
"""
import argparse
import hashlib
import json
import os
import sys


def sha_file(path, algo):
    h = hashlib.new(algo)
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bin", required=True)
    ap.add_argument("--version", required=True)
    ap.add_argument("--repo", required=True)
    ap.add_argument("--prev-manifest", default=None)
    ap.add_argument("--promote-stable", "--stable", dest="promote_stable",
                    default=None,
                    help="promosikan versi ini menjadi stable "
                         "(harus sama dengan versi baru ini, atau ada di "
                         "manifest lama sebagai latest/stable)")
    ap.add_argument("--source-tree", help="SHA tree sketch dari git")
    ap.add_argument("--out", required=True)
    args = ap.parse_args()

    tag = "v" + args.version
    base = f"https://github.com/{args.repo}/releases/download/{tag}"
    latest = {
        "version": args.version,
        "url": base + "/firmware.bin",
        "md5": sha_file(args.bin, "md5"),
        "sha256": sha_file(args.bin, "sha256"),
        "size": os.path.getsize(args.bin),
    }

    if args.source_tree:
        latest["source_tree"] = args.source_tree
    prev = None
    if args.prev_manifest:
        try:
            with open(args.prev_manifest) as f:
                prev = json.load(f)
        except (OSError, ValueError) as e:
            print(f"Manifest lama gagal dibaca ({e})", file=sys.stderr)
            return 1
        if not isinstance(prev, dict) or prev.get("board") != "esp32":
            print("Manifest lama tidak valid", file=sys.stderr)
            return 1

    def prev_entry(version):
        """Cari entri (latest/stable) berversi `version` di manifest lama."""
        if not isinstance(prev, dict):
            return None
        for key in ("latest", "stable"):
            entry = prev.get(key)
            if isinstance(entry, dict) and entry.get("version") == version:
                return entry
        return None

    if args.promote_stable:
        target = args.promote_stable
        if target == args.version:
            stable = dict(latest)
        else:
            entry = prev_entry(target)
            if entry is None:
                print(f"error: versi {target} untuk --promote-stable tidak "
                      f"ditemukan: bukan versi baru ({args.version}) dan "
                      "tidak ada di manifest lama", file=sys.stderr)
                return 1
            stable = dict(entry)
    else:
        # Tanpa promosi eksplisit: stable lama dipertahankan apa adanya.
        stable = None
        if isinstance(prev, dict):
            prev_stable = prev.get("stable")
            if isinstance(prev_stable, dict) and prev_stable.get("version"):
                stable = dict(prev_stable)
            else:
                prev_latest = prev.get("latest")
                if isinstance(prev_latest, dict) and prev_latest.get("version"):
                    stable = dict(prev_latest)
        if stable is None:
            stable = dict(latest)

    stable["url"] = (f"https://github.com/{args.repo}/releases/download/"
                     f"v{stable['version']}/firmware.bin")
    manifest = {"board": "esp32", "latest": latest, "stable": stable}
    with open(args.out, "w") as f:
        json.dump(manifest, f, indent=2)
        f.write("\n")
    print(f"manifest {args.out}: latest={latest['version']} "
          f"stable={stable['version']} size={latest['size']} md5={latest['md5']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
