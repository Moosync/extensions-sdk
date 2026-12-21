import hashlib
import json
import os
import subprocess
import sys
import tempfile
import unittest

try:
    from core.types.protos import extensions_pb2
except ImportError:
    from moosync.core.types.protos import extensions_pb2


class GenManifestTest(unittest.TestCase):
    def _run_gen_manifest(
        self,
        tmp_dir: str,
        binaries: list[dict],
        extra_files: list[str] | None = None,
    ) -> tuple[subprocess.CompletedProcess[str], str]:
        entry_path = os.path.join(tmp_dir, "spotify.wasm")
        with open(entry_path, "wb") as f:
            f.write(b"\x00asm\x01\x00\x00\x00")

        out_path = os.path.join(tmp_dir, "manifest.pb")
        paths = [{"source": "{DATA_DIR}/bin", "target": "/cache/bin", "justification": "bin"}]

        gen_manifest_path = os.path.join(os.path.dirname(__file__), "gen_manifest.py")
        cmd = [
            sys.executable,
            gen_manifest_path,
            "--out",
            out_path,
            "--name",
            "app.moosync.spotify",
            "--display-name",
            "Spotify",
            "--version",
            "0.1.5",
            "--entry",
            "spotify.wasm",
            "--entry-path",
            entry_path,
            "--paths-json",
            json.dumps(paths),
            "--binaries-json",
            json.dumps(binaries),
        ]
        for extra in extra_files or []:
            cmd.extend(["--extra-file", extra])

        proc = subprocess.run(cmd, capture_output=True, text=True)
        return proc, out_path

    def test_bundle_file_computes_binary_permission_hashes(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            bin_path = os.path.join(tmp_dir, "aaudio_sink")
            payload = b"fake-aaudio-sink-binary-payload"
            with open(bin_path, "wb") as f:
                f.write(payload)

            binaries = [
                {
                    "name": "aaudio_sink",
                    "path": "{DATA_DIR}/bin/aaudio_sink",
                    "bundle_file": "aaudio_sink",
                    "hashes": {},
                    "justification": "test",
                }
            ]

            proc, out_path = self._run_gen_manifest(tmp_dir, binaries, extra_files=[bin_path])

            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            with open(out_path, "rb") as f:
                manifest = extensions_pb2.ExtensionManifest.FromString(f.read())
            self.assertEqual(len(manifest.permissions.binaries), 1)
            hashes = manifest.permissions.binaries[0].hashes
            expected_sha256 = hashlib.sha256(payload).hexdigest()
            expected_sha512 = hashlib.sha512(payload).hexdigest()
            expected_md5 = hashlib.md5(payload).hexdigest()
            self.assertEqual(hashes["sha256"], expected_sha256)
            self.assertEqual(hashes["sha512"], expected_sha512)
            self.assertEqual(hashes["md5"], expected_md5)
            self.assertEqual(manifest.builds[0].file_hashes["aaudio_sink"], expected_sha256)

    def test_bundle_file_missing_from_extra_files_raises(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            binaries = [
                {
                    "name": "missing_bin",
                    "path": "{DATA_DIR}/bin/missing_bin",
                    "bundle_file": "missing_bin",
                    "hashes": {},
                    "justification": "test",
                }
            ]

            proc, _ = self._run_gen_manifest(tmp_dir, binaries, extra_files=[])

            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("not found in bundled files", proc.stderr)

    def test_bundle_file_with_explicit_hashes_rejected(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            bin_path = os.path.join(tmp_dir, "aaudio_sink")
            with open(bin_path, "wb") as f:
                f.write(b"payload")

            binaries = [
                {
                    "name": "aaudio_sink",
                    "path": "{DATA_DIR}/bin/aaudio_sink",
                    "bundle_file": "aaudio_sink",
                    "hashes": {"sha256": "deadbeef"},
                    "justification": "test",
                }
            ]

            proc, _ = self._run_gen_manifest(tmp_dir, binaries, extra_files=[bin_path])

            self.assertNotEqual(proc.returncode, 0)
            self.assertIn("bundle_file", proc.stderr)

    def test_explicit_hashes_binary_unchanged(self) -> None:
        with tempfile.TemporaryDirectory() as tmp_dir:
            binaries = [
                {
                    "name": "soloist",
                    "path": "{DATA_DIR}/bin/soloist",
                    "hashes": {
                        "sha256": "ABCD",
                        "sha512": "1234",
                        "md5": "EF01",
                    },
                    "justification": "soloist test",
                }
            ]

            proc, out_path = self._run_gen_manifest(tmp_dir, binaries)

            self.assertEqual(proc.returncode, 0, msg=proc.stderr)
            with open(out_path, "rb") as f:
                manifest = extensions_pb2.ExtensionManifest.FromString(f.read())
            self.assertEqual(len(manifest.permissions.binaries), 1)
            hashes = manifest.permissions.binaries[0].hashes
            self.assertEqual(hashes["sha256"], "abcd")
            self.assertEqual(hashes["sha512"], "1234")
            self.assertEqual(hashes["md5"], "ef01")


if __name__ == "__main__":
    unittest.main()
