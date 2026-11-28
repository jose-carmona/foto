"""Comprobaciones del contrato de ocupación: barrido y registrador por tokens."""

from __future__ import annotations

import os

import pytest

from foto.ui.activity import ActivityTracker, activity_phase


# El barrido es puro: estos tests no crean QApplication.
def test_activity_phase_ping_pong_sequence():
    assert [activity_phase(tick) for tick in range(9)] == [
        0,
        1,
        2,
        3,
        4,
        3,
        2,
        1,
        0,
    ]


def test_activity_phase_is_periodic():
    for tick in (0, 1, 3, 7, 8, 11, 25):
        assert activity_phase(tick) == activity_phase(tick + 8)
    # Un tick negativo se resuelve por su módulo, igual que el positivo.
    assert activity_phase(-1) == activity_phase(7)


def test_activity_phase_custom_squares_y_limites():
    assert [activity_phase(tick, squares=3) for tick in range(5)] == [0, 1, 2, 1, 0]
    assert activity_phase(7, squares=1) == 0
    with pytest.raises(ValueError):
        activity_phase(0, squares=0)


@pytest.fixture(scope="module")
def qapp():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    from PySide6.QtWidgets import QApplication

    app = QApplication.instance() or QApplication([])
    yield app


def test_begin_is_idempotent(qapp):
    tracker = ActivityTracker()
    emissions: list[bool] = []
    tracker.busy_changed.connect(emissions.append)

    tracker.begin("catalog")
    tracker.begin("catalog")

    assert tracker.active == frozenset({"catalog"})
    assert emissions == [True]
    assert tracker.transition_count == 1


def test_end_unknown_token_is_noop(qapp):
    tracker = ActivityTracker()
    emissions: list[bool] = []
    tracker.busy_changed.connect(emissions.append)

    tracker.end("ghost")
    assert tracker.active == frozenset()
    assert emissions == []
    assert tracker.transition_count == 0

    tracker.begin("catalog")
    tracker.begin("populate")
    emissions.clear()
    tracker.end("ghost")
    assert tracker.active == frozenset({"catalog", "populate"})
    assert emissions == []
    assert tracker.transition_count == 1


def test_busy_changed_only_on_zero_to_one(qapp):
    tracker = ActivityTracker()
    emissions: list[bool] = []
    tracker.busy_changed.connect(emissions.append)

    tracker.begin("a")
    tracker.begin("b")
    tracker.end("a")
    tracker.end("b")

    assert emissions == [True, False]
    assert tracker.transition_count == 2


def test_clear_releases_all_tokens(qapp):
    tracker = ActivityTracker()
    emissions: list[bool] = []
    tracker.busy_changed.connect(emissions.append)

    tracker.begin("populate")
    tracker.begin("viewer")
    assert tracker.transition_count == 1

    tracker.clear()
    assert tracker.active == frozenset()
    assert emissions == [True, False]
    assert tracker.transition_count == 2

    tracker.clear()
    assert emissions == [True, False]
    assert tracker.transition_count == 2


def test_active_is_immutable_snapshot(qapp):
    tracker = ActivityTracker()
    tracker.begin("a")
    snapshot = tracker.active

    assert isinstance(snapshot, frozenset)

    tracker.begin("b")
    assert snapshot == frozenset({"a"})
    assert tracker.active == frozenset({"a", "b"})

    tracker.end("b")
    assert snapshot == frozenset({"a"})
    assert tracker.active == frozenset({"a"})


def test_trackers_do_not_share_tokens(qapp):
    first = ActivityTracker()
    second = ActivityTracker()

    first.begin("catalog")

    assert first.active == frozenset({"catalog"})
    assert second.active == frozenset()
    assert first.transition_count == 1
    assert second.transition_count == 0
