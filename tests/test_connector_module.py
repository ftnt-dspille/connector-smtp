"""Offline coverage for connector.py itself: the execute() dispatch table.

connector.py is the thin FortiSOAR adapter the appliance loads (it imports
``connectors.core.connector``, which exists only on the box). These tests load
it under an isolated package alias with a stub for that import, and prove the
wiring: a supported operation dispatches to operations.py with the env dict
injected, an unknown operation is refused, and check_health delegates.
"""

from __future__ import annotations

import importlib.util
import sys
import types

import pytest

PKG_ALIAS = "fsr_test_pkg_smtp_ng"


def _install_framework_stub() -> None:
    """A minimal stand-in for FortiSOAR's connectors.core.connector."""
    if "connectors" in sys.modules:
        return
    connectors_pkg = types.ModuleType("connectors")
    connectors_pkg.__path__ = []
    core_pkg = types.ModuleType("connectors.core")
    core_pkg.__path__ = []

    class Connector:  # the base class the appliance provides
        pass

    def get_logger(name):
        import logging

        return logging.getLogger(name)

    core_pkg.Connector = Connector
    core_pkg.get_logger = get_logger
    connector_mod = types.ModuleType("connectors.core.connector")
    connector_mod.Connector = Connector
    connector_mod.get_logger = get_logger
    connectors_pkg.core = core_pkg
    sys.modules["connectors"] = connectors_pkg
    sys.modules["connectors.core"] = core_pkg
    sys.modules["connectors.core.connector"] = connector_mod


def _load_connector_class():
    """Import connector.py + operations.py under one package alias, so
    connector.py's `from .operations import ...` resolves against the real
    operations module (its dispatch table is patched per-test)."""
    import pathlib

    conn_dir = pathlib.Path(__file__).resolve().parent.parent / "smtp_ng"
    for mod_name in list(sys.modules):
        if mod_name == PKG_ALIAS or mod_name.startswith(PKG_ALIAS + "."):
            del sys.modules[mod_name]
    _install_framework_stub()
    pkg = types.ModuleType(PKG_ALIAS)
    pkg.__path__ = [str(conn_dir)]
    sys.modules[PKG_ALIAS] = pkg

    ops_spec = importlib.util.spec_from_file_location(PKG_ALIAS + ".operations", conn_dir / "operations.py")
    ops_mod = importlib.util.module_from_spec(ops_spec)
    sys.modules[PKG_ALIAS + ".operations"] = ops_mod
    ops_spec.loader.exec_module(ops_mod)

    conn_spec = importlib.util.spec_from_file_location(PKG_ALIAS + ".connector", conn_dir / "connector.py")
    conn_mod = importlib.util.module_from_spec(conn_spec)
    sys.modules[PKG_ALIAS + ".connector"] = conn_mod
    conn_spec.loader.exec_module(conn_mod)
    return conn_mod, ops_mod


def test_execute_dispatches_to_the_named_operation(monkeypatch):
    conn_mod, ops_mod = _load_connector_class()
    calls = []

    def fake_op(config, params):
        calls.append((config, params))
        return {"routed": True}

    monkeypatch.setitem(conn_mod.OPERATIONS, "get_users", fake_op)
    connector = conn_mod.SMTP()
    assert connector.execute({"host": "h"}, "get_users", {"x": 1}) == {"routed": True}
    # the adapter passes the params through with the run's env dict injected
    assert calls == [({"host": "h"}, {"x": 1, "env": {}})]


def test_execute_keeps_an_env_the_caller_already_set(monkeypatch):
    conn_mod, ops_mod = _load_connector_class()

    def fake_op(config, params):
        return params["env"]

    monkeypatch.setitem(conn_mod.OPERATIONS, "get_users", fake_op)
    connector = conn_mod.SMTP()
    assert connector.execute({}, "get_users", {}, env={"k": "v"}) == {"k": "v"}


def test_execute_rejects_unknown_operation():
    conn_mod, _ = _load_connector_class()
    connector = conn_mod.SMTP()
    with pytest.raises(ValueError, match="Unsupported operation"):
        connector.execute({}, "not_an_operation", {})


def test_check_health_delegates_to_operations():
    conn_mod, ops_mod = _load_connector_class()
    seen = []

    def fake_check(config, params=None):
        seen.append(config)
        return True

    conn_mod.check_health = fake_check
    connector = conn_mod.SMTP()
    assert connector.check_health({"host": "h"}) is True
    assert seen == [{"host": "h"}]
    # and the module still wires the real implementation
    assert ops_mod.check_health is not None


def test_operations_table_matches_the_manifest():
    """Every operation info.json declares is dispatched by connector.py."""
    conn_mod, _ = _load_connector_class()
    import json
    import pathlib

    info = json.loads((pathlib.Path(__file__).resolve().parent.parent / "smtp_ng" / "info.json").read_text())
    declared = {o["operation"] for o in info["operations"]}
    assert declared == set(conn_mod.OPERATIONS)
