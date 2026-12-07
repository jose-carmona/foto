"""Tests de la persistencia global conservadora y validada (C01, C02, C06).

Formato vigente: ``[[media_library]]`` en ``version = 3`` (ADR 0001), con
conversión de los formatos antiguos (v1 y v2) al leer y reescritura del
bloque de declaración al guardar.
"""

from __future__ import annotations

from pathlib import Path

import pytest

from foto.storage.config import (
    AppConfig,
    ConfigError,
    MediaLibrary,
    load_config,
    save_config,
)


def _config(tmp_path, name: str = "config.toml") -> AppConfig:
    return AppConfig(config_path=tmp_path / name)


def _with_entries(config: AppConfig, *media_libraries: MediaLibrary) -> AppConfig:
    from dataclasses import replace

    return replace(config, media_libraries=tuple(media_libraries))


# ----------------------------------------------------------------------
# Fichero nuevo: plantilla canónica (v3, ADR 0001)
# ----------------------------------------------------------------------
def test_save_config_creates_the_canonical_v3_template(tmp_path):
    config = _config(tmp_path, "nuevo.toml")

    save_config(config)

    text = config.config_path.read_text(encoding="utf-8")
    assert text == (
        "version = 3\n"
        "\n"
        "# [[media_library]]\n"
        '# name = "principal"\n'
        '# path = "/ruta/a/biblioteca"\n'
        '# tier = "fast"\n'
    )
    loaded = load_config(config.config_path)
    assert loaded.version == 3
    assert loaded.media_libraries == ()
    assert loaded.legacy_warning is None


def test_load_config_missing_file_returns_defaults(tmp_path):
    config = load_config(tmp_path / "-inexistente-.toml")

    assert config.version == 1
    assert config.media_libraries == ()
    assert config.legacy_warning is None
    assert config.metadata_path is None


# ----------------------------------------------------------------------
# Reescritura del bloque de declaración (C01): el resto queda byte a byte
# ----------------------------------------------------------------------
def test_save_rewrites_a_v1_declaration_and_preserves_the_rest(tmp_path):
    config = _config(tmp_path)
    new_path = tmp_path / "nueva-biblioteca"
    config.config_path.write_text(
        "# Mi configuración personal\n"
        "version = 1\n"
        "\n"
        "[library]\n"
        'path = "/vieja/biblioteca"\n'
        "\n"
        "# Sección desconocida para la app\n"
        "[misc]\n"
        'color = "azul"\n'
        'display = "grande"\n',
        encoding="utf-8",
    )

    save_config(
        _with_entries(config, MediaLibrary("default", new_path, "fast"))
    )

    text = config.config_path.read_text(encoding="utf-8")
    assert text == (
        "# Mi configuración personal\n"
        "version = 3\n"
        "\n"
        "[[media_library]]\n"
        'name = "default"\n'
        f'path = "{new_path}"\n'
        'tier = "fast"\n'
        "\n"
        "# Sección desconocida para la app\n"
        "[misc]\n"
        'color = "azul"\n'
        'display = "grande"\n'
    )
    loaded = load_config(config.config_path)
    assert loaded.media_libraries == (
        MediaLibrary(name="default", path=new_path.resolve(), tier="fast"),
    )
    assert loaded.legacy_warning is None


def test_save_rewrites_a_v2_list_to_v3_and_preserves_the_rest(tmp_path):
    config = _config(tmp_path)
    config.config_path.write_text(
        "# Config v2 editada a mano\n"
        "version = 2\n"
        "\n"
        "[[library.locations]]\n"
        'name = "ssd"\n'
        'path = "/ssd"\n'
        'tier = "fast"\n'
        "\n"
        "# nota del usuario\n"
        "[misc]\n"
        'color = "rojo"\n',
        encoding="utf-8",
    )
    usb = tmp_path / "usb"

    save_config(
        _with_entries(config, MediaLibrary("ssd", tmp_path / "ssd", "fast"), MediaLibrary("usb", usb, "archive"))
    )

    text = config.config_path.read_text(encoding="utf-8")
    assert text == (
        "# Config v2 editada a mano\n"
        "version = 3\n"
        "\n"
        "[[media_library]]\n"
        'name = "ssd"\n'
        f'path = "{tmp_path / "ssd"}"\n'
        'tier = "fast"\n'
        "\n"
        "[[media_library]]\n"
        'name = "usb"\n'
        f'path = "{usb}"\n'
        'tier = "archive"\n'
        "\n"
        "# nota del usuario\n"
        "[misc]\n"
        'color = "rojo"\n'
    )
    loaded = load_config(config.config_path)
    assert loaded.version == 3
    assert loaded.legacy_warning is None


def test_save_is_idempotent(tmp_path):
    root = tmp_path / "biblioteca"
    config = _with_entries(_config(tmp_path), MediaLibrary("default", root, "fast"))

    save_config(config)
    first = config.config_path.read_text(encoding="utf-8")

    save_config(config)
    second = config.config_path.read_text(encoding="utf-8")

    assert first == second
    loaded = load_config(config.config_path)
    assert loaded.media_libraries == (MediaLibrary(name="default", path=root.resolve(), tier="fast"),)


def test_save_rewrites_file_without_duplicating_entries(tmp_path):
    root = tmp_path / "biblioteca"
    config = _with_entries(_config(tmp_path), MediaLibrary("default", root, "fast"))

    save_config(config)
    save_config(config)

    text = config.config_path.read_text(encoding="utf-8")
    assert text.count("[[media_library]]") == 1
    assert text.count("path =") == 1


def test_save_appends_the_declaration_block_when_missing(tmp_path):
    config = _config(tmp_path)
    config.config_path.write_text(
        "version = 1\n\n[preferencias]\ntema = 'oscuro'\n",
        encoding="utf-8",
    )
    root = tmp_path / "biblioteca"

    save_config(_with_entries(config, MediaLibrary("default", root, "fast")))

    text = config.config_path.read_text(encoding="utf-8")
    assert text == (
        "version = 3\n"
        "\n"
        "[preferencias]\n"
        "tema = 'oscuro'\n"
        "\n"
        "[[media_library]]\n"
        'name = "default"\n'
        f'path = "{root}"\n'
        'tier = "fast"\n'
    )
    loaded = load_config(config.config_path)
    assert loaded.media_libraries[0].path == root.resolve()


def test_save_keeps_a_file_without_entries_to_write_intact(tmp_path):
    config = _config(tmp_path)
    original = (
        "# Config v2 editada a mano\n"
        "version = 2\n"
        "\n"
        "[[library.locations]]\n"
        'name = "ssd"\n'
        'path = "/ssd"\n'
        'tier = "fast"\n'
    )
    config.config_path.write_text(original, encoding="utf-8")

    save_config(_config(tmp_path))

    assert config.config_path.read_text(encoding="utf-8") == original


def test_save_rejects_future_version_instead_of_overwriting(tmp_path):
    config = _config(tmp_path)
    config.config_path.write_text(
        "version = 99\n\n[library]\npath = \"/biblioteca\"\n",
        encoding="utf-8",
    )

    with pytest.raises(ConfigError, match="más nueva"):
        save_config(_with_entries(config, MediaLibrary("default", tmp_path / "otra", "fast")))

    assert "version = 99" in config.config_path.read_text(encoding="utf-8")


def test_save_rejects_broken_toml_instead_of_rewriting(tmp_path):
    config = _config(tmp_path)
    config.config_path.write_text("version = [", encoding="utf-8")

    with pytest.raises(ConfigError, match="No se pudo leer"):
        save_config(_with_entries(config, MediaLibrary("default", tmp_path / "biblioteca", "fast")))

    assert config.config_path.read_text(encoding="utf-8") == "version = ["


# ----------------------------------------------------------------------
# Validación al cargar
# ----------------------------------------------------------------------
def test_load_rejects_boolean_version(tmp_path):
    config = _config(tmp_path)
    config.config_path.write_text("version = true\n", encoding="utf-8")

    with pytest.raises(ConfigError, match="entero"):
        load_config(config.config_path)


def test_load_rejects_non_positive_version(tmp_path):
    config = _config(tmp_path)
    config.config_path.write_text("version = 0\n", encoding="utf-8")

    with pytest.raises(ConfigError, match="no es válida"):
        load_config(config.config_path)


def test_load_rejects_legacy_library_not_a_table(tmp_path):
    config = _config(tmp_path)
    config.config_path.write_text("version = 1\nlibrary = 5\n", encoding="utf-8")

    with pytest.raises(ConfigError, match="tabla TOML"):
        load_config(config.config_path)


def test_load_rejects_legacy_path_not_a_string(tmp_path):
    config = _config(tmp_path)
    config.config_path.write_text(
        "version = 1\n\n[library]\npath = 7\n",
        encoding="utf-8",
    )

    with pytest.raises(ConfigError, match="debe ser texto"):
        load_config(config.config_path)


def test_load_rejects_broken_toml(tmp_path):
    config = _config(tmp_path)
    config.config_path.write_text("version = [", encoding="utf-8")

    with pytest.raises(ConfigError, match="No se pudo leer"):
        load_config(config.config_path)


# ----------------------------------------------------------------------
# Escapes y rutas redondeas (v3)
# ----------------------------------------------------------------------
def test_write_path_round_trip(tmp_path):
    cases = [
        tmp_path / 'con comillas " y espacios',
        tmp_path / "con backslash \\ raro",
        tmp_path / "unicode – áéíø 你好",
        tmp_path / "control\x01carácter",
    ]

    for media_library in cases:
        config = _with_entries(
            _config(tmp_path, "roundtrip.toml"),
            MediaLibrary("default", media_library, "fast"),
        )
        save_config(config)
        loaded = load_config(config.config_path)
        assert loaded.media_libraries[0].path == media_library.resolve()


def test_control_characters_are_escaped_in_output(tmp_path):
    media_library = tmp_path / "con\tsalto"
    config = _with_entries(
        _config(tmp_path, "escapes.toml"), MediaLibrary("default", media_library, "fast")
    )

    save_config(config)

    text = config.config_path.read_text(encoding="utf-8")
    assert "\\t" in text
    assert 'path = "' in text


# ----------------------------------------------------------------------
# [metadata] (ADR 0008): sección opt-in que save_config nunca toca
# ----------------------------------------------------------------------
def test_load_config_reads_metadata_section_absolute(tmp_path):
    metadata = tmp_path / "metainfo"
    config = _config(tmp_path)
    config.config_path.write_text(
        f'version = 1\n\n[metadata]\npath = "{metadata}"\n',
        encoding="utf-8",
    )

    loaded = load_config(config.config_path)

    assert loaded.metadata_path == metadata.resolve()
    assert loaded.media_libraries == ()
    assert loaded.legacy_warning is None


def test_metadata_relative_path_resolves_against_config_dir(tmp_path):
    config = _config(tmp_path)
    config.config_path.write_text(
        'version = 1\n\n[metadata]\npath = "metainfo/externa"\n',
        encoding="utf-8",
    )

    loaded = load_config(config.config_path)

    assert loaded.metadata_path == (tmp_path / "metainfo" / "externa").resolve()


def test_metadata_path_supports_home_expansion(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    config = _config(tmp_path)
    config.config_path.write_text(
        'version = 1\n\n[metadata]\npath = "~/Fotos/externa.foto"\n',
        encoding="utf-8",
    )

    loaded = load_config(config.config_path)

    assert loaded.metadata_path == tmp_path / "Fotos" / "externa.foto"


def test_load_rejects_metadata_not_a_string(tmp_path):
    config = _config(tmp_path)
    config.config_path.write_text(
        "version = 1\n\n[metadata]\npath = 7\n",
        encoding="utf-8",
    )

    with pytest.raises(ConfigError, match="debe ser texto"):
        load_config(config.config_path)


def test_load_rejects_blank_metadata_path(tmp_path):
    config = _config(tmp_path)
    config.config_path.write_text(
        'version = 1\n\n[metadata]\npath = "   "\n',
        encoding="utf-8",
    )

    with pytest.raises(ConfigError, match="no puede estar vacío"):
        load_config(config.config_path)


def test_load_rejects_metadata_not_a_table(tmp_path):
    config = _config(tmp_path)
    config.config_path.write_text("version = 1\nmetadata = 5\n", encoding="utf-8")

    with pytest.raises(ConfigError, match="tabla TOML"):
        load_config(config.config_path)


def test_save_preserves_metadata_section_byte_for_byte(tmp_path):
    metadata_block = (
        "[metadata]\n"
        "# Solo hace falta si la metainformación no va dentro de la biblioteca.\n"
        'path = "~/Fotos/externa.foto"  # disco externo\n'
    )
    config = _config(tmp_path)
    config.config_path.write_text(
        "# Mi configuración personal\n"
        "version = 1\n"
        "\n"
        "[library]\n"
        'path = "/vieja/biblioteca"\n'
        "\n"
        + metadata_block,
        encoding="utf-8",
    )

    save_config(_with_entries(config, MediaLibrary("default", tmp_path / "nueva-biblioteca", "fast")))

    text = config.config_path.read_text(encoding="utf-8")
    assert metadata_block in text
    assert 'path = "/vieja/biblioteca"' not in text
    loaded = load_config(config.config_path)
    assert loaded.metadata_path == Path("~/Fotos/externa.foto").expanduser()


def test_canonical_file_has_no_metadata_section(tmp_path):
    config = _config(tmp_path, "nuevo.toml")

    save_config(_with_entries(config, MediaLibrary("default", tmp_path / "biblioteca", "fast")))

    text = config.config_path.read_text(encoding="utf-8")
    assert "[metadata]" not in text


# ----------------------------------------------------------------------
# Lectura de los formatos antiguos (v1/v2, ADR 0001): conversión y aviso
# ----------------------------------------------------------------------
def _write_v2(path: Path, body: str) -> Path:
    path.write_text(f"version = 2\n\n{body}", encoding="utf-8")
    return path


def test_load_v2_converts_the_list_and_warns(tmp_path):
    ssd = tmp_path / "ssd"
    usb = tmp_path / "usb"
    config = _config(tmp_path)
    _write_v2(
        config.config_path,
        f'[[library.locations]]\nname = "ssd"\npath = "{ssd}"\ntier = "fast"\n'
        f'\n[[library.locations]]\nname = "usb"\npath = "{usb}"\ntier = "archive"\n',
    )

    loaded = load_config(config.config_path)

    assert loaded.version == 2
    assert loaded.media_libraries == (
        MediaLibrary(name="ssd", path=ssd.resolve(), tier="fast"),
        MediaLibrary(name="usb", path=usb.resolve(), tier="archive"),
    )
    assert loaded.legacy_warning == (
        "La configuración usa el formato antiguo (version = 2). Se ha leído "
        "y se reescribirá a 'version = 3' ('[[media_library]]') en el "
        "próximo guardado."
    )


def test_load_v1_converts_to_the_default_entry_and_warns(tmp_path):
    from_config = tmp_path / "cfg"
    config = _config(tmp_path)
    config.config_path.write_text(
        f'version = 1\n\n[library]\npath = "{from_config}"\n',
        encoding="utf-8",
    )

    loaded = load_config(config.config_path)

    assert loaded.media_libraries == (
        MediaLibrary(
            name="default",
            path=from_config.resolve(),
            tier="fast",
        ),
    )
    assert loaded.legacy_warning == (
        "La configuración usa el formato antiguo (version = 1). Se ha leído "
        "y se reescribirá a 'version = 3' ('[[media_library]]') en el "
        "próximo guardado."
    )


def test_load_v1_without_path_declares_nothing_and_does_not_warn(tmp_path):
    config = _config(tmp_path)
    config.config_path.write_text("version = 1\n\n[library]\n", encoding="utf-8")

    loaded = load_config(config.config_path)

    assert loaded.media_libraries == ()
    assert loaded.legacy_warning is None


def test_load_v2_without_locations_or_path_is_valid_and_empty(tmp_path):
    config = _config(tmp_path)
    _write_v2(config.config_path, '[geocoding]\nlanguage = "es"\n')

    loaded = load_config(config.config_path)

    assert loaded.version == 2
    assert loaded.media_libraries == ()
    assert loaded.legacy_warning is None


def test_load_v2_rejects_the_bare_path_form(tmp_path):
    config = _config(tmp_path)
    _write_v2(config.config_path, '[library]\npath = "/biblioteca"\n')

    with pytest.raises(ConfigError, match="suelto no es válido"):
        load_config(config.config_path)


def test_load_v2_rejects_the_bare_path_form_even_with_the_list(tmp_path):
    config = _config(tmp_path)
    _write_v2(
        config.config_path,
        '[library]\npath = "/biblioteca"\n\n[[library.locations]]\n'
        'name = "ssd"\npath = "/otra"\ntier = "fast"\n',
    )

    with pytest.raises(ConfigError, match="no puede convivir"):
        load_config(config.config_path)


def test_load_v1_rejects_the_legacy_list_and_suggests_v2(tmp_path):
    config = _config(tmp_path)
    config.config_path.write_text(
        'version = 1\n\n[[library.locations]]\nname = "ssd"\n'
        'path = "/ssd"\ntier = "fast"\n',
        encoding="utf-8",
    )

    with pytest.raises(ConfigError, match="version = 2"):
        load_config(config.config_path)


def test_load_rejects_duplicated_names(tmp_path):
    config = _config(tmp_path)
    _write_v2(
        config.config_path,
        '[[library.locations]]\nname = "ssd"\npath = "/uno"\ntier = "fast"\n'
        '\n[[library.locations]]\nname = "ssd"\npath = "/dos"\ntier = "fast"\n',
    )

    with pytest.raises(ConfigError, match="duplicado"):
        load_config(config.config_path)


def test_load_rejects_duplicated_expanded_paths(tmp_path):
    shared = tmp_path / "mismo"
    config = _config(tmp_path)
    _write_v2(
        config.config_path,
        f'[[library.locations]]\nname = "ssd"\npath = "{shared}"\ntier = "fast"\n'
        f'\n[[library.locations]]\nname = "otro"\npath = "{shared}"\ntier = "archive"\n',
    )

    with pytest.raises(ConfigError, match="rutas deben ser únicas"):
        load_config(config.config_path)


def test_load_rejects_unknown_tier(tmp_path):
    config = _config(tmp_path)
    _write_v2(
        config.config_path,
        '[[library.locations]]\nname = "ssd"\npath = "/ssd"\ntier = "turbo"\n',
    )

    with pytest.raises(ConfigError, match="tier"):
        load_config(config.config_path)


def test_load_rejects_blank_name(tmp_path):
    config = _config(tmp_path)
    _write_v2(
        config.config_path,
        '[[library.locations]]\nname = "  "\npath = "/ssd"\ntier = "fast"\n',
    )

    with pytest.raises(ConfigError, match="no vacío"):
        load_config(config.config_path)


def test_load_rejects_uri_scheme_paths(tmp_path):
    config = _config(tmp_path)
    _write_v2(
        config.config_path,
        '[[library.locations]]\nname = "nube"\npath = "s3://cubeta/fotos"\n'
        'tier = "archive"\n',
    )

    with pytest.raises(ConfigError, match="volúmenes remotos"):
        load_config(config.config_path)


def test_legacy_relative_paths_expand_against_the_config_dir(tmp_path):
    config = _config(tmp_path)
    _write_v2(
        config.config_path,
        '[[library.locations]]\nname = "ssd"\npath = "fotos/principal"\n'
        'tier = "fast"\n',
    )

    loaded = load_config(config.config_path)

    assert loaded.media_libraries[0].path == (tmp_path / "fotos" / "principal").resolve()


def test_legacy_paths_support_home_expansion(tmp_path, monkeypatch):
    monkeypatch.setenv("HOME", str(tmp_path))
    config = _config(tmp_path)
    _write_v2(
        config.config_path,
        '[[library.locations]]\nname = "ssd"\npath = "~/Fotos/Principal"\n'
        'tier = "fast"\n',
    )

    loaded = load_config(config.config_path)

    assert loaded.media_libraries[0].path == tmp_path / "Fotos" / "Principal"


# ----------------------------------------------------------------------
# Sintaxis antigua en un fichero v3 y sintaxis nueva fuera de v3
# ----------------------------------------------------------------------
def test_load_v3_rejects_the_legacy_library_section(tmp_path):
    config = _config(tmp_path)
    config.config_path.write_text(
        "version = 3\n\n[library]\npath = \"/biblioteca\"\n",
        encoding="utf-8",
    )

    with pytest.raises(ConfigError, match="sintaxis antigua"):
        load_config(config.config_path)


def test_load_v3_rejects_the_legacy_locations_list(tmp_path):
    config = _config(tmp_path)
    config.config_path.write_text(
        "version = 3\n\n[[library.locations]]\nname = \"ssd\"\n"
        'path = "/ssd"\ntier = "fast"\n',
        encoding="utf-8",
    )

    with pytest.raises(ConfigError, match="sintaxis antigua"):
        load_config(config.config_path)


def test_load_v1_rejects_media_library_entries(tmp_path):
    config = _config(tmp_path)
    config.config_path.write_text(
        "version = 1\n\n[[media_library]]\nname = \"ssd\"\n"
        'path = "/ssd"\ntier = "fast"\n',
        encoding="utf-8",
    )

    with pytest.raises(ConfigError, match="version = 3"):
        load_config(config.config_path)


def test_load_v2_rejects_media_library_entries(tmp_path):
    config = _config(tmp_path)
    _write_v2(
        config.config_path,
        '[[media_library]]\nname = "ssd"\npath = "/ssd"\ntier = "fast"\n',
    )

    with pytest.raises(ConfigError, match="version = 3"):
        load_config(config.config_path)


def test_load_without_version_rejects_media_library_entries(tmp_path):
    config = _config(tmp_path)
    config.config_path.write_text(
        '[[media_library]]\nname = "ssd"\npath = "/ssd"\ntier = "fast"\n',
        encoding="utf-8",
    )

    with pytest.raises(ConfigError, match="version = 3"):
        load_config(config.config_path)


# ----------------------------------------------------------------------
# Lectura del formato vigente (v3)
# ----------------------------------------------------------------------
def test_load_v3_reads_media_library_entries_without_warning(tmp_path):
    ssd = tmp_path / "ssd"
    usb = tmp_path / "usb"
    config = _config(tmp_path)
    config.config_path.write_text(
        f'version = 3\n\n[[media_library]]\nname = "ssd"\npath = "{ssd}"\n'
        'tier = "fast"\n'
        f'\n[[media_library]]\nname = "usb"\npath = "{usb}"\ntier = "archive"\n',
        encoding="utf-8",
    )

    loaded = load_config(config.config_path)

    assert loaded.version == 3
    assert loaded.media_libraries == (
        MediaLibrary(name="ssd", path=ssd.resolve(), tier="fast"),
        MediaLibrary(name="usb", path=usb.resolve(), tier="archive"),
    )
    assert loaded.legacy_warning is None


def test_load_v3_rejects_media_library_not_an_array_of_tables(tmp_path):
    config = _config(tmp_path)
    config.config_path.write_text(
        "version = 3\nmedia_library = 5\n",
        encoding="utf-8",
    )

    with pytest.raises(ConfigError, match="array de tablas"):
        load_config(config.config_path)


def test_load_v3_rejects_duplicated_entries(tmp_path):
    config = _config(tmp_path)
    config.config_path.write_text(
        "version = 3\n\n[[media_library]]\nname = \"ssd\"\npath = \"/uno\"\n"
        'tier = "fast"\n\n[[media_library]]\nname = "ssd"\npath = "/dos"\n'
        'tier = "fast"\n',
        encoding="utf-8",
    )

    with pytest.raises(ConfigError, match="duplicado"):
        load_config(config.config_path)


def test_load_v3_rejects_uri_scheme_paths(tmp_path):
    config = _config(tmp_path)
    config.config_path.write_text(
        "version = 3\n\n[[media_library]]\nname = \"nube\"\n"
        'path = "s3://cubeta/fotos"\ntier = "archive"\n',
        encoding="utf-8",
    )

    with pytest.raises(ConfigError, match="volúmenes remotos"):
        load_config(config.config_path)


def test_load_v3_rejects_unknown_tier(tmp_path):
    config = _config(tmp_path)
    config.config_path.write_text(
        "version = 3\n\n[[media_library]]\nname = \"ssd\"\npath = \"/ssd\"\n"
        'tier = "turbo"\n',
        encoding="utf-8",
    )

    with pytest.raises(ConfigError, match="tier"):
        load_config(config.config_path)
