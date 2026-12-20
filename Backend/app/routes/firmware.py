"""Distribusi OTA dari GitHub Releases. Lihat firmware/ota/README.md."""
import hashlib
import hmac
import json
import os
import re
import tempfile
import threading
import time
import urllib.request
from collections import deque
from datetime import datetime, timedelta, timezone
from urllib.parse import quote, urlsplit

from flask import Blueprint, current_app, jsonify, request, send_file

from app.auth import verify_device_key

firmware_bp = Blueprint("firmware", __name__, url_prefix="/api/firmware")

SOAK_DAYS_DEFAULT = 14
REPO = "alpinaditya401/Aquasmart"
# Satu lock untuk seluruh _ensure_bin (cek-ada -> unduh -> verifikasi -> rename),
# supaya dua request bersamaan tidak menulis cache .bin yang sama.
_bin_lock = threading.Lock()

# Versi firmware hanya boleh berbentuk X.Y.Z (angka) — ini sekaligus menolak
# ".." dan segala bentuk path traversal di URL /bin/<version>.
_VERSION_RE = re.compile(r"\d+\.\d+\.\d+")


def _cfg(key, default):
    return os.environ.get(key, default)


def _firmware_dir():
    d = _cfg("FIRMWARE_DIR", os.path.join(current_app.instance_path, "firmware"))
    os.makedirs(d, exist_ok=True)
    return d


def _pilot_devices():
    return {x.strip() for x in _cfg("PILOT_DEVICES", "AQS-KOLAM-01").split(",") if x.strip()}


def _soak_days():
    try:
        return max(0, int(_cfg("SOAK_DAYS", str(SOAK_DAYS_DEFAULT))))
    except ValueError:
        return SOAK_DAYS_DEFAULT


def _public_base():
    # ESP32 mengirim kunci perangkat ke alamat ini. Jangan ambil dari Host.
    base = os.environ.get("PUBLIC_BASE_URL", "").strip().rstrip("/")
    try:
        parts = urlsplit(base)
    except ValueError:
        return None
    if (parts.scheme == "https" and parts.hostname and not parts.username
            and not parts.password and not parts.query and not parts.fragment):
        return base
    return None


def _require_device():
    body = request.get_json(silent=True)
    if body is not None and not isinstance(body, dict):
        return None, (jsonify({"error": "payload tidak valid"}), 400)
    device_id = request.args.get("device_id") or (body or {}).get("device_id")
    key = request.headers.get("X-Device-Key", "")
    if not isinstance(device_id, str) or not device_id or not verify_device_key(device_id, key):
        return None, (jsonify({"error": "unauthorized"}), 401)
    return device_id, None


def _manifest_cache_path():
    return os.path.join(_firmware_dir(), "manifest_cache.json")


def _save_manifest_cache(manifest):
    """Simpan manifest bagus terakhir ke disk (tulis atomik via temp + replace)."""
    path = _manifest_cache_path()
    fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path),
                               prefix="manifest-", suffix=".tmp")
    try:
        with os.fdopen(fd, "w") as f:
            json.dump(manifest, f)
        os.replace(tmp, path)
    except Exception:
        try:
            os.remove(tmp)
        except OSError:
            pass
        raise


def _load_manifest_cache():
    try:
        with open(_manifest_cache_path()) as f:
            data = json.load(f)
    except (OSError, ValueError):
        return None
    return data if isinstance(data, dict) else None


def _validate_manifest(data):
    if data.get("board") != "esp32":
        raise ValueError("Board tidak cocok")
    for field in ("latest", "stable"):
        entry = data[field]
        if not (_VERSION_RE.fullmatch(entry["version"])
                and re.fullmatch(r"[0-9a-f]{64}", entry["sha256"])
                and re.fullmatch(r"[0-9a-f]{32}", entry["md5"])
                and type(entry["size"]) is int and 0 < entry["size"] <= 1310720):
            raise ValueError("Metadata firmware tidak valid")


def _github_manifest():
    """Ambil manifest release terbaru dari GitHub (cache 1 jam di memori).

    Kalau fetch gagal: pakai cache disk (manifest bagus terakhir) dan tandai
    hasilnya dengan "_stale": True. Kalau tidak ada cache disk, raise seperti
    biasa (pemanggil menjawab 502). Cache memori tetap expire 1 jam, jadi
    setelah itu fetch dicoba ulang; kalau gagal lagi, cache disk dipakai lagi
    (tidak pernah dikira fresh selamanya).
    """
    now = time.time()
    _state = current_app.extensions.setdefault("ota", {"manifest_cache": None})
    if _state["manifest_cache"] and now - _state["manifest_at"] < 3600:
        return _state["manifest_cache"]
    repo = _cfg("GITHUB_REPO", REPO)
    try:
        api_url = f"https://api.github.com/repos/{repo}/releases/latest"
        req = urllib.request.Request(api_url, headers={"Accept": "application/vnd.github+json",
                                                      "User-Agent": "aquasmart-backend"})
        with urllib.request.urlopen(req, timeout=15) as r:
            release = json.load(r)
        manifest_url = None
        for asset in release.get("assets", []):
            if asset.get("name") == "manifest.json":
                manifest_url = asset.get("browser_download_url")
        if not manifest_url:
            raise RuntimeError("release terbaru tidak punya manifest.json")
        with urllib.request.urlopen(manifest_url, timeout=30) as r:
            manifest = json.load(r)
        if release["tag_name"] != "v" + manifest["latest"]["version"]:
            raise ValueError("Versi manifest tidak cocok dengan tag")
        _validate_manifest(manifest)
        manifest["_repo"] = repo
        manifest["_released_at"] = release.get("published_at")
        manifest.pop("_stale", None)
    except Exception:
        cached = _load_manifest_cache()
        if cached is None or cached.get("_repo") != repo:
            raise
        _validate_manifest(cached)
        cached["_stale"] = True
        _state["manifest_cache"] = cached
        _state["manifest_at"] = now
        return cached
    _state["manifest_cache"] = manifest
    _state["manifest_at"] = now
    try:
        _save_manifest_cache(manifest)
    except Exception as e:  # noqa: BLE001 — cache disk gagal bukan alasan gagal layani
        current_app.logger.warning("gagal simpan cache manifest: %s", e)
    return manifest


def _soak_info(manifest):
    """Parse tanggal rilis manifest -> (released_dt, available_dt, soak_lewat).

    FAIL-CLOSED: kalau _released_at kosong atau tidak bisa diparse, soak
    dianggap BELUM lewat (soak_lewat=False, tanggal None) — perangkat fleet
    tetap di stable, jangan pernah dapat versi baru dari data yang tidak
    jelas tanggalnya.
    """
    released = manifest.get("_released_at")
    if not released:
        return None, None, False
    try:
        rel_dt = datetime.fromisoformat(str(released).replace("Z", "+00:00"))
    except ValueError:
        return None, None, False
    if rel_dt.tzinfo is None:
        return None, None, False
    available_dt = rel_dt + timedelta(days=_soak_days())
    return rel_dt, available_dt, datetime.now(timezone.utc) >= available_dt


def _bin_path(version):
    """Path .bin di dalam FIRMWARE_DIR; tolak kalau hasil akhirnya keluar
    dari direktori itu (safe join, pertahanan berlapis di samping regex
    versi di firmware_bin)."""
    base = os.path.abspath(_firmware_dir())
    path = os.path.abspath(os.path.join(base, version, "firmware.bin"))
    if not path.startswith(base + os.sep):
        raise ValueError("path .bin di luar FIRMWARE_DIR")
    return path


def _sha256_file(path):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for chunk in iter(lambda: f.read(65536), b""):
            h.update(chunk)
    return h.hexdigest()


def _ensure_bin(version, expected_sha256=None):
    """Pastikan .bin versi itu ada di disk; kalau belum, unduh dari GitHub Release.

    Seluruh cek-ada -> unduh -> verifikasi -> rename dikunci satu lock global,
    dan file temp-nya unik per request (bukan lagi satu path .tmp yang sama),
    supaya dua request bersamaan tidak saling menimpa cache. Hash sha256
    file yang diunduh diverifikasi dengan manifest SEBELUM rename ke cache;
    kalau tidak cocok, temp dihapus dan RuntimeError dilempar. Hash diperiksa lagi sebelum memakai cache.
    """
    with _bin_lock:
        path = _bin_path(version)
        if os.path.exists(path) and _sha256_file(path) == expected_sha256:
            return path
        repo = _cfg("GITHUB_REPO", REPO)
        url = f"https://github.com/{repo}/releases/download/v{version}/firmware.bin"
        os.makedirs(os.path.dirname(path), exist_ok=True)
        fd, tmp = tempfile.mkstemp(dir=os.path.dirname(path),
                                   prefix="firmware-", suffix=".tmp")
        os.close(fd)
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "aquasmart-backend"})
            with urllib.request.urlopen(req, timeout=120) as r, open(tmp, "wb") as f:
                total = 0
                while True:
                    chunk = r.read(65536)
                    if not chunk:
                        break
                    total += len(chunk)
                    if total > 1310720:
                        raise ValueError("Firmware melebihi slot OTA")
                    f.write(chunk)
            if expected_sha256:
                actual = _sha256_file(tmp)
                if actual != expected_sha256:
                    raise RuntimeError(
                        f"sha256 .bin {version} tidak cocok "
                        f"(manifest {expected_sha256}, unduhan {actual})")
            os.replace(tmp, path)
        except Exception:
            try:
                os.remove(tmp)
            except OSError:
                pass
            raise
        return path


def _versions(m):
    latest = dict(m["latest"])
    stable = dict(m["stable"])
    # Pada rilis pertama belum ada versi lama untuk rollback.
    if latest["version"] == stable["version"]:
        stable = {}
    return latest, stable


@firmware_bp.get("/manifest")
def manifest():
    device_id, err = _require_device()
    if err:
        return err
    try:
        m = _github_manifest()
    except Exception as e:  # noqa: BLE001 — perangkat hanya butuh jawaban yang jujur
        current_app.logger.warning("gagal ambil manifest GitHub: %s", e)
        return jsonify({"error": "manifest tidak tersedia"}), 502
    latest, stable = _versions(m)
    if not latest.get("version"):
        return jsonify({"error": "manifest rusak"}), 502
    # Rollout: pilot langsung dapat versi baru; fleet menunggu masa soak.
    # Fail-closed: kalau tanggal rilis tidak diketahui, fleet tetap di stable.
    group = "pilot" if device_id in _pilot_devices() else "fleet"
    available_at = None
    if group == "fleet":
        _rel_dt, available_dt, soak_ok = _soak_info(m)
        if available_dt is not None:
            available_at = available_dt.isoformat()
        if not soak_ok:
            latest = dict(stable)  # Kosong selama masa uji rilis pertama.
    # Tulis ulang URL .bin ke backend sendiri (perangkat tidak kena redirect GitHub).
    # Sertakan ?device_id= supaya perangkat tidak 401 saat mengunduh .bin.
    base = _public_base()
    if not base:
        return jsonify({"error": "PUBLIC_BASE_URL HTTPS belum dikonfigurasi"}), 503
    for entry in (latest, stable):
        if entry.get("version"):
            entry["url"] = (
                f"{base}/api/firmware/bin/{entry['version']}"
                f"?device_id={quote(device_id)}"
            )
    out = {
        "board": m.get("board", "esp32"),
        "latest": latest,
        "stable": stable,
        "rollout": {"group": group, "available_at": available_at},
        "stale": bool(m.get("_stale")),
    }
    return jsonify(out)


@firmware_bp.get("/bin/<version>")
def firmware_bin(version):
    device_id, err = _require_device()
    if err:
        return err
    if not _VERSION_RE.fullmatch(version):
        return jsonify({"error": "versi tidak valid"}), 400
    try:
        m = _github_manifest()
    except Exception as e:  # noqa: BLE001
        current_app.logger.warning("gagal ambil manifest GitHub: %s", e)
        return jsonify({"error": "manifest tidak tersedia"}), 502
    latest, stable = _versions(m)
    # Hanya versi yang diizinkan untuk perangkat ini yang boleh diunduh:
    # stable selalu boleh; latest hanya kalau pilot, atau soak sudah lewat
    # untuk fleet (logika yang sama dengan manifest()).
    allowed = set()
    if stable.get("version"):
        allowed.add(stable["version"])
    if latest.get("version"):
        if device_id in _pilot_devices():
            allowed.add(latest["version"])
        else:
            _rel_dt, _available_dt, soak_ok = _soak_info(m)
            if soak_ok:
                allowed.add(latest["version"])
    if version not in allowed:
        return jsonify({"error": "versi tidak diizinkan untuk perangkat ini"}), 403
    entry = latest if latest.get("version") == version else stable
    try:
        path = _ensure_bin(version, expected_sha256=entry.get("sha256"))
    except RuntimeError as e:
        current_app.logger.warning("verifikasi .bin %s gagal: %s", version, e)
        return jsonify({"error": ".bin tidak lolos verifikasi"}), 502
    except Exception as e:  # noqa: BLE001
        current_app.logger.warning("gagal ambil .bin %s: %s", version, e)
        return jsonify({"error": ".bin tidak tersedia"}), 502
    return send_file(path, mimetype="application/octet-stream",
                     as_attachment=True, download_name="firmware.bin")


@firmware_bp.post("/report")
def firmware_report():
    device_id, err = _require_device()
    if err:
        return err
    data = request.get_json(silent=True) or {}
    record = {
        "ts": datetime.now(timezone.utc).isoformat(),
        "device_id": device_id,
        "fw_version": data.get("fw_version"),
        "event": data.get("event"),
        "version": data.get("version"),
        "pending": data.get("pending"),
        "attempts": data.get("attempts"),
    }
    # TODO: pindahkan ke tabel firmware_reports di Postgres (saat ini JSONL).
    log_path = os.path.join(_firmware_dir(), "reports.jsonl")
    with open(log_path, "a") as f:
        f.write(json.dumps(record) + "\n")
    current_app.logger.info("laporan firmware: %s", record)
    return jsonify({"ok": True})


@firmware_bp.get("/status")
def firmware_status():
    """Ringkasan laporan terakhir per perangkat — untuk kartu laporan dashboard.

    Butuh header X-Admin-Token == env FIRMWARE_ADMIN_TOKEN. Kalau env belum
    diset, jawab 503 (fail-closed). Hanya 200 baris terakhir reports.jsonl
    yang dibaca; kalau file membesar, ganti ke seek-from-end.
    """
    admin_token = os.environ.get("FIRMWARE_ADMIN_TOKEN", "")
    if not admin_token:
        return jsonify({"error": "admin token belum dikonfigurasi"}), 503
    if not hmac.compare_digest(request.headers.get("X-Admin-Token", "").encode(), admin_token.encode()):
        return jsonify({"error": "unauthorized"}), 401
    log_path = os.path.join(_firmware_dir(), "reports.jsonl")
    last = {}
    try:
        with open(log_path) as f:
            for line in deque(f, maxlen=200):
                try:
                    rec = json.loads(line)
                except ValueError:
                    continue
                last[rec.get("device_id", "?")] = rec
    except OSError:
        pass
    return jsonify({"devices": last})
