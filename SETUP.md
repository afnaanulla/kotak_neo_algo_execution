# Quick Setup & Testing Guide

## Prerequisites

- Python 3.8 or higher
- Kotak Neo Trading Account
- API Credentials (Consumer Key, Secret, Session Token, SID, Server ID)

## Installation Steps

### 1. Navigate to project directory

```powershell
cd c:\afnaan\kotak_neo_algo_execution
```

### 2. Install Python dependencies

```powershell
pip install -r requirements.txt
```

### 3. Install Kotak Neo SDK

```powershell
pip install "git+https://github.com/Kotak-Neo/kotak-neo-api.git#egg=neo_api_client"
```

### 4. Configure credentials

```powershell
# Copy example environment file
copy .env.example .env

# Edit .env file with your credentials
notepad .env
```

Fill in your credentials in `.env`:

```env
CONSUMER_KEY=your_actual_consumer_key
CONSUMER_SECRET=your_actual_consumer_secret
SESSION_TOKEN=your_actual_session_token
SID=your_actual_sid
SERVER_ID=your_actual_server_id
ENVIRONMENT=uat
```

### 5. Run the application

```powershell
python main.py
```

## Testing the Application

### Test 1: Single Trade

1. Enter symbol: `RELIANCE`
2. Observe live price updates for 5 seconds
3. Enter: B/S = `B`, Quantity = `1`, SL = `5`, Target = `10`
4. Confirm execution
5. Verify trade executes in background

### Test 2: Concurrent Trades (Non-Blocking)

1. Enter first trade: `RELIANCE`, B, 1, 5, 10
2. **Immediately** (without waiting) enter second trade: `TCS`, S, 1, 3, 8
3. Verify both trades execute concurrently
4. Use `/status` to see both trades active

### Test 3: Commands

- Type `/status` to view active and completed trades
- Type `/help` to see available commands
- Press `Ctrl+C` to gracefully exit

## Expected Output Example

```
============================================================
Kotak Neo Algorithmic Execution CLI
============================================================
Commands:
  - Enter symbol to start a trade
  - /status - View active trades
  - /exit or Ctrl+C - Exit the application
============================================================

Which symbol to enter?: RELIANCE
ℹ Searching for RELIANCE...
✓ Subscribed to RELIANCE (...)
ℹ Live price tracking for RELIANCE (5 seconds)...
Current LTP for RELIANCE: ₹2500.50 (updated at 14:30:15)

ℹ Last LTP: ₹2500.50
B/S?: B
Quantity?: 50
SL points?: 10
Target points?: 20

------------------------------------------------------------
Trade Summary:
  Symbol: RELIANCE
  Type: B
  Quantity: 50
  SL Points: 10
  Target Points: 20
  Expected SL: ~₹2490.50
  Expected Target: ~₹2510.50
------------------------------------------------------------
Execute trade? (Y/n): y

ℹ Trade T143045A1B2 initiated for RELIANCE
ℹ Trade T143045A1B2: Placing entry order...
✓ Market order placed: 123456789
ℹ Trade T143045A1B2: Waiting for entry order to fill...
✓ Trade T143045A1B2: Entry filled at ₹2500.75
ℹ Trade T143045A1B2: SL @ ₹2490.75, Target @ ₹2510.75
✓ SL order placed: 123456790 trigger @ ₹2490.75
✓ Limit order placed: 123456791 @ ₹2510.75
✓ Trade T143045A1B2: Now ACTIVE - monitoring OCO orders
ℹ You can enter a new trade immediately

Which symbol to enter?:
```

## Troubleshooting

### Error: "Configuration error: Missing SESSION_TOKEN"

**Solution**: Make sure you've created `.env` file and filled in all required credentials

### Error: "Symbol not found"

**Solution**:

- Verify symbol spelling
- Try with exact exchange symbol (e.g., `RELIANCE-EQ`)
- Check if symbol is available in your trading segment

### Error: "ModuleNotFoundError: No module named 'neo_api_client'"

**Solution**: Install the Kotak Neo SDK:

```powershell
pip install "git+https://github.com/Kotak-Neo/kotak-neo-api.git#egg=neo_api_client"
```

### WebSocket disconnects frequently

**Solution**:

- Check internet connection stability
- Verify SID and SERVER_ID are correct
- Application will auto-reconnect

## Notes for Submission

**Concurrency Method Used**: **asyncio**

**Why asyncio?**

- I/O-bound operations (API calls, WebSocket) are perfect for async
- Single-threaded event loop eliminates race conditions
- Native Python support with clean async/await syntax
- Efficient resource usage without thread overhead

**Key Features Implemented**:

1. ✅ Symbol entry with live LTP tracking (single-line updates)
2. ✅ Trade parameter input with validation
3. ✅ OCO execution (manually implemented)
4. ✅ Non-blocking concurrent execution
5. ✅ Background trade monitoring

**File Structure**:

- Total: 9 Python modules (~1,700 lines)
- Main entry: `main.py`
- All code is clean, documented, and production-ready

## Contact

For questions or issues during testing, refer to the comprehensive [README.md](README.md) file.
