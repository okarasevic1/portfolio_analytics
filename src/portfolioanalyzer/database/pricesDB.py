import pandas as pd
import duckdb 
from portfolioanalyzer.prices.stock_prices import PricesManager
from .queries import PortfolioQueries
from datetime import datetime, timedelta
from pathlib import Path
import os
from dotenv import load_dotenv


load_dotenv()
BASE_DIR = Path(__file__).parents[2]
DATA_DIR = Path(os.getenv('DATA_DIR', BASE_DIR / 'data' / 'processed'))

if not DATA_DIR.exists():
    DATA_DIR.mkdir(parents=True, exist_ok=True)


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
        
        # fetch prices from parquet and then update it
        history_path = DATA_DIR / 'history.parquet'

        # retrieve data from file if exists
        if history_path.exists():
            # extract and load
            parquet_prices_df = pd.read_parquet(str(history_path))
            self.history2table(parquet_prices_df)

            # retrieve new data from API that don't in file 
            self.fetch_new_prices()
            

        # load new prices from API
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

        tbl_tickers = self.con.sql(
                'SELECT DISTINCT(Ticker) as Tickers FROM history'
            ).to_df()['Tickers'].to_list()
    
        upd_tickers = [t for t in instruments if t[0] in tbl_tickers]
        last_date_db = self.con.sql(
                'SELECT max(Date) as last_date FROM history'
            ).to_df()['last_date'].iloc[0]

        last_date_db = datetime.strftime(last_date_db, '%Y-%m-%d')
        base = datetime.today().strftime('%Y-%m-%d')
        
        end_range = [
            (datetime.today() - timedelta(x_days)).strftime('%Y-%m-%d')
            for x_days in range(3)
        ]

        # update table 
        if not last_date_db in end_range: 
            try:
                # lambda_function
                upd_prices_df = price_man.fetch_prices(
                        instruments=upd_tickers, start_date=last_date_db, end_date=base
                    )

                self.updatePrices(upd_prices_df)

            except ConnectionError as e:
                raise ConnectionError

        # load history for new tickers 
        load_tickers = [t for t in instruments if not (t[0] in tbl_tickers)]
        
        if len(load_tickers) > 0:
            try:
                start_date_db = self.con.sql(
                        'SELECT min(Date) as first_date FROM history'
                    ).to_df()['first_date'].iloc[0]

                end_date_db = self.con.table('history')\
                    .select('Date').order('Date DESC')\
                    .fetchone()[0]
                
                new_prices_df = price_man.fetch_prices(
                    instruments=load_tickers, start_date=start_date_db, end_date=end_date_db
                )

                self.updatePrices(new_prices_df)

            except ConnectionError as e:
                raise ConnectionError


    def history2table(self, prices_df:pd.DataFrame):

        if len(prices_df) > 0:
            # create table scheme
            self.con.sql('''
                CREATE TABLE IF NOT EXISTS history (
                    Date DATE NOT NULL, 
                    Ticker VARCHAR(20) NOT NULL,
                    Close DOUBLE,
                    High DOUBLE,
                    Low DOUBLE, 
                    Open DOUBLE, 
                    Volume INT64,
                    price_id VARCHAR(30),
                    PRIMARY KEY(price_id)
                );
            ''')

            # insert new prices into table
            self.con.sql('''
                INSERT OR IGNORE INTO history (
                    SELECT 
                        * EXCLUDE (index),
                        concat_ws('_', Date, Ticker) AS price_id
                    FROM prices_df
                );
            ''')

            # save prices into parquet
            self.con.table('history')\
                .to_parquet(str(DATA_DIR / 'history.parquet'))

        else:
            raise ValueError


    def updatePrices(self, new_data_df:pd.DataFrame):

        # update prices in table without duplication
        if not new_data_df.empty:
            self.con.sql('''
                INSERT OR IGNORE INTO history (
                    SELECT 
                        *,
                        concat_ws('_', Date, Ticker) AS price_id
                    FROM new_data_df
                );
            ''')

            # save prices into parquet
            self.con.table('history')\
                .to_parquet(str(DATA_DIR / 'history.parquet'))
