# Algo-Trading Prototype

This project is a Python script that automatically scans stocks, applies a trading strategy, and logs the results to Google Sheets with Telegram alerts.

### Features

- Fetches daily stock data for NIFTY 50 stocks.
- Applies an RSI + Moving Average Crossover strategy.
- Backtests the strategy and logs results to Google Sheets.
- Uses a simple ML model to predict next-day movement.
- Sends real-time status alerts to Telegram.

### How to Set Up

1.  Create a virtual environment and install the libraries:
    `pip install -r requirements.txt`
2.  Add your Google Cloud `credentials.json` file to the folder.
3.  Create a Google Sheet and share it with the `client_email` from the JSON file.
4.  Create three tabs in the sheet: `Trade Log`, `P&L Summary`, and `Signals`.
5.  Add your Telegram Bot Token and Chat ID to the `send_telegram_message` function in `main.py`.

### How to Run

```bash
python main.py
```
