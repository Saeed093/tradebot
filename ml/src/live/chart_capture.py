"""Generate chart images from OHLC data for model inference."""

from pathlib import Path
from datetime import datetime
from typing import Optional

import pandas as pd
import numpy as np


def generate_chart_image(
    ohlc_data: list[dict],
    pair: str,
    timeframe: str,
    output_path: Optional[str] = None,
    width: int = 1200,
    height: int = 800,
) -> str:
    """Generate a candlestick chart image from OHLC data using mplfinance.
    
    Args:
        ohlc_data: List of dicts with keys: time, open, high, low, close, volume
        pair: Currency pair name
        timeframe: Chart timeframe
        output_path: Where to save the image
        width: Image width in pixels
        height: Image height in pixels
    
    Returns:
        Path to the generated image
    """
    try:
        import mplfinance as mpf
    except ImportError:
        raise ImportError("mplfinance required: pip install mplfinance")

    df = pd.DataFrame(ohlc_data)
    df["time"] = pd.to_datetime(df["time"])
    df = df.set_index("time")
    df = df.rename(columns={
        "open": "Open",
        "high": "High",
        "low": "Low",
        "close": "Close",
        "volume": "Volume",
    })

    if output_path is None:
        output_dir = Path("../../outputs/predictions")
        output_dir.mkdir(parents=True, exist_ok=True)
        timestamp = datetime.now().strftime("%Y%m%d_%H%M%S")
        output_path = str(output_dir / f"{pair}_{timeframe}_{timestamp}.png")

    style = mpf.make_mpf_style(
        base_mpf_style="nightclouds",
        rc={"font.size": 9},
    )

    dpi = 100
    fig_width = width / dpi
    fig_height = height / dpi

    mpf.plot(
        df,
        type="candle",
        style=style,
        title=f"{pair} {timeframe}",
        ylabel="Price",
        volume=True if "Volume" in df.columns else False,
        figsize=(fig_width, fig_height),
        savefig=dict(fname=output_path, dpi=dpi, bbox_inches="tight"),
    )

    return output_path


if __name__ == "__main__":
    sample_data = [
        {"time": "2025-01-01 00:00", "open": 1.08, "high": 1.085, "low": 1.078, "close": 1.083, "volume": 100},
        {"time": "2025-01-01 01:00", "open": 1.083, "high": 1.087, "low": 1.081, "close": 1.086, "volume": 120},
        {"time": "2025-01-01 02:00", "open": 1.086, "high": 1.089, "low": 1.084, "close": 1.085, "volume": 90},
    ]
    path = generate_chart_image(sample_data, "EURUSD", "H1")
    print(f"Generated chart: {path}")
