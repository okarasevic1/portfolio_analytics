from pathlib import Path
import matplotlib.pyplot as plt
import duckdb
from portfolioanalyzer.database.queries import PortfolioQueries
import os

BASE_DIR = Path(__file__).resolve().parents[2]
IMG_REPORT_DIR = (BASE_DIR / 'imgs' / 'reports')

if not IMG_REPORT_DIR.exists():
    IMG_REPORT_DIR.mkdir(parents=True, exist_ok=True)

BENCHMARK = os.getenv('BENCHMARK', 'SPY')

class QuantAnalysis:

    def __init__(self, connector:duckdb.DuckDBPyConnection, from_dt:str, to_dt:str, benchmark:str=BENCHMARK):
        self.from_dt = from_dt
        self.to_dt = to_dt
        self.con = connector
        self.benchmark = benchmark
        self.queries = PortfolioQueries()


    def portfolio_daily_returns(self):

        benchmark_q, portfolio_q = self.queries.daily_returns(self.benchmark, self.from_dt, self.to_dt)

        benchmark_returns = self.con.sql(
            benchmark_q
        )

        daily_returns = self.con.sql(
            portfolio_q
        )

        return benchmark_returns, daily_returns


    def visualize(self, 
                  benchmark_returns:duckdb.DuckDBPyRelation, daily_returns:duckdb.DuckDBPyRelation, 
                  currency:bool=False
                ):

        benchmark_df = benchmark_returns.to_df()
        portfolio_df = daily_returns.to_df()

        portfolio_df = portfolio_df.set_index('Date')
        benchmark_df = benchmark_df.set_index('Date')
 
        if currency:
            portfolio_df = portfolio_df.drop(['prev_day', 'd_ret', 'cum_sum_pct'], axis=1)
            portfolio_df = portfolio_df.join(benchmark_df['Close'], on='Date')
            portfolio_df = portfolio_df.rename(columns={
                'portfolio_value' : 'to_visual_1',
                'Close' : 'to_visual_2',
            })

        else:
            portfolio_df = portfolio_df.drop(['portfolio_value', 'prev_day', 'd_ret'], axis=1)
            portfolio_df = portfolio_df.join(benchmark_df['cum_sum_pct_b'], on='Date')
            portfolio_df = portfolio_df.rename(columns={
                'cum_sum_pct' : 'to_visual_1',
                'cum_sum_pct_b' : 'to_visual_2',
            })

        figure = plt.figure(figsize=(14, 8))
        figure.clear()

        eq = 'Currency' if currency else 'Percentages'

        plt.plot(portfolio_df.index.values, portfolio_df['to_visual_1'].values, color='blue', lw=2, label=f'Portfolio Value in {eq}')
        plt.plot(portfolio_df.index.values, portfolio_df['to_visual_2'].values, color='orange', lw=1.5, label=f'{self.benchmark} Value in {eq}')

        plt.title('Portfolio vs Benchmark Performance', fontsize=14, fontweight='bold')
        plt.legend()
        plt.xlabel('Date')
        plt.ylabel(f'Value in {eq}')
        plt.grid(True)
        plt.tight_layout()


        figure.savefig(IMG_REPORT_DIR / 'cum_returns.png')
        plt.close(figure)