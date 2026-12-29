"""Run the 24-case verifier from a branch checkout."""
import os
import subprocess
import sys


def main():
    root = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    env = os.environ.copy()
    env.setdefault("DJANGO_SETTINGS_MODULE", "driveschool.settings")
    pythonpath = os.path.join(root, "driveschool")
    env["PYTHONPATH"] = pythonpath + os.pathsep + env.get("PYTHONPATH", "")
    cmd = [sys.executable, "-m", "pytest", "-q", "verifier"] + sys.argv[1:]
    return subprocess.call(cmd, cwd=root, env=env)


if __name__ == "__main__":
    raise SystemExit(main())
