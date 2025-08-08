import yfinance as yf
import pandas as pd
import pandas_ta as ta
import gspread
from oauth2client.service_account import ServiceAccountCredentials
import time
import schedule
import requests
from sklearn.model_selection import train_test_split
from sklearn.tree import DecisionTreeClassifier
from sklearn.metrics import accuracy_score

#Global Settings
STOCKS = ['RELIANCE.NS', 'TCS.NS', 'HDFCBANK.NS']
PERIOD = "7mo"
INTERVAL = "1d"

#Telegram Alert Function
def send_telegram_message(message):
    """Sends a message to a predefined Telegram user or group."""
    bot_token = "8382425009:AAFiVZQqyOKp7uVsHiy4ce1BkAdeaGzVvls" 
    chat_id = "903975330"
    if bot_token == "YOUR_HTTP_API_TOKEN" or chat_id == "YOUR_CHAT_ID":
        print("Telegram credentials are not set. Skipping message.")
        return
    url = f"https://api.telegram.org/bot{bot_token}/sendMessage"
    try:
        payload = {'chat_id': chat_id, 'text': message, 'parse_mode': 'Markdown'}
        response = requests.post(url, json=payload)
        if response.status_code == 200:
            print("Successfully sent Telegram message.")
        else:
            print(f"Failed to send Telegram message: {response.text}")
    except Exception as e:
        print(f"An error occurred while sending Telegram message: {e}")

#Data Ingestion Function
def fetch_data(ticker):
    print(f"Fetching data for {ticker}...")
    data = yf.download(ticker, period=PERIOD, interval=INTERVAL)
    if data.empty: return None
    if isinstance(data.columns, pd.MultiIndex):
        data.columns = data.columns.get_level_values(0)
    data.columns = [col.lower() for col in data.columns]
    return data

#Trading Strategy Function
def apply_strategy(df):
    if df is None or df.empty: return None
    df.ta.rsi(length=14, append=True)
    df.ta.sma(length=20, append=True)
    df.ta.sma(length=50, append=True)
    df.dropna(inplace=True) 
    buy_conditions = ((df['RSI_14'] < 30) & (df['SMA_20'] > df['SMA_50']) & (df['SMA_20'].shift(1) <= df['SMA_50'].shift(1)))
    sell_conditions = ((df['SMA_20'] < df['SMA_50']) & (df['SMA_20'].shift(1) >= df['SMA_50'].shift(1)))
    df['buy_signal'] = False
    df['sell_signal'] = False
    df.loc[buy_conditions, 'buy_signal'] = True
    df.loc[sell_conditions, 'sell_signal'] = True
    return df

#Machine Learning Prediction Function
def run_ml_prediction(df, ticker):
    print(f"Running ML prediction for {ticker}...")
    try:
        df['target'] = (df['close'].shift(-1) > df['close']).astype(int)
        df.dropna(inplace=True)
        features = ['close', 'volume', 'RSI_14', 'SMA_20', 'SMA_50']
        X = df[features]
        y = df['target']
        if len(X) < 20:
            print(f"  Not enough data for ML model on {ticker}.")
            return
        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.2, random_state=42)
        model = DecisionTreeClassifier(random_state=42, max_depth=5)
        model.fit(X_train, y_train)
        y_pred = model.predict(X_test)
        accuracy = accuracy_score(y_test, y_pred)
        print(f"  ML Model Accuracy: {accuracy * 100:.2f}%")
        last_row = df[features].iloc[[-1]]
        prediction = model.predict(last_row)
        signal = "UP" if prediction[0] == 1 else "DOWN"
        print(f"  Prediction for next trading day: {signal}")
    except Exception as e:
        print(f"  An error occurred during ML Prediction for {ticker}: {e}")

# Backtesting Function
def backtest_strategy(ticker, data_with_signals):
    print(f"Backtesting for {ticker}...")
    trades = []
    in_position = False
    entry_price = 0
    entry_date = None
    for index, row in data_with_signals.iterrows():
        if not in_position and row['buy_signal']:
            in_position = True
            entry_price = row['close']
            entry_date = index
            print(f"  BUY Signal on {index.date()}: Price {entry_price:.2f}")
            buy_alert = f"*BUY Signal Detected!*\n\n*Ticker:* `{ticker}`\n*Price:* ${row['close']:.2f}"
            send_telegram_message(buy_alert)
        elif in_position and row['sell_signal']:
            in_position = False
            exit_price = row['close']
            exit_date = index
            pnl = exit_price - entry_price
            pnl_percent = (pnl / entry_price) * 100
            trade = {'Ticker': ticker, 'Entry Date': entry_date.strftime('%Y-%m-%d'), 'Entry Price': round(entry_price, 2), 'Exit Date': exit_date.strftime('%Y-%m-%d'), 'Exit Price': round(exit_price, 2), 'P&L ($)': round(pnl, 2), 'P&L (%)': round(pnl_percent, 2)}
            trades.append(trade)
            print(f"  SELL Signal on {exit_date.date()}: Price {exit_price:.2f} | P&L: {pnl_percent:.2f}%")
            sell_alert = f" *SELL Signal Detected!*\n\n*Ticker:* `{ticker}`\n*Price:* ${row['close']:.2f}\n*P&L:* {pnl_percent:.2f}%"
            send_telegram_message(sell_alert)
    return trades

#Google Sheets Logging Function
def log_to_sheet(worksheet_name, df_to_log):
    try:
        SCOPE = ["https://spreadsheets.google.com/feeds", 'https://www.googleapis.com/auth/spreadsheets', "https://www.googleapis.com/auth/drive.file", "https://www.googleapis.com/auth/drive"]
        CREDS = ServiceAccountCredentials.from_json_keyfile_name("credentials.json", SCOPE)
        CLIENT = gspread.authorize(CREDS)
        sheet = CLIENT.open("Algo Trading Log").worksheet(worksheet_name)
        sheet.clear()
        data_to_upload = [df_to_log.columns.values.tolist()] + df_to_log.astype(str).values.tolist()
        sheet.update(data_to_upload)
        print(f"Successfully logged data to the '{worksheet_name}' tab in Google Sheets.")
    except Exception as e:
        error_message = f"*Google Sheets Error!*\n\nFailed to write to `{worksheet_name}`.\n*Error:* {e}"
        print(error_message)
        send_telegram_message(error_message)

#Main Workflow Function
def run_full_scan():
    start_message = "*Starting Daily Algo Scan...*"
    send_telegram_message(start_message)
    
    print("\n" + "="*60)
    print(f"--- Running Full Scan at: {time.strftime('%Y-%m-%d %H:%M:%S')} ---")
    print("="*60)

    all_trades = []
    all_signals = [] 

    for stock in STOCKS:
        stock_data = fetch_data(stock)
        if stock_data is not None:
            strategy_df = apply_strategy(stock_data.copy())
            
            if strategy_df is None or strategy_df.empty:
                print(f"  Strategy DataFrame is empty for {stock}. Skipping ML, Backtest, and Signal Logging.")
                continue

            today_signal = strategy_df.iloc[[-1]].copy()
            today_signal.insert(0, 'Ticker', stock)
            all_signals.append(today_signal)
            
            run_ml_prediction(strategy_df.copy(), stock)
            

            trades = backtest_strategy(stock, strategy_df.copy())
            all_trades.extend(trades)

    if all_signals:
        signals_df = pd.concat(all_signals)
        signals_df.reset_index(inplace=True)
        signals_df = signals_df[['Ticker', 'Date', 'close', 'RSI_14', 'SMA_20', 'SMA_50', 'buy_signal', 'sell_signal']]
        log_to_sheet("Signals", signals_df)

    if all_trades:
        trades_df = pd.DataFrame(all_trades)
    else:
        trades_df = pd.DataFrame(columns=['Ticker', 'Entry Date', 'Entry Price', 'Exit Date', 'Exit Price', 'P&L ($)', 'P&L (%)'])
    
    log_to_sheet("Trade Log", trades_df)
    
    if not trades_df.empty:
        total_pnl = trades_df['P&L ($)'].sum()
        wins = trades_df[trades_df['P&L ($)'] > 0]
        win_ratio = (len(wins) / len(trades_df)) * 100
        summary_data = {'Metric': ['Total Trades', 'Winning Trades', 'Win Ratio (%)', 'Total P&L ($)'], 'Value': [len(trades_df), len(wins), f"{win_ratio:.2f}", f"{total_pnl:.2f}"]}
    else:
        summary_data = {'Metric': ['Total Trades', 'Winning Trades', 'Win Ratio (%)', 'Total P&L ($)'], 'Value': [0, 0, "0.00", "0.00"]}
    
    summary_df = pd.DataFrame(summary_data)
    log_to_sheet("P&L Summary", summary_df)
    
    end_message = " *Daily Scan Complete.* Check Google Sheets for results."
    send_telegram_message(end_message)

# Main Execution & Scheduling Block

if __name__ == "__main__":
    run_full_scan()
    schedule.every().day.at("16:00").do(run_full_scan)
    print("\nScheduler has started. The script will run again automatically every day at 4:00 PM.")
    print("Keep this terminal window open for the scheduler to work.")
    print("Press Ctrl+C to stop the script.")
    while True:
        schedule.run_pending()
        time.sleep(1)