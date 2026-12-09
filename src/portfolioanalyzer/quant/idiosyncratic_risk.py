import numpy as np
import pandas as pd
from sklearn.linear_model import LinearRegression
from sklearn.metrics import r2_score
from sklearn.model_selection import train_test_split
import duckdb
from portfolioanalyzer.database.queries import PortfolioQueries
import matplotlib.pyplot as plt
from pathlib import Path
import os
from dotenv import load_dotenv

load_dotenv()

BASE_DIR = Path(__file__).resolve().parents[2]

REPORT_DIR = Path(os.getenv('DATA_DIR') + '/reports', BASE_DIR / 'data' / 'reports')
if not REPORT_DIR.exists():
    REPORT_DIR.mkdir(parents=True, exist_ok=True)

BENCHMARK = os.getenv('BENCHMARK', 'SPY')

class IdiosyncraticRisk:

    def __init__(self, connector:duckdb.DuckDBPyConnection):

        self.con = connector
        self.queries = PortfolioQueries


    def idiosyncratic_risk(self, X, y):
        X_train, X_test, y_train, y_test = train_test_split(X, y, test_size=0.1, random_state=42)

        model = LinearRegression()
        model.fit(X_train, y_train)
        
        y_pred = model.predict(X_test)
        r2 = r2_score(y_test, y_pred)

        return 1 - r2
    

    def idiosyncratic_risk_calculation(self, benchmark=BENCHMARK, window=252):

        history = self.con.sql(self.queries.daily_returns_query).to_df().set_index('Date')

        tickers = history['Ticker'].unique().tolist()
        tickers.remove(benchmark)

        benchmark_returns = history[history['Ticker'] == benchmark]
        benchmark_returns = benchmark_returns['d_ret'].tail(window)
        benchmark_returns = benchmark_returns.bfill()
        X = benchmark_returns.to_numpy().reshape(-1, 1)

        array_idiosyncratic_risk = []
        
        for ticker in tickers:
            y_df = history[history['Ticker'] == ticker]
            y_df = y_df['d_ret'].tail(window)
            y_df = y_df.bfill()
            y = y_df.to_numpy().reshape(-1,1)

            ticker_idiosyncratic_risk = self.idiosyncratic_risk(X, y)
            array_idiosyncratic_risk.append(ticker_idiosyncratic_risk)

        risk_df = pd.DataFrame({'Ticker':tickers, 'risk': array_idiosyncratic_risk})
        risk_df.to_csv(REPORT_DIR / 'idiosyncratic_risk.csv', sep=',', header=True, index=True)

        return risk_df


    def plot_risks(self, risk_df:pd.DataFrame):

        top_5 = risk_df.nlargest(5, columns='risk')
        top_5_lossers = risk_df.nsmallest(5, columns='risk')

        figure, (ax1, ax2) = plt.subplots(1, 2, figsize=(14,8), sharey=True)

        ax1.bar(top_5['Ticker'], top_5['risk'], color='lightblue', edgecolor='grey', label='Top 5 by Idiosyncratic Risk')

        ax2.bar(top_5_lossers['Ticker'], top_5_lossers['risk'], color='red', edgecolor='grey', label='Lossers by Idiosyncratic Risk')

        plt.legend()
        plt.title('Idiosyncratic Risk')
        plt.tight_layout()


