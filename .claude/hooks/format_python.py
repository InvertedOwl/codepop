"""Claude Code hook: after Claude edits a backend .py file, run black and ruff --fix on it.

Never blocks Claude: if the tools aren't installed or fail, it exits quietly.
"""

import json
import shutil
import subprocess
import sys

try:
    event = json.load(sys.stdin)
    path = (event.get("tool_input") or {}).get("file_path", "")
except Exception:
    sys.exit(0)

if path.endswith(".py") and "codepop_backend" in path.replace("\\", "/") and "/migrations/" not in path.replace("\\", "/"):
    for cmd in (["black", "-q", path], ["ruff", "check", "--fix", "-q", path]):
        if shutil.which(cmd[0]):
            subprocess.run(cmd, check=False, capture_output=True)
sys.exit(0)
