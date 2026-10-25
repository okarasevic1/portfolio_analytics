from ib_async import IB, Stock, util

ib = IB()
ib.connect("127.0.0.1", 7497, clientId=21)

print("Connected:", ib.isConnected())

contract = Stock("BRK B", "SMART", "USD", primaryExchange="NYSE")
qualified = ib.qualifyContracts(contract)
print("Qualified:", qualified)

if qualified:
    bars = ib.reqHistoricalData(
        contract,
        endDateTime="",
        durationStr="1 M",
        barSizeSetting="1 day",
        whatToShow="TRADES",
        useRTH=True,
        timeout=120
    )

    print("Bars received:", len(bars))
    print(util.df(bars))

ib.disconnect()