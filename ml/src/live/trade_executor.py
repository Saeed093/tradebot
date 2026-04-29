"""Execute trades on MetaTrader 5 based on model predictions."""

from dataclasses import dataclass
from typing import Optional
from datetime import datetime


@dataclass
class TradeSignal:
    pair: str
    trade_type: str  # BUY or SELL
    entry_price: float
    stop_loss: float
    take_profit: float
    confidence: float = 0.0
    reasoning: str = ""


@dataclass
class TradeResult:
    success: bool
    ticket: int = 0
    error: str = ""


class TradeExecutor:
    """Execute trades on MT5 with risk management."""

    def __init__(self, risk_percent: float = 1.0, max_daily_loss: float = 100.0):
        self.risk_percent = risk_percent
        self.max_daily_loss = max_daily_loss
        self.daily_pnl = 0.0
        self.last_trade_time: Optional[datetime] = None
        self.cooldown_minutes = 30
        self.enabled = False

    def execute(self, signal: TradeSignal) -> TradeResult:
        """Execute a trade signal on MT5."""
        if not self.enabled:
            return TradeResult(success=False, error="Trading not enabled")

        if not self._check_risk_limits(signal):
            return TradeResult(success=False, error="Risk limits exceeded")

        if not self._check_cooldown():
            return TradeResult(success=False, error="Cooldown period active")

        try:
            import MetaTrader5 as mt5

            lot_size = self._calculate_lot_size(signal)

            order_type = mt5.ORDER_TYPE_BUY if signal.trade_type == "BUY" else mt5.ORDER_TYPE_SELL

            request = {
                "action": mt5.TRADE_ACTION_DEAL,
                "symbol": signal.pair,
                "volume": lot_size,
                "type": order_type,
                "price": signal.entry_price,
                "sl": signal.stop_loss,
                "tp": signal.take_profit,
                "deviation": 10,
                "magic": 234000,
                "comment": "SMC Bot",
                "type_time": mt5.ORDER_TIME_GTC,
                "type_filling": mt5.ORDER_FILLING_IOC,
            }

            result = mt5.order_send(request)
            if result.retcode != mt5.TRADE_RETCODE_DONE:
                return TradeResult(success=False, error=f"Order failed: {result.comment}")

            self.last_trade_time = datetime.now()
            return TradeResult(success=True, ticket=result.order)

        except ImportError:
            return TradeResult(success=False, error="MetaTrader5 not installed")

    def _check_risk_limits(self, signal: TradeSignal) -> bool:
        """Check if trade is within risk limits."""
        if self.daily_pnl <= -self.max_daily_loss:
            return False
        return True

    def _check_cooldown(self) -> bool:
        """Check if cooldown period has elapsed since last trade."""
        if self.last_trade_time is None:
            return True
        elapsed = (datetime.now() - self.last_trade_time).total_seconds() / 60
        return elapsed >= self.cooldown_minutes

    def _calculate_lot_size(self, signal: TradeSignal) -> float:
        """Calculate position size based on risk percentage."""
        try:
            import MetaTrader5 as mt5

            account_info = mt5.account_info()
            if account_info is None:
                return 0.01

            balance = account_info.balance
            risk_amount = balance * (self.risk_percent / 100)

            pip_value = abs(signal.entry_price - signal.stop_loss)
            if "JPY" in signal.pair:
                pip_value *= 100
            else:
                pip_value *= 10000

            if pip_value == 0:
                return 0.01

            lot_size = risk_amount / (pip_value * 10)
            lot_size = max(0.01, min(lot_size, 10.0))
            lot_size = round(lot_size, 2)

            return lot_size

        except (ImportError, Exception):
            return 0.01
