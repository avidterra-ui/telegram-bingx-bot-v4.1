"""
Message classification for Wolf Trading Bot.
Classifies incoming Telegram messages into signal types.
"""

import re
from typing import Optional, Tuple
from telethon.tl.types import Message

from .models import SignalType
from .utils.logging_setup import get_logger

logger = get_logger(__name__)


# Results/promotional post patterns - if 2+ match, it's a results post
RESULTS_POST_PATTERNS = [
    # Header patterns
    r"TRADE\s*RESULTS?",
    r"PREMIUM\s*TRADE\s*RESULT",
    r"WOLF\s*PREMIUM\s*TRADE\s*RESULT",
    
    # Achievement indicators
    r"Target\s*\d+\s*Achieved",
    r"Take[- ]?Profit\s*Target\s*\d+\s*Achieved",
    r"ALHUMDULILAH",
    r"MASHA\s*ALLAH",
    
    # Profit announcement
    r"\+\s*\d+(\.\d+)?%\s*PROFIT",
    r"with\s*the\s*Profit\s*of",
    r"Profit\s*of\s*:\s*\+?\d+",
    
    # Closing indicators
    r"CLOSE\s*\d+%\s*NOW",
    r"CLOSE\s*NOW",
    r"CLOSED\s*(IN|WITH)\s*PROFIT",
    
    # Promotional
    r"PROOF",
    r"JOIN\s*(VIP|NOW|US|BITUNIX)",
    r"DAILY\s*(PROFIT|RESULT)",
    r"WEEKLY\s*(PROFIT|RESULT)",
]

# Required fields for FREE signal detection
FREE_SIGNAL_REQUIRED_PATTERNS = [
    r"COIN\s*NAME|#[A-Z0-9]+/USDT?|[A-Z]{2,}USDT",  # Symbol
    r"\b(LONG|SHORT)\b",  # Direction
    r"ENTRY\s*(PRICE)?|ENTRY\s*[:\-]?\s*\d",  # Entry
]


def is_results_post(text: str) -> bool:
    """
    Detect if message is a results/update post (NOT a new signal).
    Returns True if 2+ patterns match.
    """
    if not text:
        return False
    
    matches = sum(1 for p in RESULTS_POST_PATTERNS if re.search(p, text, re.IGNORECASE))
    return matches >= 2


def has_required_signal_fields(text: str) -> bool:
    """
    Check if text contains required fields for a free signal.
    Returns True if all required patterns are found.
    """
    if not text:
        return False
    
    for pattern in FREE_SIGNAL_REQUIRED_PATTERNS:
        if not re.search(pattern, text, re.IGNORECASE):
            return False
    return True


def is_vip_forward(message: Message, vip_title: str = "WOLF OFFICIAL VIP") -> bool:
    """
    Check if message is forwarded from VIP channel.
    
    Args:
        message: Telegram message object
        vip_title: Title of VIP channel to match
        
    Returns:
        True if message is forwarded from VIP channel
    """
    if not message.forward:
        return False
    
    # Check forward_from_chat (channel forwards)
    if hasattr(message.forward, 'chat') and message.forward.chat:
        chat = message.forward.chat
        if hasattr(chat, 'title') and chat.title:
            # Case-insensitive partial match
            if vip_title.lower() in chat.title.lower():
                return True
    
    # Some forwards might have from_id instead
    if hasattr(message.forward, 'from_name') and message.forward.from_name:
        if vip_title.lower() in message.forward.from_name.lower():
            return True
    
    return False


def is_first_vip_signal(message: Message) -> bool:
    """
    CRITICAL: Determine if this is the FIRST VIP signal or a reply/update.
    
    Only the FIRST forwarded post should be traded.
    Subsequent replies with PNL updates must be IGNORED.
    
    Returns:
        True if this is the first signal (tradeable)
        False if this is a reply/update (should be ignored)
    """
    # Rule 1: If it's a reply to another message, it's NOT the first signal
    if message.reply_to is not None:
        logger.debug("Message is a reply - not first signal")
        return False
    
    # Rule 2: Check caption for result indicators
    text = message.text or message.message or ""
    if hasattr(message, 'caption') and message.caption:
        text = message.caption
    
    # Result indicators that indicate this is an UPDATE, not a new signal
    RESULT_INDICATORS = [
        r"Target\s*\d+\s*Achieved",
        r"CLOSE\s*\d+%\s*NOW",
        r"with\s*the\s*Profit\s*of",
        r"\+\d+(\.\d+)?%\s*PROFIT",
        r"ALHUMDULILAH.*Achieved",
        r"TRADE\s*RESULT",
        r"CLOSED\s*(IN|WITH)",
    ]
    
    for pattern in RESULT_INDICATORS:
        if re.search(pattern, text, re.IGNORECASE):
            logger.debug(f"Result indicator found: {pattern}")
            return False  # This is a result update
    
    return True  # This is the first signal


def classify_message(
    message: Message,
    vip_channel_title: str = "WOLF OFFICIAL VIP",
    enable_vip: bool = True,
    enable_free: bool = True
) -> Tuple[SignalType, str]:
    """
    Classify incoming message type.
    
    Args:
        message: Telegram message object
        vip_channel_title: Title to identify VIP forwards
        enable_vip: Whether VIP signals are enabled
        enable_free: Whether FREE signals are enabled
    
    Returns:
        Tuple of (SignalType, reason_string)
    """
    text = message.text or message.message or ""
    if hasattr(message, 'caption') and message.caption:
        text = message.caption
    
    # Check if forwarded from VIP channel
    is_vip = is_vip_forward(message, vip_channel_title)
    
    # VIP Forward handling
    if is_vip:
        # Check if VIP signals are enabled
        if not enable_vip:
            return SignalType.UNKNOWN, "VIP signals disabled"
        
        # Check if it's a reply to another message
        if message.reply_to is not None:
            return SignalType.VIP_REPLY, "Reply to another message"
        
        # Check for result indicators in caption
        if is_results_post(text):
            return SignalType.VIP_REPLY, "Contains result indicators"
        
        # Check if has photo (required for VIP signal)
        if message.photo:
            return SignalType.VIP_SIGNAL, "Valid VIP signal with image"
        else:
            return SignalType.PROMOTIONAL, "VIP forward without photo"
    
    # Not forwarded - check for free signal
    else:
        # Check if FREE signals are enabled
        if not enable_free:
            return SignalType.UNKNOWN, "FREE signals disabled"
        
        # Check for results/promotional content
        if is_results_post(text):
            return SignalType.PROMOTIONAL, "Results/promotional post"
        
        # Check for required signal fields
        if has_required_signal_fields(text):
            return SignalType.FREE_SIGNAL, "Valid FREE signal"
        
        return SignalType.UNKNOWN, "Missing required signal fields"


def extract_forward_source(message: Message) -> Optional[str]:
    """
    Extract the source channel name from a forwarded message.
    
    Returns:
        Channel name/title or None
    """
    if not message.forward:
        return None
    
    if hasattr(message.forward, 'chat') and message.forward.chat:
        if hasattr(message.forward.chat, 'title'):
            return message.forward.chat.title
    
    if hasattr(message.forward, 'from_name'):
        return message.forward.from_name
    
    return None
