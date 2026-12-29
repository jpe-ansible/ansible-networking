"""The renewal of phpIPAM's passwords: a check run changes nothing and no run shows a value."""

import json
import os
import subprocess
import sys
import threading
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

import pytest
import yaml

ROOT = Path(__file__).resolve().parents[1]
PLAYBOOK = ROOT / "playbooks/rotate-phpipam-passwords.yml"
LIVE = {"phpipam_db_password": "live-application-value-1", "phpipam_db_root_password": "live-root-account-value-1"}
OTHER = {"phpipam_db_password": "other-application-value-2", "phpipam_db_root_password": "other-root-account-value-2"}
TOKEN = "fixture-writer-token"


def store(pair, writes):
    """Stands in for the store: health, the token's identity, one secret."""

    class Handler(BaseHTTPRequestHandler):
        def log_message(self, format, *args):
            del format, args

        def answer(self, status, body):
            raw = json.dumps(body).encode()
            self.send_response(status)
            self.send_header("Content-Type", "application/json")
            self.send_header("Content-Length", str(len(raw)))
            self.end_headers()
            self.wfile.write(raw)

        def do_GET(self):
            if self.path.startswith("/v1/sys/health"):
                self.answer(200, {"sealed": False})
            elif self.path == "/v1/auth/token/lookup-self":
                policies = ["default", "ansible-converge"]
                self.answer(200, {"data": {"policies": policies, "renewable": False, "orphan": True, "ttl": 600}})
            elif pair:
                self.answer(200, {"data": {"data": pair, "metadata": {"version": 1}}})
            else:
                self.answer(404, {"errors": []})

        def do_POST(self):
            writes.append(self.path)
            self.answer(500, {})

    return ThreadingHTTPServer(("127.0.0.1", 0), Handler)


@pytest.mark.parametrize(
    ("stored", "report"),
    [(None, "first run"), (LIVE, "new pair made"), (OTHER, "stored pair brought")],
    ids=["nothing-stored", "same-pair-stored", "stopped-run"],
)
def test_check_run_changes_nothing_and_shows_no_value(tmp_path, stored, report):
    app = {"IPAM_DATABASE_PASS": LIVE["phpipam_db_password"]}
    db = {
        "MYSQL_USER": "phpipam",
        "MYSQL_PASSWORD": LIVE["phpipam_db_password"],
        "MYSQL_ROOT_PASSWORD": LIVE["phpipam_db_root_password"],
    }
    compose = tmp_path / "docker-compose.yml"
    compose.write_text(yaml.safe_dump({"services": {"db": {"environment": db}, "phpipam": {"environment": app}}}))
    before = compose.read_bytes()
    guest = {"ansible_connection": "local", "ansible_python_interpreter": sys.executable}
    inventory = tmp_path / "hosts.yml"
    inventory.write_text(yaml.safe_dump({"phpipam_group": {"hosts": {"ipam-test": guest}}}))
    variables = {
        "ansible_become": False,
        "rotate_phpipam_data_dir": str(tmp_path),
    }

    writes = []
    server = store(stored, writes)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    try:
        run = subprocess.run(
            ["ansible-playbook", "-i", inventory, PLAYBOOK, "--check", "--diff", "-vvv", "-e", json.dumps(variables)],
            cwd=ROOT,
            env=os.environ
            | {
                "SECRET_STORE_ADDR": f"http://127.0.0.1:{server.server_port}",
                "OPENBAO_SEED_WRITER_TOKEN": TOKEN,
                "TOFU_INVENTORY_PATH": str(ROOT / "tests/fixtures/inventory.json"),
            },
            capture_output=True,
            text=True,
            timeout=120,
            check=False,
        )
    finally:
        server.shutdown()

    output = run.stdout + run.stderr
    shown = [value for value in [*LIVE.values(), *OTHER.values(), TOKEN] if value in output]
    assert not shown
    assert run.returncode == 0, output[-4000:]
    assert f"Check run, nothing changed. A real run: {report}" in output
    assert not writes
    assert compose.read_bytes() == before


def test_only_the_report_shows_its_output():
    [play] = [play for play in yaml.safe_load(PLAYBOOK.read_text()) if play.get("hosts") == "phpipam_group"]
    assert play["no_log"] is True

    def shown(tasks):
        for task in tasks:
            yield from shown(task.get("block", []))
            if task.get("no_log", True) is not True:
                yield task["name"]

    assert list(shown(play["tasks"])) == ["Report what the run did"]
