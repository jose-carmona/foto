"""Contrato de ocupación de la UI: barrido de fase y registrador por tokens."""

from __future__ import annotations

from PySide6.QtCore import QObject, Signal


def activity_phase(tick: int, squares: int = 5) -> int:
    """Devuelve el cuadrado activo del barrido ping-pong para ``tick``.

    El barrido recorre ``0, 1, …, squares - 1, …, 1, 0`` con periodo
    ``2 * (squares - 1)``. Con ``squares == 1`` el único cuadrado está
    siempre activo; con menos de uno el valor es inválido. Los ticks
    negativos se tratan por su módulo, sin errores.
    """
    if squares < 1:
        raise ValueError("squares debe ser al menos 1")
    if squares == 1:
        return 0
    span = 2 * (squares - 1)
    return squares - 1 - abs((tick % span) - (squares - 1))


class ActivityTracker(QObject):
    """Registra el trabajo en segundo plano con un conjunto de tokens propio."""

    busy_changed = Signal(bool)

    def __init__(self) -> None:
        super().__init__()
        self._tokens: set[str] = set()
        self._transition_count = 0

    def begin(self, token: str) -> None:
        """Ocupa la UI con ``token``; es idempotente para el mismo token."""
        was_empty = not self._tokens
        self._tokens.add(token)
        if was_empty:
            self._emit_busy(True)

    def end(self, token: str) -> None:
        """Libera ``token``; un token desconocido no hace nada."""
        if token not in self._tokens:
            return
        self._tokens.discard(token)
        if not self._tokens:
            self._emit_busy(False)

    def clear(self) -> None:
        """Libera todos los tokens; sobre un conjunto vacío no hace nada."""
        if not self._tokens:
            return
        self._tokens.clear()
        self._emit_busy(False)

    def _emit_busy(self, busy: bool) -> None:
        """Contabiliza y emite una única transición 0↔1."""
        self._transition_count += 1
        self.busy_changed.emit(busy)

    @property
    def active(self) -> frozenset[str]:
        """Instantánea inmutable de los tokens activos."""
        return frozenset(self._tokens)

    @property
    def transition_count(self) -> int:
        """Número de emisiones de ``busy_changed`` desde la creación."""
        return self._transition_count
