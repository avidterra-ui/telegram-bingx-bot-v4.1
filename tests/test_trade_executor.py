"""
Tests for trade executor with multi-signal support.
"""

import pytest
from datetime import datetime
from unittest.mock import AsyncMock, MagicMock, patch

import sys
import os
sys.path.insert(0, os.path.join(os.path.dirname(__file__), '..'))

from src.models import (
    RuntimeConfig, TradeSignal, TradeDirection, SignalSource,
    TPSLMode, OrderDetails, OrderStatus
)
from src.trade_executor import TradeExecutor, DryRunExecutor


class TestDuplicateTradeDetection:
    """Test duplicate trade detection with configurable max trades."""
    
    @pytest.fixture
    def config_single_trade(self):
        """Config allowing only 1 trade per symbol/direction per day."""
        return RuntimeConfig(
            enable_vip_signals=True,
            enable_free_signals=True,
            position_size_usdt=1.0,
            leverage=50,
            tp_sl_mode=TPSLMode.MANUAL,
            manual_tp_percent=10.0,
            manual_sl_percent=2.0,
            price_tolerance_percent=0.03,
            dry_run=True,
            allow_opposite_direction_same_day=True,
            max_same_direction_trades_per_day=1,
        )
    
    @pytest.fixture
    def config_multi_trade(self):
        """Config allowing 3 trades per symbol/direction per day."""
        return RuntimeConfig(
            enable_vip_signals=True,
            enable_free_signals=True,
            position_size_usdt=1.0,
            leverage=50,
            tp_sl_mode=TPSLMode.MANUAL,
            manual_tp_percent=10.0,
            manual_sl_percent=2.0,
            price_tolerance_percent=0.03,
            dry_run=True,
            allow_opposite_direction_same_day=True,
            max_same_direction_trades_per_day=3,
        )
    
    @pytest.fixture
    def config_unlimited(self):
        """Config allowing unlimited trades per symbol/direction per day."""
        return RuntimeConfig(
            enable_vip_signals=True,
            enable_free_signals=True,
            position_size_usdt=1.0,
            leverage=50,
            tp_sl_mode=TPSLMode.MANUAL,
            manual_tp_percent=10.0,
            manual_sl_percent=2.0,
            price_tolerance_percent=0.03,
            dry_run=True,
            allow_opposite_direction_same_day=True,
            max_same_direction_trades_per_day=0,  # Unlimited
        )
    
    @pytest.fixture
    def config_no_opposite(self):
        """Config NOT allowing opposite direction trades."""
        return RuntimeConfig(
            enable_vip_signals=True,
            enable_free_signals=True,
            position_size_usdt=1.0,
            leverage=50,
            tp_sl_mode=TPSLMode.MANUAL,
            manual_tp_percent=10.0,
            manual_sl_percent=2.0,
            price_tolerance_percent=0.03,
            dry_run=True,
            allow_opposite_direction_same_day=False,
            max_same_direction_trades_per_day=1,
        )
    
    def test_first_trade_allowed(self, config_single_trade):
        """First trade on a symbol should be allowed."""
        executor = DryRunExecutor(config_single_trade)
        
        # First LONG on BTCUSDT should be allowed
        is_dup = executor._is_duplicate_trade("BTCUSDT", TradeDirection.LONG)
        assert is_dup is False
    
    def test_same_direction_blocked_after_max(self, config_single_trade):
        """Same direction should be blocked after max reached."""
        executor = DryRunExecutor(config_single_trade)
        
        # Execute first LONG
        executor._mark_trade_executed("BTCUSDT", TradeDirection.LONG)
        
        # Second LONG should be blocked
        is_dup = executor._is_duplicate_trade("BTCUSDT", TradeDirection.LONG)
        assert is_dup is True
    
    def test_opposite_direction_allowed_when_enabled(self, config_single_trade):
        """Opposite direction should be allowed when config allows it."""
        executor = DryRunExecutor(config_single_trade)
        
        # Execute LONG
        executor._mark_trade_executed("BTCUSDT", TradeDirection.LONG)
        
        # SHORT should still be allowed
        is_dup = executor._is_duplicate_trade("BTCUSDT", TradeDirection.SHORT)
        assert is_dup is False
    
    def test_opposite_direction_blocked_when_disabled(self, config_no_opposite):
        """Opposite direction should be blocked when config disables it."""
        executor = DryRunExecutor(config_no_opposite)
        
        # Execute LONG
        executor._mark_trade_executed("BTCUSDT", TradeDirection.LONG)
        
        # SHORT should be blocked
        is_dup = executor._is_duplicate_trade("BTCUSDT", TradeDirection.SHORT)
        assert is_dup is True
    
    def test_multiple_same_direction_allowed_with_higher_max(self, config_multi_trade):
        """Multiple same direction trades allowed up to max."""
        executor = DryRunExecutor(config_multi_trade)
        
        # Execute 3 LONGs
        for i in range(3):
            is_dup = executor._is_duplicate_trade("BTCUSDT", TradeDirection.LONG)
            assert is_dup is False, f"Trade {i+1} should be allowed"
            executor._mark_trade_executed("BTCUSDT", TradeDirection.LONG)
        
        # 4th LONG should be blocked
        is_dup = executor._is_duplicate_trade("BTCUSDT", TradeDirection.LONG)
        assert is_dup is True, "4th trade should be blocked"
    
    def test_unlimited_trades_allowed(self, config_unlimited):
        """Unlimited trades should be allowed when max=0."""
        executor = DryRunExecutor(config_unlimited)
        
        # Execute 10 LONGs - all should be allowed
        for i in range(10):
            is_dup = executor._is_duplicate_trade("BTCUSDT", TradeDirection.LONG)
            assert is_dup is False, f"Trade {i+1} should be allowed (unlimited mode)"
            executor._mark_trade_executed("BTCUSDT", TradeDirection.LONG)
    
    def test_different_symbols_independent(self, config_single_trade):
        """Different symbols should have independent tracking."""
        executor = DryRunExecutor(config_single_trade)
        
        # Execute LONG on BTCUSDT
        executor._mark_trade_executed("BTCUSDT", TradeDirection.LONG)
        
        # LONG on ETHUSDT should still be allowed
        is_dup = executor._is_duplicate_trade("ETHUSDT", TradeDirection.LONG)
        assert is_dup is False
    
    def test_trade_count_tracking(self, config_multi_trade):
        """Trade counts should be tracked correctly."""
        executor = DryRunExecutor(config_multi_trade)
        
        # Initially 0
        count = executor._get_trade_count("BTCUSDT", TradeDirection.LONG)
        assert count == 0
        
        # After 1 trade
        executor._mark_trade_executed("BTCUSDT", TradeDirection.LONG)
        count = executor._get_trade_count("BTCUSDT", TradeDirection.LONG)
        assert count == 1
        
        # After 2 trades
        executor._mark_trade_executed("BTCUSDT", TradeDirection.LONG)
        count = executor._get_trade_count("BTCUSDT", TradeDirection.LONG)
        assert count == 2
        
        # SHORT should still be 0
        count = executor._get_trade_count("BTCUSDT", TradeDirection.SHORT)
        assert count == 0


class TestDryRunExecutor:
    """Test dry run executor."""
    
    @pytest.fixture
    def config(self):
        return RuntimeConfig(
            enable_vip_signals=True,
            enable_free_signals=True,
            position_size_usdt=1.0,
            leverage=50,
            tp_sl_mode=TPSLMode.MANUAL,
            manual_tp_percent=10.0,
            manual_sl_percent=2.0,
            price_tolerance_percent=0.03,
            dry_run=True,
            allow_opposite_direction_same_day=True,
            max_same_direction_trades_per_day=2,
        )
    
    @pytest.fixture
    def sample_signal(self):
        return TradeSignal(
            source=SignalSource.FREE,
            symbol="BTCUSDT",
            direction=TradeDirection.LONG,
            entry_price=50000.0,
            take_profits=[51000.0, 52000.0],
            stop_loss=49000.0,
            leverage=50,
            timestamp=datetime.now(),
            raw_text="Test signal",
            message_id=12345,
        )
    
    @pytest.mark.asyncio
    async def test_dry_run_executes_signal(self, config, sample_signal):
        """Dry run should simulate trade execution."""
        executor = DryRunExecutor(config)
        
        with patch('src.trade_executor.feedback'):
            order = await executor.execute_signal(sample_signal)
        
        assert order is not None
        assert order.symbol == "BTCUSDT"
        assert order.direction == TradeDirection.LONG
        assert order.status == OrderStatus.FILLED
        assert "DRY_RUN" in order.order_id
    
    @pytest.mark.asyncio
    async def test_dry_run_respects_duplicate_limit(self, config, sample_signal):
        """Dry run should respect duplicate trade limits."""
        executor = DryRunExecutor(config)
        
        with patch('src.trade_executor.feedback'):
            # First trade should succeed
            order1 = await executor.execute_signal(sample_signal)
            assert order1 is not None
            
            # Second trade should succeed (max=2)
            order2 = await executor.execute_signal(sample_signal)
            assert order2 is not None
            
            # Third trade should be blocked
            order3 = await executor.execute_signal(sample_signal)
            assert order3 is None


class TestRuntimeConfigDefaults:
    """Test RuntimeConfig default values."""
    
    def test_default_max_same_direction_trades(self):
        """Default max_same_direction_trades_per_day should be 1."""
        config = RuntimeConfig()
        assert config.max_same_direction_trades_per_day == 1
    
    def test_to_dict_includes_new_fields(self):
        """to_dict() should include new configuration fields."""
        config = RuntimeConfig(
            allow_opposite_direction_same_day=True,
            max_same_direction_trades_per_day=5,
        )
        d = config.to_dict()
        
        assert 'allow_opposite_direction_same_day' in d
        assert d['allow_opposite_direction_same_day'] is True
        assert 'max_same_direction_trades_per_day' in d
        assert d['max_same_direction_trades_per_day'] == 5


if __name__ == "__main__":
    pytest.main([__file__, "-v"])
