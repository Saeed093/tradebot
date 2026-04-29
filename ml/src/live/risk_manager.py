"""Risk management controls for live trading."""

from dataclasses import dataclass, field
from datetime import datetime, date
from typing import Optional


@dataclass
class RiskConfig:
    max_risk_per_trade_pct: float = 1.0
    max_daily_loss_usd: float = 100.0
    max_daily_trades: int = 5
    cooldown_minutes: int = 30
    max_concurrent_positions: int = 3
    min_risk_reward: float = 1.5
    min_confidence: float = 0.6
    allowed_pairs: list[str] = field(default_factory=lambda: [
        "EURUSD", "GBPUSD", "USDJPY", "XAUUSD",
    ])
    allowed_timeframes: list[str] = field(default_factory=lambda: [
        "M15", "H1", "H4",
    ])


class RiskManager:
    """Enforces risk rules before trade execution."""

    def __init__(self, config: RiskConfig):
        self.config = config
        self.daily_trades: list[dict] = []
        self.daily_pnl: float = 0.0
        self.current_date: date = date.today()

    def _reset_if_new_day(self):
        """Reset daily counters if it's a new trading day."""
        today = date.today()
        if today != self.current_date:
            self.daily_trades = []
            self.daily_pnl = 0.0
            self.current_date = today

    def check_trade_allowed(
        self,
        pair: str,
        trade_type: str,
        entry: float,
        stop_loss: float,
        take_profit: float,
        confidence: float = 0.0,
        current_positions: int = 0,
    ) -> tuple[bool, str]:
        """Check if a trade passes all risk rules. Returns (allowed, reason)."""
        self._reset_if_new_day()

        if pair not in self.config.allowed_pairs:
            return False, f"Pair {pair} not in allowed list"

        if self.daily_pnl <= -self.config.max_daily_loss_usd:
            return False, f"Daily loss limit reached ({self.daily_pnl:.2f})"

        if len(self.daily_trades) >= self.config.max_daily_trades:
            return False, f"Max daily trades reached ({self.config.max_daily_trades})"

        if current_positions >= self.config.max_concurrent_positions:
            return False, f"Max concurrent positions reached ({self.config.max_concurrent_positions})"

        risk = abs(entry - stop_loss)
        reward = abs(take_profit - entry)
        rr = reward / risk if risk > 0 else 0
        if rr < self.config.min_risk_reward:
            return False, f"R:R too low ({rr:.2f} < {self.config.min_risk_reward})"

        if confidence > 0 and confidence < self.config.min_confidence:
            return False, f"Confidence too low ({confidence:.2f} < {self.config.min_confidence})"

        if self.daily_trades:
            last_time = self.daily_trades[-1].get("time")
            if last_time:
                elapsed = (datetime.now() - last_time).total_seconds() / 60
                if elapsed < self.config.cooldown_minutes:
                    remaining = self.config.cooldown_minutes - elapsed
                    return False, f"Cooldown active ({remaining:.0f} min remaining)"

        return True, "Trade allowed"

    def record_trade(self, trade: dict):
        """Record a trade for daily tracking."""
        self._reset_if_new_day()
        trade["time"] = datetime.now()
        self.daily_trades.append(trade)

    def record_pnl(self, pnl_usd: float):
        """Record P&L from a closed trade."""
        self.daily_pnl += pnl_usd

    def get_status(self) -> dict:
        """Get current risk status."""
        self._reset_if_new_day()
        return {
            "daily_trades": len(self.daily_trades),
            "max_daily_trades": self.config.max_daily_trades,
            "daily_pnl": self.daily_pnl,
            "max_daily_loss": self.config.max_daily_loss_usd,
            "remaining_trades": self.config.max_daily_trades - len(self.daily_trades),
            "is_locked": self.daily_pnl <= -self.config.max_daily_loss_usd,
        }
