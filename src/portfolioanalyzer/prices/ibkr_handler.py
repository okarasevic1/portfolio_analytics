import pandas as pd
import numpy as np
from ib_async import *
from datetime import datetime, timedelta
import os
from dotenv import load_dotenv


class IBKR:

    ''' 
        IBKR API Async wrapper for handling missing values
    '''

    load_dotenv()
    port = os.getenv('PAPER_PORT', 7497)

    def __init__(self, end_date, start_date):
        self.end_date = datetime.fromisoformat(end_date)
        self.start_date = datetime.fromisoformat(start_date) 
        self.ib = IB()


    def connect(self):
        try:
            self.ib.connect('127.0.0.1', port=self.port, clientId=5, readonly=True)
            self.ib.sleep(1)
        except ConnectionError as e:
            raise ConnectionError('Open TWS or check connection with server')


    def fetchContract(self, isin_conid:str, currency:str, id_type:str) -> Contract:

        contract = Contract(
            conId=int(isin_conid), secType='STK', exchange='SMART', currency=currency
        ) if id_type == 'conid' \
        else Contract(
            secType='STK', secIdType='ISIN', secId=isin_conid,
            currency=currency, exchange='SMART'
        )


        details = self.ib.reqContractDetails(contract=contract)
        contract = details[0].contract
        self.ib.sleep(0.2)

        print(
            f"Symbol: {contract.symbol}, "
            f"ConId: {contract.conId}, "
            f"Exchange: {contract.primaryExchange}, "
            f"Currency: {contract.currency}"
        )

        # check maximum available data range:
        start_date = self.start_date
        available_d = self.ib.reqHeadTimeStamp(contract, whatToShow='TRADES', useRTH=False, formatDate=1)

        if start_date.date() < available_d.date():
            # update inteval and return with function, get only bussiness days
            start_date = available_d

        return contract, start_date


    def downloadBulkPrices(self, contracts:list[tuple]):

        # check connection
        if not self.ib.isConnected():
            try:
                self.connect()
                self.ib.sleep(1)
            except ConnectionError as e:
                raise ConnectionError('Open TWS or check connection with server')


        prices_df = pd.DataFrame()

        end_date_iter = self.start_date + timedelta(365)

        for contract_det in contracts:

            contract, c_start_date = self.fetchContract(
                contract_det[0], 
                contract_det[1], 
                contract_det[2]
            )
            self.ib.sleep(0.2)

            if c_start_date.date() > self.start_date.date():
                # update inteval and return with function, get only bussiness days
                end_date_iter = c_start_date + timedelta(365)

            intrv = (self.end_date.date() - c_start_date.date()).days
            num_iter = int(np.ceil(intrv / 365))

            contract_history_df = pd.DataFrame()

            # break downloads into parts 
            for n in range(num_iter):

                if end_date_iter.date() > self.end_date.date():
                    end_date_iter = self.end_date

                new_end_d = datetime.strftime(end_date_iter, '%Y-%m-%d')
                end_ib_date = self.ibkr_date_format(new_end_d)

                bars = self.ib.reqHistoricalData(
                    contract=contract, 
                    endDateTime=end_ib_date,
                    durationStr='1 Y',
                    barSizeSetting='1 day',
                    useRTH=False,
                    whatToShow='TRADES', 
                    timeout=10
                )
                self.ib.sleep(0.5)

                iter_history_df = util.df(bars)
                contract_history_df = pd.concat([contract_history_df, iter_history_df.to_pandas()], ignore_index=True)
                print(f'{n}: Prices for {end_date_iter} have been fetched')
                end_date_iter = end_date_iter + timedelta(365)


            contract_history_df['Ticker'] = contract.symbol
            prices_df = pd.concat([prices_df, contract_history_df], ignore_index=True)

            end_date_iter = self.start_date + timedelta(365)
            print('Prices retrieved successfuly!')

            self.ib.sleep(2)

        prices_df = self.preproccess_df(prices_df)

        return prices_df


    def preproccess_df(self, prices_df:pd.DataFrame):

        prep_prices_df = prices_df.copy()
        prep_prices_df = prep_prices_df.rename(columns={
            'date':'Date',
            'open':'Open',
            'high':'High',
            'low':'Low',
            'close':'Close',
            'volume':'Volume'
        })

        prep_prices_df['Date'] = pd.to_datetime(prep_prices_df['Date'])
        prep_prices_df = prep_prices_df.drop(['average', 'barCount'], axis=1)
        prep_prices_df = prep_prices_df.reset_index(drop=True)
        prep_prices_df = prep_prices_df.sort_values(['Date', 'Ticker'])


        return prep_prices_df
        


    def ibkr_date_format(self, date:str):
        dt = datetime.strptime(date, '%Y-%m-%d')
        return dt.strftime('%Y%m%d-23:59:59')

    
    def disconect(self):
        t = self.ib.disconnect()
        print(t)