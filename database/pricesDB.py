import pandas as pd
import duckdb 
from prices.stock_prices import PricesManager
from .queries import PortfolioQueries
from datetime import datetime


class PricesDB:

    def __init__(self, con:duckdb.DuckDBPyConnection):

        self.con = con

    def quotesStatement(self):

        # Create snapshot (ticker, isin, currency) from statement 
        instruments_df = self.con.sql(PortfolioQueries.snapshot_instruments).to_df()

        instruments_list = []

        for i, row in instruments_df.iterrows():
            
            # try to use conid-value, otherwise isin 
            if pd.notnull(row['conid']):
                instrument = (row['ticker'], row['conid'], row['currency'], 'conid')
            else:
                instrument = (row['ticker'], row['ISIN'], row['currency'], 'isin')
            instruments_list.append(instrument)

        # add benchmarks:
        instruments_list.append(('SPY', 'US78462F1030', 'USD', 'isin'))
        instruments_list.append(('QQQ', 'US46090E1038', 'USD', 'isin'))
        instruments_list.append(('^DJI', 'US2605661048', 'USD', 'isin'))
        instruments_list.append(('DAX', 'DE0008469008', 'USD', 'isin'))

        return instruments_list


    def loadPrices(self, instruments:list, start_date, end_date):

        price_man = PricesManager()

        try:
            prices_df = price_man.fetch_prices(
                instruments=instruments, start_date=start_date, end_date=end_date
            )
            return prices_df

        except ConnectionError:
            raise ConnectionError('Check connection with Trader Workstation')


    def fetch_new_prices(self):

        instruments = self.quotesStatement()
        price_man = PricesManager()

        try:
            # get tickers from DB-history
            tbl_tickers = self.con.sql(
                    'SELECT DISTINCT(Ticker) as Tickers FROM history'
                ).to_df()['Tickers'].to_list()
        
            upd_tickers = [t for t in instruments if t[0] in tbl_tickers]
            last_date_db = self.con.sql(
                    'SELECT max(Date) as last_date FROM history'
                ).to_df()['last_date'].iloc[0]

            last_date_db = datetime.strftime(last_date_db, '%Y-%m-%d')
            end_date = datetime.today().strftime('%Y-%m-%d')

            # lambda_function
            upd_prices_df = price_man.fetch_prices(
                    instruments=upd_tickers, start_date=last_date_db, end_date=end_date
                )

            # load history for new tickers 
            load_tickers = [t for t in instruments if not (t[0] in tbl_tickers)]
            
            if len(load_tickers) > 0:
                start_date_db = self.con.sql(
                        'SELECT min(Date) as last_date FROM history'
                    ).to_df()['last_date'].iloc[0]
                
                new_prices_df = price_man.fetch_prices(
                        instruments=load_tickers, start_date=start_date_db, end_date=end_date
                    )

        except ConnectionError as e:
            raise e('Check connection with Trader Workstation')

        # concat tables
        fetched_data = pd.concat((upd_prices_df, new_prices_df), ignore_index=True).reset_index()

        # insert into DB
        self.updatePrices(fetched_data)

        return fetched_data


    def history2table(self, prices_df:pd.DataFrame):

        if len(prices_df) > 0:
            self.con.sql('''
                CREATE OR REPLACE TABLE history AS (
                    SELECT * FROM prices_df
                );
            ''')

        else:
            raise ValueError


    def updatePrices(self, new_data_df:pd.DataFrame):

        self.con.sql(
            '''
                INSERT INTO TABLE history AS (
                    SELECT * FROM new_data_df
                );
            )'''
        )
