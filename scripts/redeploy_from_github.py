"""Push zh branch and redeploy from GitHub fork."""
from __future__ import annotations

import os
import subprocess
import sys
import time
from pathlib import Path

import paramiko

if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")

ROOT = Path(__file__).resolve().parents[1]
HOST = "172.30.2.195"
USER = "bx"
PASSWORD = os.environ.get("DEPLOY_PASSWORD", "")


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


def run_ssh(client: paramiko.SSHClient, cmd: str, timeout: int = 900) -> str:
    _, stdout, stderr = client.exec_command(cmd, timeout=timeout)
    code = stdout.channel.recv_exit_status()
    out = stdout.read().decode("utf-8", errors="replace")
    err = stderr.read().decode("utf-8", errors="replace")
    if code != 0:
        raise RuntimeError(f"Remote failed ({code}):\n{out}\n{err}")
    return out + err


def main() -> None:
    if not PASSWORD:
        raise SystemExit("Set DEPLOY_PASSWORD")

    # Upload deploy script (will be in repo after push; upload now for first run)
    local_script = ROOT / "deploy" / "from-github.sh"
    content = local_script.read_bytes().replace(b"\r\n", b"\n")

    client = connect()
    sftp = client.open_sftp()
    remote = "/home/bx/from-github-deploy.sh"
    with sftp.file(remote, "w") as f:
        f.write(content)
    sftp.chmod(remote, 0o755)
    sftp.close()

    print("Running GitHub-based deploy on server (may take several minutes)...")
    out = run_ssh(client, f"bash {remote}", timeout=1800)
    print(out)
    client.close()


if __name__ == "__main__":
    main()
