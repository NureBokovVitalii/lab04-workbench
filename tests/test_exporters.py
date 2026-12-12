import json

import pytest

from tests.fixtures import CODE, lead
from workbench.exporters import save_to_vault, sarif_json, slugify, to_vault_note

STATE = {"code": CODE, "line_count": 7, "lead_review": lead(), "rounds": 1, "stop_reason": "approved"}


def test_sarif_is_valid_json_with_locations():
    sarif = json.loads(sarif_json(STATE, "find_user.py"))
    results = sarif["runs"][0]["results"]
    assert sarif["version"] == "2.1.0" and len(results) == 3
    assert results[0]["locations"][0]["physicalLocation"]["artifactLocation"]["uri"] == "find_user.py"


def test_vault_note_has_properties_and_link():
    note = to_vault_note(STATE, "find_user.py", "abc123", "Боков")
    assert note.startswith("---\ntags: [code-review, generated, approved]")
    assert 'approved_by: "Боков"' in note and "[[Правила рев'ю коду команди]]" in note
    assert "- CWE-89" in note


def test_save_never_overwrites_and_stays_in_inbox(tmp_path):
    first = save_to_vault(tmp_path, "a", "Рев'ю x.py")
    second = save_to_vault(tmp_path, "b", "Рев'ю x.py")
    assert first.parent.name == "Inbox" and first != second and first.read_text(encoding="utf-8") == "a"
    with pytest.raises(ValueError):
        save_to_vault(tmp_path, "c", "t", folder="../outside")


def test_slugify():
    assert slugify("Рев'ю find_user.py?") == "Ревю find_user.py"
