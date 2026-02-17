"""Loop controller service: orchestrates iterative improvement."""

from __future__ import annotations

import json
import logging
from pathlib import Path

import typer

from src.config import AgentConfig
from src.models.catalog import DataCatalog
from src.models.composition import CompositionReport
from src.models.evaluation import EvaluationRun
from src.models.inventory import load_inventory
from src.models.loop import ImprovementLoop, LoopStatus
from src.services.composition_tracker import track_composition
from src.services.evaluator import evaluate_model
from src.services.manifest_builder import build_manifest
from src.services.ranker import rank_weaknesses

logger = logging.getLogger(__name__)


def generate_performance_report(
    current_run: EvaluationRun,
    previous_runs: list[EvaluationRun],
    iteration: int,
) -> dict:
    """Generate a performance report showing metrics and deltas."""
    current = current_run.aggregate_metrics
    report: dict = {
        "iteration": iteration,
        "run_id": current_run.run_id,
        "metrics": current.model_dump(),
    }

    if previous_runs:
        prev = previous_runs[-1].aggregate_metrics
        report["delta"] = {
            "accuracy": round(current.overall_accuracy - prev.overall_accuracy, 6),
            "confidence": round(current.mean_confidence - prev.mean_confidence, 6),
            "entropy": round(current.mean_entropy - prev.mean_entropy, 6),
        }

    return report


def run_loop(
    cfg: AgentConfig,
    out_dir: Path,
    catalog: DataCatalog,
    model_loader: object,
    no_review: bool = False,
    max_iterations_override: int | None = None,
    threshold_override: float | None = None,
) -> ImprovementLoop:
    """Run the iterative improvement loop.

    Each iteration:
      1. Reload inventory (may have been updated externally)
      2. Evaluate model
      3. Rank weaknesses
      4. Build manifest
      5. Review manifest (if enabled)
      6. Track composition
      7. Write performance and composition reports
      8. Check stop conditions

    Args:
        cfg: Agent configuration.
        out_dir: Output directory.
        catalog: Data catalog.
        model_loader: Callable that returns a model (re-called each iteration for reloading).
        no_review: Skip review step.
        max_iterations_override: Override max iterations from config.
        threshold_override: Override performance threshold from config.

    Returns:
        ImprovementLoop with final state.
    """
    max_iter = max_iterations_override or cfg.loop.max_iterations
    threshold = threshold_override or cfg.loop.performance_threshold

    loop = ImprovementLoop(
        max_iterations=max_iter,
        performance_threshold=threshold,
        plateau_window=cfg.loop.plateau_window,
        plateau_min_improvement=cfg.loop.plateau_min_improvement,
    )

    previous_runs: list[EvaluationRun] = []
    previous_composition: CompositionReport | None = None

    logger.info(
        "Starting improvement loop",
        extra={
            "operation": "run_loop",
            "identifiers": {"loop_id": loop.loop_id},
            "outcome": "started",
            "max_iterations": max_iter,
            "performance_threshold": threshold,
        },
    )

    for i in range(1, max_iter + 1):
        loop.current_iteration = i

        logger.info(
            f"Starting iteration {i}/{max_iter}",
            extra={
                "operation": "loop_iteration",
                "identifiers": {"loop_id": loop.loop_id, "iteration": i},
                "outcome": "started",
            },
        )

        # 1. Reload inventory
        try:
            inventory = load_inventory(Path(cfg.inventory.path), catalog)
        except Exception as exc:
            logger.error(f"Failed to reload inventory: {exc}")
            loop.status = LoopStatus.STOPPED_ERROR
            break

        # 2. Get model (re-load for potential retraining)
        model = model_loader

        # 3. Evaluate
        try:
            eval_run = evaluate_model(model, cfg, catalog)
        except ValueError as exc:
            logger.error(f"Evaluation failed at iteration {i}: {exc}")
            loop.status = LoopStatus.STOPPED_ERROR
            break

        # 4. Rank weaknesses
        weakness_report = rank_weaknesses(eval_run, catalog, cfg.scoring)

        # Write weakness report
        wr_path = out_dir / f"weakness_report_{eval_run.run_id}.json"
        weakness_report.to_json(wr_path)

        typer.echo(f"\n--- Iteration {i}/{max_iter} ---")
        typer.echo(weakness_report.to_console_summary())

        # 5. Build manifest
        manifest = build_manifest(
            weakness_report, catalog, inventory, cfg.exploration, iteration=i
        )

        # 6. Review
        if not no_review:
            typer.echo("\n" + manifest.to_console_summary())
            typer.echo("\nReview the manifest above.")
            approved = typer.confirm("Approve this manifest?", default=True)
            if approved:
                manifest = manifest.model_copy(update={"approval_status": "approved"})
            else:
                manifest = manifest.model_copy(update={"approval_status": "rejected"})
        else:
            manifest = manifest.model_copy(update={"approval_status": "approved"})

        # Write manifest
        manifest_path = out_dir / f"manifest_{manifest.manifest_id}.json"
        manifest.to_json(manifest_path)
        loop.manifest_history.append(manifest.manifest_id)

        # 7. Track composition
        comp_report = track_composition(
            inventory, catalog, previous_composition, cfg.composition.skew_threshold, iteration=i
        )
        comp_path = out_dir / f"composition_report_{i}.json"
        comp_report.to_json(comp_path)
        previous_composition = comp_report

        typer.echo(comp_report.to_console_summary())

        # 8. Performance report
        perf_report = generate_performance_report(eval_run, previous_runs, iteration=i)
        perf_path = out_dir / f"performance_report_{i}.json"
        perf_path.write_text(json.dumps(perf_report, indent=2, default=str))

        previous_runs.append(eval_run)
        loop.performance_history.append(eval_run.aggregate_metrics)

        # Log iteration summary
        delta_str = ""
        if len(previous_runs) > 1:
            prev_acc = previous_runs[-2].aggregate_metrics.overall_accuracy
            curr_acc = eval_run.aggregate_metrics.overall_accuracy
            delta_str = f", delta={curr_acc - prev_acc:+.4f}"

        logger.info(
            f"Iteration {i} complete: accuracy={eval_run.aggregate_metrics.overall_accuracy:.4f}{delta_str}",
            extra={
                "operation": "loop_iteration",
                "identifiers": {"loop_id": loop.loop_id, "iteration": i},
                "outcome": "success",
                "accuracy": eval_run.aggregate_metrics.overall_accuracy,
            },
        )

        # 9. Check stop conditions
        stop_reason = loop.should_stop()
        if stop_reason:
            loop.status = stop_reason
            logger.info(
                f"Loop stopping: {stop_reason.value}",
                extra={
                    "operation": "run_loop",
                    "identifiers": {"loop_id": loop.loop_id},
                    "outcome": stop_reason.value,
                    "iterations_completed": i,
                },
            )
            break

        # Between iterations: prompt user to continue
        if i < max_iter:
            typer.echo(
                f"\nIteration {i} complete. "
                "Acquire data based on the manifest, retrain your model, "
                "then update the inventory and dataset files."
            )
            if not typer.confirm("Continue to next iteration?", default=True):
                loop.status = LoopStatus.STOPPED_MAX_ITER
                break

    if loop.status == LoopStatus.RUNNING:
        loop.status = LoopStatus.STOPPED_MAX_ITER

    # Write loop summary
    summary = {
        "loop_id": loop.loop_id,
        "status": loop.status.value,
        "iterations_completed": loop.current_iteration,
        "max_iterations": max_iter,
        "performance_threshold": threshold,
        "manifests_generated": loop.manifest_history,
        "final_accuracy": (
            loop.performance_history[-1].overall_accuracy
            if loop.performance_history
            else None
        ),
    }
    summary_path = out_dir / f"loop_summary_{loop.loop_id}.json"
    summary_path.write_text(json.dumps(summary, indent=2, default=str))

    logger.info(
        "Loop complete",
        extra={
            "operation": "run_loop",
            "identifiers": {"loop_id": loop.loop_id},
            "outcome": "complete",
            "status": loop.status.value,
            "iterations": loop.current_iteration,
        },
    )

    return loop
