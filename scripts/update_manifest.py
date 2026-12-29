"""Regenerate MANIFEST.sha256 for the files tracked on the current branch."""
import hashlib
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent


def main():
    raw = subprocess.check_output(["git", "-C", str(ROOT), "ls-files", "-z"])
    files = [p for p in raw.decode("utf-8").split("\0") if p and p != "MANIFEST.sha256"]
    lines = []
    for rel in sorted(files):
        data = (ROOT / rel).read_bytes()
        lines.append(f"{hashlib.sha256(data).hexdigest()}  {rel}")
    (ROOT / "MANIFEST.sha256").write_text("\n".join(lines) + "\n", encoding="utf-8", newline="\n")
    print(f"wrote MANIFEST.sha256 entries={len(lines)}")


if __name__ == "__main__":
    main()
