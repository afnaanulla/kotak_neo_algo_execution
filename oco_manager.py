"""
OCO (One-Cancels-Other) Manager
Monitors SL and Target orders and cancels opposite when one executes
"""
import asyncio
from typing import Dict, Optional
from datetime import datetime

from models import TradeState, TradeStatus, OrderStatus
from order_manager import OrderManager
from utils import logger, print_success, print_error, print_warning, print_info


class OCOManager:
    """Manages OCO (One-Cancels-Other) logic for exit orders"""
    
    def __init__(self, order_manager: OrderManager):
        self.order_manager = order_manager
        self._monitoring_tasks: Dict[str, asyncio.Task] = {}
    
    async def start_monitoring(self, trade: TradeState):
        """
        Start monitoring OCO orders for a trade
        This runs as a background task
        """
        trade_id = trade.trade_id
        
        # Cancel existing monitoring task if any
        if trade_id in self._monitoring_tasks:
            self._monitoring_tasks[trade_id].cancel()
        
        # Start new monitoring task
        task = asyncio.create_task(self._monitor_oco(trade))
        self._monitoring_tasks[trade_id] = task
        
        logger.info(f"Started OCO monitoring for trade {trade_id}")
    
    async def _monitor_oco(self, trade: TradeState):
        """
        Monitor SL and Target orders
        Cancel opposite when one executes
        """
        trade_id = trade.trade_id
        sl_order_id = trade.sl_order.order_id
        target_order_id = trade.target_order.order_id
        
        try:
            logger.info(f"Monitoring OCO for {trade_id}: SL={sl_order_id}, Target={target_order_id}")
            
            # Poll order status periodically
            check_interval = 2  # Check every 2 seconds
            
            while True:
                # Check SL order status
                sl_status = await self.order_manager.get_order_status(sl_order_id)
                target_status = await self.order_manager.get_order_status(target_order_id)
                
                # SL Hit
                if sl_status and sl_status['status'] == 'complete':
                    logger.info(f"Trade {trade_id}: SL executed")
                    print_warning(f"🛑 Trade {trade_id}: Stop-Loss hit at {sl_status.get('avg_price', 'N/A')}")
                    
                    # Update trade state
                    trade.status = TradeStatus.COMPLETED
                    trade.exit_type = 'SL'
                    trade.exit_price = sl_status.get('avg_price', 0)
                    trade.exit_time = datetime.now()
                    trade.sl_order.status = OrderStatus.COMPLETE
                    trade.sl_order.filled_quantity = sl_status.get('filled_qty', 0)
                    
                    # Cancel target order
                    print_info(f"Cancelling Target order {target_order_id}...")
                    cancel_success = await self.order_manager.cancel_order(target_order_id)
                    
                    if cancel_success:
                        trade.target_order.status = OrderStatus.CANCELLED
                        print_success(f"✓ Target order cancelled for trade {trade_id}")
                    else:
                        # Target might have already executed (rare race condition)
                        print_warning(f"⚠ Could not cancel Target order (may have executed simultaneously)")
                        
                        # Check if target also executed
                        final_target_status = await self.order_manager.get_order_status(target_order_id)
                        if final_target_status and final_target_status['status'] == 'complete':
                            print_warning(f"⚠ Both SL and Target executed for trade {trade_id} (race condition)")
                            trade.exit_type = 'BOTH'
                    
                    break
                
                # Target Hit
                elif target_status and target_status['status'] == 'complete':
                    logger.info(f"Trade {trade_id}: Target executed")
                    print_success(f"🎯 Trade {trade_id}: Target hit at {target_status.get('avg_price', 'N/A')}")
                    
                    # Update trade state
                    trade.status = TradeStatus.COMPLETED
                    trade.exit_type = 'TARGET'
                    trade.exit_price = target_status.get('avg_price', 0)
                    trade.exit_time = datetime.now()
                    trade.target_order.status = OrderStatus.COMPLETE
                    trade.target_order.filled_quantity = target_status.get('filled_qty', 0)
                    
                    # Cancel SL order
                    print_info(f"Cancelling SL order {sl_order_id}...")
                    cancel_success = await self.order_manager.cancel_order(sl_order_id)
                    
                    if cancel_success:
                        trade.sl_order.status = OrderStatus.CANCELLED
                        print_success(f"✓ SL order cancelled for trade {trade_id}")
                    else:
                        # SL might have already executed (rare race condition)
                        print_warning(f"⚠ Could not cancel SL order (may have executed simultaneously)")
                        
                        # Check if SL also executed
                        final_sl_status = await self.order_manager.get_order_status(sl_order_id)
                        if final_sl_status and final_sl_status['status'] == 'complete':
                            print_warning(f"⚠ Both SL and Target executed for trade {trade_id} (race condition)")
                            trade.exit_type = 'BOTH'
                    
                    break
                
                # Check for rejected orders
                elif sl_status and sl_status['status'] in ['rejected', 'cancelled']:
                    print_error(f"Trade {trade_id}: SL order {sl_status['status']}")
                    trade.status = TradeStatus.FAILED
                    trade.error_message = f"SL order {sl_status['status']}"
                    break
                
                elif target_status and target_status['status'] in ['rejected', 'cancelled']:
                    print_error(f"Trade {trade_id}: Target order {target_status['status']}")
                    trade.status = TradeStatus.FAILED
                    trade.error_message = f"Target order {target_status['status']}"
                    break
                
                # Continue monitoring
                await asyncio.sleep(check_interval)
        
        except asyncio.CancelledError:
            logger.info(f"OCO monitoring cancelled for trade {trade_id}")
            raise
        
        except Exception as e:
            logger.error(f"Exception in OCO monitoring for trade {trade_id}: {e}")
            trade.status = TradeStatus.FAILED
            trade.error_message = f"OCO monitoring error: {e}"
            print_error(f"OCO monitoring failed for trade {trade_id}: {e}")
        
        finally:
            # Cleanup
            if trade_id in self._monitoring_tasks:
                del self._monitoring_tasks[trade_id]
            
            logger.info(f"OCO monitoring ended for trade {trade_id}")
    
    def stop_monitoring(self, trade_id: str):
        """Stop monitoring a specific trade"""
        if trade_id in self._monitoring_tasks:
            self._monitoring_tasks[trade_id].cancel()
            logger.info(f"Stopped OCO monitoring for trade {trade_id}")
    
    def stop_all(self):
        """Stop all OCO monitoring tasks"""
        for task in self._monitoring_tasks.values():
            task.cancel()
        self._monitoring_tasks.clear()
        logger.info("Stopped all OCO monitoring tasks")
