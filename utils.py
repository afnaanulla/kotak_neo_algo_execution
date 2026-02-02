"""
Utility functions for the Kotak Neo Algo Execution CLI
"""
import logging
import sys
from datetime import datetime
from typing import Optional, Dict
from colorama import Fore, Style, init as colorama_init


# Initialize colorama for Windows color support
colorama_init(autoreset=True)


def setup_logging(level: int = logging.INFO) -> logging.Logger:
    """Configure logging with colored output"""
    logger = logging.getLogger('kotak_neo_cli')
    logger.setLevel(level)
    
    # Console handler
    handler = logging.StreamHandler(sys.stdout)
    handler.setLevel(level)
    
    # Format
    formatter = logging.Formatter(
        '%(asctime)s - %(levelname)s - %(message)s',
        datefmt='%H:%M:%S'
    )
    handler.setFormatter(formatter)
    
    logger.addHandler(handler)
    return logger


# Global logger instance
logger = setup_logging()


def format_price(price: float) -> str:
    """Format price with 2 decimal places"""
    return f"₹{price:.2f}"


def format_timestamp(dt: Optional[datetime] = None) -> str:
    """Format timestamp for display"""
    if dt is None:
        dt = datetime.now()
    return dt.strftime('%H:%M:%S')


def clear_line():
    """Clear current line in terminal"""
    sys.stdout.write('\r\033[K')
    sys.stdout.flush()


def print_success(message: str):
    """Print success message in green"""
    print(f"{Fore.GREEN}✓ {message}{Style.RESET_ALL}")


def print_error(message: str):
    """Print error message in red"""
    print(f"{Fore.RED}✗ {message}{Style.RESET_ALL}")


def print_warning(message: str):
    """Print warning message in yellow"""
    print(f"{Fore.YELLOW}⚠ {message}{Style.RESET_ALL}")


def print_info(message: str):
    """Print info message in cyan"""
    print(f"{Fore.CYAN}ℹ {message}{Style.RESET_ALL}")


def validate_symbol(symbol: str) -> bool:
    """
    Basic symbol validation
    Returns True if symbol appears valid
    """
    if not symbol:
        return False
    
    # Remove spaces and convert to uppercase
    symbol = symbol.strip().upper()
    
    # Basic checks
    if len(symbol) < 2:
        return False
    
    # Allow alphanumeric and some special chars
    allowed_chars = set('ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789-& ')
    if not all(c in allowed_chars for c in symbol):
        return False
    
    return True


def validate_transaction_type(transaction_type: str) -> bool:
    """Validate B/S input"""
    return transaction_type.upper() in ['B', 'S', 'BUY', 'SELL']


def normalize_transaction_type(transaction_type: str) -> str:
    """Convert input to B or S"""
    t = transaction_type.upper()
    if t in ['B', 'BUY']:
        return 'B'
    elif t in ['S', 'SELL']:
        return 'S'
    else:
        raise ValueError(f"Invalid transaction type: {transaction_type}")


def validate_positive_number(value: str, param_name: str) -> tuple[bool, Optional[float]]:
    """
    Validate that input is a positive number
    Returns: (is_valid, parsed_value or None)
    """
    try:
        num = float(value)
        if num <= 0:
            print_error(f"{param_name} must be positive")
            return False, None
        return True, num
    except ValueError:
        print_error(f"{param_name} must be a valid number")
        return False, None


def validate_quantity(value: str) -> tuple[bool, Optional[int]]:
    """
    Validate quantity (must be positive integer)
    Returns: (is_valid, parsed_value or None)
    """
    try:
        qty = int(value)
        if qty <= 0:
            print_error("Quantity must be positive")
            return False, None
        return True, qty
    except ValueError:
        print_error("Quantity must be a valid integer")
        return False, None


class InstrumentCache:
    """Cache for symbol to instrument token mapping"""
    
    def __init__(self):
        self._cache: Dict[str, dict] = {}
    
    def add(self, symbol: str, exchange_segment: str, instrument_token: str):
        """Add instrument to cache"""
        self._cache[symbol.upper()] = {
            'exchange_segment': exchange_segment,
            'instrument_token': instrument_token
        }
    
    def get(self, symbol: str) -> Optional[dict]:
        """Get instrument data from cache"""
        return self._cache.get(symbol.upper())
    
    def has(self, symbol: str) -> bool:
        """Check if symbol exists in cache"""
        return symbol.upper() in self._cache


# Global instrument cache
instrument_cache = InstrumentCache()
