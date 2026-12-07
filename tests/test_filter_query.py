"""Tests puros de la gramática de consultas ``filter`` (Fase A, sin Qt)."""

from __future__ import annotations

import inspect
from dataclasses import FrozenInstanceError

import pytest

from foto.core.filter_query import (
    And,
    FilterSyntaxError,
    LocationTerm,
    Or,
    TagTerm,
    TextTerm,
    parse_filter,
)
from foto.storage.tags import normalize_filter_term, normalize_tag_name


def test_parse_filter_precedence_and_associativity():
    assert parse_filter("#david, #eva #fav") == Or(
        TagTerm("david"), And(TagTerm("eva"), TagTerm("fav"))
    )
    assert parse_filter("#a #b #c") == And(
        And(TagTerm("a"), TagTerm("b")), TagTerm("c")
    )
    assert parse_filter("#a, #b, #c") == Or(
        Or(TagTerm("a"), TagTerm("b")), TagTerm("c")
    )


def test_parse_filter_parentheses_override_and_nest():
    assert parse_filter("(#david, #eva) #fav") == And(
        Or(TagTerm("david"), TagTerm("eva")), TagTerm("fav")
    )
    assert parse_filter("#a, (#b, #c) #d") == Or(
        TagTerm("a"), And(Or(TagTerm("b"), TagTerm("c")), TagTerm("d"))
    )
    assert parse_filter("((#a))") == TagTerm("a")


def test_parse_filter_locations_and_text():
    assert parse_filter("@madrid") == LocationTerm("madrid")
    assert parse_filter("/texto/") == TextTerm("texto")
    assert parse_filter("/dos palabras, (literal)/") == TextTerm(
        "dos palabras, (literal)"
    )


def test_parse_filter_folds_accents_in_every_term():
    assert parse_filter("#ANIO") == TagTerm("anio")
    assert parse_filter("@Málaga") == LocationTerm("malaga")
    assert parse_filter("/Málaga/") == TextTerm("malaga")
    # El plegado es solo del filtro: la identidad de la Decisión 5 no cambia.
    assert normalize_tag_name("año 2024") == "año 2024"
    assert normalize_filter_term("AÑO 2024") == "ano 2024"


def test_parse_filter_quoted_names():
    assert parse_filter('#"cumpleaños 2024"') == TagTerm("cumpleanos 2024")
    assert parse_filter('@"nueva york"') == LocationTerm("nueva york")
    assert parse_filter('#"  cumpleaños   2024 "') == TagTerm("cumpleanos 2024")


def test_parse_filter_location_prefix_is_at_and_at_only():
    """`@` es el único prefijo de lugar; `%` quedó retirado sin alias (D1)."""
    assert parse_filter("@madrid") == LocationTerm("madrid")
    assert parse_filter("@Málaga") == LocationTerm("malaga")
    assert parse_filter('@"nueva york"') == LocationTerm("nueva york")
    for text in ("%madrid", "%", "@"):
        with pytest.raises(FilterSyntaxError) as excinfo:
            parse_filter(text)
        assert str(excinfo.value) == "término vacío en la posición 0"
        assert excinfo.value.offset == 0
    # `@` dentro de `/texto/` es literal: la rama `"/"` se tokeniza antes.
    assert parse_filter("/correo@dominio.com/") == TextTerm("correo@dominio.com")


def test_parse_filter_off_and_empty_are_none():
    assert parse_filter("off") is None
    assert parse_filter(" OFF ") is None
    assert parse_filter("") is None
    assert parse_filter("   ") is None
    assert parse_filter("#off") == TagTerm("off")


def test_parse_filter_syntax_errors_are_exact():
    cases = (
        ("/texto", "/texto/ sin cerrar en la posición 0", 0),
        ("(#fav", "falta ')' en la posición 0", 0),
        ("#fav)", "')' sin '(' en la posición 4", 4),
        ('#"ana', "nombre sin cerrar en la posición 1", 1),
        (", #fav", "término vacío en la posición 0", 0),
        ("#", "término vacío en la posición 0", 0),
        ("%madrid", "término vacío en la posición 0", 0),
    )
    for text, message, offset in cases:
        with pytest.raises(FilterSyntaxError) as excinfo:
            parse_filter(text)
        assert str(excinfo.value) == message
        assert excinfo.value.offset == offset


def test_parse_filter_is_pure():
    # La firma no admite conexión: el parser no abre catálogo ni crea etiquetas.
    assert list(inspect.signature(parse_filter).parameters) == ["text"]
    with pytest.raises(FrozenInstanceError):
        parse_filter("#a #b").left = TagTerm("x")  # type: ignore[attr-defined]
    with pytest.raises(FrozenInstanceError):
        TagTerm("x").name = "y"
