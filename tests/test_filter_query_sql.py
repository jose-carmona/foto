"""Compilación SQL del filtro: terms, precedencia, acentos e inyección (Fase B).

Tests puros, sin ``QApplication`` y sin importar PySide6: solo el AST de
``core.filter_query`` y el compilador de ``storage.filter_sql`` (D2, D6, D7).
"""

from __future__ import annotations

import hashlib

from foto.core.filter_query import And, Or, TagTerm, parse_filter
from foto.storage.filter_sql import compile_filter, fold_sql
from foto.storage.tags import ACCENT_FOLD_TABLE


def test_compile_tag_term_uses_visible_statuses_and_hash() -> None:
    """El término se liga, corre por hash y cuenta solo estados visibles (D4)."""
    fragment, parameters = compile_filter(parse_filter("#fav"))
    assert fragment.startswith("AND (EXISTS (")
    assert "pt.media_hash = p.hash" in fragment
    assert "pt.status IN ('confirmed', 'suggested')" in fragment
    assert "rejected" not in fragment
    assert "t.kind = 'system'" not in fragment
    assert fragment.count("?") == 1
    assert parameters == ["fav"]


def test_compile_and_or_keeps_parser_precedence() -> None:
    """``#david, #eva #fav`` compila con OR fuera y AND dentro (D1)."""
    fragment, parameters = compile_filter(parse_filter("#david, #eva #fav"))
    expected, _ = compile_filter(
        Or(TagTerm("david"), And(TagTerm("eva"), TagTerm("fav")))
    )
    assert fragment == expected
    assert ") OR ((" in fragment
    assert ") AND (" in fragment
    assert fragment.count("?") == len(parameters) == 3
    assert parameters == ["david", "eva", "fav"]


def test_compile_location_folds_accents() -> None:
    """``@malaga`` genera los ``REPLACE`` sobre ``place_*``, sin red (D5/D6)."""
    fragment, parameters = compile_filter(parse_filter("@malaga"))
    upper_fragment, upper_parameters = compile_filter(parse_filter("@Málaga"))
    caps_fragment, caps_parameters = compile_filter(parse_filter("@MALAGA"))
    assert fragment == upper_fragment == caps_fragment
    assert parameters == upper_parameters == caps_parameters

    assert "REPLACE(" in fragment
    for column in (
        "place_city",
        "place_municipality",
        "place_state",
        "place_country",
        "place_display_name",
        "place_address_json",
    ):
        assert f"LOWER(p.{column})" in fragment
    assert "LIKE ? ESCAPE '\\'" in fragment
    assert set(parameters) == {"%malaga%"}
    assert "http" not in fragment
    assert "nominatim" not in fragment.lower()


def test_compile_location_matches_percent_baseline() -> None:
    """La SQL de `@madrid` es byte a byte la del baseline congelado con `%`."""
    fragment, parameters = compile_filter(parse_filter("@madrid"))
    assert len(fragment) == 2828
    assert (
        hashlib.sha256(fragment.encode()).hexdigest()
        == "83789ea78e78cd2f0ffa5b48e461621152bd07567c6558b70064afc12a1979b8"
    )
    assert parameters == ["%madrid%"] * 6


def test_compile_text_escapes_like_wildcards() -> None:
    """``%``, ``_`` y ``\\`` del texto viajan escapados y ligados (D7)."""
    fragment, parameters = compile_filter(parse_filter("/100%_ Memphis/"))
    assert "LIKE ? ESCAPE '\\'" in fragment
    assert parameters
    assert all(value == "%100\\%\\_ memphis%" for value in parameters)

    backslash_fragment, backslash_parameters = compile_filter(parse_filter("/a\\b/"))
    assert "LIKE ? ESCAPE '\\'" in backslash_fragment
    assert all(value == "%a\\\\b%" for value in backslash_parameters)


def test_compile_never_interpolates_user_text() -> None:
    """Comillas, ``;``, ``%`` y ``_`` del usuario no aparecen en el SQL."""
    fragment, parameters = compile_filter(parse_filter("/O'Reilly;%_/"))
    assert "o'reilly" not in fragment
    assert "reilly" not in fragment
    assert ";" not in fragment
    assert "%" not in fragment
    assert parameters
    assert all("o'reilly;" in value for value in parameters)
    assert all("\\%" in value and "\\_" in value for value in parameters)


def test_compile_tag_kind_system_is_restricted() -> None:
    """Con ``tag_kind='system'`` se acota el `EXISTS` a la etiqueta de sistema."""
    system_fragment, system_parameters = compile_filter(
        parse_filter("#fav"), tag_kind="system"
    )
    any_fragment, _ = compile_filter(parse_filter("#fav"))
    assert "t.kind = 'system'" in system_fragment
    assert "t.kind = 'system'" not in any_fragment
    assert system_parameters == ["fav"]


def test_compile_markers_match_parameters() -> None:
    """Un término compuesto liga exactamente un ``?`` por parámetro."""
    fragment, parameters = compile_filter(parse_filter("@madrid /100%/"))
    assert fragment.startswith("AND (")
    assert fragment.endswith(")")
    assert fragment.count("?") == len(parameters)
    assert len(parameters) > 0


def test_fold_sql_uses_the_same_accent_table() -> None:
    """``fold_sql`` genera un ``REPLACE`` por par de ``ACCENT_FOLD_TABLE``."""
    expression = fold_sql("p.place_city")
    assert expression.count("REPLACE(") == len(ACCENT_FOLD_TABLE)
    for codepoint, base in ACCENT_FOLD_TABLE.items():
        assert f",'{chr(codepoint)}','{base}')" in expression
