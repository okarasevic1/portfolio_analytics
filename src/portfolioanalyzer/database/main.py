import duckdb
import os 
from dotenv import load_dotenv
from .transactions import TransactionsMain
from .pricesDB import PricesDB
from datetime import datetime
from pathlib import Path
from .queries import PortfolioQueries

load_dotenv()

BASE_DIR = Path(__file__).parents[2]
RAW_DATA_DIR = Path(os.getenv('DATA_DIR', BASE_DIR / 'data' )) / 'raw'

IBKR_START_DATE = os.getenv('IBKR_START_DATE', '20250701')
HISTORY_START_DATE = os.getenv('HISTORY_START_DATE', '2019-01-01')


def database_init(connector:duckdb.DuckDBPyConnection):

    transactions_manager = TransactionsMain(con=connector)
    prices_manager = PricesDB(con=connector)

    # load transactions into database from TRADING 212 brocker and Creates table
    transactions_212_exists:bool = connector.sql(
        PortfolioQueries.table_exists('trading_212_transactions')
    ).to_df()['exist'].iloc[0]

    if (not transactions_212_exists):
        path = RAW_DATA_DIR / 'transactions_212_1.csv' 
        if path.exists():
            transactions_manager.load_transactions(path, 'trading_212')
            transactions_212_exists = True


    # load transactions into database from TRADING 212 brocker and Creates table
    transactions_ibkr_exists:bool = connector.sql(
        PortfolioQueries.table_exists('ibkr_transactions')
    ).to_df()['exist'].iloc[0]

    if (not transactions_ibkr_exists):
        # from_date Insert AS variable into Docker
        transactions_manager.load_transactions('', brocker='ibkr', from_date=IBKR_START_DATE, end_date='20251231')
        transactions_ibkr_exists = True

    # calculate statement from Both portfolios and get snapshot for quotes 
    transactions_manager.create_statements_views()

    # load prices into table if not exists:
    history_exists:bool = connector.sql(
        PortfolioQueries.table_exists('history')
    ).to_df()['exist'].iloc[0]

    if (not history_exists):

        instruments = prices_manager.quotesStatement()
        end_date = datetime.today().strftime('%Y-%m-%d')
        prices_df = prices_manager.loadPrices(instruments, HISTORY_START_DATE, end_date)

        # save prices into DB
        prices_manager.history2table(prices_df)


def main_fn_db(connector: duckdb.DuckDBPyConnection):
    
    transactions_manager = TransactionsMain(con=connector)

    # if Database has not yet been created
    database_init(connector)

    # update transactions for every brocker with automatic update of DB-view and prices
    csv_pattern = RAW_DATA_DIR / 'transactions_212_*.csv'
    transactions_manager.update_transactions(csv_pattern, 'trading_212')
    transactions_manager.update_transactions('', 'ibkr')
