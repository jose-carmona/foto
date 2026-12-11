"""Sincronización del worker de carga con ``wait()`` (SIGSEGV, informe § 3.1).

``QThread.isRunning()`` pasa a ``False`` mientras el hilo sigue en su rutina de
cierre, así que la aplicación debe terminar siempre con ``wait()``: si suelta la
última referencia al worker antes de que el hilo acabe, Shiboken usa un objeto
Python ya liberado. Estos tests fijan ese contrato con un hilo y una aplicación
falsos, sin depender del reparto de tiempos entre hilos.
"""

from __future__ import annotations

import logging
import os
from types import SimpleNamespace

import pytest
from PySide6.QtWidgets import QApplication

from foto.ui import app as app_module
from foto.ui.app import MainWindow

AVISO = "el worker de filtro no terminó en 10 s"


@pytest.fixture(scope="module")
def qapp():
    os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
    app = QApplication.instance() or QApplication([])
    yield app


class HiloFalso:
    """``QThread`` mínimo: controla ``isRunning`` y registra ``quit``/``wait``."""

    def __init__(
        self,
        running: list[bool] | None = None,
        wait_result: bool = True,
        registro: list[str] | None = None,
    ) -> None:
        self.estados = list(running) if running is not None else [False]
        self.wait_result = wait_result
        self.registro = registro
        self.quit_calls = 0
        self.wait_calls: list[int] = []

    def isRunning(self) -> bool:
        if len(self.estados) > 1:
            return self.estados.pop(0)
        return self.estados[0]

    def quit(self) -> None:
        self.quit_calls += 1

    def wait(self, ms: int) -> bool:
        self.wait_calls.append(ms)
        if self.registro is not None:
            self.registro.append("wait")
        return self.wait_result


def _parchear_app(monkeypatch, registro: list[str]) -> None:
    """Sustituye ``QApplication`` en el módulo y cuenta cada bombeo."""

    class AplicacionFalsa:
        @staticmethod
        def instance():
            return aplicacion

        def processEvents(self) -> None:
            registro.append("evento")

    aplicacion = AplicacionFalsa()
    monkeypatch.setattr(app_module, "QApplication", AplicacionFalsa)


def test_wait_loader_siempre_llama_a_wait(qapp, monkeypatch) -> None:
    """Con ``isRunning()`` falso desde el inicio, ``wait()`` se llama igual."""
    registro: list[str] = []
    _parchear_app(monkeypatch, registro)
    hilo = HiloFalso(running=[False])

    MainWindow._wait_loader(hilo, AVISO)

    assert len(hilo.wait_calls) == 1
    assert 0 < hilo.wait_calls[0] <= 10_000


def test_wait_loader_bombea_antes_de_wait(qapp, monkeypatch) -> None:
    """El bombeo ocurre antes de ``wait()``: la señal ``quit`` no queda encolada."""
    registro: list[str] = []
    _parchear_app(monkeypatch, registro)
    hilo = HiloFalso(running=[True, True, False], registro=registro)

    MainWindow._wait_loader(hilo, AVISO)

    assert registro == ["evento", "evento", "wait"]
    assert len(hilo.wait_calls) == 1


def test_wait_loader_advierte_si_wait_falla(qapp, monkeypatch, caplog) -> None:
    """Solo un ``wait()`` fallido (plazo agotado) produce el aviso."""
    registro: list[str] = []
    _parchear_app(monkeypatch, registro)
    hilo = HiloFalso(wait_result=False)

    with caplog.at_level(logging.WARNING):
        MainWindow._wait_loader(hilo, AVISO)

    assert AVISO in caplog.text


def test_shutdown_siempre_espera_al_hilo(qapp) -> None:
    """El apagado hace ``quit()`` + ``wait(10_000)`` aunque el hilo no corra."""
    ventana = MainWindow.__new__(MainWindow)
    ventana.activity = SimpleNamespace(clear=lambda: None)
    ventana._load_cancelled = False
    ventana._loader = SimpleNamespace(cancel=lambda: None)
    hilo = HiloFalso(running=[False])
    ventana._loader_thread = hilo
    ventana._thumbnail_service = SimpleNamespace(shutdown=lambda: None)
    ventana._visible_timer = SimpleNamespace(stop=lambda: None)
    ventana._g_timer = SimpleNamespace(stop=lambda: None)
    ventana._loader_pool = SimpleNamespace(clear=lambda: None, waitForDone=lambda ms: True)
    ventana._cancel_populate = lambda: None

    MainWindow._shutdown_background_work(ventana)

    assert hilo.quit_calls == 1
    assert hilo.wait_calls == [10_000]
