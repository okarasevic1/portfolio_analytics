import pandas as pd 
import yfinance as yf 
from datetime import datetime, timedelta
from .ibkr_handler import IBKR


class PricesManager:

    def fetch_prices(self, instruments:list, 
                     start_date=None, end_date=None, 
                     interval=182
                    ):
        '''
            tickers: what prices does it to fetch
            start_date: can bee none, from what date do we need prices 
            end_date: by what date do the prices need to provided 
            interval (in days): if end_date or start_date are not given then define it

            Returns: 
                dataframe (time-series data); the method returns daily prices of stocks for given time.
                The dataFrame will be returned as long-table inseted of wide-table. (Unpivoted/melted) 
        '''

        # calculate the start_date and end_date if it wasn't given directly
        t_date = datetime.today()

        if (start_date is None) and (end_date is None) and (interval is not None):
            end_date = t_date
            start_date = end_date - timedelta(interval)

        if (start_date is None) & (not end_date is None) & (not interval is None):
            start_date = end_date - timedelta(interval)

        if (not start_date is None) & (end_date is None) & (not interval is None):
            end_date = start_date + timedelta(interval)
            
            if end_date > t_date:
                end_date = t_date

        tickers = []
        
        for instrument in instruments:
            tickers.append(instrument[0])

        prices_df = yf.download(tickers, start_date, end_date)
        handle, missed_instruments = self.check_nulls(instruments, prices_df)
        # drop columns with null values and transform it into long-table
        prices_df = prices_df.dropna(axis=1)
        prices_df_long = prices_df.stack(level=1, future_stack=True).reset_index()

        if handle:
            handled_df = self.handle_missing_equities(missed_instruments, end_date, start_date)
            prices_df_long = pd.concat([prices_df_long, handled_df], ignore_index=True).reset_index()

        # preprocess data before DB
        prices_df_long['Date'] = pd.to_datetime(prices_df_long['Date']).dt.date
        prices_df_long = prices_df_long.sort_values(by=['Date', 'Ticker'], ascending=True)

        return prices_df_long

    
    def check_nulls(self, instruments:list, prices_df:pd.DataFrame):
        '''
            Receives the data frame with values and ticker-list. 
            And checks whether fetcher found the right symbol
        '''

        handle = False

        result_instruments = []

        for instrument  in instruments:

            if not prices_df['Close', instrument[0]].notna().all():
                result_instruments.append((instrument[1], instrument[2], instrument[3]))
                handle = True

        return handle, result_instruments


    def handle_missing_equities(self, instruments:list, end_date, start_date):

        ib = IBKR(end_date, start_date)

        try:
            handled_prices_df = ib.downloadBulkPrices(contracts=instruments)
            ib.disconect()

            return handled_prices_df
        
        except Exception as e:
            print(e)
            raise e    

