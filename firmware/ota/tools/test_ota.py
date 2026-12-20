"""Tes offline untuk pipeline OTA. Jalankan dari direktori utama repo."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

from prepare_ota import check_config, check_manifest, prepare, semver, SLOT

ROOT = Path(__file__).resolve().parents[1]
HEADER = 'constexpr char FW_VERSION[] = "1.4.4"; // release\n'
TREE = "a" * 64
REPO = "alpinaditya401/Aquasmart"


def sample():
    item = {"size": 100, "md5": "1" * 32, "sha256": "2" * 64}
    return {"board": "esp32", "latest": dict(item, version="1.3.0"),
            "stable": dict(item, version="1.1.1")}


class OtaTests(unittest.TestCase):
    def test_first_release(self):
        self.assertEqual(prepare(HEADER, bootstrap=True)[1], "1.4.5")

    def test_version(self):
        self.assertEqual(prepare(HEADER), (HEADER, "1.4.4"))
        header, version = prepare(HEADER, sample())
        self.assertEqual(version, "1.4.5")
        self.assertEqual(header, HEADER.replace("1.4.4", version))
        old = sample()
        old["latest"]["version"] = "1.10.9"
        self.assertEqual(prepare(HEADER, old)[1], "1.10.10")
        for value in ["1.2", "1.2.3-rc", "01.2.3", "1.2.3\n", "-1.2.3"]:
            with self.assertRaises(ValueError):
                semver(value)

    def test_invalid_metadata(self):
        check_manifest(sample(), "v1.3.0")
        with self.assertRaises(ValueError):
            check_manifest(sample(), "v1.3.1")
        for key, value in [("size", SLOT + 1), ("version", "2.0.0"),
                           ("md5", ""), ("sha256", "x" * 64)]:
            data = sample()
            data["stable"][key] = value
            with self.assertRaises(ValueError):
                check_manifest(data, "v1.3.0")

    def test_no_credentials(self):
        config = (ROOT / "aquasmart_esp32/config.example.h").read_text(encoding="utf8")
        check_config(config)
        with self.assertRaises(ValueError):
            check_config(config.replace("GANTI_SEBELUM_UPLOAD", "test-only"))
        with self.assertRaises(ValueError):
            check_config(config.replace("DEVELOPMENT_INSECURE_TLS = false",
                                        "DEVELOPMENT_INSECURE_TLS = true"))

    def test_manifest_and_rerun(self):
        with tempfile.TemporaryDirectory() as tmp:
            work = Path(tmp)
            sketch = work / "aquasmart_esp32"
            sketch.mkdir()
            config = ROOT / "aquasmart_esp32/config.example.h"
            (sketch / config.name).write_bytes(config.read_bytes())
            header = sketch / "version.h"
            header.write_text(HEADER)
            manifest = work / "previous.json"
            manifest.write_text(json.dumps(sample()))

            def plan(tag):
                return subprocess.check_output([
                    sys.executable, ROOT / "tools/prepare_ota.py", "--previous",
                    manifest, "--tag", tag, "--tree", TREE], cwd=tmp, text=True)

            self.assertEqual(plan("v1.3.0"), "publish=true\nversion=1.4.5\n")
            self.assertIn('"1.4.5"', header.read_text())
            binary = b"test firmware 1.4.5"
            (work / "firmware.bin").write_bytes(binary)
            cmd = [sys.executable, ROOT / "tools/make_manifest.py",
                   "--bin", "firmware.bin", "--version", "1.4.5", "--repo", REPO,
                   "--prev-manifest", manifest, "--source-tree", TREE,
                   "--out", "manifest.json"]
            subprocess.run(cmd, cwd=tmp, check=True, capture_output=True)
            result = (work / "manifest.json").read_text()
            data = json.loads(result)
            check_manifest(data, "v1.4.5")
            self.assertEqual(data["latest"]["sha256"], hashlib.sha256(binary).hexdigest())
            self.assertEqual(data["stable"]["version"], "1.1.1")
            self.assertIn(REPO, data["stable"]["url"])
            manifest.write_text(result)
            header.write_text(HEADER)
            self.assertEqual(plan("v1.4.5"), "publish=false\nversion=1.4.4\n")
            manifest.write_text("{")
            self.assertNotEqual(subprocess.run(cmd, cwd=tmp, capture_output=True).returncode, 0)


if __name__ == "__main__":
    unittest.main()
