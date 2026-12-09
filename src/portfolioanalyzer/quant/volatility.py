import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import duckdb
from portfolioanalyzer.database.queries import PortfolioQueries
from pathlib import Path
import os
from dotenv import load_dotenv


load_dotenv()

BASE_DIR = Path(__file__).resolve().parents[2]
OUTPUT_DIR = (BASE_DIR / 'data' / 'reports')
if not OUTPUT_DIR.exists():
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)

IMG_REPORT_DIR = (BASE_DIR / 'imgs' / 'reports')
if not IMG_REPORT_DIR.exists():
    IMG_REPORT_DIR.mkdir(parents=True, exist_ok=True)

BENCHMARK = os.getenv('BENCHMARK', 'SPY')

class Volatility: 

    def __init__(self, connector:duckdb.DuckDBPyConnection):
        self.con = connector
        self.queries = PortfolioQueries()


    def year_volatility(self):

        year_vol_df = self.con.sql(self.queries.year_vol).to_df()

        year_vol_df.to_csv(OUTPUT_DIR / 'year_vol.csv', sep=',', header=True, index=True)

        figure = plt.figure(figsize=(14, 8))
        figure.clear()

        mean = year_vol_df['annual_vol'].mean()
        median = year_vol_df['annual_vol'].median()

        plt.bar(year_vol_df['Ticker'].values, year_vol_df['annual_vol'], color='#74c0fc', edgecolor='black', width=0.8)
        plt.axhline(y=median, color='orange', lw=1, linestyle='--', label='Median of annual volatility')
        plt.axhline(y=mean, color='red', lw=1, linestyle='--', label='Mean of annual volatility')

        plt.legend()
        plt.title('Annulized Volatility')
        plt.xlabel('Ticker')
        plt.xticks(range(0, year_vol_df.shape[0]), year_vol_df['Ticker'].values, rotation=90)
        plt.ylabel('1Y Vol in %')

        plt.grid(True, axis='y')
        plt.tight_layout()

        plt.savefig(OUTPUT_DIR / 'y_vol.png')
        plt.close(figure)


    def drawdown_exposure(self,):

        # calculate the max drawdown for each ticker including portfolio history

        # get the history of the portfolio
        portfolio_df = self.portfolio_value()

        # Union history tables and portfolio_df and get drawdown from MDD
        daily_dd = self.con.sql(self.queries.max_dd_visulization).to_df()

        self.mdd_plot(daily_dd, 'QQQ')

        max_dd_df = self.con.sql(self.queries.max_dd).to_df()

        # Top 5 most stable quotes
        top_5 = max_dd_df.nlargest(5, 'mdd_pct')

        fig, (ax_bar, ax_table) = plt.subplots(
            2, 1,
            figsize=(14, 9),
            gridspec_kw={'height_ratios': [2, 3]}
        )

        # 1. Bar chart
        ax_bar.barh(top_5['Ticker'], top_5['mdd_pct'])
        ax_bar.set_title('Top 5 Most Stable Quotes')
        ax_bar.set_xlabel('Maximum Drawdown (%)')
        ax_bar.invert_yaxis()

        # 2. Table
        cell_vals = max_dd_df[['max_drawdown', 'mdd_pct']].round(2).to_numpy()
        row_text = max_dd_df['Ticker'].tolist()

        ax_table.axis('off')

        table = ax_table.table(
            rowLabels=row_text,
            colLabels=['Max Drawdown', 'MDD (%)'],
            cellText=cell_vals,
            loc='center',
            cellLoc='center'
        )

        table.auto_set_font_size(False)
        table.set_fontsize(9)
        table.scale(1, 1.3)

        fig.suptitle('Maximum Drawdown Analysis Since 2019')
        plt.tight_layout()
        fig.savefig(IMG_REPORT_DIR / 'drawdown_exposure.png')
        fig.clear()



    def portfolio_value(self, benchmark:str=BENCHMARK):

        # get the history returns on Benchmart and Portfolio
        benchmark_q, portfolio_q = self.queries.daily_returns(benchmark, '2019-01-01', '2026-10-01')

        history_df = self.con.sql(portfolio_q).to_df()
        return history_df[['Date', 'portfolio_value']]


    def mdd_plot(self, dd_df:pd.DataFrame, benchmark:str=BENCHMARK):

        portfolio_mdd = dd_df[dd_df['Ticker'] == 'Portfolio']
        b_mdd = dd_df[dd_df['Ticker'] == benchmark]

        figure = plt.figure(figsize=(14, 8))

        plt.plot(portfolio_mdd['Date'].values, portfolio_mdd['dd_from_ath'].to_numpy(), color='red', lw=0.5, label='Portfolio MDD')
        plt.plot(b_mdd['Date'].values, b_mdd['dd_from_ath'].to_numpy(), color='blue', lw=0.5, label=f'{benchmark} MDD')

        plt.legend()

        figure.savefig(IMG_REPORT_DIR / 'mdd_fig.png')
        figure.clear()
        plt.close(figure)

    

