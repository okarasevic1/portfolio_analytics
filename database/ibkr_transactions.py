import pandas as pd
import numpy as np
import duckdb
from queries import PortfolioQueries
from helpers.load_store import LoadStoreData
import os, errno
import requests
import xml.etree.ElementTree as ET
import time


class IBKRTransactions:

    REQEUST_URL = 'https://ndcdyn.interactivebrokers.com/AccountManagement/FlexWebService/SendRequest'
    FETCH_URL = 'https://ndcdyn.interactivebrokers.com/AccountManagement/FlexWebService/GetStatement'
    FLEX_TOKEN = os.environ.get('FLEX_QUERY_TOKEN')
    QUERY_ID = os.environ.get('QUERY_ID')


    def __init__(self, con:duckdb.DuckDBPyConnection):
        self.con = con
        self.f_loader = LoadStoreData()
        self.parquet_storage = '/Users/okarasevic1/Documents/PortfolioAnalyzer/database/file_data/transactions_ibkr.parquet'


    def request_report(self, from_date:str=None, to_date:str=None) -> str:

        '''
            Step 1: 
            Flex-query requests a permission for report generation; 
            Default range is 365 days, additionaly it is possible to request custom date-range

            Returns:
                string value with requst code
        '''

        if from_date and to_date:
            params = {                        
                    't': self.FLEX_TOKEN,
                    'q': self.QUERY_ID,
                    'v':'3',
                    'fd':from_date,
                    'td':to_date,
                }

        else:
            params = {                        
                    't': self.FLEX_TOKEN,
                    'q': self.QUERY_ID,
                    'v':'3',
                }

        response = requests.get(self.REQEUST_URL, params=params, timeout=30)
        response.raise_for_status()

        root = ET.fromstring(response.text)
        status = root.findtext(".//Status")
        
        if status == "Success":
            ref_code = root.findtext(".//ReferenceCode")
            print(f"Statement requested. Reference: {ref_code}")
            return ref_code
        else:
            error = root.findtext('.//ErrorMessage')
            raise RuntimeError(f"Request failed: {error if error is not None else 'Unknown error'}")


    def fetch_report(self, ref_code, max_retries:int=5, wait_seconds:int=10):

        '''
            Step 2:
                Fetch XML-report from IBKR-brocker.
            
            Returns XML-type of requests 
        '''

        params = {                        
            't': self.FLEX_TOKEN,
            'q': ref_code,
            'v':'3',
        }

        for attempt in range(max_retries):
            response = requests.get(self.FETCH_URL, params=params, timeout=60)
            response.raise_for_status()

            print(response.status_code)
            print(response.text[:1000])
            print(response.text[-1000:])

            if 'FlexQueryResponse' in response.text and response.status_code == 200:
                # root = ET.fromstring(response.text)
                
                # status = root.findtext('.//Status')

                # if status != "Success":
                #     print(f"  Attempt {attempt + 1}: Still generating, waiting {wait_seconds}s...")
                #     time.sleep(wait_seconds)
                #     continue

                return response.text

        raise TimeoutError(f"Statement not ready after {max_retries} attempts")


    def xml2df(self, f_response:requests.Response) -> pd.DataFrame:

        '''
            Step 3:
                Preprocess (Not transformation) data and saves it into parquet file
        '''

        root = ET.fromstring(f_response)

        trades = []

        # All trades into list
        for trade in root.iter('Trade'):
            trades.append({
                'tradeID': trade.get('tradeID', ''),
                'tradeDate': trade.get('tradeDate', '1990-1-1'),
                'symbol': trade.get('symbol', ''),
                'description': trade.get('description', ''),
                'conid': trade.get('conid', None),
                'isin': trade.get('isin', None),
                'tradePrice': trade.get('tradePrice', 0.0),
                'quantity': trade.get('quantity', 0.0),
                'changeInQuantity': trade.get('changeInQuantity', 0.0),
                'listingExchange': trade.get('listingExchange', ''),
                'transactionType': trade.get('transactionType', ''),
                'exchange': trade.get('exchange', ''),
                'buySell': trade.get('buySell', ''),        
                'proceeds': trade.get('proceeds', 0.0),
                'currency': trade.get('currency', 0.0),
                'assetCategory':trade.get('assetCategory', ''),
            })

        trades_df = pd.DataFrame(trades)

        cash_transactions = []
        # All cash transactions into list
        for cash_tr in root.iter('CashTransaction'):

            cash_transactions.append({
                'tradeDate': trade.get('dateTime', ''),
                'tradeID': trade.get('tradeID', '1990-1-1'),
                'symbol': trade.get('symbol', ''),
                'description': trade.get('description', ''),
                'conid': trade.get('conid', None),
                'isin': trade.get('isin', None),
                'transactionID': trade.get('transactionID', 0.0),
                'listingExchange': trade.get('listingExchange', ''),
                'currency': trade.get('currency', 0.0)
            })

        cash_transactions_df = pd.DataFrame(cash_transactions)

        # concatenation of all transactions and saving it into parquet
        transactions_df = pd.concat([trades_df, cash_transactions_df], ignore_index=True)
        transactions_df.to_parquet('/Users/okarasevic1/Documents/PortfolioAnalyzer/database/file_data/transactions_ibkr.parquet')

        print('All transactions were saved into parquet file!')


    def __extract_transactions(self, _file_path:str):
            new_name = 'transactions_ibkr_temp'
            p_path = self.f_loader.load_csv(_file_path, new_name) 
            return p_path

    
    def __calculate_statement(self):

        # check if table exists:
        check_tbl = self.con.sql('''
            SELECT EXISTS (
                SELECT 1 
                FROM information_schema.tables
                WHERE table_name = 'ibkr_transactions'
            ) as exist; 
        ''').to_df()

        if check_tbl['exist'].iloc[0] != True:
            self.load_transactions()

        # Transform transactions and create statement of the brocker 
        try: 
            self.con.sql(PortfolioQueries.ibkr_query_trans)

        except Exception as e:
            print(e)


    def silentremove(self, filename):
        try:
            os.remove(filename)
        except OSError as e:
            if e.errno != errno.ENOENT: 
                raise e


    def load_transactions(self, file_path_csv):
        """
            'ibkr' - Interactive Brockers, 
        """

        try:

            p_path = self.__extract_transactions(file_path_csv)

            self.con.sql(f'''
                CREATE OR REPLACE TABLE ibkr_transactions AS (
                    SELECT * FROM read_parquet('{p_path}')
                    ORDER BY Date
                );
            ''')

            # save all transactions into parquet
            self.silentremove(p_path)
            self.con.table('ibkr_transactions').to_parquet(self.parquet_storage)

            self.__calculate_statement()
                
                
        except duckdb.InvalidInputException as e:
            print(e)
            raise duckdb.InvalidInputException


    def update_transactions(self, file_path_csv):

        try: 

            p_path = self.__extract_transactions(file_path_csv)

            self.con.sql(f'''
                INSERT INTO ibkr_transactions BY NAME (
                    SELECT * FROM read_parquet('{p_path}')
                    ORDER BY Date
                );
            ''')

            # save all transactions into one file as reserve:
            self.con.table('ibkr_transactions').to_parquet(
                self.parquet_storage
            )

            self.silentremove(p_path)
            self.__calculate_statement()
                            
        except duckdb.InvalidInputException as e:
            print(e)
            raise duckdb.InvalidInputException
            

