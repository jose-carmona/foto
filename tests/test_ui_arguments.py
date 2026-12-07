"""Argumentos y resolución de ubicaciones de la UI ``foto`` (ADR 0010, T2.4).

El parseo y la resolución no necesitan una instancia de Qt: se ejercitan los
mismos resolutores que los CLIs. ``load_photos`` con metainformación externa
tampoco (ver ``tests/test_ui_load_photos.py``).
"""

from __future__ import annotations

import pytest

from foto.core.errors import MediaLibraryError
from foto.storage.catalog import Catalog
from foto.storage.config import MediaLibrary
from foto.ui.app import (
    _build_ui_parser,
    _resolve_before_dialog,
    _resolve_metadata_dir,
    load_photos,
)
from tests.conftest import write_image, write_v3_config


@pytest.fixture(scope="module")
def qapp():
    import os

    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    yield app


def _parse(*argv: str):
    return _build_ui_parser().parse_args(list(argv))


class _DummyWindow:
    """Sustituto de ``MainWindow`` para el test del diálogo."""

    def __init__(self, *args, **kwargs):
        pass

    def __getattr__(self, name):
        return lambda *args, **kwargs: None


class _FakeQApplication:
    """Sustituto de ``QApplication``: sin bucle de eventos real."""

    def __init__(self, argv):
        pass

    def setApplicationName(self, name):
        pass

    def setWindowIcon(self, icon):
        pass

    def exec(self):
        return 0

    @staticmethod
    def processEvents():
        pass


class _FakeDialogs:
    """Sustituto de ``QMessageBox``: registra los diálogos modales."""

    def __init__(self):
        self.calls: list[tuple] = []

    def critical(self, parent, title, text):
        self.calls.append((title, text))


def test_first_run_dialogue_persists_the_default_entry_in_v3(
    tmp_path, monkeypatch, qapp
):
    """Sin declaración, el diálogo persiste una única entrada default (v3)."""
    import sys

    from foto.ui import app as app_module

    config_path = tmp_path / "config.toml"
    biblioteca = tmp_path / "biblioteca"
    biblioteca.mkdir()

    dialogs = _FakeDialogs()
    monkeypatch.setattr(sys, "argv", ["foto", "--config", str(config_path)])
    monkeypatch.setattr(app_module, "QApplication", _FakeQApplication)
    monkeypatch.setattr(app_module, "apply_theme", lambda app: None)
    monkeypatch.setattr(
        app_module, "QFileDialog", type(
            "_FD", (), {
                "getExistingDirectory": staticmethod(
                    lambda *a, **k: str(biblioteca)
                )
            },
        )
    )
    monkeypatch.setattr(app_module, "QMessageBox", dialogs)
    monkeypatch.setattr(app_module, "MainWindow", _DummyWindow)
    monkeypatch.setattr(app_module, "_activate_window", lambda *a, **k: None)

    with pytest.raises(SystemExit) as raised:
        app_module.main()

    assert raised.value.code == 0
    assert dialogs.calls == []
    assert config_path.read_text(encoding="utf-8") == (
        "version = 3\n"
        "\n"
        "[[media_library]]\n"
        'name = "default"\n'
        f'path = "{biblioteca}"\n'
        'tier = "fast"\n'
    )
    from foto.storage.config import load_config

    loaded = load_config(config_path)
    assert loaded.media_libraries == (
        MediaLibrary(name="default", path=biblioteca.resolve(), tier="fast"),
    )
    assert loaded.version == 3
    assert loaded.legacy_warning is None


def test_first_run_dialogue_keeps_the_v2_guard(tmp_path, monkeypatch, qapp):
    """Un fichero v2 sin declaración no se toca: guard explícito (ADR 0010)."""
    import sys

    from foto.ui import app as app_module

    config_path = tmp_path / "config.toml"
    config_path.write_text(
        "version = 2\n\n[geocoding]\nlanguage = \"es\"\n", encoding="utf-8"
    )
    before = config_path.read_text(encoding="utf-8")

    dialogs = _FakeDialogs()
    monkeypatch.setattr(sys, "argv", ["foto", "--config", str(config_path)])
    monkeypatch.setattr(app_module, "QApplication", _FakeQApplication)
    monkeypatch.setattr(app_module, "apply_theme", lambda app: None)
    monkeypatch.setattr(app_module, "QMessageBox", dialogs)

    with pytest.raises(SystemExit) as raised:
        app_module.main()

    assert raised.value.code == 1
    assert len(dialogs.calls) == 1
    assert "[[media_library]]" in dialogs.calls[0][1]
    assert config_path.read_text(encoding="utf-8") == before


def test_ui_parser_accepts_the_two_flags(tmp_path):
    args = _parse(
        "--config", str(tmp_path / "config.toml"),
        "--metadata", str(tmp_path / "metainfo"),
    )

    assert args.config == tmp_path / "config.toml"
    assert args.metadata == tmp_path / "metainfo"


def test_ui_parser_rejects_the_retired_library_flag(tmp_path, capsys):
    with pytest.raises(SystemExit) as raised:
        _parse("--library", str(tmp_path / "biblioteca"))

    assert raised.value.code == 2
    assert "unrecognized arguments" in capsys.readouterr().err


def test_ui_parser_defaults_to_none():
    args = _parse()

    assert args.config is None
    assert args.metadata is None


def test_ui_help_documents_the_declaration_and_chains(capsys):
    with pytest.raises(SystemExit) as raised:
        _parse("--help")

    assert raised.value.code == 0
    output = capsys.readouterr().out
    assert "[[media_library]]" in output
    assert "FOTO_MEDIA_LIBRARY" in output
    assert "FOTO_LIBRARY" in output
    assert "--metadata" in output
    assert "FOTO_METADATA" in output
    assert "[metadata].path" in output
    assert "--config" in output


def test_ui_resolves_the_media_libraries_like_the_clis(tmp_path, monkeypatch):
    monkeypatch.delenv("FOTO_MEDIA_LIBRARY", raising=False)
    monkeypatch.delenv("FOTO_LIBRARY", raising=False)
    from_config = tmp_path / "biblioteca-config"
    config = tmp_path / "config.toml"
    config.write_text(
        f'version = 1\n\n[library]\npath = "{from_config}"\n',
        encoding="utf-8",
    )
    args = _parse("--config", str(config))

    config_loaded, media_libraries, _warning = _resolve_before_dialog(args)

    assert media_libraries == (
        MediaLibrary(name="default", path=from_config.resolve(), tier="fast"),
    )
    assert config_loaded.config_path == config.resolve()


def test_ui_resolves_a_v3_declaration(tmp_path, monkeypatch):
    monkeypatch.delenv("FOTO_MEDIA_LIBRARY", raising=False)
    monkeypatch.delenv("FOTO_LIBRARY", raising=False)
    usb = tmp_path / "usb"
    config = write_v3_config(
        tmp_path / "config.toml", [("usb", usb, "archive")]
    )
    args = _parse("--config", str(config))

    _, media_libraries, _warning = _resolve_before_dialog(args)

    assert media_libraries == (MediaLibrary(name="usb", path=usb.resolve(), tier="archive"),)


def test_ui_legacy_environment_library_is_read_with_a_warning(tmp_path, monkeypatch):
    """``FOTO_LIBRARY`` se lee con la biblioteca añadida (enmienda ADR 0008)."""
    monkeypatch.setenv("FOTO_LIBRARY", str(tmp_path / "entorno"))
    # Config aislada: sin ella, la resolución leería el config.toml real del
    # usuario (platformdirs) y taparía el resultado del entorno.
    args = _parse("--config", str(tmp_path / "config.toml"))

    _, media_libraries, warning = _resolve_before_dialog(args)

    assert [media_library.name for media_library in media_libraries] == ["entorno"]
    assert warning is not None
    assert "FOTO_LIBRARY" in warning


def test_ui_metadata_follows_the_same_chain_as_the_clis(tmp_path, monkeypatch):
    monkeypatch.delenv("FOTO_METADATA", raising=False)
    root = tmp_path / "biblioteca"
    root.mkdir()
    from_config = tmp_path / "metainfo-config"
    config = tmp_path / "config.toml"
    config.write_text(
        f'version = 1\n\n[metadata]\npath = "{from_config}"\n',
        encoding="utf-8",
    )
    args = _parse("--config", str(config))

    metadata_dir = _resolve_metadata_dir(
        (MediaLibrary(name="default", path=root, tier="fast"),), args
    )

    assert metadata_dir == from_config.resolve()


def test_ui_metadata_option_beats_the_environment(tmp_path, monkeypatch):
    root = tmp_path / "biblioteca"
    root.mkdir()
    from_option = tmp_path / "metainfo-opcion"
    from_env = tmp_path / "metainfo-entorno"
    monkeypatch.setenv("FOTO_METADATA", str(from_env))
    args = _parse("--metadata", str(from_option))

    metadata_dir = _resolve_metadata_dir(
        (MediaLibrary(name="default", path=root, tier="fast"),), args
    )

    assert metadata_dir == from_option.resolve()


def test_ui_metadata_default_is_derived_from_the_media_library(tmp_path, monkeypatch):
    monkeypatch.delenv("FOTO_METADATA", raising=False)
    root = tmp_path / "biblioteca"
    root.mkdir()
    # Config aislada: sin ella, el nivel 3 del ADR 0008 leería el
    # config.toml real del usuario (platformdirs) y taparía el default.
    args = _parse("--config", str(tmp_path / "config.toml"))

    metadata_dir = _resolve_metadata_dir(
        (MediaLibrary(name="default", path=root, tier="fast"),), args
    )

    assert metadata_dir == root / ".foto"


def test_ui_metadata_invalid_path_raises_explicitly(tmp_path):
    root = tmp_path / "biblioteca"
    root.mkdir()
    not_a_dir = tmp_path / "fichero"
    not_a_dir.write_text("", encoding="utf-8")
    args = _parse("--metadata", str(not_a_dir))

    try:
        _resolve_metadata_dir(
            (MediaLibrary(name="default", path=root, tier="fast"),), args
        )
    except MediaLibraryError as exc:
        assert "no es un directorio" in str(exc)
    else:
        raise AssertionError("se esperaba MediaLibraryError")


def test_ui_load_photos_reads_the_external_metadata_dir(tmp_path, monkeypatch):
    monkeypatch.delenv("FOTO_METADATA", raising=False)
    root = tmp_path / "biblioteca"
    write_image(root / "2026" / "una.jpg", b"externa")
    external = tmp_path / "metainfo-externa"

    external.mkdir()
    declared = (MediaLibrary("default", root, "fast"),)
    catalog = Catalog.open(
        external / "catalog.sqlite", declared_media_libraries=declared
    )
    try:
        media_library_id = catalog.insert_named_media_library(
            name="default", path=root, tier="fast", now="2026-11-13T00:00:00"
        )
        catalog.insert_photo("sha256:" + "a" * 64, ".jpg", "JPEG", "2026-11-13T00:00:00")
        catalog.insert_file(
            media_library_id=media_library_id,
            rel_path="2026/una.jpg",
            media_hash="sha256:" + "a" * 64,
            size=6,
            mtime_ns=1,
            inode=1,
            device=1,
            now="2026-11-13T00:00:00",
        )
        catalog.commit()
    finally:
        catalog.close()

    photos = load_photos(root, external)

    assert len(photos) == 1
    assert photos[0].name == "una.jpg"
    assert not (root / ".foto").exists()
