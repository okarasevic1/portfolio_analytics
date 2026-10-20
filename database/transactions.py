import duckdb
import pandas as pd
import os
os.path.join('/Users/okarasevic1/Documents/PortfolioAnalyzer/database/')

from trading_212_transactions import Trading212Transactions
from ibkr_transactions import IBKRTransactions

os.path.join('/Users/okarasevic1/Documents/PortfolioAnalyzer/database/extract_data/')
from queries import PortfolioQueries



class MainDB:

    def __init__(self, con:duckdb.DuckDBPyConnection):
        self.con = con
        self.ibkr = IBKRTransactions(con)
        self.tr212 = Trading212Transactions(con)

    
    def load_transactions(self, reg_pattern:str, brocker:str, from_date:str=None, end_date:str=None):
        '''
            The statement will be generated automaticaly after the transactions were loaded, 
            and in the end it will update or create view with info from two brockers
        '''

        tbl_name = 'ibkr_transactions' if brocker == 'ibkr' else 'trading_212_transactions'
        
        # checking the existance of the table
        bool_tbl = self.con.sql(f'''
            SELECT EXISTS (
                SELECT 1
                FROM information_schema.tables
                WHERE table_name = '{tbl_name}'
            ) as exist;
        ''').to_df()['exist'].iloc[0]

        # if it exists -> then we need to update it
        if bool_tbl:
            print('The table already exists! Please use update function to append new transactions')
            return None
        
        if brocker == 'ibkr':

            if from_date and end_date:
                self.ibkr.load_transactions('', from_date, end_date)
            else:
                self.ibkr.load_transactions('')

        elif brocker == 'trading_212':
            self.tr212.load_transactions(reg_pattern)

        elif brocker == 'both':
            # split the pathes: ibkr is first and trading 212 is second
            bs_pathes = reg_pattern.split() 
            self.ibkr.load_transactions(bs_pathes[0])
            self.tr212.load_transactions(bs_pathes[1])


    def update_transactions(self, file_path, brocker:str):
            '''
                Insert new transactions from the file into corresponding brocker account;
                It automaticaly updates the current statement table with corresponding brocker

                :Brockers: 
                    ibkr - interactive brocker, 
                    trading_212 - trading 212, 
                    
                    both;
            '''
            
            tbl_name = 'ibkr_transactions' if brocker == 'ibkr' else 'trading_212_transactions'

            # checking the existance of the table
            bool_tbl = self.con.sql(f'''
                SELECT EXISTS (
                    SELECT 1
                    FROM information_schema.tables
                    WHERE table_name = '{tbl_name}'
                ) as exist;
            ''').to_df()['exist'].iloc[0]

            if bool_tbl:
                if brocker == 'ibkr':
                    self.ibkr.update_transactions()
        
                elif brocker == 'trading_212':
                    self.tr212.update_transactions(csv_transaction_path=file_path)

    
    def create_statements_views(self):

        try:
            self.con.sql(PortfolioQueries.combine_statements)
        except Exception as e:
            raise e


    def pull_data(self, brocker:str='both', as_df:bool=False)-> pd.DataFrame | duckdb.DuckDBPyRelation: 

        tbl_name = 'portfolio_statement' 

        if brocker in ('ibkr', 'trading_212'):
            tbl_name = 'ibkr_statement' if brocker == 'ibkr' else 'trading_212_statement'

        try: 

            if as_df:
                # receive data frame and returns it 
                stmnt_df = self.con.table(tbl_name).to_df()
                return stmnt_df

            else:
                # returns the duck relational table
                rel_tbl = self.con.table(tbl_name)
                return rel_tbl

        except duckdb.CatalogException as e:
            print('No such a table;')
            raise e
