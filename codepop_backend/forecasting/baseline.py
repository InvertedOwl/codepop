"""The Sprint 2 baseline forecast: each weekday's average usage over the last 8 weeks.

The LLD's model is Prophet (SARIMA for series Prophet can't fit). That arrives in Sprint 3 behind the
same two calls, so RunSupplyForecast doesn't change:

    fit_and_predict(history, start)  -> 30 Predictions with an 80% interval, clipped at 0
    accuracy(history)                -> how the model and "repeat last month" did on the last 30 days

`history` is {date: quantity used} for every day from the first to the last day with data.
"""

import statistics
from collections import defaultdict
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal

MODEL_TYPE = "baseline"
MIN_HISTORY_DAYS = 60  # LLD RunSupplyForecast step 2 (a starting value to tune)
HORIZON_DAYS = 30
LOOKBACK_DAYS = 56  # 8 weeks, so every weekday has 8 samples
HOLDOUT_DAYS = 30
Z_80 = 1.2816  # half-width of a two-sided 80% interval, in standard deviations
CENT = Decimal("0.01")


@dataclass(frozen=True)
class Prediction:
    date: date
    predicted: Decimal
    lower: Decimal
    upper: Decimal


def _money_like(value: float) -> Decimal:
    """A non-negative NUMERIC(10, 2) value. Usage can't be negative (LLD step 3)."""
    return Decimal(str(max(value, 0.0))).quantize(CENT, rounding=ROUND_HALF_UP)


def _fit(history: dict[date, Decimal]) -> tuple[dict[int, float], float, float]:
    """(average by weekday, overall average, standard deviation of the residuals)."""
    days = sorted(history)[-LOOKBACK_DAYS:]
    by_weekday = defaultdict(list)
    for day in days:
        by_weekday[day.weekday()].append(float(history[day]))
    means = {weekday: statistics.fmean(values) for weekday, values in by_weekday.items()}
    overall = statistics.fmean(float(history[d]) for d in days)
    residuals = [float(history[d]) - means[d.weekday()] for d in days]
    sigma = statistics.pstdev(residuals) if len(residuals) > 1 else 0.0
    return means, overall, sigma


def fit_and_predict(history: dict[date, Decimal], start: date, days: int = HORIZON_DAYS) -> list[Prediction]:
    """Predict `days` days from `start`. Clipping all three values at 0 keeps lower <= predicted <= upper."""
    means, overall, sigma = _fit(history)
    predictions = []
    for offset in range(days):
        day = start + timedelta(days=offset)
        mean = means.get(day.weekday(), overall)
        predictions.append(
            Prediction(
                date=day,
                predicted=_money_like(mean),
                lower=_money_like(mean - Z_80 * sigma),
                upper=_money_like(mean + Z_80 * sigma),
            )
        )
    return predictions


def _mape(actual: list[float], predicted: list[float]) -> float | None:
    """Mean absolute percentage error over the days something was used (undefined on zero days)."""
    pairs = [(a, p) for a, p in zip(actual, predicted, strict=True) if a > 0]
    if not pairs:
        return None
    return round(statistics.fmean(abs(a - p) / a for a, p in pairs), 4)


def accuracy(history: dict[date, Decimal]) -> dict:
    """LLD step 4: fit without the last 30 days, then compare with what was used and with simply
    repeating the 30 days before. Needs MIN_HISTORY_DAYS of history (60 = 30 to fit + 30 to check)."""
    days = sorted(history)
    train, test = days[:-HOLDOUT_DAYS], days[-HOLDOUT_DAYS:]
    model = fit_and_predict({d: history[d] for d in train}, test[0], len(test))
    actual = [float(history[d]) for d in test]
    last_month = [float(history[d - timedelta(days=HOLDOUT_DAYS)]) for d in test]
    return {"mape": _mape(actual, [float(p.predicted) for p in model]), "lastMonthMape": _mape(actual, last_month)}


def much_worse_than_last_month(result: dict) -> bool:
    """True when the model's error is over 1.5x that of repeating last month (logged so it can be tuned)."""
    mape, last_month = result.get("mape"), result.get("lastMonthMape")
    return mape is not None and last_month is not None and mape > 1.5 * last_month
