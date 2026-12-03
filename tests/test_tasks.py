"""Contrat commun des tâches longues : progression, annulation, erreurs."""

from __future__ import annotations

import pytest

from bdstyler.tasks import (
    BackendError,
    BackendUnavailableError,
    OperationCancelled,
    TaskContext,
    ToolError,
    UnsupportedPlanError,
)


class TestTaskContext:
    def test_report_clamps_to_the_unit_interval(self) -> None:
        seen: list[tuple[str, float]] = []
        context = TaskContext(progress=lambda m, f: seen.append((m, f)))
        context.report("a", -0.5)
        context.report("b", 0.25)
        context.report("c", 3.0)
        assert seen == [("a", 0.0), ("b", 0.25), ("c", 1.0)]

    def test_no_callbacks_is_fine(self) -> None:
        TaskContext().report("rien", 0.5)
        TaskContext().check()

    def test_report_is_a_cancellation_point(self) -> None:
        seen: list[str] = []
        context = TaskContext(progress=lambda m, f: seen.append(m), cancel=lambda: True)
        with pytest.raises(OperationCancelled):
            context.report("trop tard", 0.5)
        assert seen == []  # on ne rapporte pas une étape qu'on n'exécutera pas

    def test_window_maps_a_sub_progress_into_a_range(self) -> None:
        seen: list[float] = []
        context = TaskContext(progress=lambda m, f: seen.append(f))
        callback = context.window(0.2, 0.6, "étape")
        callback(0.0)
        callback(0.5)
        callback(1.0)
        assert seen == [pytest.approx(0.2), pytest.approx(0.4), pytest.approx(0.6)]

    def test_scaled_context_nests_and_keeps_cancellation(self) -> None:
        seen: list[tuple[str, float]] = []
        stop = {"now": False}
        parent = TaskContext(progress=lambda m, f: seen.append((m, f)), cancel=lambda: stop["now"])
        child = parent.scaled(0.5, 1.0)
        child.report("moitié", 0.5)
        assert seen == [("moitié", pytest.approx(0.75))]
        grandchild = child.scaled(0.0, 0.5)
        grandchild.report("quart", 1.0)
        assert seen[-1] == ("quart", pytest.approx(0.75))
        stop["now"] = True
        with pytest.raises(OperationCancelled):
            grandchild.report("annulé", 0.0)

    def test_scaled_without_progress_returns_the_same_context(self) -> None:
        context = TaskContext(cancel=lambda: False)
        assert context.scaled(0.0, 0.5) is context


class TestErrors:
    def test_hierarchy(self) -> None:
        assert issubclass(BackendUnavailableError, ToolError)
        assert issubclass(BackendError, ToolError)
        assert issubclass(UnsupportedPlanError, BackendError)
        assert not issubclass(OperationCancelled, ToolError)  # une annulation n'est pas une erreur

    def test_unsupported_plan_lists_its_problems(self) -> None:
        error = UnsupportedPlanError(["cadence", "taille de menu"])
        assert error.problems == ("cadence", "taille de menu")
        assert "cadence ; taille de menu" in str(error)
