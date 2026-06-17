"""Parser for TongDaXin daily .day files."""

from __future__ import annotations

import struct
from dataclasses import dataclass
from datetime import date, datetime
from pathlib import Path
from typing import Iterable, Iterator

from .symbols import classify_tdx_symbol, price_scale_for_tdx_symbol

TDX_DAY_RECORD_SIZE = 32
TDX_DAY_STRUCT = struct.Struct("<IIIIIfII")


@dataclass(frozen=True)
class TdxDailyBar:
    symbol: str
    date: date
    open: float
    high: float
    low: float
    close: float
    amount: float
    volume: int
    asset_class: str


def _symbol_from_day_file(path: Path) -> str:
    name = path.name.lower().replace("\\", "/").split("/")[-1]
    stem = Path(name).stem
    if len(stem) >= 8 and stem[:2] in {"sh", "sz", "bj"}:
        return stem[:8]

    stem = path.stem.lower()
    if len(stem) >= 8 and stem[:2] in {"sh", "sz", "bj"}:
        return stem[:8]

    raise ValueError(f"Cannot derive TDX symbol from day file: {path}")


def parse_day_file(path: str | Path) -> list[TdxDailyBar]:
    """Parse a TDX .day file into daily bars."""
    file_path = Path(path)
    symbol = _symbol_from_day_file(file_path)
    scale = price_scale_for_tdx_symbol(symbol)
    asset_class = classify_tdx_symbol(symbol).value

    raw = file_path.read_bytes()
    if len(raw) % TDX_DAY_RECORD_SIZE != 0:
        raise ValueError(
            f"Invalid .day file size for {file_path}: {len(raw)} bytes is not "
            f"a multiple of {TDX_DAY_RECORD_SIZE}"
        )

    bars: list[TdxDailyBar] = []
    for offset in range(0, len(raw), TDX_DAY_RECORD_SIZE):
        (
            raw_date,
            raw_open,
            raw_high,
            raw_low,
            raw_close,
            amount,
            volume,
            _reserved,
        ) = TDX_DAY_STRUCT.unpack_from(raw, offset)

        try:
            trading_date = datetime.strptime(str(raw_date), "%Y%m%d").date()
        except ValueError as exc:
            raise ValueError(
                f"Invalid trading date {raw_date} in {file_path} at offset {offset}"
            ) from exc

        bars.append(
            TdxDailyBar(
                symbol=symbol,
                date=trading_date,
                open=raw_open / scale,
                high=raw_high / scale,
                low=raw_low / scale,
                close=raw_close / scale,
                amount=float(amount),
                volume=int(volume),
                asset_class=asset_class,
            )
        )

    return bars


def iter_day_files(day_file_dir: str | Path) -> Iterator[Path]:
    """Yield TDX .day files from a directory, including flattened Windows names."""
    root = Path(day_file_dir)
    for path in root.rglob("*.day"):
        name = path.name.lower()
        stem = path.stem.lower()
        if stem[:2] in {"sh", "sz", "bj"} or any(
            marker in name for marker in ("sh\\", "sz\\", "bj\\")
        ):
            yield path


def parse_day_dir(day_file_dir: str | Path) -> Iterable[TdxDailyBar]:
    """Parse all TDX .day files under a directory."""
    for path in iter_day_files(day_file_dir):
        yield from parse_day_file(path)
