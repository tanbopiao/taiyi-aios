"""taiko.py CLI 冒烟测试：结构不变量必须全过。"""
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def test_taiko_invariants_all_pass():
    r = subprocess.run(
        [sys.executable, str(ROOT / "taiko.py"), "invariants"],
        capture_output=True, text=True, timeout=60,
    )
    assert r.returncode == 0, r.stdout + r.stderr
    assert "total 13 / failed []" in r.stdout


def test_taiko_status_shows_manifest():
    r = subprocess.run(
        [sys.executable, str(ROOT / "taiko.py"), "status"],
        capture_output=True, text=True, timeout=60,
    )
    assert r.returncode == 0
    assert "v0.3.2" in r.stdout
    assert "wooden-barrel" in r.stdout
