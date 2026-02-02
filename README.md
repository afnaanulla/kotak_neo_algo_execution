# Kotak Neo Algorithmic Execution CLI

A Python-based CLI tool for managing live trades via the Kotak Neo API with asynchronous execution, real-time price tracking, and automated OCO (One-Cancels-Other) exit strategies.

## Features

✅ **Asynchronous Execution** - Handle multiple concurrent trades without blocking  
✅ **Live Price Streaming** - Real-time LTP updates via WebSocket  
✅ **OCO Logic** - Automatic exit order cancellation (Stop-Loss ↔ Target)  
✅ **Non-Blocking CLI** - Enter new trades while existing ones execute  
✅ **Error Handling** - Comprehensive retry logic and error recovery  
✅ **Trade Monitoring** - Track active and completed trades with `/status` command

## Technical Stack

- **Concurrency**: `asyncio` for non-blocking asynchronous execution
- **WebSocket**: Socket.IO client for live price streaming
- **CLI**: `aioconsole` for async input handling
- **API Client**: Kotak Neo official Python SDK

## Requirements

- Python 3.8+
- Kotak Neo Trading Account
- API credentials (Consumer Key, Secret, Session Token, SID, Server ID)

## Installation

1. **Clone/Download the project**

```bash
cd c:\afnaan\kotak_neo_algo_execution
```

2. **Install dependencies**

```bash
pip install -r requirements.txt
```

3. **Install Kotak Neo SDK**

```bash
pip install "git+https://github.com/Kotak-Neo/kotak-neo-api.git#egg=neo_api_client"
```

4. **Configure credentials**

Copy `.env.example` to `.env` and fill in your credentials:

```bash
copy .env.example .env
```

Edit `.env` with your credentials:

```env
CONSUMER_KEY=your_consumer_key
CONSUMER_SECRET=your_consumer_secret
SESSION_TOKEN=your_session_token
SID=your_sid
SERVER_ID=your_server_id
ENVIRONMENT=uat
```

> **Note**: As per the assignment, we assume authentication (login/2FA) is already completed. The session credentials must be obtained externally and provided in the `.env` file.

## Usage

### Starting the Application

```bash
python main.py
```

### Trading Workflow

1. **Enter Symbol**

   ```
   Which symbol to enter?: RELIANCE
   ```

2. **View Live Price** (updates for 5 seconds)

   ```
   Current LTP for RELIANCE: ₹2500.50 (updated at 14:30:15)
   ```

3. **Enter Trade Parameters**

   ```
   B/S?: B
   Quantity?: 50
   SL points?: 10
   Target points?: 20
   ```

4. **Confirm and Execute**
   - Trade executes in background
   - Terminal immediately returns for next trade entry

5. **Monitor Trades**
   ```
   /status  - View all active and completed trades
   ```

### Available Commands

- `/status` - Display active and completed trades
- `/exit` - Exit the application
- `/help` - Show help message
- `Ctrl+C` - Graceful shutdown

## How It Works

### Asynchronous Architecture

The application uses Python's `asyncio` to manage multiple concurrent trades:

1. **Main Event Loop** - Single thread running async event loop
2. **Trade Tasks** - Each trade runs as an independent `asyncio.Task`
3. **OCO Monitoring** - Background tasks monitor order status and trigger cancellations
4. **Non-Blocking Input** - `aioconsole.ainput()` allows concurrent user input

### OCO (One-Cancels-Other) Logic

Since Kotak Neo API doesn't natively support OCO orders, we implement manual OCO:

1. **Entry Order** → Market order executed
2. **Exit Orders** → Both SL and Target orders placed simultaneously
3. **Monitoring** → Background task polls order status every 2 seconds
4. **Cancellation** → When one order executes, opposite order is automatically cancelled

**Edge Cases Handled:**

- Both orders execute simultaneously (rare race condition) → Accept dual execution
- Cancellation fails → Retry with exponential backoff
- Network disconnection → Reconnect and verify order states

### Trade Lifecycle

```
Symbol Input → Search & Subscribe → Live Price Display (5s) →
Parameters Input → Confirmation → Market Order → Wait for Fill →
Calculate SL/Target → Place Exit Orders → OCO Monitoring →
Auto-Cancel Opposite → Trade Complete
```

## Project Structure

```
kotak_neo_algo_execution/
├── main.py                 # Application entry point
├── cli.py                  # CLI interface with async input
├── config.py               # Configuration management
├── models.py               # Data models (TradeState, OrderInfo)
├── utils.py                # Utility functions
├── order_manager.py        # Order placement/cancellation
├── price_tracker.py        # WebSocket price streaming
├── oco_manager.py          # OCO monitoring logic
├── trade_coordinator.py    # Trade workflow orchestration
├── requirements.txt        # Python dependencies
├── .env.example            # Environment variables template
└── README.md               # This file
```

## Configuration Options

All configurable options can be set via environment variables in `.env`:

| Variable                | Description                  | Default  |
| ----------------------- | ---------------------------- | -------- |
| `CONSUMER_KEY`          | API Consumer Key             | Required |
| `CONSUMER_SECRET`       | API Consumer Secret          | Required |
| `SESSION_TOKEN`         | Session Token from login     | Required |
| `SID`                   | Session ID                   | Required |
| `SERVER_ID`             | WebSocket Server ID          | Required |
| `ENVIRONMENT`           | `uat` or `prod`              | `uat`    |
| `MAX_CONCURRENT_TRADES` | Max concurrent trades        | `10`     |
| `ORDER_TIMEOUT`         | Order fill timeout (seconds) | `30`     |
| `MAX_RETRIES`           | Max retry attempts           | `3`      |
| `PRICE_STALE_THRESHOLD` | Stale price threshold (sec)  | `30`     |

## Concurrency Implementation

**Method Used**: **asyncio** (not threading or multiprocessing)

**Why asyncio?**

- WebSocket and API calls are I/O-bound (not CPU-bound)
- Single-threaded event loop eliminates race conditions
- Native Python async/await provides clean, readable code
- Efficient resource usage (no thread overhead)
- Perfect for concurrent network operations

**Key Techniques:**

- `asyncio.create_task()` - Spawn background trade tasks
- `asyncio.to_thread()` - Run blocking API calls in thread pool
- `aioconsole.ainput()` - Non-blocking user input
- `asyncio.sleep()` - Non-blocking delays

## Assumptions & Limitations

### Assumptions (As Per Assignment)

- ✅ Authentication (login/2FA) is already completed
- ✅ Session credentials provided via environment variables
- ✅ Focus is on logic and concurrency, not authentication flow

### Known Limitations

- **OCO Execution Gap**: ~100ms window between one order executing and opposite being cancelled (inherent to manual OCO)
- **Price Data Dependency**: Relies on WebSocket connection for live prices
- **No Persistence**: Trade history is in-memory (lost on restart)
- **Error Recovery**: Some edge cases may require manual intervention

## Error Handling

- **Network Errors**: Auto-retry with exponential backoff (3 attempts)
- **Order Rejection**: Graceful failure with user notification
- **WebSocket Disconnect**: Auto-reconnect (5 attempts)
- **Invalid Input**: Validation with clear error messages
- **Concurrent Limit**: Prevents exceeding max trades

## Testing

Since this tool integrates with live API, testing involves:

### Manual Testing Steps

1. **Single Trade** - Execute one trade, verify OCO logic
2. **Concurrent Trades** - Enter 3 trades rapidly, verify all execute independently
3. **Live Price Display** - Verify single-line updates (no scrolling)
4. **Error Cases** - Test invalid symbol, network disconnect
5. **Shutdown** - Test Ctrl+C graceful shutdown with active trades

### UAT Environment

- Use `ENVIRONMENT=uat` in `.env` for testing
- Switch to `ENVIRONMENT=prod` only for live trading

## Troubleshooting

### "Configuration error: Missing SESSION_TOKEN"

- Ensure you've copied `.env.example` to `.env`
- Fill in all required credentials

### "Symbol not found"

- Verify symbol name spelling
- Try adding exchange suffix (e.g., `RELIANCE-EQ`)

### "WebSocket disconnected"

- Check internet connection
- Verify SID and SERVER_ID are correct
- Application will auto-reconnect

### "Order placement failed"

- Check account balance/margin
- Verify trading hours
- Check order parameters (quantity, price)

## Development Notes

### Code Quality

- Clean, modular architecture with separation of concerns
- Type hints for better IDE support
- Comprehensive logging for debugging
- Colorized terminal output for better UX

### Performance

- Async I/O for maximum throughput
- Minimal CPU overhead (single thread)
- WebSocket for real-time data (no polling)
- Efficient order status caching

## Author

Developed for Kotak Neo API Technical Assessment

**Concurrency Method**: asyncio  
**Python Version**: 3.8+  
**API Version**: Kotak Neo API v1

## License

This is assessment code - all rights reserved.

---

**⚠️ Disclaimer**: This is a demonstration tool for technical assessment purposes. Use at your own risk. Always test thoroughly in UAT before live trading.
