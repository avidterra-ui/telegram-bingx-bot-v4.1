# 🐺 Wolf Trading Bot v4.1

**Telegram → BingX Auto-Trading System**

A production-ready Python bot that monitors THE WOLF (CRYPTO)® Telegram channel for trading signals and automatically executes trades on BingX Futures.

---

## 📋 Features

### Signal Detection
- ✅ **VIP Signals**: Automatically detects forwarded signals from WOLF OFFICIAL VIP
- ✅ **FREE Signals**: Parses direct text signals with full trade details
- ✅ **Image TP/SL Extraction**: Reads TP/SL values from attached chart images (NEW in v4.1)
- ✅ **First-Post Detection**: Only trades the FIRST VIP signal (ignores replies/updates)
- ✅ **Results Filtering**: Automatically ignores promotional and results posts

### Trading Execution
- ✅ **BingX Futures**: Places limit orders with TP/SL
- ✅ **Leverage Management**: Configurable up to 50× (or max available)
- ✅ **Position Sizing**: Fixed USDT amount per trade
- ✅ **Multi-Signal Mode**: Configurable max trades per symbol/direction per day (NEW in v4.1)
- ✅ **Bi-Directional Trading**: Support LONG then SHORT on same pair (scalping mode)

### Safety & Security
- ✅ **Dry Run Mode**: Test without real trades
- ✅ **Price Tolerance**: Skip trades if price deviates too much (1-5%)
- ✅ **SL Limit**: Maximum 5% stop loss (without leverage)
- ✅ **Minimal Permissions**: Trading-only API access

### User Experience
- ✅ **Interactive Startup**: Configure settings on every launch
- ✅ **Colored Console**: Rich formatted output
- ✅ **Real-time Feedback**: See what the bot is processing

---

## 🆕 What's New in v4.1

### 1. FREE Signal Image TP/SL Extraction
The bot now reads TP/SL values from attached chart images in FREE signals. When a FREE signal has an attached TradingView chart image with overlay text, the bot will:
- Extract Take Profit levels (TP1, TP2, TP3, etc.)
- Extract Stop Loss value
- Merge image data with text signal data

### 2. Multi-Signal Mode
New configuration options for scalping-focused channels:
- **Max Same Direction Trades**: Configure how many times to trade the same symbol in the same direction per day (default: 1)
- **Opposite Direction Trading**: Allow LONG then SHORT on the same pair (enabled by default)

Example scenarios:
- `max_same_direction_trades_per_day = 1`: Only first LONG signal on BTCUSDT per day
- `max_same_direction_trades_per_day = 3`: Follow up to 3 LONG signals on BTCUSDT per day
- `max_same_direction_trades_per_day = 0`: Unlimited (not recommended)

---

## 🚀 Quick Start

### Prerequisites

1. **Python 3.10+**: Download from [python.org](https://python.org)
2. **Tesseract OCR**: Download from [UB-Mannheim](https://github.com/UB-Mannheim/tesseract/wiki)
   - Add to PATH: `C:\Program Files\Tesseract-OCR`
3. **Telegram API**: Get credentials from [my.telegram.org](https://my.telegram.org)
4. **BingX API**: Create API key with **TRADING ONLY** permissions

### Installation

```batch
# 1. Run the installer
install.bat

# 2. Edit .env with your API keys
notepad .env

# 3. Authenticate with Telegram
auth.bat

# 4. Start the bot
run_bot.bat
```

### Manual Installation

```bash
# Create virtual environment
python -m venv venv
venv\Scripts\activate

# Install dependencies
pip install -r requirements.txt

# Setup configuration
copy config\config.example.yaml config\config.yaml
copy .env.example .env

# Edit .env with your API keys
# Then run:
python -m src.main
```

---

## ⚙️ Configuration

### Environment Variables (`.env`)

```bash
# Telegram (from https://my.telegram.org)
TELEGRAM_API_ID=123456
TELEGRAM_API_HASH=abcdef1234567890

# BingX (TRADING ONLY permissions!)
BINGX_API_KEY=your_api_key
BINGX_API_SECRET=your_api_secret
```

### Interactive Startup Options

On every startup, you'll configure:

| Setting | Description | Default |
|---------|-------------|---------|
| VIP Signals | Enable forwarded VIP signals | Yes |
| FREE Signals | Enable direct text signals | Yes |
| Position Size | USDT per trade | $1.00 |
| Leverage | Trading leverage | 50× |
| TP/SL Mode | manual / from_signal / pnl_based | manual |
| Take Profit | % without leverage | 10% |
| Stop Loss | % without leverage (max 5%) | 2% |
| Price Tolerance | Max deviation from entry | 3% |
| **Opposite Direction** | Allow LONG & SHORT same pair | Yes |
| **Max Same Direction** | Trades per symbol/direction/day | 1 |
| Dry Run | Test without real trades | Yes |

---

## 📊 Signal Types

### VIP Signal (Forwarded)
```
THE WOLF (CRYPTO)®
Forwarded from 🐺 WOLF OFFICIAL VIP
─────────────────────────────────
[Bitunix Pro Screenshot]
ICNTUSDT | Long 50X
Entry Price: 0.4623
─────────────────────────────────
```

### FREE Signal (Direct - Text Only)
```
👍THE WOLF SCALPER👍

✔️COIN NAME: 1000LUNC(USDT)
LEVERAGE: 75x
🔼TRADE TYPE: LONG 📈
✔️ENTRY PRICE (0.04040-0.03950)

☄️TAKE-PROFITS
1️⃣ 0.04150
2️⃣ 0.04250
3️⃣ 0.04400

STOP LOSS: 0.03860
```

### FREE Signal (With Chart Image) - NEW!
```
[Attached TradingView Chart Image with overlay:]
┌─────────────────────────────────────────┐
│ 🪙 COIN NAME: POWER(USDT)               │
│ ✅ LEVERAGE: 75x                         │
│ 📈 TRADE TYPE: LONG                      │
│ 📉 ENTRY PRICE (0.3280-0.3200)           │
│ 1️⃣ 0.3350                               │
│ 2️⃣ 0.3400                               │
│ 3️⃣ 0.3460                               │
│ 🤖 STOP LOSS: 0.3100                    │
└─────────────────────────────────────────┘
```

The bot extracts TP/SL from both the text and the attached image, merging them together.

---

## 📈 TP/SL System

### Leverage Awareness

All percentages are displayed **WITH and WITHOUT** leverage:

| Without Leverage | With 50× Leverage |
|------------------|-------------------|
| 1% | 50% |
| 2% (default SL) | 100% |
| 5% (max SL) | 250% |
| 10% (default TP) | 500% |

### TP/SL Modes

1. **Manual**: Use fixed percentages from config
2. **From Signal**: Extract from FREE signal text AND image (fallback for VIP)
3. **PNL Based**: Calculate from target profit/loss in USDT

---

## 🔒 Security

### Telegram Permissions
- ✅ Read messages from THE WOLF (CRYPTO)® only
- ❌ Cannot read private messages
- ❌ Cannot read other channels
- ❌ Cannot send messages

### BingX Permissions
- ✅ Place futures trades
- ✅ Set leverage
- ✅ Check balance
- ❌ Cannot withdraw
- ❌ Cannot access wallet

### Recommendations
1. Create BingX API key with **TRADING ONLY** permissions
2. Enable **IP whitelist** in BingX
3. Never share your `.env` file
4. Start with **DRY RUN** mode

---

## 📁 Project Structure

```
wolf-trading-bot/
├── src/
│   ├── __init__.py
│   ├── main.py                 # Entry point
│   ├── startup.py              # Interactive configuration
│   ├── telegram_client.py      # Telegram monitoring
│   ├── message_classifier.py   # Message type detection
│   ├── free_signal_parser.py   # FREE signal parsing
│   ├── image_analyzer.py       # OCR for VIP & FREE images
│   ├── tolerance_checker.py    # Price tolerance
│   ├── tp_sl_calculator.py     # TP/SL calculations
│   ├── bingx_client.py         # BingX API
│   ├── trade_executor.py       # Order management
│   ├── feedback.py             # Console output
│   ├── models.py               # Data classes
│   └── utils/
│       ├── logging_setup.py
│       └── security.py
├── tests/
│   ├── test_message_classifier.py
│   ├── test_free_signal_parser.py
│   ├── test_tolerance.py
│   ├── test_tp_sl.py
│   ├── test_trade_executor.py   # NEW in v4.1
│   └── test_image_analyzer.py   # NEW in v4.1
├── config/
│   ├── config.yaml
│   └── config.example.yaml
├── logs/
├── .env.example
├── requirements.txt
├── install.bat
├── auth.bat
├── run_bot.bat
└── README.md
```

---

## 🧪 Testing

```bash
# Run all tests
pytest tests/ -v

# Run specific test file
pytest tests/test_free_signal_parser.py -v

# Run new tests
pytest tests/test_trade_executor.py -v
pytest tests/test_image_analyzer.py -v
```

---

## ⚠️ Risk Disclaimer

**Trading cryptocurrencies involves substantial risk of loss.** This bot is provided as-is with no guarantees. You are solely responsible for your trading decisions.

- Always start with **DRY RUN** mode
- Use small position sizes ($1 recommended for $50 capital)
- Monitor the bot regularly
- Never risk money you can't afford to lose

---

## 📝 License

MIT License - See LICENSE file for details.

---

## 🆘 Troubleshooting

### Telegram Authentication Failed
- Ensure your `TELEGRAM_API_ID` and `TELEGRAM_API_HASH` are correct
- Run `auth.bat` to create a new session

### OCR Not Working
- Verify Tesseract is installed and in PATH
- Try uncommenting `tesseract_cmd` in config.yaml

### Orders Not Filling
- Increase price tolerance
- Check if symbol exists on BingX
- Verify sufficient balance

### Bot Missing Signals
- Check if signal type is enabled
- Verify channel username is correct
- Check logs in `logs/` folder

### Image TP/SL Not Extracted
- Ensure Tesseract OCR is installed
- Check image quality (blurry images may fail)
- The bot will fall back to text parsing if image fails

---

## 📜 Changelog

### v4.1 (Current)
- ✅ Added FREE signal image TP/SL extraction via OCR
- ✅ Added configurable max trades per symbol/direction per day
- ✅ Improved multi-signal handling for scalping channels
- ✅ New tests for trade executor and image analyzer

### v4.0
- Initial production release
- VIP and FREE signal detection
- BingX futures trading
- Interactive startup configuration

---

**Made with 🐺 by Wolf Trading Bot**
