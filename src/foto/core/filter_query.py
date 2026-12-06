"""Gramática pura de consultas ``filter``: AST inmutable y errores con offset.

Sin Qt, sin SQL y sin catálogo: el parser es puramente sintáctico. La
validación de etiquetas contra ``tag_catalog`` vive en la UI (Fase C) y la
compilación a SQL en ``storage/`` (Fase B), según la enmienda del ADR 0006 del
2026-11-29. Reutiliza el plegado de acentos de ``storage.tags`` (D6) con el
mismo patrón de importación que ``core.media_library``.
"""

from __future__ import annotations

from dataclasses import dataclass

from foto.storage.tags import fold_accents, normalize_filter_term


@dataclass(frozen=True)
class TagTerm:
    """Etiqueta ``#nombre``: nombre normalizado y plegado para el filtro."""

    name: str


@dataclass(frozen=True)
class LocationTerm:
    """Lugar ``%lugar``: nombre normalizado y plegado para el filtro."""

    name: str


@dataclass(frozen=True)
class TextTerm:
    """Texto literal ``/texto/``: plegado, con espacios y signos intactos."""

    text: str


@dataclass(frozen=True)
class And:
    """Conjunción binaria (espacio), asociada a la izquierda."""

    left: FilterExpr
    right: FilterExpr


@dataclass(frozen=True)
class Or:
    """Disyunción binaria (coma), asociada a la izquierda."""

    left: FilterExpr
    right: FilterExpr


FilterExpr = TagTerm | LocationTerm | TextTerm | And | Or


class FilterSyntaxError(ValueError):
    """Error de sintaxis del filtro con offset 0-based sobre la entrada recortada."""

    def __init__(self, message: str, offset: int) -> None:
        super().__init__(message)
        self.offset = offset


@dataclass(frozen=True)
class _Token:
    """Token interno: ``AND``, ``OR``, paréntesis o término con su offset."""

    kind: str
    offset: int
    value: FilterExpr | None = None


def _is_separator(char: str) -> bool:
    """Espacio o delimitador de un nombre sin comillas."""
    return char.isspace() or char in ",()"


def _tokenize(text: str) -> list[_Token]:
    """Tokeniza la cadena recortada en un solo paso, con offsets exactos."""
    tokens: list[_Token] = []
    index = 0
    length = len(text)
    while index < length:
        char = text[index]
        if char.isspace():
            start = index
            while index < length and text[index].isspace():
                index += 1
            tokens.append(_Token("AND", start))
        elif char == ",":
            tokens.append(_Token("OR", index))
            index += 1
        elif char == "(":
            tokens.append(_Token("LPAREN", index))
            index += 1
        elif char == ")":
            tokens.append(_Token("RPAREN", index))
            index += 1
        elif char == "/":
            start = index
            closing = text.find("/", index + 1)
            if closing < 0:
                raise FilterSyntaxError(
                    f"/texto/ sin cerrar en la posición {start}", start
                )
            content = text[index + 1 : closing]
            tokens.append(_Token("TERM", start, TextTerm(fold_accents(content))))
            index = closing + 1
        elif char in "#%":
            start = index
            index += 1
            if index >= length or _is_separator(text[index]):
                raise FilterSyntaxError(
                    f"término vacío en la posición {start}", start
                )
            quote_offset = index
            if text[index] == '"':
                closing = text.find('"', index + 1)
                if closing < 0:
                    raise FilterSyntaxError(
                        f"nombre sin cerrar en la posición {quote_offset}",
                        quote_offset,
                    )
                raw = text[index + 1 : closing]
                index = closing + 1
            else:
                end = index
                while end < length and not _is_separator(text[end]):
                    end += 1
                raw = text[index:end]
                index = end
            name = normalize_filter_term(raw)
            term = TagTerm(name) if char == "#" else LocationTerm(name)
            tokens.append(_Token("TERM", start, term))
        else:
            raise FilterSyntaxError(f"término vacío en la posición {index}", index)
    # El espacio alrededor de una coma o un paréntesis es formato, no un AND:
    # solo enlaza cuando tiene un término (o un grupo) a cada lado.
    cleaned: list[_Token] = []
    for position, token in enumerate(tokens):
        if token.kind == "AND":
            previous = cleaned[-1].kind if cleaned else None
            following = tokens[position + 1].kind if position + 1 < len(tokens) else None
            if previous not in ("TERM", "RPAREN") or following not in ("TERM", "LPAREN"):
                continue
        cleaned.append(token)
    return cleaned


class _Parser:
    """Parser recursivo-descendiente con precedencia AND > OR."""

    def __init__(self, tokens: list[_Token], end: int) -> None:
        self._tokens = tokens
        self._end = end
        self._index = 0

    def parse(self) -> FilterExpr:
        """Devuelve el AST o levanta el error de sobrante (paréntesis huérfano)."""
        expression = self._parse_or(None)
        if self._index < len(self._tokens):
            token = self._tokens[self._index]
            if token.kind == "RPAREN":
                raise FilterSyntaxError(
                    f"')' sin '(' en la posición {token.offset}", token.offset
                )
            raise FilterSyntaxError(
                f"término vacío en la posición {token.offset}", token.offset
            )
        return expression

    def _parse_or(self, open_offset: int | None) -> FilterExpr:
        expression = self._parse_and(open_offset)
        while self._peek("OR"):
            self._index += 1
            expression = Or(expression, self._parse_and(open_offset))
        return expression

    def _parse_and(self, open_offset: int | None) -> FilterExpr:
        expression = self._parse_primary(open_offset)
        while self._peek("AND"):
            self._index += 1
            expression = And(expression, self._parse_primary(open_offset))
        return expression

    def _parse_primary(self, open_offset: int | None) -> FilterExpr:
        if self._index >= len(self._tokens):
            if open_offset is not None:
                raise FilterSyntaxError(
                    f"falta ')' en la posición {open_offset}", open_offset
                )
            raise FilterSyntaxError(
                f"término vacío en la posición {self._end}", self._end
            )
        token = self._tokens[self._index]
        if token.kind == "TERM":
            self._index += 1
            assert token.value is not None  # los tokens TERM siempre traen término
            return token.value
        if token.kind == "LPAREN":
            self._index += 1
            inner = self._parse_or(token.offset)
            if self._index >= len(self._tokens) or self._tokens[self._index].kind != "RPAREN":
                raise FilterSyntaxError(
                    f"falta ')' en la posición {token.offset}", token.offset
                )
            self._index += 1
            return inner
        if token.kind == "RPAREN":
            raise FilterSyntaxError(
                f"')' sin '(' en la posición {token.offset}", token.offset
            )
        raise FilterSyntaxError(
            f"término vacío en la posición {token.offset}", token.offset
        )

    def _peek(self, kind: str) -> bool:
        return (
            self._index < len(self._tokens)
            and self._tokens[self._index].kind == kind
        )


def parse_filter(text: str) -> FilterExpr | None:
    """Parsea una consulta ``filter`` y devuelve su AST inmutable.

    Recorta la entrada con ``strip()``; los offsets de ``FilterSyntaxError``
    son índices 0-based sobre esa cadena recortada. ``off`` (sin
    distinción de mayúsculas) y la cadena vacía devuelven ``None``, que es el
    ``filter_expr=None`` de las fases B y C. No valida etiquetas ni abre
    catálogo: es puramente sintáctico.
    """
    trimmed = text.strip()
    if not trimmed or trimmed.casefold() == "off":
        return None
    return _Parser(_tokenize(trimmed), len(trimmed)).parse()
