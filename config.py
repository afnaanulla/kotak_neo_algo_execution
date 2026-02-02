"""
Configuration management for Kotak Neo API credentials and settings
"""
import os
from dotenv import load_dotenv
from typing import Optional


class Config:
    """Application configuration"""
    
    def __init__(self):
        # Load environment variables from .env file
        load_dotenv()
        
        # API Credentials
        self.consumer_key: str = os.getenv('CONSUMER_KEY', '')
        self.consumer_secret: str = os.getenv('CONSUMER_SECRET', '')
        self.session_token: str = os.getenv('SESSION_TOKEN', '')
        self.sid: str = os.getenv('SID', '')
        self.server_id: str = os.getenv('SERVER_ID', '')
        self.access_token: Optional[str] = os.getenv('ACCESS_TOKEN')
        self.neo_fin_key: Optional[str] = os.getenv('NEO_FIN_KEY')
        
        # Environment
        self.environment: str = os.getenv('ENVIRONMENT', 'uat')
        
        # Trading limits
        self.max_concurrent_trades: int = int(os.getenv('MAX_CONCURRENT_TRADES', '10'))
        
        # Timeouts and retries
        self.order_timeout: int = int(os.getenv('ORDER_TIMEOUT', '30'))
        self.max_retries: int = int(os.getenv('MAX_RETRIES', '3'))
        self.retry_delay: int = int(os.getenv('RETRY_DELAY', '1'))
        
        # Price data
        self.price_stale_threshold: int = int(os.getenv('PRICE_STALE_THRESHOLD', '30'))
        self.price_update_interval: float = float(os.getenv('PRICE_UPDATE_INTERVAL', '1.0'))
        
        # WebSocket
        self.websocket_ping_interval: int = int(os.getenv('WEBSOCKET_PING_INTERVAL', '25'))
        self.websocket_reconnect_attempts: int = int(os.getenv('WEBSOCKET_RECONNECT_ATTEMPTS', '5'))
        
    def validate(self) -> tuple[bool, str]:
        """
        Validate that required configuration is present
        Returns: (is_valid, error_message)
        """
        # Check if we have either access_token or consumer_key/secret
        has_consumer_creds = self.consumer_key and self.consumer_secret
        has_access_token = self.access_token
        
        if not (has_consumer_creds or has_access_token):
            return False, "Missing credentials: Provide either (CONSUMER_KEY + CONSUMER_SECRET) or ACCESS_TOKEN"
        
        # For this assignment, session credentials should be pre-configured
        if not self.session_token:
            return False, "Missing SESSION_TOKEN in .env file"
        
        if not self.sid:
            return False, "Missing SID in .env file"
        
        if not self.server_id:
            return False, "Missing SERVER_ID in .env file"
        
        # Validate environment
        if self.environment not in ['uat', 'prod']:
            return False, f"Invalid ENVIRONMENT: {self.environment}. Must be 'uat' or 'prod'"
        
        return True, "Configuration valid"
    
    def __repr__(self) -> str:
        """String representation (masks sensitive data)"""
        return (
            f"Config(environment={self.environment}, "
            f"has_consumer_key={bool(self.consumer_key)}, "
            f"has_session_token={bool(self.session_token)})"
        )


# Global config instance
config = Config()
