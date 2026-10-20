from transactions import MainDB
import duckdb
from pricesDB import PricesDB

with duckdb.connect() as connector:

    cl_db = MainDB(con=connector)
    price_db = PricesDB(con=connector)

    cl_db.load_transactions('', 'ibkr', '20250701', '20260101')
    cl_db.load_transactions('/Users/okarasevic1/Documents/PortfolioAnalyzer/database/file_data/transactions_212_*.csv', 'trading_212')

    cl_db.create_statements_views()

    instruments = price_db.quotesStatement()

    prices = price_db.loadPrices(instruments, '2026-01-01', '2026-10-01')
    price_db.history2table(prices_df=prices)

    connector.sql('''
        SELECT * FROM history
        USING SAMPLE 5;
    ''').show()

    connector.sql('SELECT count(*) FROM ibkr_transactions').show()

    cl_db.update_transactions(None, 'ibkr')

    connector.close()