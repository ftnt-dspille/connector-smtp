"""Manifest contract: every operation declares an output schema whose shape
matches what the code returns, the package version agrees with pyproject, and
the shipped sources stay ASCII so they load cleanly on the appliance."""

import json
import re
from pathlib import Path

from smtp_ng.models import SendResult

ROOT = Path(__file__).resolve().parents[1]
PKG = ROOT / "smtp_ng"
INFO = json.loads((PKG / "info.json").read_text(encoding="utf-8"))
OPS = {op["operation"]: op for op in INFO["operations"]}
SEND_OPS = ("send_email_new", "send_email", "send_richtext_email")
READ_OPS = ("get_users", "get_teams", "get_email_templates")


def _shape(value):
    """Structure only: dict keys recurse, lists collapse to a marker, scalars to a type name."""
    if isinstance(value, dict):
        return {k: _shape(v) for k, v in value.items()}
    if isinstance(value, list):
        return "list"
    return type(value).__name__


def test_every_operation_declares_an_output_schema():
    for name, op in OPS.items():
        assert op.get("output_schema"), f"{name} has no output_schema"


def test_send_output_schema_matches_send_result_shape():
    expected = _shape(SendResult(message_id="<id>").as_output())
    for name in SEND_OPS:
        assert _shape(OPS[name]["output_schema"]) == expected, name


def test_read_operations_declare_a_list_schema():
    for name in READ_OPS:
        assert isinstance(OPS[name]["output_schema"], list) and len(OPS[name]["output_schema"]) == 1, name


def test_info_version_matches_pyproject():
    pyproject = (ROOT / "pyproject.toml").read_text(encoding="utf-8")
    assert re.search(rf'^version = "{re.escape(INFO["version"])}"$', pyproject, re.M)


def test_shipped_sources_are_ascii():
    for path in list(PKG.glob("*.py")) + [PKG / "info.json", PKG / "requirements.txt"]:
        path.read_bytes().decode("ascii")  # raises if a non-ASCII character slipped in
