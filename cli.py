"""
CLI Interface
Handles user input and interaction with non-blocking prompts
"""
import asyncio
import sys
from typing import Optional
from aioconsole import ainput

from models import TransactionType
from trade_coordinator import TradeCoordinator
from price_tracker import PriceTracker
from utils import (
    print_success, print_error, print_warning, print_info,
    validate_symbol, validate_transaction_type, normalize_transaction_type,
    validate_positive_number, validate_quantity, format_price, logger
)
from colorama import Fore, Style


class CLI:
    """Command-line interface for trade execution"""
    
    def __init__(
        self,
        trade_coordinator: TradeCoordinator,
        price_tracker: PriceTracker
    ):
        self.trade_coordinator = trade_coordinator
        self.price_tracker = price_tracker
        self._running = True
    
    async def start(self):
        """Start the CLI main loop"""
        self.print_welcome()
        
        while self._running:
            try:
                await self.trade_input_flow()
            except KeyboardInterrupt:
                print("\n")
                break
            except Exception as e:
                logger.error(f"Exception in CLI loop: {e}")
                print_error(f"An error occurred: {e}")
                await asyncio.sleep(1)
    
    def print_welcome(self):
        """Print welcome message"""
        print("\n" + "="*60)
        print(f"{Fore.CYAN}Kotak Neo Algorithmic Execution CLI{Style.RESET_ALL}")
        print("="*60)
        print("Commands:")
        print("  - Enter symbol to start a trade")
        print("  - /status - View active trades")
        print("  - /exit or Ctrl+C - Exit the application")
        print("="*60 + "\n")
    
    async def trade_input_flow(self):
        """
        Main trade input flow
        Non-blocking - returns immediately after initiating trade
        """
        # Step 1: Get symbol
        symbol = await self.get_symbol_input()
        
        if symbol is None:
            return  # User entered a command or invalid input
        
        # Step 2: Search and subscribe to symbol
        print_info(f"Searching for {symbol}...")
        success = await self.price_tracker.search_and_subscribe(symbol)
        
        if not success:
            print_error(f"Could not find symbol: {symbol}")
            return
        
        # Step 3: Show live price for a few seconds
        print_info(f"Live price tracking for {symbol} (5 seconds)...")
        await self.price_tracker.start_live_display(symbol, duration=5.0)
        
        # Show last LTP
        ltp = self.price_tracker.get_ltp(symbol)
        if ltp:
            print_info(f"Last LTP: {format_price(ltp)}")
        
        # Step 4: Get trade parameters
        transaction_type = await self.get_transaction_type_input()
        if transaction_type is None:
            return
        
        quantity = await self.get_quantity_input()
        if quantity is None:
            return
        
        sl_points = await self.get_sl_points_input()
        if sl_points is None:
            return
        
        target_points = await self.get_target_points_input()
        if target_points is None:
            return
        
        # Step 5: Confirm and execute
        print("\n" + "-"*60)
        print(f"{Fore.YELLOW}Trade Summary:{Style.RESET_ALL}")
        print(f"  Symbol: {symbol}")
        print(f"  Type: {transaction_type}")
        print(f"  Quantity: {quantity}")
        print(f"  SL Points: {sl_points}")
        print(f"  Target Points: {target_points}")
        if ltp:
            trans_enum = TransactionType.BUY if transaction_type == 'B' else TransactionType.SELL
            sl_price = ltp - sl_points if trans_enum == TransactionType.BUY else ltp + sl_points
            target_price = ltp + target_points if trans_enum == TransactionType.BUY else ltp - target_points
            print(f"  Expected SL: ~{format_price(sl_price)}")
            print(f"  Expected Target: ~{format_price(target_price)}")
        print("-"*60)
        
        confirm = await ainput(f"{Fore.GREEN}Execute trade? (Y/n): {Style.RESET_ALL}")
        
        if confirm.strip().lower() not in ['', 'y', 'yes']:
            print_warning("Trade cancelled by user")
            return
        
        # Execute trade (non-blocking)
        trade_id = await self.trade_coordinator.execute_trade(
            symbol=symbol,
            transaction_type=transaction_type,
            quantity=quantity,
            sl_points=sl_points,
            target_points=target_points
        )
        
        if trade_id:
            print_success(f"Trade {trade_id} executing in background...")
            print_info("You can enter a new trade immediately\n")
        else:
            print_error("Failed to initiate trade\n")
    
    async def get_symbol_input(self) -> Optional[str]:
        """Get symbol from user"""
        while True:
            symbol_input = await ainput(f"{Fore.CYAN}Which symbol to enter? (or /command): {Style.RESET_ALL}")
            symbol_input = symbol_input.strip()
            
            # Check for commands
            if symbol_input.startswith('/'):
                await self.handle_command(symbol_input)
                return None
            
            # Validate symbol
            if validate_symbol(symbol_input):
                return symbol_input.upper()
            else:
                print_error("Invalid symbol. Please use alphanumeric characters only.")
    
    async def get_transaction_type_input(self) -> Optional[str]:
        """Get B/S input"""
        while True:
            trans_input = await ainput(f"{Fore.CYAN}B/S?: {Style.RESET_ALL}")
            trans_input = trans_input.strip()
            
            if validate_transaction_type(trans_input):
                return normalize_transaction_type(trans_input)
            else:
                print_error("Invalid input. Enter 'B' for Buy or 'S' for Sell.")
    
    async def get_quantity_input(self) -> Optional[int]:
        """Get quantity input"""
        while True:
            qty_input = await ainput(f"{Fore.CYAN}Quantity?: {Style.RESET_ALL}")
            
            is_valid, qty = validate_quantity(qty_input.strip())
            if is_valid:
                return qty
    
    async def get_sl_points_input(self) -> Optional[float]:
        """Get SL points input"""
        while True:
            sl_input = await ainput(f"{Fore.CYAN}SL points?: {Style.RESET_ALL}")
            
            is_valid, sl = validate_positive_number(sl_input.strip(), "SL points")
            if is_valid:
                return sl
    
    async def get_target_points_input(self) -> Optional[float]:
        """Get target points input"""
        while True:
            target_input = await ainput(f"{Fore.CYAN}Target points?: {Style.RESET_ALL}")
            
            is_valid, target = validate_positive_number(target_input.strip(), "Target points")
            if is_valid:
                return target
    
    async def handle_command(self, command: str):
        """Handle special commands"""
        command = command.lower().strip()
        
        if command == '/status':
            await self.show_status()
        
        elif command == '/exit' or command == '/quit':
            self._running = False
            print_info("Exiting...")
        
        elif command == '/help':
            self.print_welcome()
        
        else:
            print_error(f"Unknown command: {command}")
            print_info("Available commands: /status, /exit, /help")
    
    async def show_status(self):
        """Show status of all trades"""
        active = self.trade_coordinator.get_all_active_trades()
        completed = self.trade_coordinator.get_completed_trades()
        
        print("\n" + "="*60)
        print(f"{Fore.YELLOW}Active Trades:{Style.RESET_ALL}")
        print("="*60)
        
        if active:
            for trade_id, trade in active.items():
                print(f"  {trade_id}: {trade.symbol} | {trade.transaction_type.value} {trade.quantity} | Status: {trade.status.value}")
                if trade.entry_price > 0:
                    print(f"    Entry: {format_price(trade.entry_price)} | SL: {format_price(trade.get_sl_price())} | Target: {format_price(trade.get_target_price())}")
        else:
            print("  No active trades")
        
        print("\n" + "="*60)
        print(f"{Fore.YELLOW}Completed Trades:{Style.RESET_ALL}")
        print("="*60)
        
        if completed:
            for trade_id, trade in list(completed.items())[-5:]:  # Show last 5
                exit_info = f"via {trade.exit_type}" if trade.exit_type else ""
                print(f"  {trade_id}: {trade.symbol} | {trade.status.value} {exit_info}")
                if trade.entry_price > 0 and trade.exit_price > 0:
                    pnl = (trade.exit_price - trade.entry_price) * trade.quantity
                    if trade.transaction_type == TransactionType.SELL:
                        pnl = -pnl
                    pnl_color = Fore.GREEN if pnl >= 0 else Fore.RED
                    print(f"    Entry: {format_price(trade.entry_price)} | Exit: {format_price(trade.exit_price)} | P&L: {pnl_color}{format_price(pnl)}{Style.RESET_ALL}")
        else:
            print("  No completed trades")
        
        print("="*60 + "\n")
    
    def stop(self):
        """Stop the CLI"""
        self._running = False
