import os
import stat
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).resolve().parent / "pcap2text.py"

FAKE_TSHARK = """#!/usr/bin/env python3
import os
import sys

args = sys.argv[1:]
if "-r" not in args:
    print("missing -r", file=sys.stderr)
    sys.exit(2)
pcap_path = args[args.index("-r") + 1]
if not os.path.isfile(pcap_path):
    print(f"file not found: {pcap_path}", file=sys.stderr)
    sys.exit(2)

for line in [
    "00:00:0b:00:00:00:00:00",
    "00:00:00:00:00:00:00:00",
    "00:00:0c:00:00:00:00:00",
    "00:00:00:00:00:00:00:00",
    "00:00:2c:00:00:00:00:00",
    "00:00:00:00:00:00:00:00",
]:
    print(line)
"""


class TestPcap2Text(unittest.TestCase):
    def _make_fake_tshark_env(self, bin_dir: Path) -> dict:
        bin_dir.mkdir(parents=True, exist_ok=True)
        tshark = bin_dir / "tshark"
        tshark.write_text(FAKE_TSHARK, encoding="utf-8")
        tshark.chmod(tshark.stat().st_mode | stat.S_IEXEC)
        env = os.environ.copy()
        env["PATH"] = str(bin_dir) + os.pathsep + env.get("PATH", "")
        return env

    def test_path_with_spaces(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            env = self._make_fake_tshark_env(root / "bin")
            pcap = root / "dir with spaces" / "my capture.pcapng"
            pcap.parent.mkdir(parents=True)
            pcap.write_bytes(b"dummy")

            res = subprocess.run(
                [sys.executable, str(SCRIPT), str(pcap)],
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertEqual(res.returncode, 0, msg=res.stderr)
            self.assertIn("'hi '", res.stdout)

    def test_shell_metacharacters_not_executed(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            env = self._make_fake_tshark_env(root / "bin")
            marker = root / "injected.txt"
            pcap = root / "cap;touch injected.txt;.pcapng"
            pcap.write_bytes(b"dummy")

            res = subprocess.run(
                [sys.executable, str(SCRIPT), pcap.name],
                cwd=root,
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertFalse(marker.exists(), "shell metacharacters in filename must not be executed")
            self.assertEqual(res.returncode, 0, msg=res.stderr)
            self.assertIn("'hi '", res.stdout)

    def test_tshark_failure_exits_nonzero(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            env = self._make_fake_tshark_env(root / "bin")
            missing = root / "does_not_exist.pcapng"

            res = subprocess.run(
                [sys.executable, str(SCRIPT), str(missing)],
                env=env,
                capture_output=True,
                text=True,
            )
            self.assertNotEqual(res.returncode, 0)


if __name__ == "__main__":
    unittest.main()
