import duckdb
import os 
from dotenv import load_dotenv
from database.transactions import MainDB
from database.pricesDB import PricesDB
from quant.cum_ret_11 import QuantAnalysis
from quant.section_2 import Volatility
from quant.metrics import Metrics

load_dotenv()


def main_fn_db():
     
    db_name = os.getenv('DATABASE')

    with duckdb.connect(database=db_name) as connector:

        transactions_manager = MainDB(con=connector)
        prices_manager = PricesDB(con=connector)

        # load transactions into database from TRADING 212 brocker and Creates table
        transactions_212_exists:bool = connector.sql('''
            SELECT EXISTS (
                SELECT 1 
                FROM information_schema.tables
                WHERE table_name = 'trading_212_transactions'
            ) as exist;  
        ''').to_df()['exist'].iloc[0]

        if not transactions_212_exists:
            csv_212_pattern = '/Users/okarasevic1/Documents/PortfolioAnalyzer/database/file_data/transactions_212_2.csv'
            transactions_manager.load_transactions(csv_212_pattern, 'trading_212')
            transactions_212_exists = True

        elif transactions_212_exists:
            print('The Table already exists. Please use update method to append new transactions')

        # load transactions into database from TRADING 212 brocker and Creates table
        transactions_ibkr_exists:bool = connector.sql('''
            SELECT EXISTS (
                SELECT 1 
                FROM information_schema.tables
                WHERE table_name = 'ibkr_transactions'
            ) as exist;  
        ''').to_df()['exist'].iloc[0]

        if not transactions_ibkr_exists:
            transactions_manager.load_transactions('', brocker='ibkr', from_date='20250701', end_date='20251231')
            transactions_ibkr_exists = True

        elif transactions_ibkr_exists:
                print('The Table already exists. Please use update method to append new transactions')


        # calculate statement from Both portfolios and get snapshot for quotes 
        transactions_manager.create_statements_views()
        instruments = prices_manager.quotesStatement()

        # load prices into
        prices_df = prices_manager.loadPrices(instruments, '2019-01-01', '2026-10-01')
        prices_manager.history2table(prices_df)

        connector.sql('SELECT * FROM portfolio_statement;').show()
        connector.sql('SELECT * FROM history LIMIT 5').show()



if __name__ == '__main__':

    # main_fn_db()

    db_name = os.getenv('DATABASE')

    # analyze the portfolio return and visualize it
    # with duckdb.connect(db_name) as connector_db: 
    #     quant1 = QuantAnalysis(connector_db, '2019-01-01', '2026-10-01', benchmark='AMZN')
        
    #     b1, p1 = quant1.portfolio_daily_returns()
    #     quant1.visualize(b1, p1, currency=True)
    #     connector_db.close()

    with duckdb.connect(db_name) as connetror_db:

        quant = Metrics(connector=connetror_db)
        sharpe_df = quant.calculate_sharpe_ratio()
        quant.plot_top5(sharpe_df)
        
        connetror_db.close()

    