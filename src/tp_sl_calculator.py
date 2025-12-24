"""
TP/SL calculator with leverage awareness for Wolf Trading Bot.
Handles all TP/SL calculation modes with proper leverage conversion.
"""

from typing import Optional
from .models import (
    TPSLCalculation, TradeSignal, RuntimeConfig, 
    TPSLMode, TradeDirection, SignalSource
)
from .utils.logging_setup import get_logger

logger = get_logger(__name__)


# SL limits (without leverage)
SL_MIN_PERCENT = 0.5   # Minimum 0.5%
SL_MAX_PERCENT = 5.0   # Maximum 5%

# TP has no limit but has defaults
TP_DEFAULT_PERCENT = 10.0


def convert_percent_with_leverage(percent_without_leverage: float, leverage: int) -> float:
    """
    Convert percentage from without-leverage to with-leverage.
    
    Example with 50× leverage:
    - 1% without leverage = 50% with leverage
    - 10% without leverage = 500% with leverage
    """
    return percent_without_leverage * leverage


def convert_percent_without_leverage(percent_with_leverage: float, leverage: int) -> float:
    """
    Convert percentage from with-leverage to without-leverage.
    """
    return percent_with_leverage / leverage


def enforce_sl_limits(sl_percent: float) -> float:
    """
    Enforce stop loss limits.
    
    Args:
        sl_percent: SL percentage WITHOUT leverage
        
    Returns:
        Adjusted SL percentage within limits
    """
    if sl_percent < SL_MIN_PERCENT:
        logger.warning(f"SL {sl_percent}% below minimum, adjusting to {SL_MIN_PERCENT}%")
        return SL_MIN_PERCENT
    
    if sl_percent > SL_MAX_PERCENT:
        logger.warning(f"SL {sl_percent}% exceeds maximum, capping at {SL_MAX_PERCENT}%")
        return SL_MAX_PERCENT
    
    return sl_percent


def calculate_tp_sl_prices(
    entry_price: float,
    direction: TradeDirection,
    tp_percent: float,
    sl_percent: float,
    leverage: int = 50
) -> TPSLCalculation:
    """
    Calculate TP/SL prices from percentages.
    
    All percentages should be WITHOUT leverage.
    
    Args:
        entry_price: Entry price for the trade
        direction: LONG or SHORT
        tp_percent: Take profit % WITHOUT leverage (e.g., 10 for 10%)
        sl_percent: Stop loss % WITHOUT leverage (e.g., 2 for 2%)
        leverage: Leverage multiplier for display purposes
        
    Returns:
        TPSLCalculation with prices and both leverage/non-leverage percentages
    """
    # Enforce SL limits
    sl_percent = enforce_sl_limits(sl_percent)
    
    # Convert percentages to price distance
    tp_distance = entry_price * (tp_percent / 100)
    sl_distance = entry_price * (sl_percent / 100)
    
    if direction == TradeDirection.LONG:
        tp_price = entry_price + tp_distance
        sl_price = entry_price - sl_distance
    else:  # SHORT
        tp_price = entry_price - tp_distance
        sl_price = entry_price + sl_distance
    
    return TPSLCalculation(
        tp_price=tp_price,
        sl_price=sl_price,
        tp_percent_without_leverage=tp_percent,
        tp_percent_with_leverage=tp_percent * leverage,
        sl_percent_without_leverage=sl_percent,
        sl_percent_with_leverage=sl_percent * leverage,
    )


def calculate_percent_from_prices(
    entry_price: float,
    target_price: float,
    direction: TradeDirection
) -> float:
    """
    Calculate percentage move from entry to target price.
    
    Returns percentage WITHOUT leverage.
    """
    if direction == TradeDirection.LONG:
        return ((target_price - entry_price) / entry_price) * 100
    else:  # SHORT
        return ((entry_price - target_price) / entry_price) * 100


def calculate_tp_sl_from_pnl(
    entry_price: float,
    direction: TradeDirection,
    position_usdt: float,
    target_profit_usdt: float,
    stop_loss_usdt: float,
    leverage: int = 50
) -> TPSLCalculation:
    """
    Calculate TP/SL prices from target PNL in USDT.
    
    Args:
        entry_price: Entry price
        direction: Trade direction
        position_usdt: Position size in USDT
        target_profit_usdt: Target profit in USDT
        stop_loss_usdt: Maximum loss in USDT
        leverage: Leverage multiplier
        
    Returns:
        TPSLCalculation
    """
    # Position value with leverage
    position_value = position_usdt * leverage
    
    # Calculate required price moves
    tp_percent = (target_profit_usdt / position_value) * 100
    sl_percent = (stop_loss_usdt / position_value) * 100
    
    return calculate_tp_sl_prices(entry_price, direction, tp_percent, sl_percent, leverage)


def get_tp_sl_for_signal(
    signal: TradeSignal,
    config: RuntimeConfig,
    entry_price: float
) -> TPSLCalculation:
    """
    Get TP/SL calculation based on configured mode.
    
    Args:
        signal: The trading signal
        config: Runtime configuration
        entry_price: Actual entry price used
        
    Returns:
        TPSLCalculation with TP/SL prices and percentages
    """
    leverage = config.leverage
    
    if config.tp_sl_mode == TPSLMode.MANUAL:
        # Use manual values from config
        tp_percent = config.manual_tp_percent
        sl_percent = config.manual_sl_percent
        
        logger.debug(f"Using MANUAL TP/SL: TP={tp_percent}%, SL={sl_percent}%")
        
    elif config.tp_sl_mode == TPSLMode.FROM_SIGNAL:
        if signal.source == SignalSource.FREE and signal.take_profits and signal.stop_loss:
            # Calculate percentages from signal prices
            if signal.take_profits:
                tp_price = signal.take_profits[0]  # Use first TP target
                tp_percent = abs(calculate_percent_from_prices(
                    entry_price, tp_price, signal.direction
                ))
            else:
                tp_percent = config.fallback_tp_percent
            
            if signal.stop_loss:
                sl_percent = abs(calculate_percent_from_prices(
                    entry_price, signal.stop_loss, signal.direction
                ))
            else:
                sl_percent = config.fallback_sl_percent
            
            logger.debug(f"Using FROM_SIGNAL TP/SL: TP={tp_percent:.2f}%, SL={sl_percent:.2f}%")
        else:
            # VIP signals don't have TP/SL in image - use fallback
            tp_percent = config.fallback_tp_percent
            sl_percent = config.fallback_sl_percent
            
            logger.debug(f"Using FALLBACK TP/SL for VIP: TP={tp_percent}%, SL={sl_percent}%")
            
    elif config.tp_sl_mode == TPSLMode.PNL_BASED:
        # Calculate from target PNL
        return calculate_tp_sl_from_pnl(
            entry_price=entry_price,
            direction=signal.direction,
            position_usdt=config.position_size_usdt,
            target_profit_usdt=config.target_profit_usdt,
            stop_loss_usdt=config.stop_loss_usdt,
            leverage=leverage
        )
    else:
        # Default to manual
        tp_percent = config.manual_tp_percent
        sl_percent = config.manual_sl_percent
    
    return calculate_tp_sl_prices(entry_price, signal.direction, tp_percent, sl_percent, leverage)


def format_tp_sl_display(calc: TPSLCalculation) -> str:
    """
    Format TP/SL calculation for display.
    
    Returns:
        Formatted string showing TP/SL with and without leverage
    """
    return (
        f"TP: {calc.tp_price:.6f} "
        f"({calc.tp_percent_without_leverage:.1f}% / {calc.tp_percent_with_leverage:.0f}% with leverage)\n"
        f"SL: {calc.sl_price:.6f} "
        f"({calc.sl_percent_without_leverage:.1f}% / {calc.sl_percent_with_leverage:.0f}% with leverage)"
    )
