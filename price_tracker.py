"""
Price Tracker Module
Manages live price streaming via WebSocket
"""
import asyncio
import sys
from typing import Dict, Optional, Callable
from datetime import datetime, timedelta
from neo_api_client import NeoAPI

from models import PriceData
from config import config
from utils import logger, print_error, print_warning, format_price, format_timestamp, clear_line


class PriceTracker:
    """Tracks live prices using WebSocket connection"""
    
    def __init__(self, client: NeoAPI):
        self.client = client
        self._prices: Dict[str, PriceData] = {}
        self._subscriptions: Dict[str, dict] = {}  # symbol -> instrument info
        self._is_connected: bool = False
        self._display_task: Optional[asyncio.Task] = None
        self._current_display_symbol: Optional[str] = None
        
        # Setup callbacks
        self.client.on_message = self._on_message
        self.client.on_error = self._on_error
        self.client.on_close = self._on_close
        self.client.on_open = self._on_open
    
    def _on_open(self, message):
        """WebSocket connection opened"""
        self._is_connected = True
        logger.info("WebSocket connected")
    
    def _on_close(self, message):
        """WebSocket connection closed"""
        self._is_connected = False
        logger.warning("WebSocket disconnected")
    
    def _on_error(self, error_message):
        """WebSocket error occurred"""
        logger.error(f"WebSocket error: {error_message}")
    
    def _on_message(self, message):
        """
        Handle incoming WebSocket messages
        Message format varies, typically contains instrument_token and ltp
        """
        try:
            if isinstance(message, dict):
                # Extract price data
                instrument_token = message.get('tk') or message.get('instrument_token')
                ltp = message.get('lp') or message.get('ltp')
                
                if instrument_token and ltp:
                    # Find symbol for this token
                    for symbol, data in self._subscriptions.items():
                        if data.get('instrument_token') == str(instrument_token):
                            # Update price
                            if symbol in self._prices:
                                self._prices[symbol].ltp = float(ltp)
                                self._prices[symbol].last_update = datetime.now()
                            else:
                                self._prices[symbol] = PriceData(
                                    symbol=symbol,
                                    ltp=float(ltp),
                                    last_update=datetime.now(),
                                    exchange_segment=data.get('exchange_segment', ''),
                                    instrument_token=str(instrument_token)
                                )
                            break
        
        except Exception as e:
            logger.error(f"Error processing WebSocket message: {e}")
    
    async def search_and_subscribe(self, symbol: str) -> bool:
        """
        Search for symbol and subscribe to price feed
        Returns True if successful
        """
        try:
            # Search for the symbol
            logger.info(f"Searching for symbol: {symbol}")
            
            # Try common exchange segments
            exchange_segments = ["nse_cm", "bse_cm", "nse_fo"]
            
            for exchange_segment in exchange_segments:
                try:
                    search_result = await asyncio.to_thread(
                        self.client.search_scrip,
                        exchange_segment=exchange_segment,
                        symbol=symbol
                    )
                    
                    if search_result and isinstance(search_result, list) and len(search_result) > 0:
                        # Take the first match
                        scrip = search_result[0]
                        instrument_token = scrip.get('pSymbol') or scrip.get('stkPrc') or scrip.get('trdSymb')
                        trading_symbol = scrip.get('trdSymb', symbol)
                        
                        if instrument_token:
                            # Subscribe to this instrument
                            await self.subscribe_symbol(
                                symbol=symbol,
                                exchange_segment=exchange_segment,
                                instrument_token=str(instrument_token),
                                trading_symbol=trading_symbol
                            )
                            return True
                
                except Exception as e:
                    logger.debug(f"Search failed for {symbol} in {exchange_segment}: {e}")
                    continue
            
            print_error(f"Symbol not found: {symbol}")
            return False
        
        except Exception as e:
            logger.error(f"Exception in search_and_subscribe: {e}")
            print_error(f"Failed to search symbol: {e}")
            return False
    
    async def subscribe_symbol(
        self,
        symbol: str,
        exchange_segment: str,
        instrument_token: str,
        trading_symbol: Optional[str] = None
    ):
        """Subscribe to price feed for a symbol"""
        try:
            if trading_symbol is None:
                trading_symbol = symbol
            
            # Store subscription info
            self._subscriptions[symbol] = {
                'exchange_segment': exchange_segment,
                'instrument_token': instrument_token,
                'trading_symbol': trading_symbol
            }
            
            # Subscribe via WebSocket
            instrument_tokens = [{
                'instrument_token': instrument_token,
                'exchange_segment': exchange_segment
            }]
            
            await asyncio.to_thread(
                self.client.subscribe,
                instrument_tokens=instrument_tokens,
                isIndex=False,
                isDepth=False
            )
            
            logger.info(f"Subscribed to {symbol} ({instrument_token})")
            
        except Exception as e:
            logger.error(f"Exception in subscribe_symbol: {e}")
            raise
    
    def get_ltp(self, symbol: str) -> Optional[float]:
        """Get latest traded price for symbol"""
        if symbol in self._prices:
            price_data = self._prices[symbol]
            
            # Check if price is stale
            age = (datetime.now() - price_data.last_update).seconds
            if age > config.price_stale_threshold:
                logger.warning(f"Price data for {symbol} is {age}s old")
            
            return price_data.ltp
        
        return None
    
    def is_price_fresh(self, symbol: str, max_age_seconds: int = 5) -> bool:
        """Check if price data is fresh (updated recently)"""
        if symbol not in self._prices:
            return False
        
        age = (datetime.now() - self._prices[symbol].last_update).seconds
        return age <= max_age_seconds
    
    async def start_live_display(self, symbol: str, duration: float = 5.0):
        """
        Display live price updates for a symbol on a single line
        Updates in place for specified duration
        """
        self._current_display_symbol = symbol
        start_time = datetime.now()
        
        try:
            while (datetime.now() - start_time).seconds < duration:
                ltp = self.get_ltp(symbol)
                
                if ltp is not None:
                    timestamp = format_timestamp()
                    # Clear line and print updated price
                    clear_line()
                    sys.stdout.write(f"\rCurrent LTP for {symbol}: {format_price(ltp)} (updated at {timestamp})")
                    sys.stdout.flush()
                else:
                    clear_line()
                    sys.stdout.write(f"\rWaiting for price data for {symbol}...")
                    sys.stdout.flush()
                
                await asyncio.sleep(config.price_update_interval)
            
            # Final newline after display ends
            print()
            
        except asyncio.CancelledError:
            print()  # Newline before cancelling
            raise
        
        finally:
            self._current_display_symbol = None
    
    def stop_live_display(self):
        """Stop the current live display"""
        if self._display_task and not self._display_task.done():
            self._display_task.cancel()
    
    def get_instrument_info(self, symbol: str) -> Optional[dict]:
        """Get exchange segment and instrument token for symbol"""
        return self._subscriptions.get(symbol)
