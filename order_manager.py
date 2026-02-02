"""
Order Management Module
Handles all order-related operations with the Kotak Neo API
"""
import asyncio
from typing import Optional, Dict
from datetime import datetime
from neo_api_client import NeoAPI

from config import config
from models import OrderInfo, OrderStatus, TransactionType
from utils import logger, print_error, print_success, print_warning


class OrderManager:
    """Manages order placement, modification, and cancellation"""
    
    def __init__(self, client: NeoAPI):
        self.client = client
        self._order_cache: Dict[str, OrderInfo] = {}
    
    async def place_market_order(
        self,
        symbol: str,
        exchange_segment: str,
        transaction_type: str,
        quantity: int,
        product: str = "MIS"
    ) -> Optional[OrderInfo]:
        """
        Place a market order
        Returns OrderInfo or None if failed
        """
        try:
            logger.info(f"Placing market order: {transaction_type} {quantity} {symbol}")
            
            for attempt in range(config.max_retries):
                try:
                    response = await asyncio.to_thread(
                        self.client.place_order,
                        exchange_segment=exchange_segment,
                        product=product,
                        price="0",
                        order_type="MKT",
                        quantity=str(quantity),
                        validity="DAY",
                        trading_symbol=symbol,
                        transaction_type=transaction_type,
                        amo="NO",
                        disclosed_quantity="0",
                        market_protection="0",
                        pf="N",
                        trigger_price="0"
                    )
                    
                    if response and response.get('stat') == 'Ok':
                        order_id = response.get('nOrdNo')
                        order_info = OrderInfo(
                            order_id=order_id,
                            status=OrderStatus.OPEN,
                            quantity=quantity
                        )
                        self._order_cache[order_id] = order_info
                        print_success(f"Market order placed: {order_id}")
                        return order_info
                    else:
                        error_msg = response.get('errMsg', 'Unknown error') if response else 'No response'
                        logger.warning(f"Order placement failed (attempt {attempt + 1}): {error_msg}")
                        
                        if attempt < config.max_retries - 1:
                            await asyncio.sleep(config.retry_delay * (attempt + 1))
                        else:
                            print_error(f"Failed to place order after {config.max_retries} attempts: {error_msg}")
                            return None
                
                except Exception as e:
                    logger.error(f"Exception in order placement (attempt {attempt + 1}): {e}")
                    if attempt < config.max_retries - 1:
                        await asyncio.sleep(config.retry_delay * (attempt + 1))
                    else:
                        print_error(f"Order placement exception: {e}")
                        return None
        
        except Exception as e:
            logger.error(f"Critical error in place_market_order: {e}")
            return None
    
    async def place_limit_order(
        self,
        symbol: str,
        exchange_segment: str,
        transaction_type: str,
        quantity: int,
        price: float,
        product: str = "MIS"
    ) -> Optional[OrderInfo]:
        """
        Place a limit order (for target)
        """
        try:
            logger.info(f"Placing limit order: {transaction_type} {quantity} {symbol} @ {price}")
            
            response = await asyncio.to_thread(
                self.client.place_order,
                exchange_segment=exchange_segment,
                product=product,
                price=str(price),
                order_type="L",
                quantity=str(quantity),
                validity="DAY",
                trading_symbol=symbol,
                transaction_type=transaction_type,
                amo="NO",
                disclosed_quantity="0",
                market_protection="0",
                pf="N",
                trigger_price="0"
            )
            
            if response and response.get('stat') == 'Ok':
                order_id = response.get('nOrdNo')
                order_info = OrderInfo(
                    order_id=order_id,
                    status=OrderStatus.OPEN,
                    price=price,
                    quantity=quantity
                )
                self._order_cache[order_id] = order_info
                print_success(f"Limit order placed: {order_id} @ {price}")
                return order_info
            else:
                error_msg = response.get('errMsg', 'Unknown error') if response else 'No response'
                print_error(f"Limit order placement failed: {error_msg}")
                return None
        
        except Exception as e:
            logger.error(f"Exception in place_limit_order: {e}")
            print_error(f"Failed to place limit order: {e}")
            return None
    
    async def place_sl_order(
        self,
        symbol: str,
        exchange_segment: str,
        transaction_type: str,
        quantity: int,
        trigger_price: float,
        product: str = "MIS"
    ) -> Optional[OrderInfo]:
        """
        Place a stop-loss market order
        """
        try:
            logger.info(f"Placing SL order: {transaction_type} {quantity} {symbol} trigger @ {trigger_price}")
            
            response = await asyncio.to_thread(
                self.client.place_order,
                exchange_segment=exchange_segment,
                product=product,
                price="0",
                order_type="SL-M",
                quantity=str(quantity),
                validity="DAY",
                trading_symbol=symbol,
                transaction_type=transaction_type,
                amo="NO",
                disclosed_quantity="0",
                market_protection="0",
                pf="N",
                trigger_price=str(trigger_price)
            )
            
            if response and response.get('stat') == 'Ok':
                order_id = response.get('nOrdNo')
                order_info = OrderInfo(
                    order_id=order_id,
                    status=OrderStatus.OPEN,
                    price=trigger_price,
                    quantity=quantity
                )
                self._order_cache[order_id] = order_info
                print_success(f"SL order placed: {order_id} trigger @ {trigger_price}")
                return order_info
            else:
                error_msg = response.get('errMsg', 'Unknown error') if response else 'No response'
                print_error(f"SL order placement failed: {error_msg}")
                return None
        
        except Exception as e:
            logger.error(f"Exception in place_sl_order: {e}")
            print_error(f"Failed to place SL order: {e}")
            return None
    
    async def cancel_order(self, order_id: str, max_retries: Optional[int] = None) -> bool:
        """
        Cancel an order
        Returns True if successfully cancelled
        """
        if max_retries is None:
            max_retries = config.max_retries
        
        try:
            logger.info(f"Cancelling order: {order_id}")
            
            for attempt in range(max_retries):
                try:
                    response = await asyncio.to_thread(
                        self.client.cancel_order,
                        order_id=order_id
                    )
                    
                    if response and response.get('stat') == 'Ok':
                        if order_id in self._order_cache:
                            self._order_cache[order_id].status = OrderStatus.CANCELLED
                        print_success(f"Order cancelled: {order_id}")
                        return True
                    else:
                        error_msg = response.get('errMsg', 'Unknown error') if response else 'No response'
                        logger.warning(f"Order cancellation failed (attempt {attempt + 1}): {error_msg}")
                        
                        # Check if order is already complete or cancelled
                        if 'already' in error_msg.lower() or 'complete' in error_msg.lower():
                            logger.info(f"Order {order_id} already executed or cancelled")
                            return False
                        
                        if attempt < max_retries - 1:
                            await asyncio.sleep(0.5 * (attempt + 1))
                        else:
                            print_error(f"Failed to cancel order {order_id}: {error_msg}")
                            return False
                
                except Exception as e:
                    logger.error(f"Exception in cancel_order (attempt {attempt + 1}): {e}")
                    if attempt < max_retries - 1:
                        await asyncio.sleep(0.5 * (attempt + 1))
                    else:
                        print_error(f"Failed to cancel order {order_id}: {e}")
                        return False
        
        except Exception as e:
            logger.error(f"Critical error in cancel_order: {e}")
            return False
    
    async def get_order_status(self, order_id: str) -> Optional[Dict]:
        """
        Get current status of an order
        """
        try:
            # Check cache first
            if order_id in self._order_cache:
                cached = self._order_cache[order_id]
                if cached.status in [OrderStatus.COMPLETE, OrderStatus.CANCELLED]:
                    return {
                        'order_id': order_id,
                        'status': cached.status.value,
                        'filled_qty': cached.filled_quantity
                    }
            
            # Fetch from API
            response = await asyncio.to_thread(
                self.client.order_report
            )
            
            if response and isinstance(response, list):
                for order in response:
                    if order.get('nOrdNo') == order_id:
                        status_str = order.get('ordSt', '').lower()
                        
                        # Map status
                        if 'complete' in status_str or 'traded' in status_str:
                            status = OrderStatus.COMPLETE
                        elif 'reject' in status_str:
                            status = OrderStatus.REJECTED
                        elif 'cancel' in status_str:
                            status = OrderStatus.CANCELLED
                        else:
                            status = OrderStatus.OPEN
                        
                        filled_qty = int(order.get('fldQty', 0))
                        
                        # Update cache
                        if order_id in self._order_cache:
                            self._order_cache[order_id].status = status
                            self._order_cache[order_id].filled_quantity = filled_qty
                        
                        return {
                            'order_id': order_id,
                            'status': status.value,
                            'filled_qty': filled_qty,
                            'avg_price': float(order.get('avgPrc', 0))
                        }
            
            return None
        
        except Exception as e:
            logger.error(f"Exception in get_order_status: {e}")
            return None
    
    async def wait_for_order_fill(self, order_id: str, timeout: int = 30) -> Optional[Dict]:
        """
        Wait for an order to be filled
        Returns order details if filled, None if timeout or error
        """
        start_time = datetime.now()
        
        while (datetime.now() - start_time).seconds < timeout:
            status_info = await self.get_order_status(order_id)
            
            if status_info:
                if status_info['status'] == 'complete':
                    logger.info(f"Order {order_id} filled at {status_info.get('avg_price', 'N/A')}")
                    return status_info
                elif status_info['status'] in ['rejected', 'cancelled']:
                    logger.warning(f"Order {order_id} {status_info['status']}")
                    return None
            
            await asyncio.sleep(1)
        
        logger.warning(f"Timeout waiting for order {order_id} to fill")
        return None
