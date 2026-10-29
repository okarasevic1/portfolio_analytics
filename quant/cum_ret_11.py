import pandas as pd
import numpy as np
import matplotlib.pyplot as plt
import duckdb
from database.queries import PortfolioQueries

plt.style.use('fivethirtyeight')

class QuantAnalysis:

    def __init__(self, connector:duckdb.DuckDBPyConnection, from_dt:str, to_dt:str, benchmark:str='SPY'):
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
        plt.plot(portfolio_df.index.values, portfolio_df['to_visual_2'].values, color='orange', lw=1.5, label=f'Index Value in {eq}')

        plt.title('Portfolio vs Benchmark Performance', fontsize=14, fontweight='bold')
        plt.legend()
        plt.xlabel('Date')
        plt.ylabel(f'Value in {eq}')
        plt.grid(True)
        plt.tight_layout()

        plt.show()





    

# def cumulative_return(history_prices_path, portfolio_history_path, benchmark, days=252): 

#     history_prices = pd.read_csv(history_prices_path)
#     history_prices['Date'] = pd.to_datetime(history_prices['Date'])
#     history_prices = history_prices.set_index('Date')
    

#     # Get the history prices of Index
#     benchmark_df = pd.DataFrame({
#         'SPY': pd.Series(history_prices[benchmark], index=history_prices.index)
#     })

#     range_benchmark = benchmark_df.tail(days).copy()

#     # the history prices of Portfolio
#     portfolio_history = pd.read_csv(portfolio_history_path)
#     portfolio_history['Date'] = pd.to_datetime(portfolio_history['Date'])
#     portfolio_history = portfolio_history.set_index('Date')

#     range_portfolio_history = portfolio_history.tail(days).copy()
#     range_portfolio_history = range_portfolio_history.ffill()

#     # Daily changes in Price (%)
#     portfolio_daily_returns = range_portfolio_history.pct_change().dropna()
#     benchmark_daily_returns = range_benchmark.pct_change().dropna()

#     # Get the Cummulative return of the Prices changes
#     portfolio_cum_return = ((1 + portfolio_daily_returns).cumprod() - 1) * 100
#     benchmark_cum_return = ((1 + benchmark_daily_returns).cumprod() - 1) * 100

#     # Plot
#     plt.figure(figsize=(14, 8))
#     plt.plot(portfolio_cum_return, color='orange', linewidth=2, label='Portfolio Performance')
#     plt.plot(benchmark_cum_return, color='green', linewidth=2, label='SPY Performance')

#     plt.title('Portfolio vs Benchmark Performance', fontsize=14, fontweight='bold')
#     plt.xlabel('Date', fontsize=12)
#     plt.ylabel('Cumulative Return', fontsize=12)
#     plt.legend(fontsize=11)
#     plt.grid(True, alpha=0.3)
#     plt.xticks(rotation=45)
#     plt.tight_layout()
#     plt.show()

#     print(f'Index {benchmark} total return in last {days} days: {benchmark_cum_return.tail(1)}%')
#     print(f'Portfolio total return in last {days} days: {portfolio_cum_return.tail(1)}')

#     # return portfolio_beta, portolio_return, expected_rm