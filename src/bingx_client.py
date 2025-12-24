"""
Secure BingX API client for Wolf Trading Bot.
Implements trading-only operations with minimal permissions.
"""

import time
import hmac
import hashlib
import json
from typing import Optional, Dict, Any, List
from urllib.parse import urlencode
import aiohttp

from .models import TradeDirection, OrderStatus
from .utils.logging_setup import get_logger
from . import feedback

logger = get_logger(__name__)


class BingXError(Exception):
    """Base exception for BingX API errors."""
    pass


class InsufficientBalanceError(BingXError):
    """Not enough balance to place trade."""
    pass


class SymbolNotFoundError(BingXError):
    """Symbol not available on exchange."""
    pass


class OrderFailedError(BingXError):
    """Order placement failed."""
    pass


class SecureBingXClient:
    """
    Secure BingX API client with minimal permissions.
    
    Security measures:
    1. Only uses TRADING endpoints (not withdrawal)
    2. API key should have trading-only permissions
    3. Does NOT access account personal data
    4. All requests signed with HMAC-SHA256
    """
    
    # Permitted endpoints (trading operations only)
    PERMITTED_ENDPOINTS = [
        "/openApi/swap/v2/trade/order",      # Place order
        "/openApi/swap/v2/trade/leverage",   # Set leverage
        "/openApi/swap/v2/trade/allOrders",  # Query orders
        "/openApi/swap/v2/quote/price",      # Get price
        "/openApi/swap/v2/quote/contracts",  # Get contract info
        "/openApi/swap/v2/user/balance",     # Available balance
        "/openApi/swap/v1/trade/fullOrder",  # Full order (TP/SL)
    ]
    
    BASE_URL = "https://open-api.bingx.com"
    
    def __init__(self, api_key: str, api_secret: str):
        """
        Initialize BingX client.
        
        Args:
            api_key: BingX API key (trading permissions only)
            api_secret: BingX API secret
        """
        self.api_key = api_key
        self.api_secret = api_secret
        self._session: Optional[aiohttp.ClientSession] = None
        
        # Cache for contract info
        self._contracts: Dict[str, Dict] = {}
    
    async def _get_session(self) -> aiohttp.ClientSession:
        """Get or create aiohttp session."""
        if self._session is None or self._session.closed:
            self._session = aiohttp.ClientSession()
        return self._session
    
    async def close(self):
        """Close the HTTP session."""
        if self._session and not self._session.closed:
            await self._session.close()
    
    def _sign_request(self, params: Dict[str, Any]) -> str:
        """
        Sign request parameters with HMAC-SHA256.
        """
        # Add timestamp
        params['timestamp'] = int(time.time() * 1000)
        
        # Sort parameters and create query string
        sorted_params = sorted(params.items())
        query_string = urlencode(sorted_params)
        
        # Create signature
        signature = hmac.new(
            self.api_secret.encode('utf-8'),
            query_string.encode('utf-8'),
            hashlib.sha256
        ).hexdigest()
        
        return f"{query_string}&signature={signature}"
    
    async def _request(
        self,
        method: str,
        endpoint: str,
        params: Optional[Dict] = None,
        signed: bool = True
    ) -> Dict[str, Any]:
        """
        Make API request.
        
        Args:
            method: HTTP method (GET, POST, DELETE)
            endpoint: API endpoint
            params: Request parameters
            signed: Whether to sign the request
            
        Returns:
            API response as dictionary
        """
        session = await self._get_session()
        params = params or {}
        
        headers = {
            'X-BX-APIKEY': self.api_key,
            'Content-Type': 'application/json',
        }
        
        url = f"{self.BASE_URL}{endpoint}"
        
        if signed:
            query = self._sign_request(params)
            url = f"{url}?{query}"
        elif params:
            url = f"{url}?{urlencode(params)}"
        
        try:
            async with session.request(method, url, headers=headers) as response:
                data = await response.json()
                
                if response.status != 200:
                    logger.error(f"API error: {response.status} - {data}")
                    raise BingXError(f"API error: {data.get('msg', 'Unknown error')}")
                
                if data.get('code') != 0:
                    error_msg = data.get('msg', 'Unknown error')
                    logger.error(f"BingX error: {error_msg}")
                    
                    if 'insufficient' in error_msg.lower() or 'balance' in error_msg.lower():
                        raise InsufficientBalanceError(error_msg)
                    if 'symbol' in error_msg.lower() and 'not' in error_msg.lower():
                        raise SymbolNotFoundError(error_msg)
                    
                    raise BingXError(error_msg)
                
                return data
                
        except aiohttp.ClientError as e:
            logger.error(f"Network error: {e}")
            raise BingXError(f"Network error: {e}")
    
    async def get_contract_info(self, symbol: str) -> Optional[Dict]:
        """
        Get contract information for a symbol.
        
        Returns:
            Contract info or None if not found
        """
        # Check cache first
        if symbol in self._contracts:
            return self._contracts[symbol]
        
        try:
            response = await self._request(
                'GET',
                '/openApi/swap/v2/quote/contracts',
                signed=False
            )
            
            contracts = response.get('data', [])
            for contract in contracts:
                self._contracts[contract['symbol']] = contract
            
            return self._contracts.get(symbol)
            
        except BingXError as e:
            logger.error(f"Failed to get contract info: {e}")
            return None
    
    async def get_current_price(self, symbol: str) -> Optional[float]:
        """
        Get current market price for a symbol.
        """
        try:
            response = await self._request(
                'GET',
                '/openApi/swap/v2/quote/price',
                params={'symbol': symbol},
                signed=False
            )
            
            data = response.get('data', {})
            if data:
                return float(data.get('price', 0))
            return None
            
        except BingXError as e:
            logger.error(f"Failed to get price for {symbol}: {e}")
            return None
    
    async def get_available_balance(self) -> float:
        """
        Get available USDT balance for trading.
        """
        try:
            response = await self._request(
                'GET',
                '/openApi/swap/v2/user/balance',
                signed=True
            )
            
            balance_data = response.get('data', {}).get('balance', {})
            available = float(balance_data.get('availableMargin', 0))
            logger.debug(f"Available balance: {available} USDT")
            return available
            
        except BingXError as e:
            logger.error(f"Failed to get balance: {e}")
            return 0.0
    
    async def set_leverage(self, symbol: str, leverage: int) -> int:
        """
        Set leverage for a symbol.
        
        Args:
            symbol: Trading symbol
            leverage: Desired leverage
            
        Returns:
            Actual leverage set (may be capped at max)
        """
        # Get max leverage for symbol
        contract = await self.get_contract_info(symbol)
        if contract:
            max_leverage = int(contract.get('maxLongLeverage', 125))
            if leverage > max_leverage:
                logger.warning(f"{symbol}: Requested {leverage}x, max is {max_leverage}x")
                feedback.log_leverage_fallback(symbol, leverage, max_leverage)
                leverage = max_leverage
        
        try:
            await self._request(
                'POST',
                '/openApi/swap/v2/trade/leverage',
                params={
                    'symbol': symbol,
                    'side': 'LONG',
                    'leverage': leverage,
                },
                signed=True
            )
            
            await self._request(
                'POST',
                '/openApi/swap/v2/trade/leverage',
                params={
                    'symbol': symbol,
                    'side': 'SHORT',
                    'leverage': leverage,
                },
                signed=True
            )
            
            feedback.log_leverage_set(symbol, leverage)
            return leverage
            
        except BingXError as e:
            logger.error(f"Failed to set leverage for {symbol}: {e}")
            raise
    
    async def place_limit_order(
        self,
        symbol: str,
        direction: TradeDirection,
        quantity: float,
        price: float,
        tp_price: Optional[float] = None,
        sl_price: Optional[float] = None,
    ) -> Optional[str]:
        """
        Place a limit order with optional TP/SL.
        
        Args:
            symbol: Trading symbol
            direction: LONG or SHORT
            quantity: Order quantity
            price: Limit price
            tp_price: Take profit price
            sl_price: Stop loss price
            
        Returns:
            Order ID if successful
        """
        side = "BUY" if direction == TradeDirection.LONG else "SELL"
        position_side = "LONG" if direction == TradeDirection.LONG else "SHORT"
        
        feedback.log_order_placed("LIMIT", symbol, side, price, quantity)
        
        params = {
            'symbol': symbol,
            'side': side,
            'positionSide': position_side,
            'type': 'LIMIT',
            'quantity': quantity,
            'price': price,
        }
        
        # Add TP/SL if provided
        if tp_price is not None:
            params['takeProfit'] = json.dumps({
                'type': 'TAKE_PROFIT_MARKET',
                'stopPrice': tp_price,
                'price': tp_price,
                'workingType': 'MARK_PRICE',
            })
        
        if sl_price is not None:
            params['stopLoss'] = json.dumps({
                'type': 'STOP_MARKET',
                'stopPrice': sl_price,
                'price': sl_price,
                'workingType': 'MARK_PRICE',
            })
        
        try:
            response = await self._request(
                'POST',
                '/openApi/swap/v2/trade/order',
                params=params,
                signed=True
            )
            
            order_data = response.get('data', {}).get('order', {})
            order_id = order_data.get('orderId')
            
            if order_id:
                logger.info(f"Order placed: {order_id}")
                return str(order_id)
            
            return None
            
        except BingXError as e:
            logger.error(f"Order failed: {e}")
            raise OrderFailedError(str(e))
    
    async def get_order_status(self, symbol: str, order_id: str) -> OrderStatus:
        """
        Get order status.
        """
        try:
            response = await self._request(
                'GET',
                '/openApi/swap/v2/trade/order',
                params={
                    'symbol': symbol,
                    'orderId': order_id,
                },
                signed=True
            )
            
            order_data = response.get('data', {}).get('order', {})
            status = order_data.get('status', '').upper()
            
            status_map = {
                'NEW': OrderStatus.PENDING,
                'PENDING': OrderStatus.PENDING,
                'PARTIALLY_FILLED': OrderStatus.PARTIALLY_FILLED,
                'FILLED': OrderStatus.FILLED,
                'CANCELED': OrderStatus.CANCELLED,
                'CANCELLED': OrderStatus.CANCELLED,
                'FAILED': OrderStatus.FAILED,
            }
            
            return status_map.get(status, OrderStatus.PENDING)
            
        except BingXError as e:
            logger.error(f"Failed to get order status: {e}")
            return OrderStatus.PENDING
    
    async def cancel_order(self, symbol: str, order_id: str) -> bool:
        """
        Cancel an order.
        """
        try:
            await self._request(
                'DELETE',
                '/openApi/swap/v2/trade/order',
                params={
                    'symbol': symbol,
                    'orderId': order_id,
                },
                signed=True
            )
            
            feedback.log_order_cancelled(order_id)
            return True
            
        except BingXError as e:
            logger.error(f"Failed to cancel order: {e}")
            return False
    
    async def wait_for_fill(
        self,
        symbol: str,
        order_id: str,
        timeout_seconds: int = 10,
        poll_interval: float = 0.5
    ) -> OrderStatus:
        """
        Wait for order to be filled.
        
        Args:
            symbol: Trading symbol
            order_id: Order ID to wait for
            timeout_seconds: Maximum time to wait
            poll_interval: Seconds between status checks
            
        Returns:
            Final order status
        """
        start_time = time.time()
        
        while time.time() - start_time < timeout_seconds:
            status = await self.get_order_status(symbol, order_id)
            
            if status in [OrderStatus.FILLED, OrderStatus.CANCELLED, OrderStatus.FAILED]:
                if status == OrderStatus.FILLED:
                    feedback.log_order_filled(order_id, 0)  # Price would need separate lookup
                return status
            
            await asyncio.sleep(poll_interval)
        
        # Timeout - return current status
        return await self.get_order_status(symbol, order_id)
    
    def calculate_quantity(
        self,
        position_usdt: float,
        price: float,
        contract_info: Optional[Dict] = None
    ) -> float:
        """
        Calculate order quantity from USDT amount.
        
        Args:
            position_usdt: Position size in USDT
            price: Current/entry price
            contract_info: Optional contract info for precision
            
        Returns:
            Quantity adjusted for contract specifications
        """
        quantity = position_usdt / price
        
        # Adjust for contract precision if available
        if contract_info:
            size_precision = contract_info.get('quantityPrecision', 4)
            quantity = round(quantity, size_precision)
            
            # Check minimum quantity
            min_qty = float(contract_info.get('minQty', 0))
            if quantity < min_qty:
                logger.warning(f"Quantity {quantity} below minimum {min_qty}")
                quantity = min_qty
        else:
            quantity = round(quantity, 4)
        
        return quantity
    
    def get_permissions_summary(self) -> str:
        """Return human-readable permissions summary."""
        return """
╔══════════════════════════════════════════════════════════════╗
║                    BINGX API PERMISSIONS                      ║
╠══════════════════════════════════════════════════════════════╣
║ ✅ CAN place futures trades                                  ║
║ ✅ CAN set leverage                                          ║
║ ✅ CAN check available balance                               ║
║ ✅ CAN read market prices                                    ║
║ ❌ CANNOT withdraw funds                                     ║
║ ❌ CANNOT access wallet                                      ║
║ ❌ CANNOT access personal account data                       ║
║ ❌ CANNOT transfer funds                                     ║
╚══════════════════════════════════════════════════════════════╝

⚠️  RECOMMENDATION: Create API key with TRADING-ONLY permissions
    and enable IP whitelist in BingX dashboard.
        """


# Import asyncio for sleep
import asyncio
