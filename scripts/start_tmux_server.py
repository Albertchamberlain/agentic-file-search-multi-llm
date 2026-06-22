"""Upload and run start-tmux.sh on remote server."""
from __future__ import annotations

import os
import sys
import time
from pathlib import Path

import paramiko

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

HOST = "172.30.2.195"
USER = "bx"
PASSWORD = os.environ.get("DEPLOY_PASSWORD", "")
LOCAL = Path(__file__).resolve().parents[1] / "deploy" / "start-tmux.sh"
REMOTE = "/home/bx/agentic-file-search/start-tmux.sh"


def connect() -> paramiko.SSHClient:
    last: Exception | None = None
    for i in range(10):
        try:
            c = paramiko.SSHClient()
            c.set_missing_host_key_policy(paramiko.AutoAddPolicy())
            c.connect(HOST, username=USER, password=PASSWORD, timeout=30, banner_timeout=90)
            return c
        except Exception as exc:
            last = exc
            time.sleep(2 * (i + 1))
    raise last  # type: ignore[misc]


def main() -> None:
    if not PASSWORD:
        raise SystemExit("Set DEPLOY_PASSWORD")

    client = connect()
    sftp = client.open_sftp()
    content = LOCAL.read_bytes().replace(b"\r\n", b"\n")
    with sftp.file(REMOTE, "w") as f:
        f.write(content)
    sftp.chmod(REMOTE, 0o755)
    sftp.close()

    _, stdout, stderr = client.exec_command(f"bash {REMOTE}", timeout=60)
    print(stdout.read().decode("utf-8", errors="replace"))
    err = stderr.read().decode("utf-8", errors="replace")
    if err:
        print("stderr:", err)
    client.close()

    time.sleep(8)
    client = connect()
    _, stdout, _ = client.exec_command(
        "curl -sf -o /dev/null -w 'http=%{http_code}' http://127.0.0.1:8020/; echo; "
        "pgrep -af fs_explorer.server || true",
        timeout=30,
    )
    print(stdout.read().decode("utf-8", errors="replace"))
    client.close()
    print(f"\ntmux attach -t afs-deploy   (ssh {USER}@{HOST})")


if __name__ == "__main__":
    main()
