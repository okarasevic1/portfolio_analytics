import pandas as pd
import numpy as np
import duckdb
from portfolioanalyzer.database.queries import PortfolioQueries
import matplotlib.pyplot as plt
from pathlib import Path
import os
from dotenv import load_dotenv


load_dotenv()

BASE_DIR = Path(__file__).resolve().parents[2]
IMG_REPORT_DIR = (BASE_DIR / 'imgs' / 'reports')

if not IMG_REPORT_DIR.exists():
    IMG_REPORT_DIR.mkdir(parents=True, exist_ok=True)

REPORT_DIR = Path(os.getenv('DATA_DIR') + '/reports', BASE_DIR / 'data' / 'reports')
if not REPORT_DIR.exists():
    REPORT_DIR.mkdir(parents=True, exist_ok=True)


class Metrics: 

    def __init__(self, connector:duckdb.DuckDBPyConnection):
        self.con = connector
        self.queries = PortfolioQueries

    def calculate_sharpe_ratio(self, rf_rate=0.0):

        # get the the last 365-calendar days and resample data from daily into monthly
        mnth_ret_df = self.con.sql(self.queries.resample_to_mnth).to_df()

        grouped_mean = mnth_ret_df.groupby(['Ticker'])['mnth_ret'].mean()
        grouped_std = mnth_ret_df.groupby(['Ticker'])['mnth_ret'].std()

        # Sharpe Ratio: mean - risk_free / std * √12
        sharpes_df = (grouped_mean / grouped_std) * np.sqrt(12)
        sharpes_df.to_csv(REPORT_DIR / 'sharpe_ratio.csv', sep=',', header=True, index=True)

        return sharpes_df


    def calculate_sortino_ratio(self, rf_rate=0.0):
    
        # get the the last 365-calendar days and resample data from daily into monthly
        mnth_ret_df = self.con.sql(self.queries.resample_to_mnth).to_df()

        grouped_mean = mnth_ret_df.groupby(['Ticker'])['mnth_ret'].mean()

        # calculate variance, where return is smaller than risk-free rate
        grouped_std = mnth_ret_df.where(mnth_ret_df['mnth_ret'] < rf_rate)
        grouped_std = grouped_std.groupby(['Ticker'])['mnth_ret'].std(skipna=True)

        # Sortion Ratio: mean - risk_free / std * √12
        sortino_df = (grouped_mean / grouped_std) * np.sqrt(12)
        sortino_df.to_csv(REPORT_DIR / 'sortinoratio.csv', sep=',', header=True, index=True)

        return sortino_df


    def plot_top5(self, df:pd.DataFrame, by=''):

        top_5win = df.nlargest(5)
        top_5loss = df.nsmallest(5)

        top_5win = top_5win.sort_index()
        top_5loss = top_5loss.sort_index()

        figure, (ax1, ax2) = plt.subplots(nrows=1, ncols=2, sharey=True, figsize=(14, 8))

        ax1.bar(top_5win.index.values, top_5win.values, color='blue', width=0.7, edgecolor='black', label=f'Top 5 Tickers by {by}')
        ax2.bar(top_5loss.index.values, top_5loss.values, color='red', width=0.7, edgecolor='black', label=f'Top 5 Tickers by {by}')

        plt.legend()
        plt.title(f'{by}: most active')
        plt.tight_layout()
