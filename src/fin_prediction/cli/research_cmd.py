import typer
from rich.console import Console
from rich.table import Table

console = Console()


def train_cmd(
    ticker: str = typer.Argument(..., help="Ticker symbol to train on"),
    model: str = typer.Option("lightgbm", help="Model to train"),
    label_scheme: str = typer.Option("fwd_ret_5d", help="Label scheme"),
    horizon: int = typer.Option(5, help="Forward return horizon in days"),
    save: bool = typer.Option(False, help="Save model to artifacts"),
) -> None:
    """Train ML model on historical data with walk-forward validation."""
    import numpy as np
    import pandas as pd
    import pickle

    from fin_prediction.config.settings import Settings
    from fin_prediction.features.store import FeatureStore
    from fin_prediction.labels.generator import LabelGenerator, LabelScheme
    from fin_prediction.models.base import ModelRegistry
    from fin_prediction.validation.walk_forward import WalkForwardValidator
    from fin_prediction.evaluation.statistics import compute_all_metrics
    from fin_prediction.evaluation.calibration import compute_ece, PlattScaler
    from fin_prediction.data.models.ohlcv import OhlcvRow, GapStatus
    from fin_prediction.data.storage.engine import get_sync_session
    from fin_prediction.research.experiment import Experiment
    from fin_prediction.research.tracker import ExperimentTracker
    from sqlalchemy import select

    settings = Settings.load()
    console.print(f"[bold]Training {model} for {ticker}[/bold]")

    try:
        scheme = LabelScheme(label_scheme)
    except ValueError:
        console.print(f"[red]Unknown label scheme: {label_scheme}[/red]")
        raise typer.Exit(1)

    console.print(f"Label scheme: {label_scheme}")
    console.print(f"Horizon: {horizon} days")

    console.print("\n[dim]Training pipeline:[/dim]")
    console.print("  1. Load OHLCV data from database...")
    
    with get_sync_session(settings) as session:
        query = (
            select(OhlcvRow)
            .where(
                OhlcvRow.ticker == ticker,
                OhlcvRow.status == GapStatus.PRESENT,
            )
            .order_by(OhlcvRow.date)
        )
        rows = session.scalars(query).all()

    if not rows:
        console.print(f"[red]No data found for ticker {ticker} in the database.[/red]")
        console.print("Run 'fin-prediction ingest' first to populate the database.")
        raise typer.Exit(1)

    data = [r.__dict__ for r in rows]
    for d in data:
        d.pop("_sa_instance_state", None)
    ohlcv_df = pd.DataFrame(data)
    ohlcv_df["date"] = pd.to_datetime(ohlcv_df["date"])
    console.print(f"  Loaded {len(ohlcv_df)} trading days.")

    console.print("  2. Build feature matrix via FeatureStore...")
    store = FeatureStore()
    features_df = store.build_features(ticker, ohlcv_df)

    console.print("  3. Generate labels via LabelGenerator...")
    generator = LabelGenerator(scheme=scheme)
    y = generator.generate(ohlcv_df["close"].values)

    # Pre-generate actual forward returns for computing strategy returns
    fwd_scheme_name = f"fwd_ret_{horizon}d"
    try:
        fwd_scheme = LabelScheme(fwd_scheme_name)
    except ValueError:
        fwd_scheme = LabelScheme.FORWARD_RETURN_5D
    fwd_gen = LabelGenerator(scheme=fwd_scheme)
    fwd_returns = fwd_gen.generate(ohlcv_df["close"].values)

    console.print("  4. Walk-forward validation...")
    is_regression = label_scheme.startswith("fwd_ret") or label_scheme.startswith("excess_ret") or label_scheme.startswith("vol_adj")
    task_type = "regression" if is_regression else "classification"
    params = {"task": task_type}

    validator = WalkForwardValidator(
        min_train_size=252,
        test_size=63,
        step_size=21,
        expanding=True,
        purge=5,
        embargo=5,
    )
    folds = validator.split(len(features_df))

    if not folds:
        console.print("[red]Insufficient data for walk-forward validation (need at least 325 rows).[/red]")
        raise typer.Exit(1)

    all_test_preds = []
    all_test_probs = []
    all_test_y = []
    all_strategy_returns = []

    for fold_idx, (train_idx, test_idx) in enumerate(folds):
        X_train_fold, y_train_fold = features_df.iloc[train_idx], y[train_idx]
        X_test_fold, y_test_fold = features_df.iloc[test_idx], y[test_idx]

        fold_model = ModelRegistry.get(model, params=params)
        try:
            fold_model.fit(X_train_fold, y_train_fold)
            preds = fold_model.predict(X_test_fold)
            all_test_preds.append(preds)
            all_test_y.append(y_test_fold)

            if task_type == "classification":
                probs = fold_model.predict_proba(X_test_fold)
                if len(probs.shape) > 1 and probs.shape[1] == 2:
                    all_test_probs.append(probs[:, 1])
                else:
                    all_test_probs.append(np.max(probs, axis=1))
            else:
                probs = fold_model.predict_proba(X_test_fold)
                if len(probs.shape) > 1 and probs.shape[1] == 2:
                    all_test_probs.append(probs[:, 1])
                else:
                    all_test_probs.append(probs)

            # Map predictions to strategy signals
            if label_scheme.startswith("binary_outperform"):
                signals = np.where(preds == 1, 1.0, 0.0)
            elif label_scheme.startswith("tertiary"):
                signals = preds
            else:
                signals = np.sign(preds)

            # Strategy returns: signal * forward asset returns
            fold_strat_returns = signals * fwd_returns[test_idx]
            all_strategy_returns.append(fold_strat_returns)
        except ValueError as e:
            continue

    if not all_test_preds:
        console.print("[red]Failed to train on any walk-forward folds.[/red]")
        raise typer.Exit(1)

    test_predictions = np.concatenate(all_test_preds)
    test_actuals = np.concatenate(all_test_y)
    test_strat_returns = np.concatenate(all_strategy_returns)

    valid_mask = ~np.isnan(test_strat_returns) & ~np.isnan(test_predictions) & ~np.isnan(test_actuals)
    clean_strat_returns = test_strat_returns[valid_mask]
    clean_preds = test_predictions[valid_mask]
    clean_actuals = test_actuals[valid_mask]

    console.print("  5. Train final model and compute metrics...")
    report = compute_all_metrics(
        returns=clean_strat_returns,
        predictions=clean_preds,
        labels=clean_actuals,
    )

    if task_type == "classification":
        if label_scheme.startswith("binary_outperform"):
            ece_actual = clean_actuals
        else:
            ece_actual = (clean_actuals > 0).astype(float)
        test_probs_concat = np.concatenate(all_test_probs)[valid_mask]
        ece = compute_ece(test_probs_concat, ece_actual)
    else:
        binary_actual = (clean_actuals > 0).astype(float)
        try:
            scaler = PlattScaler()
            scaler.fit(clean_preds, binary_actual)
            test_probs = scaler.calibrate(clean_preds)
            ece = compute_ece(test_probs, binary_actual)
        except Exception:
            ece = 0.0

    final_model = ModelRegistry.get(model, params=params)
    final_model.fit(features_df, y)
    feature_importance = final_model.get_feature_importance()

    console.print("  6. Save experiment to research/experiments/...")
    metrics_dict = report.to_dict()
    metrics_dict["ece"] = round(ece, 4)

    experiment = Experiment(
        name=f"{model}_{ticker}_{label_scheme}",
        model_name=model,
        label_scheme=label_scheme,
        hyperparameters=final_model.params,
        metrics=metrics_dict,
        feature_importance=feature_importance,
        notes=f"Walk-forward validation on {ticker} using {model} and {label_scheme}.",
    )

    if save:
        tracker = ExperimentTracker()
        exp_path = tracker.log(experiment)
        model_path = exp_path.with_suffix(".pkl")
        with open(model_path, "wb") as f:
            pickle.dump(final_model, f)
        console.print(f"[green]Saved model binary to: {model_path}[/green]")
    else:
        console.print("[dim]Model not saved. Pass --save to persist model artifacts.[/dim]")

    console.print(f"\n[bold green]Training Completed Successfully![/bold green]")
    console.print(f"Total walk-forward folds run: {len(all_test_preds)}")
    console.print(f"Total test samples evaluated: {len(clean_preds)}")

    table = Table(title="Walk-Forward Validation Metrics")
    table.add_column("Metric", style="cyan")
    table.add_column("Value", style="green")

    table.add_row("Sharpe Ratio", f"{report.sharpe_ratio:.4f}")
    table.add_row("Sortino Ratio", f"{report.sortino_ratio:.4f}")
    table.add_row("Max Drawdown", f"{report.max_drawdown:.4f}")
    table.add_row("Annualized Return", f"{report.annualized_return:.4f}")
    table.add_row("Annualized Volatility", f"{report.annualized_volatility:.4f}")
    table.add_row("Hit Rate (Win Rate)", f"{report.hit_rate * 100:.2f}%")
    table.add_row("Profit Factor", f"{report.profit_factor:.4f}")
    table.add_row("ECE (Calibration)", f"{ece:.4f}")
    table.add_row("Information Coefficient (IC)", f"{report.information_coefficient:.4f}")

    console.print(table)


def research_cmd(
    tickers: str = typer.Option("", help="Comma-separated tickers (default: all configured)"),
    models: str = typer.Option("logistic,random_forest,xgboost,lightgbm", help="Models to compare"),
    label_schemes: str = typer.Option("fwd_ret_5d,fwd_ret_10d,fwd_ret_20d", help="Label schemes to test"),
    output: str = typer.Option("research/experiments", help="Output directory"),
) -> None:
    """Run research experiment comparing models across label schemes."""
    console.print("[bold]Research Experiment Runner[/bold]")

    ticker_list = [t.strip() for t in tickers.split(",") if t.strip()] if tickers else None
    model_list = [m.strip() for m in models.split(",")]
    scheme_list = [s.strip() for s in label_schemes.split(",")]

    if not ticker_list:
        settings = Settings.load()
        ticker_list = settings.tickers

    console.print(f"\nTickers: {ticker_list}")
    console.print(f"Models: {model_list}")
    console.print(f"Label schemes: {scheme_list}")
    console.print(f"Output: {output}")

    console.print("\n[yellow]Note: This command requires pre-ingested data.[/yellow]")
    console.print("Run 'fin-prediction ingest' first.")


def portfolio_cmd(
    tickers: str = typer.Option("", help="Comma-separated tickers"),
    method: str = typer.Option("vol_target", help="Weighting method"),
    vol_target: float = typer.Option(0.10, help="Target portfolio volatility"),
) -> None:
    """Construct and analyze portfolio weights."""
    from fin_prediction.portfolio.constructor import PortfolioConstructor, WeightMethod

    console.print("[bold]Portfolio Construction[/bold]")

    ticker_list = [t.strip() for t in tickers.split(",") if t.strip()]
    if not ticker_list:
        settings = Settings.load()
        ticker_list = settings.tickers

    try:
        weight_method = WeightMethod(method)
    except ValueError:
        console.print(f"[red]Unknown method: {method}[/red]")
        console.print(f"Available: {[m.value for m in WeightMethod]}")
        raise typer.Exit(1)

    console.print(f"\nTickers: {ticker_list}")
    console.print(f"Method: {weight_method.value}")
    console.print(f"Vol target: {vol_target}")

    signals = {t: 0.5 for t in ticker_list}
    constructor = PortfolioConstructor(method=weight_method, vol_target=vol_target)
    weights = constructor.construct(signals, tickers=ticker_list)

    table = Table(title="Portfolio Weights")
    table.add_column("Ticker", style="cyan")
    table.add_column("Weight", style="green")

    for t, w in sorted(weights.items()):
        table.add_row(t, f"{w:.4f}")

    console.print(table)


def importance_cmd(
    ticker: str = typer.Argument(..., help="Ticker symbol"),
    model: str = typer.Option("lightgbm", help="Model to analyze"),
    method: str = typer.Option("shap", help="Importance method: shap or permutation"),
    top_n: int = typer.Option(20, help="Number of top features to show"),
) -> None:
    """Analyze feature importance for a trained model."""
    console.print(f"[bold]Feature Importance Analysis[/bold]")
    console.print(f"Ticker: {ticker}")
    console.print(f"Model: {model}")
    console.print(f"Method: {method}")
    console.print(f"Top N: {top_n}")

    console.print("\n[yellow]Note: This command requires a trained model.[/yellow]")
    console.print("Run 'fin-prediction train' first.")


def compare_cmd(
    experiment_dir: str = typer.Option("research/experiments", help="Experiment directory"),
    metric: str = typer.Option("sharpe_ratio", help="Metric to sort by"),
) -> None:
    """Compare all saved experiments."""
    from fin_prediction.research.tracker import ExperimentTracker

    tracker = ExperimentTracker(experiment_dir)
    df = tracker.compare(metric=metric)

    if df.empty:
        console.print("[yellow]No experiments found.[/yellow]")
        return

    table = Table(title=f"Experiment Comparison (sorted by {metric})")
    for col in df.columns[:10]:
        table.add_column(col)

    for _, row in df.head(20).iterrows():
        table.add_row(*[str(row.get(c, ""))[:20] for c in df.columns[:10]])

    console.print(table)
