"""
Trade Coordinator
Orchestrates the complete trade lifecycle from entry to exit
"""
import asyncio
import uuid
from typing import Dict, Optional
from datetime import datetime

from models import TradeState, TradeStatus, TransactionType, OrderInfo, OrderStatus
from order_manager import OrderManager
from price_tracker import PriceTracker
from oco_manager import OCOManager
from config import config
from utils import logger, print_success, print_error, print_warning, print_info, format_price


class TradeCoordinator:
    """Coordinates complete trade execution with OCO logic"""
    
    def __init__(
        self,
        order_manager: OrderManager,
        price_tracker: PriceTracker,
        oco_manager: OCOManager
    ):
        self.order_manager = order_manager
        self.price_tracker = price_tracker
        self.oco_manager = oco_manager
        
        # Track active trades
        self.active_trades: Dict[str, TradeState] = {}
        self._trade_tasks: Dict[str, asyncio.Task] = {}
    
    async def execute_trade(
        self,
        symbol: str,
        transaction_type: str,
        quantity: int,
        sl_points: float,
        target_points: float
    ) -> Optional[str]:
        """
        Execute a complete trade with OCO exit orders
        Returns trade_id if successful, None if failed
        This method returns immediately after spawning the trade task
        """
        # Check concurrent trade limit
        if len(self.active_trades) >= config.max_concurrent_trades:
            print_error(f"Maximum concurrent trades limit reached ({config.max_concurrent_trades})")
            print_warning("Please wait for some trades to complete before entering new ones")
            return None
        
        # Generate unique trade ID
        trade_id = f"T{datetime.now().strftime('%H%M%S')}{str(uuid.uuid4())[:4]}"
        
        # Normalize transaction type
        trans_type = TransactionType.BUY if transaction_type.upper() in ['B', 'BUY'] else TransactionType.SELL
        
        # Create trade state
        trade = TradeState(
            trade_id=trade_id,
            symbol=symbol,
            transaction_type=trans_type,
            quantity=quantity,
            sl_points=sl_points,
            target_points=target_points,
            status=TradeStatus.PENDING
        )
        
        # Add to active trades
        self.active_trades[trade_id] = trade
        
        # Start trade execution in background
        task = asyncio.create_task(self._execute_trade_workflow(trade))
        self._trade_tasks[trade_id] = task
        
        print_info(f"Trade {trade_id} initiated for {symbol}")
        return trade_id
    
    async def _execute_trade_workflow(self, trade: TradeState):
        """
        Execute the complete trade workflow
        This runs as a background task
        """
        trade_id = trade.trade_id
        symbol = trade.symbol
        
        try:
            # Step 1: Get instrument info
            instrument_info = self.price_tracker.get_instrument_info(symbol)
            if not instrument_info:
                raise Exception(f"Symbol {symbol} not found or not subscribed")
            
            exchange_segment = instrument_info['exchange_segment']
            
            # Step 2: Get current LTP for reference
            current_ltp = self.price_tracker.get_ltp(symbol)
            if current_ltp:
                print_info(f"Trade {trade_id}: Current LTP = {format_price(current_ltp)}")
            
            # Check if price data is fresh
            if not self.price_tracker.is_price_fresh(symbol, max_age_seconds=5):
                print_warning(f"Trade {trade_id}: Price data may be stale, proceeding anyway...")
            
            # Step 3: Place entry market order
            print_info(f"Trade {trade_id}: Placing entry order...")
            trade.status = TradeStatus.ENTRY_PLACED
            
            entry_order = await self.order_manager.place_market_order(
                symbol=symbol,
                exchange_segment=exchange_segment,
                transaction_type=trade.transaction_type.value,
                quantity=trade.quantity
            )
            
            if not entry_order or not entry_order.order_id:
                raise Exception("Failed to place entry order")
            
            trade.entry_order = entry_order
            
            # Step 4: Wait for entry order to fill
            print_info(f"Trade {trade_id}: Waiting for entry order {entry_order.order_id} to fill...")
            
            entry_status = await self.order_manager.wait_for_order_fill(
                entry_order.order_id,
                timeout=config.order_timeout
            )
            
            if not entry_status or entry_status['status'] != 'complete':
                raise Exception(f"Entry order not filled: {entry_status.get('status', 'timeout') if entry_status else 'timeout'}")
            
            # Update trade with entry details
            trade.entry_price = entry_status.get('avg_price', current_ltp if current_ltp else 0)
            trade.entry_time = datetime.now()
            trade.entry_order.status = OrderStatus.COMPLETE
            trade.entry_order.filled_quantity = entry_status.get('filled_qty', trade.quantity)
            
            print_success(f"Trade {trade_id}: Entry filled at {format_price(trade.entry_price)}")
            
            # Step 5: Calculate SL and Target prices
            sl_price = trade.get_sl_price()
            target_price = trade.get_target_price()
            
            print_info(f"Trade {trade_id}: SL @ {format_price(sl_price)}, Target @ {format_price(target_price)}")
            
            # Step 6: Place SL order
            exit_transaction_type = trade.get_opposite_transaction_type()
            
            sl_order = await self.order_manager.place_sl_order(
                symbol=symbol,
                exchange_segment=exchange_segment,
                transaction_type=exit_transaction_type,
                quantity=trade.entry_order.filled_quantity,
                trigger_price=sl_price
            )
            
            if not sl_order or not sl_order.order_id:
                raise Exception("Failed to place SL order")
            
            trade.sl_order = sl_order
            
            # Step 7: Place Target order
            target_order = await self.order_manager.place_limit_order(
                symbol=symbol,
                exchange_segment=exchange_segment,
                transaction_type=exit_transaction_type,
                quantity=trade.entry_order.filled_quantity,
                price=target_price
            )
            
            if not target_order or not target_order.order_id:
                # If target placement fails, cancel SL and exit
                print_error(f"Trade {trade_id}: Failed to place Target order, cancelling SL...")
                await self.order_manager.cancel_order(sl_order.order_id)
                raise Exception("Failed to place Target order")
            
            trade.target_order = target_order
            trade.status = TradeStatus.ACTIVE
            
            print_success(f"Trade {trade_id}: Now ACTIVE - monitoring OCO orders")
            
            # Step 8: Start OCO monitoring
            await self.oco_manager.start_monitoring(trade)
            
            # Wait for OCO monitoring to complete
            # The OCO manager will update trade status when complete
            while trade.status == TradeStatus.ACTIVE:
                await asyncio.sleep(2)
            
            # Trade completed
            if trade.status == TradeStatus.COMPLETED:
                print_success(f"✓ Trade {trade_id} COMPLETED via {trade.exit_type}")
            else:
                print_error(f"✗ Trade {trade_id} ended with status: {trade.status.value}")
        
        except asyncio.CancelledError:
            logger.info(f"Trade {trade_id} workflow cancelled")
            trade.status = TradeStatus.CANCELLED
            raise
        
        except Exception as e:
            logger.error(f"Trade {trade_id} failed: {e}")
            trade.status = TradeStatus.FAILED
            trade.error_message = str(e)
            print_error(f"Trade {trade_id} failed: {e}")
        
        finally:
            # Cleanup
            if trade_id in self._trade_tasks:
                del self._trade_tasks[trade_id]
            
            # Keep in active_trades for status viewing
            # Clean up after some time in a real system
    
    def get_trade_status(self, trade_id: str) -> Optional[TradeState]:
        """Get current status of a trade"""
        return self.active_trades.get(trade_id)
    
    def get_all_active_trades(self) -> Dict[str, TradeState]:
        """Get all active trades"""
        return {
            tid: trade for tid, trade in self.active_trades.items()
            if trade.status in [TradeStatus.PENDING, TradeStatus.ENTRY_PLACED, TradeStatus.ACTIVE]
        }
    
    def get_completed_trades(self) -> Dict[str, TradeState]:
        """Get all completed/failed trades"""
        return {
            tid: trade for tid, trade in self.active_trades.items()
            if trade.status in [TradeStatus.COMPLETED, TradeStatus.FAILED, TradeStatus.CANCELLED]
        }
    
    async def cancel_trade(self, trade_id: str) -> bool:
        """Cancel a trade (if still pending)"""
        if trade_id not in self.active_trades:
            print_error(f"Trade {trade_id} not found")
            return False
        
        trade = self.active_trades[trade_id]
        
        # Cancel the task
        if trade_id in self._trade_tasks:
            self._trade_tasks[trade_id].cancel()
        
        # Stop OCO monitoring
        self.oco_manager.stop_monitoring(trade_id)
        
        # Cancel any open orders
        if trade.sl_order.order_id:
            await self.order_manager.cancel_order(trade.sl_order.order_id)
        if trade.target_order.order_id:
            await self.order_manager.cancel_order(trade.target_order.order_id)
        
        trade.status = TradeStatus.CANCELLED
        print_info(f"Trade {trade_id} cancelled")
        return True
