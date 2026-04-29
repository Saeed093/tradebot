"""MetaTrader 5 connection and data retrieval."""

from datetime import datetime
from typing import Optional
from dataclasses import dataclass


@dataclass
class MT5Config:
    account: int = 0
    password: str = ""
    server: str = ""
    path: str = r"C:\Program Files\MetaTrader 5\terminal64.exe"


class MT5Connector:
    """Manages connection to MetaTrader 5 terminal."""

    def __init__(self, config: MT5Config):
        self.config = config
        self._connected = False

    def connect(self) -> bool:
        """Initialize and connect to MT5 terminal."""
        try:
            import MetaTrader5 as mt5

            if not mt5.initialize(path=self.config.path):
                print(f"MT5 initialization failed: {mt5.last_error()}")
                return False

            if self.config.account:
                authorized = mt5.login(
                    self.config.account,
                    password=self.config.password,
                    server=self.config.server,
                )
                if not authorized:
                    print(f"MT5 login failed: {mt5.last_error()}")
                    return False

            self._connected = True
            info = mt5.account_info()
            print(f"Connected to MT5: {info.server}, Balance: {info.balance}")
            return True

        except ImportError:
            print("MetaTrader5 package not installed. Run: pip install MetaTrader5")
            return False

    def disconnect(self):
        """Shutdown MT5 connection."""
        if self._connected:
            import MetaTrader5 as mt5
            mt5.shutdown()
            self._connected = False

    def get_ohlc(
        self,
        symbol: str,
        timeframe: str,
        count: int = 200,
    ) -> Optional[list[dict]]:
        """Fetch OHLC data for a symbol."""
        if not self._connected:
            return None

        import MetaTrader5 as mt5

        tf_map = {
            "M1": mt5.TIMEFRAME_M1,
            "M5": mt5.TIMEFRAME_M5,
            "M15": mt5.TIMEFRAME_M15,
            "M30": mt5.TIMEFRAME_M30,
            "H1": mt5.TIMEFRAME_H1,
            "H4": mt5.TIMEFRAME_H4,
            "D1": mt5.TIMEFRAME_D1,
            "W1": mt5.TIMEFRAME_W1,
        }

        mt5_tf = tf_map.get(timeframe.upper())
        if mt5_tf is None:
            print(f"Invalid timeframe: {timeframe}")
            return None

        rates = mt5.copy_rates_from_pos(symbol, mt5_tf, 0, count)
        if rates is None:
            return None

        return [
            {
                "time": datetime.fromtimestamp(r[0]).isoformat(),
                "open": r[1],
                "high": r[2],
                "low": r[3],
                "close": r[4],
                "volume": r[5],
            }
            for r in rates
        ]

    def get_account_info(self) -> Optional[dict]:
        """Get current account information."""
        if not self._connected:
            return None

        import MetaTrader5 as mt5
        info = mt5.account_info()
        if info is None:
            return None

        return {
            "balance": info.balance,
            "equity": info.equity,
            "margin": info.margin,
            "free_margin": info.margin_free,
            "profit": info.profit,
            "leverage": info.leverage,
        }

    def get_positions(self) -> list[dict]:
        """Get current open positions."""
        if not self._connected:
            return []

        import MetaTrader5 as mt5
        positions = mt5.positions_get()
        if positions is None:
            return []

        return [
            {
                "ticket": p.ticket,
                "symbol": p.symbol,
                "type": "BUY" if p.type == 0 else "SELL",
                "volume": p.volume,
                "price_open": p.price_open,
                "price_current": p.price_current,
                "sl": p.sl,
                "tp": p.tp,
                "profit": p.profit,
                "time": datetime.fromtimestamp(p.time).isoformat(),
            }
            for p in positions
        ]
