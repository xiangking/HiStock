"""Data quality validation for the local market database."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal
from uuid import uuid4

from loguru import logger

from histock.adapters.assets.baostock_adapter import BaoStockAdapter
from histock.adapters.assets.types import AssetPrice

from .repository import LocalDailyBar, LocalMarketRepository, QualityCheckRow
from .symbols import tdx_to_internal_ticker


@dataclass(frozen=True)
class FieldTolerance:
    price_abs: float = 0.01
    price_pct: float = 0.001
    volume_pct: float = 0.02


@dataclass(frozen=True)
class ValidationSummary:
    run_id: str
    checked_symbols: int
    checked_rows: int
    failed_checks: int
    warning_checks: int
    saved_checks: int
    started_at: datetime
    completed_at: datetime
    messages: list[str] = field(default_factory=list)


class BaoStockQualityValidator:
    """Validate local TDX daily bars against BaoStock daily K data."""

    def __init__(
        self,
        repository: LocalMarketRepository | None = None,
        baostock_adapter: BaoStockAdapter | None = None,
        tolerance: FieldTolerance | None = None,
    ):
        self.repository = repository or LocalMarketRepository()
        self.baostock_adapter = baostock_adapter or BaoStockAdapter()
        self.tolerance = tolerance or FieldTolerance()

    def validate_symbols(
        self,
        symbols: list[str],
        start_date: date,
        end_date: date,
        save_results: bool = True,
    ) -> ValidationSummary:
        run_id = str(uuid4())
        started_at = datetime.now()
        checks: list[QualityCheckRow] = []
        messages: list[str] = []
        checked_rows = 0

        for symbol in symbols:
            try:
                internal_ticker = tdx_to_internal_ticker(symbol)
            except ValueError as exc:
                messages.append(str(exc))
                continue

            local_bars = self.repository.query_daily_bars(
                symbol=symbol,
                start_date=start_date,
                end_date=end_date,
            )
            if not local_bars:
                messages.append(f"No local bars for {symbol}")
                continue

            reference_prices = self.baostock_adapter.get_historical_prices(
                ticker=internal_ticker,
                start_date=datetime.combine(start_date, datetime.min.time()),
                end_date=datetime.combine(end_date, datetime.min.time()),
                interval="1d",
            )
            reference_by_date = {
                price.timestamp.date(): price for price in reference_prices
            }

            for local_bar in local_bars:
                reference = reference_by_date.get(local_bar.date)
                if reference is None:
                    checks.append(
                        self._build_check(
                            run_id=run_id,
                            symbol=symbol,
                            trading_date=local_bar.date,
                            field="row",
                            local_value=1.0,
                            reference_value=None,
                            status="warning",
                            message="BaoStock has no matching trading date",
                        )
                    )
                    continue

                checked_rows += 1
                checks.extend(self._compare_bar(run_id, local_bar, reference))

        saved_checks = self.repository.save_quality_checks(checks) if save_results else 0
        failed_checks = sum(1 for check in checks if check.status == "failed")
        warning_checks = sum(1 for check in checks if check.status == "warning")
        completed_at = datetime.now()

        logger.info(
            "BaoStock validation run {} completed: symbols={}, rows={}, failed={}, warnings={}",
            run_id,
            len(symbols),
            checked_rows,
            failed_checks,
            warning_checks,
        )
        return ValidationSummary(
            run_id=run_id,
            checked_symbols=len(symbols),
            checked_rows=checked_rows,
            failed_checks=failed_checks,
            warning_checks=warning_checks,
            saved_checks=saved_checks,
            started_at=started_at,
            completed_at=completed_at,
            messages=messages,
        )

    def validate_latest_sample(
        self,
        sample_size: int = 100,
        lookback_days: int = 3,
        save_results: bool = True,
    ) -> ValidationSummary:
        latest_date = self.repository.get_latest_date()
        if latest_date is None:
            now = datetime.now()
            return ValidationSummary(
                run_id=str(uuid4()),
                checked_symbols=0,
                checked_rows=0,
                failed_checks=0,
                warning_checks=0,
                saved_checks=0,
                started_at=now,
                completed_at=now,
                messages=["Local market database has no daily bars"],
            )

        symbols = self.repository.get_symbols(["stock"])[:sample_size]
        start_date = latest_date - timedelta(days=max(lookback_days - 1, 0))
        end_date = latest_date
        return self.validate_symbols(
            symbols=symbols,
            start_date=start_date,
            end_date=end_date,
            save_results=save_results,
        )

    def _compare_bar(
        self,
        run_id: str,
        local_bar: LocalDailyBar,
        reference: AssetPrice,
    ) -> list[QualityCheckRow]:
        field_pairs = [
            ("open", local_bar.open, reference.open_price),
            ("high", local_bar.high, reference.high_price),
            ("low", local_bar.low, reference.low_price),
            ("close", local_bar.close, reference.close_price or reference.price),
            ("volume", float(local_bar.volume), reference.volume),
        ]
        return [
            self._compare_field(
                run_id=run_id,
                symbol=local_bar.symbol,
                trading_date=local_bar.date,
                field=field,
                local_value=local_value,
                reference_value=reference_value,
            )
            for field, local_value, reference_value in field_pairs
        ]

    def _compare_field(
        self,
        run_id: str,
        symbol: str,
        trading_date: date,
        field: str,
        local_value: float | int | Decimal | None,
        reference_value: float | int | Decimal | None,
    ) -> QualityCheckRow:
        local_float = self._to_float(local_value)
        reference_float = self._to_float(reference_value)
        if local_float is None or reference_float is None:
            return self._build_check(
                run_id,
                symbol,
                trading_date,
                field,
                local_float,
                reference_float,
                "warning",
                "Missing comparable value",
            )

        diff_abs = abs(local_float - reference_float)
        base = abs(reference_float) if reference_float != 0 else 1.0
        diff_pct = diff_abs / base

        if field == "volume":
            status = "passed" if diff_pct <= self.tolerance.volume_pct else "failed"
            message = "ok" if status == "passed" else "Volume differs beyond tolerance"
            if status == "failed" and reference_float:
                ratio = local_float / reference_float
                if 99 <= ratio <= 101 or 0.0099 <= ratio <= 0.0101:
                    message = "Volume differs by roughly 100x; check share/lot units"
        else:
            status = (
                "passed"
                if diff_abs <= self.tolerance.price_abs
                or diff_pct <= self.tolerance.price_pct
                else "failed"
            )
            message = "ok" if status == "passed" else "Price differs beyond tolerance"

        return self._build_check(
            run_id,
            symbol,
            trading_date,
            field,
            local_float,
            reference_float,
            status,
            message,
            diff_abs,
            diff_pct,
        )

    def _build_check(
        self,
        run_id: str,
        symbol: str,
        trading_date: date,
        field: str,
        local_value: float | None,
        reference_value: float | None,
        status: str,
        message: str,
        diff_abs: float | None = None,
        diff_pct: float | None = None,
    ) -> QualityCheckRow:
        return QualityCheckRow(
            run_id=run_id,
            checked_at=datetime.now(),
            validator="baostock",
            symbol=symbol,
            date=trading_date,
            field=field,
            local_value=local_value,
            reference_value=reference_value,
            diff_abs=diff_abs,
            diff_pct=diff_pct,
            status=status,
            message=message,
        )

    @staticmethod
    def _to_float(value: float | int | Decimal | None) -> float | None:
        if value is None:
            return None
        return float(value)
