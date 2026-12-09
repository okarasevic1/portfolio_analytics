import pandas as pd
import numpy as np
import duckdb
from .queries import PortfolioQueries
from .helpers.load_store import LoadStoreData
import os, errno
import requests
import xml.etree.ElementTree as ET
import time
from datetime import datetime, timedelta
from dotenv import load_dotenv
from pathlib import Path


BASE_DIR = Path(__file__).parents[2]
DATA_DIR = Path(os.getenv('DARA_DIR', BASE_DIR / 'data' / 'processed'))

if not DATA_DIR.exists():
    DATA_DIR.mkdir(parents=True, exist_ok=True)


class IBKRTransactions:

    load_dotenv()

    REQEUST_URL = os.getenv('REQEUST_URL')
    FETCH_URL = os.getenv('FETCH_URL')
    FLEX_TOKEN = os.getenv('FLEX_QUERY_TOKEN')
    QUERY_ID = os.getenv('QUERY_ID')


    def __init__(self, con:duckdb.DuckDBPyConnection):
        self.con = con
        self.f_loader = LoadStoreData()
        self.parquet_storage = DATA_DIR / 'transactions_ibkr.parquet'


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

            # if the request is not empty and was successful -> returns resulr, othwerwise retries
            if 'FlexQueryResponse' in response.text and response.status_code == 200:
                return response.text

        raise TimeoutError(f"Statement not ready after {max_retries} attempts")


    def xml2parquet(self, f_response:requests.Response, update:bool=False) -> pd.DataFrame:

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
                'tradeDate': cash_tr.get('dateTime', ''),
                'tradeID': cash_tr.get('tradeID', '1990-1-1'),
                'symbol': cash_tr.get('symbol', ''),
                'description': cash_tr.get('description', ''),
                'conid': cash_tr.get('conid', None),
                'isin': cash_tr.get('isin', None),
                'transactionID': cash_tr.get('transactionID', 0.0),
                'listingExchange': cash_tr.get('listingExchange', ''),
                'currency': cash_tr.get('currency', 0.0)
            })

        cash_transactions_df = pd.DataFrame(cash_transactions)

        # concatenation of all transactions and saving it into parquet
        transactions_df = pd.concat([trades_df, cash_transactions_df], ignore_index=True)

        if update:
            self.con.sql(f'''
                WITH old_transactions AS (
                    SELECT * FROM ibkr_transactions
                    ORDER BY tradeDate
                ), new_transactions AS (
                    SELECT * FROM transactions_df
                    ORDER BY tradeDate
                ), all_transactions AS (
                    SELECT * FROM old_transactions
                    UNION ALL BY NAME 
                    SELECT * FROM new_transactions
                ) 
                SELECT * FROM all_transactions ORDER BY tradeDate;
            ''').to_parquet(str(self.parquet_storage))

            return self.parquet_storage

        # if it is new table -> then create a file with transactions 
        transactions_df.to_parquet(str(self.parquet_storage))
        print('All transactions were saved into parquet file!')

        # returns the path of the parquet_file
        return self.parquet_storage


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


    def load_transactions(self, file_path_csv, from_date:str=None, to_date:str=None):
        """
            'ibkr' - Interactive Brockers,
        """

        try:

            req_code = None 
            if from_date and to_date:
                req_code = self.request_report(from_date, to_date)
            else: 
                # by default the last 365 days 
                req_code = self.request_report()

            transactions_report = self.fetch_report(req_code)
            
            # returns the parquet path where the transactions were saved
            p_path = self.xml2parquet(transactions_report)

            # Creae 
            self.con.sql(f'''
                CREATE OR REPLACE TABLE ibkr_transactions AS (
                    SELECT * FROM read_parquet('{p_path}')
                    WHERE transactionID IS NULL
                    ORDER BY tradeDate
                );
            ''')

            self.con.sql('''
                ALTER TABLE ibkr_transactions
                ADD PRIMARY KEY(tradeID);
            ''')

            self.__calculate_statement()
                
                
        except duckdb.InvalidInputException as e:
            print(e)
            raise duckdb.InvalidInputException


    def update_transactions(self, file_path_csv=None):

        '''
            Updates transactions up to date
        '''

        try: 

            # select all transactions from table and then extract the last date
            last_date = self.con.table('ibkr_transactions')\
                .select('tradeDate').order('tradeDate DESC')\
                .fetchone()[0]

            last_date = last_date.replace('-', '')

            # last_date = datetime.strftime(last_date, '%Y%m%d')
            last_date = '20260601'
            # end_date = datetime.today() - timedelta(2)
            end_date = datetime(2026, 11, 30)
            end_date = datetime.strftime(end_date, '%Y%m%d')

            # add sleep function to avoid IBKR-Limitation in case of quick requests
            time.sleep(2)

            # request a code and then xml-report
            ref_code = self.request_report(last_date, end_date) 
            xml_report = self.fetch_report(ref_code)
            p_path = self.xml2parquet(xml_report, True)


            self.con.sql(f'''
                INSERT OR IGNORE INTO ibkr_transactions BY NAME (
                    SELECT * FROM read_parquet('{p_path}')
                    ORDER BY tradeDate
                );
            ''')

            # save all transactions into one file as reserve:
            self.con.table('ibkr_transactions').to_parquet(
                str(self.parquet_storage)
            )

            # update the statement again 
            self.__calculate_statement()
                            
        except duckdb.InvalidInputException as e:
            print(e)
            raise duckdb.InvalidInputException
            

