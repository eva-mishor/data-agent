"""CLI entry point for the data-agent active learning agent."""

from __future__ import annotations

import importlib
import json
import logging
import pickle
from pathlib import Path
from typing import Optional

import typer

from src.config import AgentConfig, load_config
from src.logging_config import configure_logging
from src.models.catalog import DataCatalog
from src.models.manifest import AcquisitionManifest
from src.models.weakness import WeaknessReport

app = typer.Typer(
    name="data-agent",
    help="Active learning agent for training data analysis.",
    no_args_is_help=True,
)

logger = logging.getLogger(__name__)


def _load_model(model_path: str) -> object:
    """Load a model from a module:callable path or pickle file."""
    if ":" in model_path:
        module_name, attr_name = model_path.rsplit(":", 1)
        try:
            module = importlib.import_module(module_name)
        except ImportError as exc:
            logger.error(f"Cannot import model module: {module_name}")
            raise typer.Exit(code=2) from exc
        try:
            return getattr(module, attr_name)
        except AttributeError as exc:
            logger.error(f"Model attribute {attr_name!r} not found in {module_name}")
            raise typer.Exit(code=2) from exc
    else:
        path = Path(model_path)
        if not path.is_file():
            logger.error(f"Model file not found: {model_path}")
            raise typer.Exit(code=2)
        with open(path, "rb") as f:
            return pickle.load(f)  # noqa: S301


def _setup_and_validate(
    config_path: Path,
    output_dir: Path | None,
    verbose: bool,
    need_inventory: bool = False,
) -> tuple:
    """Common setup: load config, configure logging, validate inputs.

    Returns (cfg, out_dir, catalog, inventory_or_None, model).
    """
    from src.validators import (
        validate_catalog,
        validate_dataset,
        validate_inventory,
        validate_model,
        validate_output_dir,
    )

    try:
        cfg = load_config(config_path)
    except Exception as exc:
        typer.echo(f"Configuration error: {exc}", err=True)
        raise typer.Exit(code=1) from exc

    out_dir = Path(output_dir) if output_dir else Path(cfg.output.dir)
    configure_logging(out_dir / cfg.output.log_file, verbose=verbose)

    try:
        validate_output_dir(out_dir)
    except OSError as exc:
        logger.error(f"Output directory error: {exc}")
        raise typer.Exit(code=1) from exc

    try:
        catalog = validate_catalog(Path(cfg.catalog.path))
    except Exception as exc:
        logger.error(f"Catalog validation error: {exc}")
        raise typer.Exit(code=1) from exc

    try:
        validate_dataset(Path(cfg.dataset.path), cfg.dataset.format)
    except FileNotFoundError as exc:
        logger.error(f"Dataset error: {exc}")
        raise typer.Exit(code=3) from exc
    except ValueError as exc:
        logger.error(f"Dataset error: {exc}")
        raise typer.Exit(code=3) from exc

    inventory = None
    if need_inventory:
        try:
            inventory = validate_inventory(Path(cfg.inventory.path), catalog)
        except Exception as exc:
            logger.error(f"Inventory validation error: {exc}")
            raise typer.Exit(code=1) from exc

    try:
        model = _load_model(cfg.model.path)
        validate_model(model)
    except (TypeError, ValueError) as exc:
        logger.error(f"Model error: {exc}")
        raise typer.Exit(code=2) from exc

    return cfg, out_dir, catalog, inventory, model


def _run_evaluate(
    model: object, cfg: AgentConfig, catalog: DataCatalog, out_dir: Path
) -> tuple:
    """Run evaluation and ranking, write weakness report. Returns (eval_run, weakness_report)."""
    from src.services.evaluator import evaluate_model as run_evaluation
    from src.services.ranker import rank_weaknesses

    try:
        evaluation_run = run_evaluation(model, cfg, catalog)
    except ValueError as exc:
        logger.error(f"Evaluation error: {exc}")
        raise typer.Exit(code=2) from exc

    weakness_report = rank_weaknesses(evaluation_run, catalog, cfg.scoring)

    report_path = out_dir / f"weakness_report_{evaluation_run.run_id}.json"
    weakness_report.to_json(report_path)

    logger.info(
        "Weakness report written",
        extra={
            "operation": "write_report",
            "identifiers": {"path": str(report_path)},
            "outcome": "success",
        },
    )

    return evaluation_run, weakness_report


def _review_manifest(manifest: AcquisitionManifest, no_review: bool) -> AcquisitionManifest:
    """Display manifest for review and get approval."""
    typer.echo("\n" + manifest.to_console_summary())

    if no_review:
        return manifest.model_copy(update={"approval_status": "approved"})

    typer.echo("\nReview the manifest above.")
    approved = typer.confirm("Approve this manifest?", default=True)

    if approved:
        return manifest.model_copy(update={"approval_status": "approved"})
    else:
        return manifest.model_copy(update={"approval_status": "rejected"})


def _find_latest_weakness_report(out_dir: Path) -> Path | None:
    """Find the most recent weakness report JSON in the output directory."""
    reports = sorted(out_dir.glob("weakness_report_*.json"), key=lambda p: p.stat().st_mtime)
    return reports[-1] if reports else None


@app.command()
def evaluate(
    config: Path = typer.Option("config.toml", "--config", help="Path to config file"),
    output_dir: Optional[Path] = typer.Option(None, "--output-dir", help="Override output directory"),
    verbose: bool = typer.Option(False, "--verbose", help="Enable DEBUG-level console output"),
) -> None:
    """Run a single evaluation pass: analyze model, produce weakness report."""
    cfg, out_dir, catalog, _, model = _setup_and_validate(config, output_dir, verbose)
    _, weakness_report = _run_evaluate(model, cfg, catalog, out_dir)

    typer.echo(weakness_report.to_console_summary())
    typer.echo(f"\nReport written to: {out_dir}")


@app.command()
def manifest(
    config: Path = typer.Option("config.toml", "--config", help="Path to config file"),
    weakness_report: Optional[Path] = typer.Option(None, "--weakness-report", help="Path to weakness report"),
    output_dir: Optional[Path] = typer.Option(None, "--output-dir", help="Override output directory"),
    review: bool = typer.Option(True, "--review/--no-review", help="Show manifest for approval"),
    verbose: bool = typer.Option(False, "--verbose", help="Enable DEBUG-level console output"),
) -> None:
    """Generate acquisition manifest from a weakness report."""
    cfg, out_dir, catalog, inventory, _ = _setup_and_validate(
        config, output_dir, verbose, need_inventory=True
    )

    # Load weakness report
    if weakness_report:
        report_path = weakness_report
    else:
        report_path = _find_latest_weakness_report(out_dir)
        if report_path is None:
            logger.error("No weakness report found in output directory")
            raise typer.Exit(code=5)

    try:
        raw = json.loads(report_path.read_text())
        wr = WeaknessReport.model_validate(raw)
    except Exception as exc:
        logger.error(f"Failed to load weakness report: {exc}")
        raise typer.Exit(code=5) from exc

    from src.services.manifest_builder import build_manifest

    manifest_obj = build_manifest(wr, catalog, inventory, cfg.exploration)
    manifest_obj = _review_manifest(manifest_obj, no_review=not review)

    if manifest_obj.approval_status == "rejected":
        typer.echo("Manifest rejected.")
        raise typer.Exit(code=4)

    manifest_path = out_dir / f"manifest_{manifest_obj.manifest_id}.json"
    manifest_obj.to_json(manifest_path)

    logger.info(
        "Manifest written",
        extra={
            "operation": "write_manifest",
            "identifiers": {"path": str(manifest_path)},
            "outcome": "success",
        },
    )

    typer.echo(f"\nManifest written to: {manifest_path}")


@app.command()
def run(
    config: Path = typer.Option("config.toml", "--config", help="Path to config file"),
    output_dir: Optional[Path] = typer.Option(None, "--output-dir", help="Override output directory"),
    review: bool = typer.Option(True, "--review/--no-review", help="Show manifest for approval"),
    verbose: bool = typer.Option(False, "--verbose", help="Enable DEBUG-level console output"),
) -> None:
    """Execute single-pass mode: evaluate + generate manifest in one invocation."""
    cfg, out_dir, catalog, inventory, model = _setup_and_validate(
        config, output_dir, verbose, need_inventory=True
    )

    # Step 1: Evaluate
    _, weakness_report = _run_evaluate(model, cfg, catalog, out_dir)
    typer.echo(weakness_report.to_console_summary())

    # Step 2: Build manifest
    from src.services.manifest_builder import build_manifest

    manifest_obj = build_manifest(weakness_report, catalog, inventory, cfg.exploration)
    manifest_obj = _review_manifest(manifest_obj, no_review=not review)

    if manifest_obj.approval_status == "rejected":
        typer.echo("Manifest rejected.")
        raise typer.Exit(code=4)

    manifest_path = out_dir / f"manifest_{manifest_obj.manifest_id}.json"
    manifest_obj.to_json(manifest_path)

    typer.echo(f"\nManifest written to: {manifest_path}")


@app.command()
def loop(
    config: Path = typer.Option("config.toml", "--config", help="Path to config file"),
    output_dir: Optional[Path] = typer.Option(None, "--output-dir", help="Override output directory"),
    max_iterations: Optional[int] = typer.Option(None, "--max-iterations", help="Override max iterations"),
    threshold: Optional[float] = typer.Option(None, "--threshold", help="Override performance threshold"),
    review: bool = typer.Option(True, "--review/--no-review", help="Show manifest for approval each iteration"),
    verbose: bool = typer.Option(False, "--verbose", help="Enable DEBUG-level console output"),
) -> None:
    """Execute iterative improvement loop."""
    cfg, out_dir, catalog, _, model = _setup_and_validate(
        config, output_dir, verbose, need_inventory=False
    )

    from src.services.loop_controller import run_loop

    loop_state = run_loop(
        cfg=cfg,
        out_dir=out_dir,
        catalog=catalog,
        model_loader=model,
        no_review=not review,
        max_iterations_override=max_iterations,
        threshold_override=threshold,
    )

    # Print final summary
    typer.echo(f"\n{'='*60}")
    typer.echo(f"Loop complete: {loop_state.status.value}")
    typer.echo(f"Iterations completed: {loop_state.current_iteration}")
    typer.echo(f"Manifests generated: {len(loop_state.manifest_history)}")
    if loop_state.performance_history:
        final = loop_state.performance_history[-1]
        typer.echo(f"Final accuracy: {final.overall_accuracy:.4f}")
        if len(loop_state.performance_history) > 1:
            first = loop_state.performance_history[0]
            typer.echo(
                f"Accuracy trajectory: {first.overall_accuracy:.4f} → {final.overall_accuracy:.4f} "
                f"(delta: {final.overall_accuracy - first.overall_accuracy:+.4f})"
            )

    if loop_state.status.value == "stopped_error":
        raise typer.Exit(code=6)
