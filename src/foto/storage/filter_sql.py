"""Compilador puro de ``FilterExpr`` a fragmentos SQL con parámetros ligados.

Sin Qt, sin catálogo abierto y sin estado global: consume el AST inmutable de
``core.filter_query`` y devuelve un fragmento seguro para concatenar entre el
``FROM``/``WHERE`` compartido y el ``ORDER BY`` de ``storage.catalog``. Según la
enmienda del ADR 0006 del 2026-11-29, la validación de etiquetas contra
``tag_catalog`` sigue en la UI (D3) y aquí solo se compila la consulta (D2).

Reglas aplicadas: D1 (precedencia AND > OR, conservada tal cual en el AST), D4
(estados visibles ``confirmed``/``suggested``, nunca ``rejected``), D6 (plegado
de acentos compartido con el parser: se pliega la **columna**, no el parámetro)
y D7 (``LIKE ? ESCAPE '\\'`` sobre listas explícitas de columnas, sin FTS5).

**Nunca se interpola un valor del usuario.** Solo se interpolan constantes de
código: nombres de columna de las tuplas explícitas de este módulo y la cadena
finita de ``REPLACE`` generada desde ``ACCENT_FOLD_TABLE``. Todo término viaja
ligado con ``?`` en el mismo orden de recorrido izquierda→derecha del AST.

``tag_kind='system'`` es una extensión nueva del compilador, no una decisión
reabierta: es lo que permite que el arranque exprese las favoritas como
``parse_filter('#fav')`` (B.3) sin igualar por error una etiqueta libre con el
mismo nombre (ADR 0006, Decisión 4). Con ``None`` vale cualquier ``kind``
(taxonomía plana, P13).
"""

from __future__ import annotations

from foto.core.filter_query import And, FilterExpr, LocationTerm, Or, TagTerm, TextTerm
from foto.storage.tags import ACCENT_FOLD_TABLE

#: Columnas de lugar de ``photos`` (D5): sin red, solo lo ya geocodificado.
_LOCATION_COLUMNS = (
    "p.place_city",
    "p.place_municipality",
    "p.place_state",
    "p.place_country",
    "p.place_display_name",
    "p.place_address_json",
)

#: Cobertura en SQL del documento de ``presentation.photo_search_text`` (D7):
#: campos raw del catálogo, columnas de lugar y el nombre de la ubicación. Las
#: rutas de todas las apariciones y los nombres de etiqueta van en ``EXISTS``
#: separados por hash, para no filtrar réplicas sueltas.
_TEXT_COLUMNS = (
    "p.hash",
    "p.captured_at",
    "p.camera_make",
    "p.camera_model",
    "p.lens_model",
    "p.iso",
    "p.f_number",
    "p.exposure_time",
    "p.focal_length",
    "p.file_type",
    "p.extension",
    *_LOCATION_COLUMNS,
    "loc.name",
)

#: Numéricos que ``photo_search_text`` formatea como texto: se comparan con
#: ``CAST(... AS TEXT)`` para que el ``LIKE`` sea posible sin columnas nuevas.
_TEXT_NUMERIC_COLUMNS = frozenset(
    {"p.iso", "p.f_number", "p.exposure_time", "p.focal_length"}
)

_VISIBLE_STATUSES_SQL = "'confirmed', 'suggested'"


def fold_sql(column: str) -> str:
    """Expresión SQL INNER que pliega los acentos de ``column`` (D6).

    Devuelve ``REPLACE(REPLACE(…LOWER(column)…),'á','a')`` con los mismos pares
    de ``ACCENT_FOLD_TABLE`` que usa ``fold_accents``. El argumento es siempre
    un nombre de columna de una lista explícita de este módulo: nunca un valor
    del usuario. No añade ``AND`` ni ``WHERE``; el llamador lo inserta donde
    corresponda. Sin funciones SQLite personalizadas ni columnas derivadas.

    Limitación conocida: ``LOWER`` de SQLite solo baja ASCII, no es
    ``casefold()`` universal; las mayúsculas acentuadas de la base pueden no
    plegarse. Se verifica con el banco sintético y se registra la divergencia.
    """
    expression = f"LOWER({column})"
    for codepoint, base in ACCENT_FOLD_TABLE.items():
        expression = f"REPLACE({expression},'{chr(codepoint)}','{base}')"
    return expression


def _like_term(term: str) -> str:
    """Comodines ``%…%`` con escape de ``\\``, ``%`` y ``_`` del término (D7).

    El término ya llega con ``casefold()`` y plegado aplicados por el parser:
    aquí solo se prepara para ``LIKE … ESCAPE '\\'``, en ese orden para no
    escapar dos veces la barra invertida introducida por el propio escape.
    """
    return "%" + term.replace("\\", "\\\\").replace("%", "\\%").replace("_", "\\_") + "%"


def _like(column: str, term: str, parameters: list[object]) -> str:
    """Predicado ``LIKE`` sobre una columna, ligando el término con ``?``."""
    expression = f"CAST({column} AS TEXT)" if column in _TEXT_NUMERIC_COLUMNS else column
    parameters.append(_like_term(term))
    return f"{fold_sql(expression)} LIKE ? ESCAPE '\\'"


def _compile_node(
    expr: FilterExpr, parameters: list[object], tag_kind: str | None
) -> str:
    """Compila un nodo del AST y devuelve solo la expresión booleana."""
    if isinstance(expr, TagTerm):
        # D4: el predicado corre sobre el hash de la foto, no sobre la
        # aparición; todas las réplicas viajan juntas. kind='system' solo en
        # el arranque con favoritas; con None, taxonomía plana (P13).
        kind = " AND t.kind = 'system'" if tag_kind == "system" else ""
        parameters.append(expr.name)
        return (
            "EXISTS ("
            "SELECT 1 FROM photo_tags pt "
            "JOIN tags t ON t.id = pt.tag_id "
            "WHERE pt.photo_hash = p.hash "
            f"AND pt.status IN ({_VISIBLE_STATUSES_SQL}){kind} "
            f"AND {fold_sql('t.name_normalized')} = ?"
            ")"
        )
    if isinstance(expr, LocationTerm):
        return "(" + " OR ".join(
            _like(column, expr.name, parameters) for column in _LOCATION_COLUMNS
        ) + ")"
    if isinstance(expr, TextTerm):
        # Un texto coincide si lo hace cualquier columna de la foto, cualquier
        # aparición presente (nombre de ubicación o ruta relativa/absoluta) o
        # cualquier etiqueta visible. EXISTS por hash: nunca se filtra una
        # réplica suelta (§ 2 del contrato de Fase B).
        clauses = [_like(column, expr.text, parameters) for column in _TEXT_COLUMNS]
        path_clauses = " OR ".join(
            (
                _like("f2.rel_path", expr.text, parameters),
                _like("loc2.name", expr.text, parameters),
                _like("loc2.path", expr.text, parameters),
            )
        )
        clauses.append(
            "EXISTS ("
            "SELECT 1 FROM files f2 "
            "JOIN media_libraries loc2 ON loc2.id = f2.media_library_id "
            "WHERE f2.photo_hash = p.hash "
            "AND f2.status = 'present' AND loc2.state = 'active' "
            f"AND ({path_clauses})"
            ")"
        )
        clauses.append(
            "EXISTS ("
            "SELECT 1 FROM photo_tags pt2 "
            "JOIN tags t2 ON t2.id = pt2.tag_id "
            "WHERE pt2.photo_hash = p.hash "
            f"AND pt2.status IN ({_VISIBLE_STATUSES_SQL}) "
            f"AND {_like('t2.name', expr.text, parameters)}"
            ")"
        )
        return "(" + " OR ".join(clauses) + ")"
    if isinstance(expr, And):
        left = _compile_node(expr.left, parameters, tag_kind)
        right = _compile_node(expr.right, parameters, tag_kind)
        return f"({left}) AND ({right})"
    if isinstance(expr, Or):
        left = _compile_node(expr.left, parameters, tag_kind)
        right = _compile_node(expr.right, parameters, tag_kind)
        return f"({left}) OR ({right})"
    raise TypeError(f"Nodo de filtro no soportado: {type(expr).__name__}")


def compile_filter(
    expr: FilterExpr, *, tag_kind: str | None = None
) -> tuple[str, list[object]]:
    """Compila ``expr`` a ``(fragmento, parámetros)`` (D1, D4, D6, D7).

    El fragmento empieza por ``AND (`` y es seguro concatenarlo entre
    ``_PRESENT_FILES_FROM``/``_PRESENT_COUNT_SQL`` y ``_PRESENT_FILES_ORDER``.
    Los ``?`` y la lista de parámetros siguen el orden izquierda→derecha del
    AST; cada hijo de ``And``/``Or`` se envuelve entre paréntesis para no
    reimplementar la precedencia cerrada en D1. No acepta ``None``: el
    llamador comprueba ``filter_expr is None`` y usa ``("", [])``. No valida
    ni crea etiquetas (D3), de modo que un término desconocido simplemente no
    devuelve filas.
    """
    parameters: list[object] = []
    fragment = _compile_node(expr, parameters, tag_kind)
    return f"AND ({fragment})", parameters
