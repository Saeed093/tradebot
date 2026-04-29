"""Overlay model predictions on chart images."""

from PIL import Image, ImageDraw, ImageFont
from pathlib import Path
from typing import Optional


COLORS = {
    "buy": (34, 197, 94),       # green
    "sell": (239, 68, 68),      # red
    "stop_loss": (249, 115, 22),# orange
    "take_profit": (59, 130, 246),# blue
    "order_block": (168, 85, 247),# purple
    "fvg": (234, 179, 8),       # yellow
    "supply": (239, 68, 68, 60),# red transparent
    "demand": (34, 197, 94, 60),# green transparent
}


def overlay_prediction(
    image_path: str,
    prediction: dict,
    output_path: Optional[str] = None,
    chart_price_range: Optional[tuple[float, float]] = None,
) -> Image.Image:
    """Draw prediction overlays on a chart image.
    
    Args:
        image_path: Path to the original chart image
        prediction: Dict with keys: trade_type, entry_price, stop_loss, take_profit, zones
        output_path: Where to save the annotated image (optional)
        chart_price_range: (low, high) price range visible in the chart
    """
    img = Image.open(image_path).convert("RGBA")
    overlay = Image.new("RGBA", img.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)

    width, height = img.size

    try:
        font = ImageFont.truetype("arial.ttf", 14)
        font_small = ImageFont.truetype("arial.ttf", 11)
    except OSError:
        font = ImageFont.load_default()
        font_small = font

    if chart_price_range:
        low, high = chart_price_range

        def price_to_y(price: float) -> int:
            ratio = (high - price) / (high - low)
            return int(ratio * height * 0.8 + height * 0.1)

        entry = prediction.get("entry_price")
        sl = prediction.get("stop_loss")
        tp = prediction.get("take_profit")
        trade_type = prediction.get("trade_type", "").upper()

        if entry:
            y = price_to_y(entry)
            color = COLORS["buy"] if trade_type == "BUY" else COLORS["sell"]
            draw.line([(0, y), (width, y)], fill=color + (180,), width=2)
            label = f"{'▲' if trade_type == 'BUY' else '▼'} Entry: {entry:.5f}"
            draw.text((10, y - 18), label, fill=color + (255,), font=font)

        if sl:
            y = price_to_y(sl)
            draw.line([(0, y), (width, y)], fill=COLORS["stop_loss"] + (150,), width=1)
            draw.text((10, y + 4), f"SL: {sl:.5f}", fill=COLORS["stop_loss"] + (255,), font=font_small)

        if tp:
            y = price_to_y(tp)
            draw.line([(0, y), (width, y)], fill=COLORS["take_profit"] + (150,), width=1)
            draw.text((10, y + 4), f"TP: {tp:.5f}", fill=COLORS["take_profit"] + (255,), font=font_small)

        for zone in prediction.get("zones", []):
            zone_type = zone.get("type", "")
            y1 = price_to_y(zone["price_start"])
            y2 = price_to_y(zone["price_end"])

            if "order_block" in zone_type:
                fill_color = COLORS["order_block"] + (40,)
                border_color = COLORS["order_block"] + (120,)
            elif "fvg" in zone_type:
                fill_color = COLORS["fvg"] + (30,)
                border_color = COLORS["fvg"] + (100,)
            elif "supply" in zone_type:
                fill_color = (239, 68, 68, 30)
                border_color = (239, 68, 68, 100)
            elif "demand" in zone_type:
                fill_color = (34, 197, 94, 30)
                border_color = (34, 197, 94, 100)
            else:
                fill_color = (128, 128, 128, 30)
                border_color = (128, 128, 128, 100)

            draw.rectangle([(50, min(y1, y2)), (width - 50, max(y1, y2))], fill=fill_color, outline=border_color)
            if zone.get("label"):
                draw.text((55, min(y1, y2) - 14), zone["label"], fill=border_color, font=font_small)

    bias = prediction.get("bias", "")
    badge_color = COLORS["buy"] if bias == "bullish" else COLORS["sell"] if bias == "bearish" else (128, 128, 128)
    draw.rounded_rectangle([(width - 140, 10), (width - 10, 36)], radius=4, fill=badge_color + (200,))
    draw.text((width - 130, 14), f"Bias: {bias.upper()}", fill=(255, 255, 255, 255), font=font)

    result = Image.alpha_composite(img, overlay)
    result = result.convert("RGB")

    if output_path:
        Path(output_path).parent.mkdir(parents=True, exist_ok=True)
        result.save(output_path, quality=95)

    return result


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Overlay predictions on chart")
    parser.add_argument("--image", type=str, required=True)
    parser.add_argument("--output", type=str, default="output.png")
    args = parser.parse_args()

    sample_prediction = {
        "bias": "bearish",
        "trade_type": "SELL",
        "entry_price": 1.0845,
        "stop_loss": 1.0875,
        "take_profit": 1.0790,
        "zones": [
            {"type": "order_block", "price_start": 1.0845, "price_end": 1.0860, "label": "Bearish OB"},
            {"type": "fvg", "price_start": 1.0820, "price_end": 1.0835, "label": "FVG"},
        ],
    }

    overlay_prediction(
        args.image,
        sample_prediction,
        output_path=args.output,
        chart_price_range=(1.0750, 1.0900),
    )
    print(f"Saved annotated chart to {args.output}")
