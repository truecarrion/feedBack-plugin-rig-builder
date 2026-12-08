from __future__ import annotations

import importlib.util
import tempfile
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def _routes_module():
    spec = importlib.util.spec_from_file_location(
        "rig_builder_routes_for_bundled_test", ROOT / "routes.py")
    assert spec and spec.loader
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_resolve_bundled_vst_prefers_plugin_dir():
    routes = _routes_module()
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        # Dev checkout: the file lives under _plugin_dir/vst/...
        plugin_dir = tmp / "plugin"
        (plugin_dir / "vst" / "pedals").mkdir(parents=True)
        bundled_file = plugin_dir / "vst" / "pedals" / "CH-2.vst3"
        bundled_file.write_text("x")
        routes._plugin_dir = plugin_dir
        routes._config_dir = None
        assert routes._resolve_bundled_vst("vst/pedals/CH-2.vst3") == bundled_file


def test_resolve_bundled_vst_falls_back_to_downloaded_root():
    routes = _routes_module()
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        # Packaged build: _plugin_dir/vst is stripped (no file there), and the
        # pack is downloaded into _config_dir/nam_rig_builder/vst/pedals/...
        plugin_dir = tmp / "plugin"
        plugin_dir.mkdir()
        config_dir = tmp / "config"
        downloaded = config_dir / "nam_rig_builder" / "vst" / "pedals"
        downloaded.mkdir(parents=True)
        downloaded_file = downloaded / "CH-2.vst3"
        downloaded_file.write_text("x")
        routes._plugin_dir = plugin_dir
        routes._config_dir = config_dir
        # The leading "vst/" is stripped before joining the downloaded root.
        assert routes._resolve_bundled_vst("vst/pedals/CH-2.vst3") == downloaded_file


def test_resolve_bundled_vst_none_when_missing_everywhere():
    routes = _routes_module()
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        routes._plugin_dir = tmp / "plugin"
        (tmp / "plugin").mkdir()
        routes._config_dir = tmp / "config"
        (tmp / "config").mkdir()
        assert routes._resolve_bundled_vst("vst/pedals/CH-2.vst3") is None
        assert routes._resolve_bundled_vst("") is None


def test_is_bundled_vst_path():
    routes = _routes_module()
    with tempfile.TemporaryDirectory() as tmp:
        tmp = Path(tmp)
        plugin_dir = tmp / "plugin"
        (plugin_dir / "vst" / "pedals").mkdir(parents=True)
        config_dir = tmp / "config"
        downloaded = config_dir / "nam_rig_builder" / "vst" / "pedals"
        downloaded.mkdir(parents=True)
        routes._plugin_dir = plugin_dir
        routes._config_dir = config_dir
        # Under the read-only bundled root.
        assert routes._is_bundled_vst_path(str(plugin_dir / "vst" / "pedals" / "A.vst3")) is True
        # Under the writable downloaded root (packaged builds).
        assert routes._is_bundled_vst_path(str(downloaded / "B.vst3")) is True
        # An external / user-installed VST.
        assert routes._is_bundled_vst_path("/elsewhere/C.vst3") is False
        # Empty.
        assert routes._is_bundled_vst_path("") is False
