from __future__ import annotations

import importlib.util
import sqlite3
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def _routes_module():
    spec = importlib.util.spec_from_file_location("rig_builder_routes_for_gate_test", ROOT / "routes.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def _make_conn() -> sqlite3.Connection:
    conn = sqlite3.connect(":memory:")
    conn.execute(
        "CREATE TABLE presets (id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT UNIQUE, "
        "model_file TEXT, ir_file TEXT, input_gain REAL, output_gain REAL, "
        "gate_threshold REAL, gate_enabled INTEGER NOT NULL DEFAULT 0, "
        "gate_release REAL NOT NULL DEFAULT 100.0, gate_depth REAL NOT NULL DEFAULT -60.0, "
        "settings_json TEXT)"
    )
    conn.execute(
        "CREATE TABLE preset_pieces (id INTEGER PRIMARY KEY AUTOINCREMENT, preset_id INTEGER, "
        "slot_order INTEGER, slot TEXT, rs_gear_type TEXT, kind TEXT, file TEXT, "
        "params_json TEXT DEFAULT '{}', tone3000_id INTEGER, assigned_mode TEXT, "
        "bypassed INTEGER DEFAULT 0, vst_path TEXT, vst_format TEXT, vst_state TEXT)"
    )
    return conn


def _insert_preset(conn, routes, *, name, gate, pieces):
    ge, gt, gr, gd = gate
    conn.execute(
        "INSERT INTO presets (name, input_gain, output_gain, gate_threshold, "
        "gate_enabled, gate_release, gate_depth) VALUES (?, 0.9, 1.1, ?, ?, ?, ?)",
        (name, gt, ge, gr, gd),
    )
    pid = conn.execute("SELECT id FROM presets WHERE name = ?", (name,)).fetchone()[0]
    for i, (gear, kind, file, bypassed) in enumerate(pieces):
        conn.execute(
            "INSERT INTO preset_pieces (preset_id, slot_order, slot, rs_gear_type, kind, "
            "file, bypassed) VALUES (?, ?, 'amp', ?, ?, ?, ?)",
            (pid, i, gear, kind, file, bypassed),
        )
    return pid


def test_preset_gate_returns_configured_gate_as_is():
    routes = _routes_module()
    conn = _make_conn()
    routes._conn = conn
    routes._load_settings = lambda: {}
    # A user-configured gate (enabled, custom threshold) is returned verbatim —
    # the high-gain auto-gate must not override an explicit choice.
    pid = _insert_preset(
        conn, routes, name="configured",
        gate=(1, -50.0, 120.0, -60.0),
        pieces=[("Amp_DS1", "nam", "amps/distortion.nam", 0)],
    )
    assert routes._preset_gate(pid) == {
        "enabled": True, "threshold": -50.0, "release": 120.0, "depth": -60.0,
    }


def test_preset_gate_auto_enables_for_high_gain_untouched():
    routes = _routes_module()
    conn = _make_conn()
    routes._conn = conn
    routes._load_settings = lambda: {}
    # Stored gate is exactly the untouched default AND the chain carries an
    # active high-gain stage → the auto-gate is supplied.
    pid = _insert_preset(
        conn, routes, name="high_gain",
        gate=(0, -60.0, 100.0, -60.0),
        pieces=[("Amp_DS1", "nam", "amps/distortion.nam", 0)],
    )
    assert routes._preset_gate(pid) == {
        "enabled": True, "threshold": -55.0, "release": 150.0, "depth": -60.0,
    }


def test_preset_gate_off_for_clean_untouched_chain():
    routes = _routes_module()
    conn = _make_conn()
    routes._conn = conn
    routes._load_settings = lambda: {}
    # Untouched gate but no high-gain gear → stays at the default (gate off).
    pid = _insert_preset(
        conn, routes, name="clean",
        gate=(0, -60.0, 100.0, -60.0),
        pieces=[("Amp_Clean", "nam", "amps/clean.nam", 0)],
    )
    assert routes._preset_gate(pid) == {
        "enabled": False, "threshold": -60.0, "release": 100.0, "depth": -60.0,
    }


def test_preset_gate_default_for_missing_preset():
    routes = _routes_module()
    conn = _make_conn()
    routes._conn = conn
    routes._load_settings = lambda: {}
    assert routes._preset_gate(None) == {
        "enabled": False, "threshold": -60.0, "release": 100.0, "depth": -60.0,
    }
    assert routes._preset_gate(9999) == {
        "enabled": False, "threshold": -60.0, "release": 100.0, "depth": -60.0,
    }
