"""
Main Entry Point
Kotak Neo Algorithmic Execution CLI
"""
import asyncio
import sys
import signal
from neo_api_client import NeoAPI

from config import config
from order_manager import OrderManager
from price_tracker import PriceTracker
from oco_manager import OCOManager
from trade_coordinator import TradeCoordinator
from cli import CLI
from utils import logger, print_success, print_error, print_warning, print_info
from colorama import Fore, Style


class Application:
    """Main application orchestrator"""
    
    def __init__(self):
        self.client: NeoAPI = None
        self.order_manager: OrderManager = None
        self.price_tracker: PriceTracker = None
        self.oco_manager: OCOManager = None
        self.trade_coordinator: TradeCoordinator = None
        self.cli: CLI = None
        self._shutdown_event = asyncio.Event()
    
    async def initialize(self):
        """Initialize all components"""
        try:
            # Validate configuration
            is_valid, error_msg = config.validate()
            if not is_valid:
                print_error(f"Configuration error: {error_msg}")
                print_warning("Please check your .env file")
                return False
            
            print_info(f"Initializing Kotak Neo API client (environment: {config.environment})...")
            
            # Initialize Neo API client
            # Assuming authentication is already done (as per assignment)
            self.client = NeoAPI(
                consumer_key=config.consumer_key if config.consumer_key else None,
                consumer_secret=config.consumer_secret if config.consumer_secret else None,
                environment=config.environment,
                access_token=config.access_token,
                neo_fin_key=config.neo_fin_key
            )
            
            # Since we assume login/2FA is done, we'll set session details manually
            # In real usage, this would come from the login response
            # For this assignment, we expect these to be provided in .env
            
            print_success("API client initialized")
            
            # Initialize components
            print_info("Initializing trading components...")
            
            self.order_manager = OrderManager(self.client)
            self.price_tracker = PriceTracker(self.client)
            self.oco_manager = OCOManager(self.order_manager)
            self.trade_coordinator = TradeCoordinator(
                self.order_manager,
                self.price_tracker,
                self.oco_manager
            )
            self.cli = CLI(self.trade_coordinator, self.price_tracker)
            
            print_success("All components initialized")
            return True
        
        except Exception as e:
            logger.error(f"Initialization failed: {e}")
            print_error(f"Failed to initialize: {e}")
            return False
    
    async def run(self):
        """Run the main application"""
        try:
            # Start CLI
            await self.cli.start()
        
        except KeyboardInterrupt:
            print("\n")
            print_warning("Interrupted by user")
        
        except Exception as e:
            logger.error(f"Application error: {e}")
            print_error(f"Application error: {e}")
        
        finally:
            await self.shutdown()
    
    async def shutdown(self):
        """Graceful shutdown"""
        print_info("Shutting down...")
        
        try:
            # Stop all OCO monitoring
            if self.oco_manager:
                self.oco_manager.stop_all()
            
            # Show final trade status
            if self.trade_coordinator:
                active_trades = self.trade_coordinator.get_all_active_trades()
                if active_trades:
                    print_warning(f"Warning: {len(active_trades)} trades still active")
                    print_info("Active trade IDs:")
                    for trade_id, trade in active_trades.items():
                        print(f"  - {trade_id}: {trade.symbol} ({trade.status.value})")
            
            # Close WebSocket connections
            if self.client:
                try:
                    await asyncio.to_thread(self.client.logout)
                    print_success("Logged out from API")
                except Exception as e:
                    logger.warning(f"Logout error (non-critical): {e}")
            
            print_success("Shutdown complete")
        
        except Exception as e:
            logger.error(f"Error during shutdown: {e}")
    
    def handle_signal(self, sig, frame):
        """Handle interrupt signals"""
        print("\n")
        print_warning("Received interrupt signal, shutting down...")
        if self.cli:
            self.cli.stop()


async def main():
    """Main entry point"""
    print(f"\n{Fore.CYAN}{'='*60}{Style.RESET_ALL}")
    print(f"{Fore.CYAN}Kotak Neo Algorithmic Execution CLI{Style.RESET_ALL}")
    print(f"{Fore.CYAN}Version 1.0{Style.RESET_ALL}")
    print(f"{Fore.CYAN}{'='*60}{Style.RESET_ALL}\n")
    
    # Create application
    app = Application()
    
    # Setup signal handlers
    signal.signal(signal.SIGINT, app.handle_signal)
    signal.signal(signal.SIGTERM, app.handle_signal)
    
    # Initialize
    if not await app.initialize():
        print_error("Initialization failed. Exiting.")
        return 1
    
    # Run
    await app.run()
    
    return 0


if __name__ == "__main__":
    try:
        exit_code = asyncio.run(main())
        sys.exit(exit_code)
    except KeyboardInterrupt:
        print("\nInterrupted")
        sys.exit(0)
    except Exception as e:
        logger.error(f"Fatal error: {e}")
        print_error(f"Fatal error: {e}")
        sys.exit(1)
