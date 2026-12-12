"""Tests del resolvedor de bibliotecas y metainformación (ADR 0008/0010).

La declaración se lee desde ``config.toml`` (``[[media_library]]``; los
formatos antiguos v1/v2 se convierten al leer) y el entorno:
``FOTO_MEDIA_LIBRARY`` declara **una** biblioteca que se **añade** a las
declaradas, y ``FOTO_LIBRARY`` se lee como valor heredado con un aviso único
(``MediaLibraryResolution.warning``). Los tests inyectan el entorno con el
parámetro ``environment`` o con ``monkeypatch``.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from foto.storage.config import ConfigError, MediaLibrary
from foto.storage.resolver import (
    DEFAULT_MEDIA_LIBRARY_NAME,
    DEFAULT_MEDIA_LIBRARY_TIER,
    ENVIRONMENT_MEDIA_LIBRARY,
    LEGACY_ENVIRONMENT_LIBRARY,
    resolve_media_libraries,
)
from tests.conftest import write_v3_config


def _single(name: str, path: Path, tier: str = "fast") -> tuple[MediaLibrary, ...]:
    return (MediaLibrary(name=name, path=path, tier=tier),)


def test_v1_config_declares_a_single_default_location(tmp_path, monkeypatch):
    monkeypatch.delenv("FOTO_MEDIA_LIBRARY", raising=False)
    monkeypatch.delenv("FOTO_LIBRARY", raising=False)
    from_config = tmp_path / "biblioteca-config"
    config = tmp_path / "config.toml"
    config.write_text(
        f'version = 1\n[library]\npath = "{from_config}"\n',
        encoding="utf-8",
    )

    resolution = resolve_media_libraries(config_path=config)

    assert resolution.media_libraries == _single(
        DEFAULT_MEDIA_LIBRARY_NAME, from_config.resolve(), DEFAULT_MEDIA_LIBRARY_TIER
    )
    assert resolution.warning is None


def test_v2_config_declares_the_list_in_order(tmp_path, monkeypatch):
    """Formato antiguo (v2): la lista se convierte al leer (ADR 0001)."""
    monkeypatch.delenv("FOTO_MEDIA_LIBRARY", raising=False)
    monkeypatch.delenv("FOTO_LIBRARY", raising=False)
    ssd = tmp_path / "ssd"
    usb = tmp_path / "usb"
    config = tmp_path / "config.toml"
    config.write_text(
        "version = 2\n"
        "\n"
        "[[library.locations]]\n"
        'name = "ssd"\n'
        f'path = "{ssd}"\n'
        'tier = "fast"\n'
        "\n"
        "[[library.locations]]\n"
        'name = "usb"\n'
        f'path = "{usb}"\n'
        'tier = "archive"\n',
        encoding="utf-8",
    )

    resolution = resolve_media_libraries(config_path=config)

    assert resolution.media_libraries == (
        MediaLibrary(name="ssd", path=ssd.resolve(), tier="fast"),
        MediaLibrary(name="usb", path=usb.resolve(), tier="archive"),
    )


def test_missing_config_declares_nothing(tmp_path, monkeypatch):
    monkeypatch.delenv("FOTO_MEDIA_LIBRARY", raising=False)
    monkeypatch.delenv("FOTO_LIBRARY", raising=False)

    resolution = resolve_media_libraries(config_path=tmp_path / "ausente.toml")

    assert resolution.media_libraries == ()
    assert resolution.warning is None


def test_v3_config_declares_the_entries_in_order(tmp_path, monkeypatch):
    monkeypatch.delenv("FOTO_MEDIA_LIBRARY", raising=False)
    monkeypatch.delenv("FOTO_LIBRARY", raising=False)
    ssd = tmp_path / "ssd"
    usb = tmp_path / "usb"
    config = write_v3_config(
        tmp_path / "config.toml",
        [
            ("ssd", ssd, "fast"),
            ("usb", usb, "archive"),
        ],
    )

    resolution = resolve_media_libraries(config_path=config)

    assert resolution.media_libraries == (
        MediaLibrary(name="ssd", path=ssd.resolve(), tier="fast"),
        MediaLibrary(name="usb", path=usb.resolve(), tier="archive"),
    )


def test_v2_without_locations_or_path_is_valid_and_empty(tmp_path, monkeypatch):
    monkeypatch.delenv("FOTO_MEDIA_LIBRARY", raising=False)
    monkeypatch.delenv("FOTO_LIBRARY", raising=False)
    config = tmp_path / "config.toml"
    config.write_text("version = 2\n", encoding="utf-8")

    resolution = resolve_media_libraries(config_path=config)

    assert resolution.media_libraries == ()


def test_relative_v1_path_resolves_against_the_config_dir(tmp_path, monkeypatch):
    monkeypatch.delenv("FOTO_MEDIA_LIBRARY", raising=False)
    monkeypatch.delenv("FOTO_LIBRARY", raising=False)
    config = tmp_path / "configs"
    config.mkdir()
    fichero = config / "config.toml"
    fichero.write_text(
        'version = 1\n[library]\npath = "biblioteca-relativa"\n',
        encoding="utf-8",
    )

    resolution = resolve_media_libraries(config_path=fichero)

    assert resolution.media_libraries == _single(
        DEFAULT_MEDIA_LIBRARY_NAME, tmp_path / "configs" / "biblioteca-relativa"
    )


# ----------------------------------------------------------------------
# Entorno: FOTO_MEDIA_LIBRARY declara una biblioteca que se añade
# ----------------------------------------------------------------------


def test_environment_declares_a_library_added_to_the_config_ones(tmp_path):
    """Dos declaradas en config + el entorno → catálogo con tres."""
    ssd = tmp_path / "ssd"
    usb = tmp_path / "usb"
    del_entorno = tmp_path / "entorno"
    del_entorno.mkdir()
    config = write_v3_config(
        tmp_path / "config.toml",
        [
            ("ssd", ssd, "fast"),
            ("usb", usb, "archive"),
        ],
    )

    resolution = resolve_media_libraries(
        config_path=config,
        environment={"FOTO_MEDIA_LIBRARY": str(del_entorno)},
    )

    assert resolution.media_libraries == (
        MediaLibrary(name="ssd", path=ssd.resolve(), tier="fast"),
        MediaLibrary(name="usb", path=usb.resolve(), tier="archive"),
        MediaLibrary(
            name="entorno",
            path=del_entorno.resolve(),
            tier=DEFAULT_MEDIA_LIBRARY_TIER,
        ),
    )
    assert resolution.warning is None


def test_environment_library_with_already_declared_path_adds_nothing(tmp_path):
    """La ruta del entorno ya está declarada: no se añade y no hay aviso."""
    ssd = tmp_path / "ssd"
    ssd.mkdir()
    config = write_v3_config(tmp_path / "config.toml", [("ssd", ssd, "fast")])

    resolution = resolve_media_libraries(
        config_path=config,
        environment={"FOTO_MEDIA_LIBRARY": str(ssd)},
    )

    assert resolution.media_libraries == _single("ssd", ssd.resolve())
    assert resolution.warning is None


def test_environment_library_with_clashing_name_raises(tmp_path):
    """Nombre colisionado: ``ConfigError`` con el mensaje de config."""
    ssd = tmp_path / "raiz" / "ssd"
    ssd.mkdir(parents=True)
    otra = tmp_path / "otro" / "ssd"
    otra.mkdir(parents=True)
    config = write_v3_config(tmp_path / "config.toml", [("ssd", ssd, "fast")])

    with pytest.raises(ConfigError, match="duplicado"):
        resolve_media_libraries(
            config_path=config,
            environment={"FOTO_MEDIA_LIBRARY": str(otra)},
        )


# ----------------------------------------------------------------------
# Lectura heredada de FOTO_LIBRARY (enmienda del ADR 0008, 2026-12-06)
# ----------------------------------------------------------------------


def test_legacy_environment_library_is_read_with_a_warning(tmp_path):
    """Solo ``FOTO_LIBRARY``: se lee con la misma semántica y un aviso."""
    del_entorno = tmp_path / "entorno"
    del_entorno.mkdir()

    resolution = resolve_media_libraries(
        config_path=tmp_path / "ausente.toml",
        environment={"FOTO_LIBRARY": str(del_entorno)},
    )

    assert resolution.media_libraries == _single(
        "entorno", del_entorno.resolve(), DEFAULT_MEDIA_LIBRARY_TIER
    )
    assert resolution.warning is not None
    assert LEGACY_ENVIRONMENT_LIBRARY in resolution.warning
    assert ENVIRONMENT_MEDIA_LIBRARY in resolution.warning


def test_new_environment_wins_over_the_legacy_one_with_a_warning(tmp_path):
    """Las dos variables a la vez: manda la nueva y se avisa de la ignorada."""
    nueva = tmp_path / "nueva"
    heredada = tmp_path / "heredada"
    nueva.mkdir()
    heredada.mkdir()
    config = tmp_path / "ausente.toml"

    resolution = resolve_media_libraries(
        config_path=config,
        environment={
            "FOTO_MEDIA_LIBRARY": str(nueva),
            "FOTO_LIBRARY": str(heredada),
        },
    )

    assert resolution.media_libraries == _single("nueva", nueva.resolve())
    assert resolution.warning is not None
    assert LEGACY_ENVIRONMENT_LIBRARY in resolution.warning
    assert "ignora" in resolution.warning


def test_the_warning_is_a_single_line(tmp_path):
    """El aviso del entorno heredado es una línea única, estilo config."""
    del_entorno = tmp_path / "entorno"
    del_entorno.mkdir()

    resolution = resolve_media_libraries(
        config_path=tmp_path / "ausente.toml",
        environment={"FOTO_LIBRARY": str(del_entorno)},
    )

    assert resolution.warning is not None
    assert "\n" not in resolution.warning


def test_legacy_library_environment_with_declared_path_adds_nothing(tmp_path):
    """``FOTO_LIBRARY`` con una ruta ya declarada: no se añade y no hay aviso."""
    ssd = tmp_path / "ssd"
    ssd.mkdir()
    config = write_v3_config(tmp_path / "config.toml", [("ssd", ssd, "fast")])

    resolution = resolve_media_libraries(
        config_path=config,
        environment={"FOTO_LIBRARY": str(ssd)},
    )

    assert resolution.media_libraries == _single("ssd", ssd.resolve())
    assert resolution.warning is None


def test_invalid_config_propagates_config_error(tmp_path, monkeypatch):
    """Vía de bibliotecas: ``resolve_media_libraries`` rechaza la versión."""
    monkeypatch.delenv("FOTO_MEDIA_LIBRARY", raising=False)
    monkeypatch.delenv("FOTO_LIBRARY", raising=False)
    config = tmp_path / "config.toml"
    config.write_text("version = 99\n", encoding="utf-8")

    with pytest.raises(ConfigError, match="más nueva"):
        resolve_media_libraries(config_path=config)
