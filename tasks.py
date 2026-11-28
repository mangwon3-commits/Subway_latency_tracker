"""사람용 명령 한 곳. Windows에도 make가 없으니 파이썬 파일 하나로 한다.

python tasks.py run                 로컬 서버(http://localhost:8000)
python tasks.py check               비밀 값 검사 + pytest (PR 전, CI)
python tasks.py smoke --url URL     배포 주소에서 시연 흐름 점검
python tasks.py zip                 제출용 코드 ZIP(git이 관리하는 파일만, .env는 절대 안 들어감)
"""
from __future__ import annotations

import json
import os
import re
import subprocess
import sys
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SECRET_PATTERNS = [
    re.compile(rb"sk-ant-[A-Za-z0-9_\-]{10,}"),     # Anthropic
    re.compile(rb"sk-(proj-)?[A-Za-z0-9]{20,}"),     # OpenAI
    re.compile(rb"AKIA[0-9A-Z]{16}"),                # AWS 액세스 키
    re.compile(rb"-----BEGIN [A-Z ]*PRIVATE KEY-----"),
    re.compile(rb"ghp_[A-Za-z0-9]{30,}"),            # GitHub 토큰
]


def line(ok: bool, name: str, detail: str = "") -> None:
    print(f"{'ok  ' if ok else 'FAIL'}  {name:12s} {detail}")


def tracked_files() -> list[str]:
    out = subprocess.run(["git", "ls-files", "-z"], cwd=ROOT, capture_output=True, check=True).stdout
    return [f for f in out.decode().split("\0") if f]


def secret_scan() -> bool:
    bad = []
    for f in tracked_files():
        name = Path(f).name
        if name == ".env" or (name.startswith(".env.") and name != ".env.example"):
            bad.append(f"{f} (.env 파일이 git에 있음)")
            continue
        p = ROOT / f
        if p.is_file() and p.stat().st_size < 5_000_000:
            data = p.read_bytes()
            if any(rx.search(data) for rx in SECRET_PATTERNS):
                bad.append(f"{f} (키 모양 문자열)")
    line(not bad, "비밀 값", "; ".join(bad) or "git이 관리하는 파일에 키·.env 없음")
    return not bad


def cmd_check() -> int:
    ok = secret_scan()
    env = {**os.environ, "LLM_PROVIDER": "rule"}  # 테스트에서 LLM을 부르지 않는다
    r = subprocess.run([sys.executable, "-m", "pytest"], cwd=ROOT, env=env)
    line(r.returncode == 0, "pytest")
    return 0 if ok and r.returncode == 0 else 1


def cmd_run() -> int:
    env_file = ROOT / ".env"
    env = dict(os.environ)
    if env_file.exists():
        for raw in env_file.read_text(encoding="utf-8").splitlines():
            if "=" in raw and not raw.lstrip().startswith("#"):
                k, v = raw.split("=", 1)
                env.setdefault(k.strip(), v.strip())
    return subprocess.call([sys.executable, "-m", "uvicorn", "app.main:app", "--reload", "--port", "8000"],
                           cwd=ROOT, env=env)


def _req(url: str, method: str = "GET", token: str = "") -> dict:
    req = urllib.request.Request(url, method=method, headers={"X-Demo-Token": token})
    with urllib.request.urlopen(req, timeout=30) as r:
        return json.loads(r.read())


def cmd_smoke(url: str, token: str) -> int:
    url = url.rstrip("/")
    fails = 0
    try:
        ok = _req(f"{url}/health") == {"status": "ok"}
        line(ok, "health"); fails += not ok
        nights = _req(f"{url}/api/nights")
        line(bool(nights), "밤 재생 자료", f"{len(nights)}개"); fails += not nights
        if nights:
            n = nights[0]
            _req(f"{url}/api/nights/{n['id']}/start", "POST", token)
            entry = _req(f"{url}/api/nights/{n['id']}/step/0", "POST", token)
            src = entry["llm"]["source"]
            line(src == "llm", "LLM 연결", f"source={src} {entry['llm'].get('error') or ''} {entry['llm']['ms']}ms")
            fails += src != "llm"
            _req(f"{url}/api/demo/reset", "POST", token)
    except Exception as e:  # 점검 도구라 원인을 한 줄로 보여 주고 끝낸다
        line(False, "연결", repr(e)); fails += 1
    return 1 if fails else 0


def cmd_zip() -> int:
    if not secret_scan():
        line(False, "zip", "비밀 값 검사를 먼저 통과해야 한다")
        return 1
    head = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    out = ROOT / "dist" / f"subway_latency_tracker_{head or 'nohead'}.zip"
    out.parent.mkdir(exist_ok=True)
    # git archive는 커밋된 파일만 담는다 → .env·.venv·녹음 같은 무시 파일은 들어갈 수 없다
    subprocess.run(["git", "archive", "--format=zip", "-o", str(out), "HEAD"], cwd=ROOT, check=True)
    line(True, "zip", f"{out.relative_to(ROOT)} (커밋 {head} 기준. 커밋 안 한 변경은 빠진다)")
    return 0


def main() -> int:
    args = sys.argv[1:]
    if not args:
        print(__doc__)
        return 1
    if args[0] == "run":
        return cmd_run()
    if args[0] == "check":
        return cmd_check()
    if args[0] == "smoke":
        url = args[args.index("--url") + 1] if "--url" in args else "http://localhost:8000"
        return cmd_smoke(url, os.getenv("DEMO_TOKEN", ""))
    if args[0] == "zip":
        return cmd_zip()
    print(__doc__)
    return 1


if __name__ == "__main__":
    sys.exit(main())
