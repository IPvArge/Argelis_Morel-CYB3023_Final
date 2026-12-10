import subprocess
import tempfile
import shutil
import time
import json
import urllib.request
from pathlib import Path

root = Path.cwd()
out = root / "evidence/m3"
out.mkdir(parents=True, exist_ok=True)

with tempfile.TemporaryDirectory(prefix="fanfest-clean-") as tmp:
    target = Path(tmp) / "project"

    shutil.copytree(
        root, target,
        ignore=shutil.ignore_patterns(
            ".git", ".venv", "__pycache__",
            "evidence", "*.zip", ".DS_Store"
        )
    )

    config = target / "docker-compose.yml"
    if not config.exists():
        config = target / "compose.yml"
    if not config.exists():
        config = target / "compose.yaml"
    if not config.exists():
        config = target / "docker-compose.yaml"

    content = config.read_text()
    content = content.replace("8001:8000", "8002:8000")
    content = content.replace("5434:5432", "5435:5432")
    content = content.replace("6380:6379", "6381:6379")
    config.write_text(content)

    def compose(*args):
        return subprocess.check_output(
            ["docker", "compose", "-p",
             "campus-fanfest-clean-test", *args],
            cwd=target, text=True
        )

    try:
        compose("up", "-d", "--build")

        health = None

        for _ in range(90):
            try:
                with urllib.request.urlopen(
                    "http://127.0.0.1:8002/health",
                    timeout=5
                ) as response:
                    health = json.load(response)
                if health.get("status") == "ok":
                    break
            except Exception:
                pass
            time.sleep(2)

        with urllib.request.urlopen(
            "http://127.0.0.1:8002/api/events"
        ) as response:
            events = json.load(response)

        attendees = compose(
            "exec", "-T", "postgres", "psql",
            "-U", "fanfest", "-d", "campus_fanfest",
            "-At", "-c", "SELECT COUNT(*) FROM attendees;"
        ).strip()

        passed = (
            health is not None
            and health.get("status") == "ok"
            and len(events) == 3
            and all(e["confirmed"] == 0 for e in events)
            and attendees == "24"
        )

        result = {
            "health": health,
            "events": events,
            "attendees": attendees,
            "services": compose("ps"),
            "result": "PASS" if passed else "FAIL"
        }

        (out / "clean-install.json").write_text(
            json.dumps(result, indent=2)
        )

        print("CLEAN INSTALL", result["result"])

    finally:
        compose("down", "-v")

print("Temporary environment removed.")
print("Original project and database preserved.")
