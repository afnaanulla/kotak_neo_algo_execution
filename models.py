"""
Data models for the Kotak Neo Algo Execution CLI
"""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional
from enum import Enum


class TradeStatus(Enum):
    """Trade lifecycle status"""
    PENDING = "pending"           # Initial state
    ENTRY_PLACED = "entry_placed" # Entry order placed
    ACTIVE = "active"             # Entry filled, SL/Target placed
    COMPLETED = "completed"       # Exit executed
    FAILED = "failed"             # Error occurred
    CANCELLED = "cancelled"       # User cancelled


class OrderStatus(Enum):
    """Order status from API"""
    PENDING = "pending"
    OPEN = "open"
    COMPLETE = "complete"
    REJECTED = "rejected"
    CANCELLED = "cancelled"


class TransactionType(Enum):
    """Buy or Sell"""
    BUY = "B"
    SELL = "S"


@dataclass
class OrderInfo:
    """Information about a single order"""
    order_id: Optional[str] = None
    status: OrderStatus = OrderStatus.PENDING
    price: float = 0.0
    quantity: int = 0
    filled_quantity: int = 0
    error_message: Optional[str] = None


@dataclass
class TradeState:
    """Complete state of a single trade"""
    trade_id: str
    symbol: str
    transaction_type: TransactionType
    quantity: int
    sl_points: float
    target_points: float
    
    # Order information
    entry_order: OrderInfo = field(default_factory=OrderInfo)
    sl_order: OrderInfo = field(default_factory=OrderInfo)
    target_order: OrderInfo = field(default_factory=OrderInfo)
    
    # Trade tracking
    status: TradeStatus = TradeStatus.PENDING
    entry_price: float = 0.0
    exit_price: float = 0.0
    exit_type: Optional[str] = None  # 'SL' or 'TARGET'
    
    # Timestamps
    created_at: datetime = field(default_factory=datetime.now)
    entry_time: Optional[datetime] = None
    exit_time: Optional[datetime] = None
    
    # Error handling
    error_message: Optional[str] = None
    
    def get_sl_price(self) -> float:
        """Calculate SL trigger price based on entry"""
        if self.entry_price == 0.0:
            return 0.0
        if self.transaction_type == TransactionType.BUY:
            return round(self.entry_price - self.sl_points, 2)
        else:
            return round(self.entry_price + self.sl_points, 2)
    
    def get_target_price(self) -> float:
        """Calculate target price based on entry"""
        if self.entry_price == 0.0:
            return 0.0
        if self.transaction_type == TransactionType.BUY:
            return round(self.entry_price + self.target_points, 2)
        else:
            return round(self.entry_price - self.target_points, 2)
    
    def get_opposite_transaction_type(self) -> str:
        """Get opposite transaction type for exit orders"""
        return "S" if self.transaction_type == TransactionType.BUY else "B"


@dataclass
class PriceData:
    """Live price data for a symbol"""
    symbol: str
    ltp: float
    last_update: datetime = field(default_factory=datetime.now)
    exchange_segment: str = ""
    instrument_token: str = ""
