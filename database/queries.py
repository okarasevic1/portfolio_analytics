

class PortfolioQueries:

    # Transform transactions and create statement of the brocker IBKR
    ibkr_query_trans = '''
        CREATE OR REPLACE TABLE ibkr_statement AS (
            WITH market_transactions AS (
                SELECT * EXCLUDE(tradeDate, quantity, tradePrice),
                    try_cast(tradeDate AS DATE) as trade_Date,
                    try_cast(quantity AS DOUBLE) as shares_amount, 
                    try_cast(tradePrice AS FLOAT) as price, 
                    round((shares_amount * price) * 0.05, 2) as commission,
                    shares_amount * price AS gross_amount,
                    gross_amount + commission AS net_amount,
                FROM ibkr_transactions 
                WHERE buySell IN ('BUY', 'SELL')
            ), avg_prices AS (
                SELECT 
                    symbol AS ticker, 
                    Description AS name,
                    round(sum(shares_amount), 4) as total_shares,
                    round(sum(gross_amount), 4) AS total_gross,
                    round(sum(net_amount), 4) AS total_net,
                    round(sum(commission), 4) AS total_fees,
                    round(total_gross / total_shares, 4) AS avg_price,
                    round(total_net / total_shares, 4) AS net_avg_price,
                    currency, 
                    first(trade_Date)::DATE AS appearance_date, 
                    last(trade_Date)::DATE AS last_transaction,
                FROM market_transactions
                GROUP BY ticker, name, currency
            )
            SELECT *
            FROM avg_prices
            WHERE total_shares > 0
        );
    '''

    # Transform transactions and create statement of the brocker Trading 212
    trading_212_query_trans = '''
        CREATE OR REPLACE TABLE trading_212_statement AS (
            WITH market_transactions AS (
                SELECT 
                    "Time (UTC)" AS Date, 
                    Ticker AS ticker, "Name" as name,
                    "No. of shares" AS quantity, 'Price / share' AS price,
                    "Currency (Price / share)" as exhange_currency, 
                    if (
                        exhange_currency = 'USD',
                        "Gross Total" * ex_rates.rates, 
                        "Gross Total"
                    ) AS gross_total, 
                    coalesce("Currency conversion fee" * -1, 0) as commission,
                    gross_total - commission AS net_total
                FROM trading_212_transactions
                JOIN ex_rates
                    ON trading_212_transactions."Time (UTC)"::DATE = ex_rates.Date
                        AND trading_212_transactions."Currency (Gross Total)" = ex_rates.currency
                WHERE Action LIKE '%buy' OR Action LIKE '%sell'
                ORDER BY Date
            ), avg_prices AS (
                SELECT 
                    ticker, name, 
                    round(sum(quantity), 4) AS total_shares, 
                    round(sum(gross_total), 4) AS total_gross, 
                    round(sum(net_total), 4) AS total_net, 
                    sum(commission) AS total_fees, 
                    round(total_gross / total_shares, 4) AS avg_price, 
                    round(total_net / total_shares, 4) AS net_avg_price, 
                    exhange_currency AS currency,
                    first(Date)::DATE AS appearance_date, 
                    last(Date)::DATE AS last_transaction
                FROM market_transactions
                GROUP BY ticker, name, exhange_currency
            ) 
            SELECT * FROM avg_prices
            WHERE total_shares > 0
        );
    '''

    combine_statements = '''
        CREATE OR REPLACE VIEW portfolio_statement AS (

            WITH opened_pos AS (
                (SELECT * EXCLUDE(avg_price, net_avg_price) FROM ibkr_statement)
                UNION ALL BY NAME
                (SELECT * EXCLUDE(avg_price, net_avg_price) FROM trading_212_statement)
            ), calc_tbl AS (
                SELECT
                    replace(ticker, '.', ' ') AS l_ticker,
                    any_value(name) AS name,
                    sum(total_shares) AS total_shares_g, 
                    sum(total_gross) AS total_gross_g, 
                    sum(total_net) AS total_net_g,
                    sum(total_fees) AS total_fees_g,
                    round(total_gross_g / total_shares_g) AS avg_price, 
                    round(total_net_g / total_shares_g) AS net_avg_price, 
                    currency, 
                    first(appearance_date) AS appearance_date,
                    last(last_transaction) AS last_transaction
                FROM opened_pos
                GROUP BY l_ticker, currency
                ORDER BY total_gross_g DESC
            )
            SELECT *,
                round(
                    total_gross_g / sum(total_gross_g) OVER(), 
                    4
                ) AS weight
            FROM calc_tbl
        );
    '''

    snapshot_instruments = '''
        WITH tickers AS(
            SELECT l_ticker AS ticker 
            FROM portfolio_statement
        ), 
        trading_212_snap AS (
            SELECT 
                tickers.ticker, ISIN, "Currency (Price / share)" AS currency
            FROM tickers
            INNER JOIN trading_212_transactions
                ON tickers.ticker = trading_212_transactions.Ticker
            GROUP BY ALL
        ), 
        ibkr_snap AS (
            SELECT 
                tickers.ticker, NULL as ISIN, "Price Currency" AS currency
            FROM tickers 
            INNER JOIN ibkr_transactions
                ON tickers.ticker = ibkr_transactions.Symbol 
            WHERE ibkr_transactions."Price Currency" <> '-'
            GROUP BY ALL
        ), 
        snap AS (
            SELECT * FROM trading_212_snap
            WHERE ISIN IS NOT NULL
            UNION ALL BY NAME 
            SELECT * FROM ibkr_snap
            WHERE currency IS NOT NULL
        ) 
        SELECT * FROM snap WHERE ISIN IS NOT NULL;
    '''