"""Export and parse MetaTrader 5 trade history."""

import pandas as pd
from pathlib import Path
from datetime import datetime
from typing import Optional


def parse_mt5_csv(filepath: Path) -> pd.DataFrame:
    """Parse an MT5-exported trade history CSV file."""
    df = pd.read_csv(filepath)

    column_mapping = {
        "Time": "entry_time",
        "Open Time": "entry_time",
        "Close Time": "exit_time",
        "Symbol": "pair",
        "Type": "trade_type",
        "Volume": "volume",
        "Price": "entry_price",
        "Open Price": "entry_price",
        "Close Price": "exit_price",
        "S / L": "stop_loss",
        "T / P": "take_profit",
        "Profit": "pnl_dollars",
        "Commission": "commission",
        "Swap": "swap",
    }

    renamed = {}
    for old_name, new_name in column_mapping.items():
        if old_name in df.columns:
            renamed[old_name] = new_name
    df = df.rename(columns=renamed)

    if "trade_type" in df.columns:
        df["trade_type"] = df["trade_type"].str.upper().str.strip()
        df["trade_type"] = df["trade_type"].replace({
            "BUY": "BUY",
            "SELL": "SELL",
            "BUY LIMIT": "BUY",
            "SELL LIMIT": "SELL",
            "BUY STOP": "BUY",
            "SELL STOP": "SELL",
        })

    if "entry_time" in df.columns:
        df["entry_time"] = pd.to_datetime(df["entry_time"], errors="coerce")
    if "exit_time" in df.columns:
        df["exit_time"] = pd.to_datetime(df["exit_time"], errors="coerce")

    if "pnl_dollars" in df.columns and "entry_price" in df.columns and "exit_price" in df.columns:
        df["outcome"] = df["pnl_dollars"].apply(
            lambda x: "win" if x > 0 else ("loss" if x < 0 else "breakeven")
        )

    return df


def calculate_pips(row: pd.Series) -> Optional[float]:
    """Calculate pip difference between entry and exit."""
    if pd.isna(row.get("entry_price")) or pd.isna(row.get("exit_price")):
        return None

    pair = str(row.get("pair", "")).upper()
    diff = row["exit_price"] - row["entry_price"]

    if row.get("trade_type") == "SELL":
        diff = -diff

    if "JPY" in pair:
        return diff * 100
    return diff * 10000


def to_trade_records(df: pd.DataFrame) -> list[dict]:
    """Convert DataFrame to list of trade record dicts for database insertion."""
    if "pnl_pips" not in df.columns:
        df["pnl_pips"] = df.apply(calculate_pips, axis=1)

    records = []
    for _, row in df.iterrows():
        record = {
            "pair": row.get("pair", ""),
            "trade_type": row.get("trade_type", ""),
            "entry_price": row.get("entry_price"),
            "exit_price": row.get("exit_price"),
            "stop_loss": row.get("stop_loss"),
            "take_profit": row.get("take_profit"),
            "entry_time": row.get("entry_time"),
            "exit_time": row.get("exit_time"),
            "pnl_pips": row.get("pnl_pips"),
            "pnl_dollars": row.get("pnl_dollars"),
            "outcome": row.get("outcome"),
            "source": "backtest",
        }
        record = {k: v for k, v in record.items() if pd.notna(v)}
        records.append(record)

    return records


if __name__ == "__main__":
    import sys

    if len(sys.argv) > 1:
        path = Path(sys.argv[1])
        if path.exists():
            df = parse_mt5_csv(path)
            print(f"Parsed {len(df)} trades")
            print(df.head())
            records = to_trade_records(df)
            print(f"\nReady to insert {len(records)} records")
