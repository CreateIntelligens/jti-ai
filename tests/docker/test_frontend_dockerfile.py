import re
import shutil
import subprocess
from pathlib import Path

import pytest


ROOT = Path(__file__).resolve().parents[2]
DOCKERFILE = ROOT / "docker" / "frontend" / "Dockerfile"
DOCKERIGNORE = ROOT / "docker" / "frontend" / "Dockerfile.dockerignore"
COMPOSE = ROOT / "docker-compose.yml"


def _public_allowlist() -> set[str]:
    return {
        line[1:].strip()
        for line in DOCKERIGNORE.read_text().splitlines()
        if line.startswith("!frontend/public/")
    }


def _frontend_service(text: str) -> str:
    """docker-compose.yml 裡 frontend 服務那一段（到下一個頂層服務為止）。"""
    match = re.search(r"^  frontend:\n(.*?)(?=^  \S|\Z)", text, re.S | re.M)
    assert match, "docker-compose.yml 沒有 frontend 服務"
    return match.group(1)


def test_public_allowlist_matches_tracked_public_files():
    """frontend/public 的檔案會原樣對外提供，只能打包 git 追蹤的那些。

    2026-12 入侵時後門頁面就放在主機的 frontend/public；build context 若整個
    收進 public/，未追蹤的檔案會跟著上線。白名單漏列則該檔案在正式版 404。
    """
    if not shutil.which("git") or not (ROOT / ".git").exists():
        pytest.skip("需要 git checkout 才能比對追蹤中的檔案")
    # -z：檔名含空白或非 ASCII 字元時不會被引號包起來或切開。
    output = subprocess.run(
        ["git", "ls-files", "-z", "--", "frontend/public"],
        cwd=ROOT,
        capture_output=True,
        text=True,
        check=True,
    ).stdout
    tracked = {name for name in output.split("\0") if name}
    assert "frontend/public/*" in DOCKERIGNORE.read_text().splitlines()
    assert _public_allowlist() == tracked


def test_production_frontend_has_no_vite_dev_server():
    """沒指定 target 時 build 的是最後一個 stage，它必須是不含 node 的 runner。"""
    text = DOCKERFILE.read_text()
    stages = re.findall(r"^FROM (\S+) AS (\w+)", text, re.M)
    assert stages[-1][1] == "runner"
    runner = text.split("AS runner", 1)[1]
    assert not stages[-1][0].startswith("node")
    assert "pnpm" not in runner
    assert re.search(r"^USER nginx$", runner, re.M)


def test_production_compose_does_not_mount_frontend_sources():
    service = _frontend_service(COMPOSE.read_text())
    assert "target: runner" in service
    assert "./frontend:" not in service
    assert "pull_policy: build" in service
