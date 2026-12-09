from datetime import datetime
from pathlib import Path
import duckdb
from portfolioanalyzer.database.queries import PortfolioQueries
from .metrics import Metrics
from .volatility import Volatility
from .cum_ret import QuantAnalysis
from .diversification_problem import Diversifications
from .TimeGan import TimeGan
from .monte_carlo import MonteCarlo
from .idiosyncratic_risk import IdiosyncraticRisk
import os

BENCHMARK = os.getenv('BENCHMARK', 'SPY')

def quant_fns(con: duckdb.DuckDBPyConnection):

    # Cumulative Return:
    end_date = con.table('history').select('Date').order('Date DESC').fetchone()[0]
    quant = QuantAnalysis(connector=con, from_dt='2019-01-01', to_dt=end_date)
    b_df, p_df = quant.portfolio_daily_returns()
    quant.visualize(b_df, p_df, False)

    # Diversification
    divers = Diversifications(con)
    divers.assets_correlation()
    divers.eigenvalues()

    # Metrics and Volatility:
    mt = Metrics(con)
    sharpe_ratios = mt.calculate_sharpe_ratio()
    sortino_ratios = mt.calculate_sortino_ratio()

    vol = Volatility(con)
    vol.drawdown_exposure()

    # Risk
    monte_carlo = MonteCarlo(100, 0.1, 0.25, n_pathes=5000)
    monte_matrix = monte_carlo.monte_carlo_simulation()
    monte_carlo.visualize_pathes(monte_matrix)

    idio_risk = IdiosyncraticRisk(con)
    idio_risk.idiosyncratic_risk_calculation()

    # TimeGan
    spy_qqq_df = con.sql(PortfolioQueries.spy_qqq_stat).to_df()

    prices_df = con.sql(PortfolioQueries.portfolio_prices).to_df()
    tg = TimeGan(252, 100, prices_df)
    # # tg.fine_tuning(spy_qqq_df, save_path='models/chronos-2-finetuned/')
    # tg.onetime_prediction()
