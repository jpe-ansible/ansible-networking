"""Each playbook outside site.yml starts and ends with the wall-clock budget."""

from pathlib import Path

import pytest
import yaml

PLAYBOOKS = Path(__file__).resolve().parents[1] / "playbooks"


@pytest.mark.parametrize("path", sorted(set(PLAYBOOKS.glob("*.yml")) - {PLAYBOOKS / "site.yml"}), ids=lambda path: path.stem)
def test_budget_brackets_the_playbook(path):
    plays = yaml.safe_load(path.read_text(encoding="utf-8"))
    gate = "dryvist.homelab.converge_gate"
    assert [play.get("ansible.builtin.import_playbook") for play in (plays[0], plays[-1])] == [gate, gate]
