import pandas as pd
import numpy as np
import asyncio 
from ib_async import *
from datetime import datetime, timedelta
import os
from dotenv import load_dotenv


class IBKR:

    ''' 
        IBKR API Async wrapper for handling missing values
    '''

    load_dotenv()
    port = os.getenv('PAPER_PORT')

    def __init__(self, end_date, start_date):
        self.end_date = end_date
        self.start_date = start_date # interval by default if available
        self.ib = IB()


    async def connect(self):
        await self.ib.connectAsync('127.0.0.1', port=self.port, clientId=21)


    async def fetchContract(self, isin_conid:str, currency:str, id_type:str) -> Contract:

        if id_type == 'conid':
            contract = Contract(
                conId=isin_conid,
                secType='STK',
                exchange='SMART',
                currency=currency,
            )

        if id_type == 'isin':
            contract = Contract(
                secType='STK',
                secIdType='ISIN',
                secId=isin_conid,
                currency=currency,
                exchange='SMART'
            )


        details = await self.ib.reqContractDetailsAsync(contract=contract)
        contract = details[0].contract

        print(
            f"Symbol: {contract.symbol}, "
            f"ConId: {contract.conId}, "
            f"Exchange: {contract.primaryExchange}, "
            f"Currency: {contract.currency}"
        )

        # check maximum available data range:
        start_date = datetime.fromisoformat(self.start_date)
        available_d = await self.ib.reqHeadTimeStampAsync(contract, whatToShow='TRADES', useRTH=False, formatDate=1)

        if start_date < available_d:
            # update inteval and return with function, get only bussiness days
            start_date = available_d

        return contract, start_date


    def downloadBulkPrices(self, contracts:list[tuple], start_date):

        # calculate the interval for history request
        strf_aval_d = datetime.strftime(start_date, format='%Y-%m-%d')
        interval = int(np.busday_count(strf_aval_d, self.end_date)) - 1

        # ib_date = self.ibkr_date_format(self.end_date)

        # break downloads into parts 
        if interval > 365:

            end_date_dt = datetime.strptime(self.end_date, '%Y-%m-%d')
            prices_df = pd.DataFrame()

            end_date_iter = start_date + timedelta(365)
            interval = (end_date_dt - start_date).days
            # num_iter = int(np.ceil(interval / 365))

            for contract_det in contracts:

                contract = Contract(
                    conId=contract_det[0], secType='STK', 
                    exchange='SMART', currency=contract_det[1],) \
                    if contract_det[2] == 'conid' \
                    else Contract(
                            secType='STK', secIdType='ISIN', secId=contract_det[0],
                            currency=contract_det[1], exchange='SMART'
                        )

                contracts_requests = self.ib.reqContractDetails(contract)
                contract = contracts_requests[0].contract
                contract_available_date = self.ib.reqHeadTimeStamp(contract, whatToShow='TRADES', useRTH=False, formatDate=1)
                c_start_date = start_date

                if c_start_date < contract_available_date:
                    # update inteval and return with function, get only bussiness days
                    c_start_date = contract_available_date
                    end_date_iter = contract_available_date + timedelta(365)

                intrv = (end_date_dt - c_start_date).days
                num_iter = int(np.ceil(intrv / 365))

                self.ib.sleep(0.5)

                contract_history_df = pd.DataFrame()

                for n in range(num_iter):

                    if end_date_iter < contract_available_date:
                        end_date_iter = end_date_iter + timedelta(365)
                        continue

                    if end_date_iter > end_date_dt:
                        end_date_iter = end_date_dt

                    new_end_d = datetime.strftime(end_date_iter, '%Y-%m-%d')
                    end_ib_date = self.ibkr_date_format(new_end_d)

                    bars = self.ib.reqHistoricalData(
                        contract=contract, 
                        endDateTime=end_ib_date,
                        durationStr='1 Y',
                        barSizeSetting='1 day',
                        useRTH=False,
                        whatToShow='TRADES', timeout=10
                    )
                    self.ib.sleep(0.5)

                    temp_df = util.df(bars)
                    contract_history_df = pd.concat([contract_history_df, temp_df], ignore_index=True)

                    end_date_iter = end_date_iter + timedelta(365)


                contract_history_df['Ticker'] = contract.symbol
                prices_df = pd.concat([prices_df, contract_history_df], ignore_index=True)
                end_date_iter = start_date + timedelta(365)
                print('Prices retrieved successfuly!')

                self.ib.sleep(2)

            prices_df['date'] = pd.to_datetime(prices_df['date'])

            return prices_df

        # prices_df = util.df(bars)
        # prices_df['Ticker'] = contract.symbol

        # # preprocess dataframe for future concatenation
        # prices_df = prices_df.drop(['barCount', 'average'], axis=1)

        # prices_df = prices_df.rename({
        #         'date':'Date',
        #         'open':'Open',
        #         'high':'High',
        #         'low':'Low',
        #         'close':'Close',
        #         'volume':'Volume'
        #     }, axis=1
        # )

        return prices_df 


    async def fetchMany(self, instruments:list):
        '''
            Fetch async contracts and their prices
        '''

        try:
            await self.connect()
        except ConnectionError:
            raise ConnectionError('Open TWS or try to connect again')
        
        # request Contact Details by ISIN
        async with asyncio.TaskGroup() as task_group:

            tasks = [
                task_group.create_task(
                    self.fetchContract(isin_conid, curr, id_type)
                )
                for isin_conid, curr, id_type in instruments
            ]

        result_contracts = [task.result() for task in tasks]

        return result_contracts


    def ibkr_date_format(self, date:str):
        dt = datetime.strptime(date, '%Y-%m-%d')
        return dt.strftime('%Y%m%d-23:59:59')

    
    def disconect(self):
        t = self.ib.disconnect()
        print(t)




ib = IBKR('2026-10-01', '2020-01-01')



try: 
    ib.ib.connect("127.0.0.1", 7497, clientId=21)
    ib.ib.sleep(1)

    contracts = [
        ('505002183', 'USD', 'conid'),
        ('199169591', 'USD', 'conid'),
        ('3691937', 'USD', 'conid'),
        ('NO0011202772', 'EUR', 'isin'),
        ('271826693', 'USD', 'conid'),
        ('IE00BD4TXV59', 'EUR', 'isin'),
        ('IE00BJ5JP105', 'EUR', 'isin'),
        ('US91324P1021', 'USD', 'isin')
    ]

    prices_df = ib.downloadBulkPrices(contracts, datetime(2019, 1, 1))
    print('Done!')

finally:
    ib.disconect()