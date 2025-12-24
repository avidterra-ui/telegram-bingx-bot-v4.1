"""
Tests for TP/SL calculator.
"""

import pytest
import sys
sys.path.insert(0, str(__file__).rsplit('/tests', 1)[0])

from src.tp_sl_calculator import (
    convert_percent_with_leverage,
    convert_percent_without_leverage,
    enforce_sl_limits,
    calculate_tp_sl_prices,
    calculate_percent_from_prices,
    calculate_tp_sl_from_pnl,
    get_tp_sl_for_signal,
    SL_MIN_PERCENT,
    SL_MAX_PERCENT,
)
from src.models import (
    TradeDirection, TradeSignal, RuntimeConfig, TPSLMode, SignalSource
)


class TestLeverageConversion:
    """Tests for leverage percentage conversion."""
    
    def test_with_leverage_50x(self):
        """1% without leverage = 50% with 50× leverage."""
        assert convert_percent_with_leverage(1.0, 50) == 50.0
    
    def test_with_leverage_10_percent(self):
        """10% without leverage = 500% with 50× leverage."""
        assert convert_percent_with_leverage(10.0, 50) == 500.0
    
    def test_without_leverage(self):
        """50% with leverage = 1% without 50× leverage."""
        assert convert_percent_without_leverage(50.0, 50) == 1.0
    
    def test_round_trip(self):
        """Converting back and forth should preserve value."""
        original = 5.0
        with_lev = convert_percent_with_leverage(original, 50)
        without_lev = convert_percent_without_leverage(with_lev, 50)
        assert abs(without_lev - original) < 0.001


class TestEnforceSLLimits:
    """Tests for SL limit enforcement."""
    
    def test_within_limits(self):
        """SL within limits should be unchanged."""
        assert enforce_sl_limits(2.0) == 2.0
        assert enforce_sl_limits(3.0) == 3.0
    
    def test_below_minimum(self):
        """SL below minimum should be adjusted."""
        assert enforce_sl_limits(0.1) == SL_MIN_PERCENT
    
    def test_above_maximum(self):
        """SL above maximum should be capped."""
        assert enforce_sl_limits(10.0) == SL_MAX_PERCENT
        assert enforce_sl_limits(100.0) == SL_MAX_PERCENT
    
    def test_at_limits(self):
        """SL at limits should be unchanged."""
        assert enforce_sl_limits(SL_MIN_PERCENT) == SL_MIN_PERCENT
        assert enforce_sl_limits(SL_MAX_PERCENT) == SL_MAX_PERCENT


class TestCalculateTPSLPrices:
    """Tests for TP/SL price calculation."""
    
    def test_long_tp_sl(self):
        """LONG TP should be above entry, SL below."""
        result = calculate_tp_sl_prices(
            entry_price=100.0,
            direction=TradeDirection.LONG,
            tp_percent=10.0,
            sl_percent=2.0,
            leverage=50
        )
        
        assert result.tp_price == 110.0
        assert result.sl_price == 98.0
        assert result.tp_percent_without_leverage == 10.0
        assert result.tp_percent_with_leverage == 500.0
        assert result.sl_percent_without_leverage == 2.0
        assert result.sl_percent_with_leverage == 100.0
    
    def test_short_tp_sl(self):
        """SHORT TP should be below entry, SL above."""
        result = calculate_tp_sl_prices(
            entry_price=100.0,
            direction=TradeDirection.SHORT,
            tp_percent=10.0,
            sl_percent=2.0,
            leverage=50
        )
        
        assert result.tp_price == 90.0
        assert result.sl_price == 102.0
    
    def test_sl_capped(self):
        """SL should be capped at 5%."""
        result = calculate_tp_sl_prices(
            entry_price=100.0,
            direction=TradeDirection.LONG,
            tp_percent=10.0,
            sl_percent=10.0,  # Should be capped to 5%
            leverage=50
        )
        
        assert result.sl_percent_without_leverage == 5.0
        assert result.sl_price == 95.0
        assert result.sl_percent_with_leverage == 250.0


class TestCalculatePercentFromPrices:
    """Tests for percentage calculation from prices."""
    
    def test_long_profit(self):
        """LONG profit percentage should be calculated."""
        pct = calculate_percent_from_prices(100.0, 110.0, TradeDirection.LONG)
        assert abs(pct - 10.0) < 0.001
    
    def test_long_loss(self):
        """LONG loss percentage should be positive (for SL)."""
        pct = calculate_percent_from_prices(100.0, 95.0, TradeDirection.LONG)
        assert abs(pct - (-5.0)) < 0.001
    
    def test_short_profit(self):
        """SHORT profit percentage should be calculated."""
        pct = calculate_percent_from_prices(100.0, 90.0, TradeDirection.SHORT)
        assert abs(pct - 10.0) < 0.001


class TestCalculateTPSLFromPNL:
    """Tests for PNL-based TP/SL calculation."""
    
    def test_pnl_based_long(self):
        """PNL-based calculation for LONG."""
        result = calculate_tp_sl_from_pnl(
            entry_price=100.0,
            direction=TradeDirection.LONG,
            position_usdt=1.0,
            target_profit_usdt=0.5,
            stop_loss_usdt=0.25,
            leverage=50
        )
        
        # With $1 position and 50× leverage = $50 effective
        # $0.5 profit = 1% move without leverage
        # $0.25 loss = 0.5% move without leverage
        assert result.tp_percent_without_leverage == 1.0
        assert result.sl_percent_without_leverage == 0.5


class TestGetTPSLForSignal:
    """Tests for signal-based TP/SL calculation."""
    
    def test_manual_mode(self):
        """Manual mode should use config values."""
        config = RuntimeConfig(
            tp_sl_mode=TPSLMode.MANUAL,
            manual_tp_percent=15.0,
            manual_sl_percent=3.0,
            leverage=50
        )
        
        signal = TradeSignal(
            source=SignalSource.FREE,
            symbol="BTCUSDT",
            direction=TradeDirection.LONG,
        )
        
        result = get_tp_sl_for_signal(signal, config, 100.0)
        
        assert result.tp_percent_without_leverage == 15.0
        assert result.sl_percent_without_leverage == 3.0
    
    def test_from_signal_mode_free(self):
        """From signal mode should use signal values for FREE."""
        config = RuntimeConfig(
            tp_sl_mode=TPSLMode.FROM_SIGNAL,
            leverage=50
        )
        
        signal = TradeSignal(
            source=SignalSource.FREE,
            symbol="BTCUSDT",
            direction=TradeDirection.LONG,
            entry_price=100.0,
            take_profits=[110.0, 120.0],
            stop_loss=95.0,
        )
        
        result = get_tp_sl_for_signal(signal, config, 100.0)
        
        # TP from 100 to 110 = 10%
        assert abs(result.tp_percent_without_leverage - 10.0) < 0.1
        # SL from 100 to 95 = 5%
        assert abs(result.sl_percent_without_leverage - 5.0) < 0.1
    
    def test_from_signal_mode_vip_fallback(self):
        """From signal mode should use fallback for VIP."""
        config = RuntimeConfig(
            tp_sl_mode=TPSLMode.FROM_SIGNAL,
            fallback_tp_percent=12.0,
            fallback_sl_percent=2.5,
            leverage=50
        )
        
        signal = TradeSignal(
            source=SignalSource.VIP,
            symbol="BTCUSDT",
            direction=TradeDirection.LONG,
        )
        
        result = get_tp_sl_for_signal(signal, config, 100.0)
        
        assert result.tp_percent_without_leverage == 12.0
        assert result.sl_percent_without_leverage == 2.5


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
