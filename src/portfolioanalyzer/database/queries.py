

class PortfolioQueries:

    # Transform transactions and create statement of the brocker IBKR
    def table_exists(tbl_name:str) -> str:

        tbl_exists_query = f'''  
            SELECT EXISTS (
                SELECT 1 
                FROM information_schema.tables
                WHERE table_name = '{tbl_name}'
            ) as exist;  
        '''

        return tbl_exists_query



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
                tickers.ticker, isin as ISIN, conid, currency
            FROM tickers 
            INNER JOIN ibkr_transactions
                ON tickers.ticker = ibkr_transactions.symbol 
            WHERE ibkr_transactions.currency <> '-'
            GROUP BY ALL
        ), 
        snap AS (
            SELECT * FROM ibkr_snap 
            WHERE ISIN IS NOT NULL
            UNION ALL BY NAME 
            SELECT * FROM trading_212_snap
            WHERE currency IS NOT NULL
        ) 
        SELECT * FROM snap WHERE ISIN IS NOT NULL;
    '''


    year_vol = '''
        WITH m_dt_tbl AS (
            SELECT *, max(Date) OVER () AS max_dt
            FROM history
        ), y_data AS (
            SELECT *, 
                lag("Close") OVER (PARTITION BY Ticker ORDER BY Date) as prev_close
            FROM m_dt_tbl
            WHERE Date BETWEEN max_dt - INTERVAL 1 YEAR 
                AND max_dt
        ), dret_tbl AS (
            SELECT *,
                ln("Close"/prev_close) AS d_ret
            FROM y_data
        ), stdv_tbl AS (
            SELECT 
                Ticker,
                stddev_pop(d_ret) as ticker_stdv
            FROM dret_tbl
            GROUP BY Ticker
        ) SELECT * EXCLUDE(ticker_stdv),
            ticker_stdv * sqrt(252) * 100 AS annual_vol
        FROM stdv_tbl
        ORDER BY annual_vol;
    '''

    max_dd_visulization = '''
        WITH united_tbls AS (
            SELECT * FROM history
            UNION ALL BY NAME
            SELECT Date, portfolio_value AS Close, 
                'Portfolio' AS Ticker 
            FROM portfolio_df
        ), max_vals AS (
            SELECT *,
                max("Close") OVER (
                    PARTITION BY Ticker 
                    ORDER BY Date 
                    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
                ) AS roll_max_val
            FROM united_tbls
        ), daily_dd AS (
            SELECT *,
                ("Close"/roll_max_val) - 1.0 AS dd_from_ath
            FROM max_vals
        )
        SELECT * FROM daily_dd;
        '''
    
    max_dd = '''
        WITH aths AS (
            SELECT *,
                if("Close" >= roll_max_val, 1, 0) AS new_ath
            FROM daily_dd
        ), ath_id AS (
        SELECT *, 
            sum(new_ath) OVER (
                    PARTITION BY Ticker 
                    ORDER BY Date 
                    ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW
                ) as ath_id
            FROM aths
        ), mdd_by_id AS (
            SELECT 
                Ticker, min(dd_from_ath) AS m_dd
            FROM ath_id
            GROUP BY Ticker, ath_id
            ORDER BY ath_id
        )
        SELECT 
            Ticker, 
            min(m_dd) AS max_drawdown, 
            max_drawdown * 100 AS mdd_pct 
        FROM mdd_by_id GROUP BY Ticker;
    '''

    clean_history_view = '''
        WITH business_days AS (
            SELECT generate_series::DATE AS date_value
            FROM generate_series(
                (SELECT MIN(Date) FROM history)::TIMESTAMP, 
                (SELECT MAX(Date) FROM history)::TIMESTAMP, 
                INTERVAL 1 DAY
            )
            WHERE date_part('dow', generate_series) BETWEEN 1 AND 5
        ),
        final_grid AS (
            SELECT 
                bd.date_value,
                dr.*,
                LAST_VALUE(dr.Close IGNORE NULLS) OVER (
                    PARTITION BY dr.Ticker 
                    ORDER BY bd.date_value
                ) AS filled_close,
                MIN(dr.Date) OVER (PARTITION BY dr.Ticker) AS first_trade_date
            FROM business_days bd
            CROSS JOIN (SELECT DISTINCT Ticker FROM history) tickers
            LEFT JOIN history AS dr 
                ON bd.date_value = dr.Date 
                AND tickers.Ticker = dr.Ticker
        )
        SELECT *,
            date_value AS Date,
        FROM final_grid
        WHERE date_value >= first_trade_date
        ORDER BY Date;
    '''

    def daily_returns(self, bench_symbol:str, from_dt:str, to_dt:str):

        query = f'''
            WITH prev_close_tbl AS (
                SELECT *, 
                    lag("Close") OVER (ORDER BY DATE) as prev_close
                FROM history
                WHERE Ticker = '{bench_symbol}'
                    AND Date BETWEEN '{from_dt}'::DATE AND '{to_dt}'::DATE
                ORDER BY Date
            ), d_rets AS (
                SELECT *,
                    ln("Close"/prev_close) AS d_ret
                FROM prev_close_tbl
            ) SELECT *,
                sum(d_ret) OVER (ORDER BY Date ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) * 100 as cum_sum_pct_b
            FROM d_rets;
        '''

        portfolio_returns = f'''
            WITH daily_ret AS (
                SELECT 
                    Date, 
                    Ticker, 
                    Close,
                    LN(Close / LAG(Close) OVER (PARTITION BY Ticker ORDER BY Date)) AS d_ret
                FROM history
            ),
            business_days AS (
                SELECT generate_series::DATE AS date_value
                FROM generate_series(
                    (SELECT MIN(Date) FROM history)::TIMESTAMP, 
                    (SELECT MAX(Date) FROM history)::TIMESTAMP, 
                    INTERVAL 1 DAY
                )
                WHERE date_part('dow', generate_series) BETWEEN 1 AND 5
            ),
            final_grid AS (
                SELECT 
                    bd.date_value,
                    dr.Ticker,
                    dr.Close,
                    dr.d_ret,
                    LAST_VALUE(dr.Close IGNORE NULLS) OVER (
                        PARTITION BY dr.Ticker 
                        ORDER BY bd.date_value
                    ) AS filled_close,
                    MIN(dr.Date) OVER (PARTITION BY dr.Ticker) AS first_trade_date
                FROM business_days bd
                CROSS JOIN (SELECT DISTINCT Ticker FROM history) tickers
                LEFT JOIN daily_ret dr 
                    ON bd.date_value = dr.Date 
                    AND tickers.Ticker = dr.Ticker
            ), ffill_matrix AS (
                SELECT 
                    date_value AS Date,
                    Ticker,
                    filled_close AS Close,
                    d_ret
                FROM final_grid
                WHERE date_value >= first_trade_date
                ORDER BY Date
            ), comb_tbl AS (
                SELECT ffill_matrix.*, port.weight, port.total_shares_g
                FROM ffill_matrix
                JOIN portfolio_statement AS port
                    ON ffill_matrix.Ticker = port.l_ticker
                WHERE Date BETWEEN '{from_dt}'::DATE AND '{to_dt}'::DATE
            ), value_stk AS (
                SELECT *,
                    "Close" * total_shares_g AS stk_value
                FROM comb_tbl
                ORDER BY DAte, Ticker
            ), portfolio_history AS (
                SELECT Date,
                    sum(stk_value) portfolio_value
                FROM value_stk 
                GROUP BY Date
            ), portfolio_ret AS (
                SELECT *,
                    lag(portfolio_value) OVER (ORDER BY DATE) as prev_day 
                FROM portfolio_history
            ), portfolio_d_ret AS (
                SELECT *,
                    ln(portfolio_value/prev_day)AS d_ret
                FROM portfolio_ret
            ), norm_ret AS (
                SELECT * EXCLUDE(portfolio_value, d_ret),
                    fill(portfolio_value) OVER (ORDER BY Date) as portfolio_value,
                    fill(d_ret) OVER (ORDER BY Date) as d_ret
                FROM(
                    SELECT * EXCLUDE(portfolio_value, d_ret),
                        if(d_ret NOT BETWEEN -0.1 AND 0.1, NULL, portfolio_value) as portfolio_value,
                        if(d_ret NOT BETWEEN -0.1 AND 0.1, NULL, d_ret) as d_ret
                    FROM portfolio_d_ret
                )
            ) 
            SELECT *,
                sum(d_ret) OVER (ORDER BY Date ROWS BETWEEN UNBOUNDED PRECEDING AND CURRENT ROW) * 100 as cum_sum_pct
            FROM norm_ret;
            '''

        return query, portfolio_returns


    # portfolio_prices = '''
    #     WITH comb_tbl AS (
    #         SELECT history.*, port.weight, port.total_shares_g
    #         FROM history
    #         JOIN portfolio_statement AS port
    #             ON history.Ticker = port.l_ticker
    #     ), value_stk AS (
    #         SELECT *,
    #             "Close" * total_shares_g AS stk_value
    #         FROM comb_tbl
    #         ORDER BY Date, Ticker
    #     ), portfolio_history AS (
    #         SELECT Date,
    #             sum(stk_value) portfolio_value
    #         FROM value_stk 
    #         GROUP BY Date
    #         ORDER BY Date
    #     ) SELECT * FROM portfolio_history;
    # '''


    resample_to_mnth = '''
        WITH annual_history AS (
            SELECT *
            FROM history
            WHERE Date BETWEEN 
                (SELECT max(Date) FROM history) - INTERVAL 1 YEAR  AND (SELECT max(Date) FROM history)
            ORDER BY Date
        ), mnth_res AS (
            SELECT 
                Ticker,
                first(Date) AS open_date, 
                last(Date) AS close_date, 
                first(Open) AS open,
                last(Close) AS close, 
                ln(last(Open) / first(Close)) AS mnth_ret
            FROM annual_history
            GROUP BY Ticker, year(Date), month(Date)
            ORDER BY open_date
        ) SELECT * FROM mnth_res;
    '''


    wide_returns = '''
        WITH prev_closes AS (
            SELECT 
                Date, 
                Ticker, 
                Close, 
                lag(Close) OVER (ORDER BY DATE) AS prev_close
            FROM history
            ORDER BY DATE
        ), daily_ret AS (
            SELECT 
                Date, Ticker, ln(Close/prev_close) AS d_ret
            FROM prev_closes
        ) PIVOT daily_ret
        ON Ticker
        USING first(d_ret)
        GROUP BY Date;
    '''


    daily_returns_query = '''
        WITH prev_close AS (
            SELECT Date, Ticker, Close, lag(Close) OVER (PARTITION BY Ticker ORDER BY Date) AS prev_close
            FROM history
            ORDER By Date
        ), daily_ret AS (
            SELECT *, ln(Close/prev_close) AS d_ret
            FROM prev_close
        ) SELECT * FROM daily_ret;
    '''

    spy_qqq_stat = '''
        WITH prev_ret AS (
            SELECT 
                Date, Ticker, Close, 
                lag(Close) OVER (ORDER BY Date) as prev_close
            FROM history
            WHERE Ticker in ('SPY', 'QQQ')
        ), ret_prices AS (
            SELECT *, ln(Close/prev_close) daily_ret
            FROM prev_ret
        ), ret_w_vol_prices AS (
            SELECT *,
            stddev_samp(daily_ret) OVER (ORDER BY Date RANGE BETWEEN INTERVAL 1 YEAR PRECEDING AND CURRENT ROW) as y1_vol,
            stddev_samp(daily_ret) OVER (ORDER BY Date RANGE BETWEEN INTERVAL 1 MONTH PRECEDING AND CURRENT ROW) as m1_vol
            FROM ret_prices
        ) SELECT * FROM ret_w_vol_prices;
    '''

    portfolio_prices = '''
        WITH daily_ret AS (
            SELECT 
                Date, 
                Ticker, 
                Close,
                LN(Close / LAG(Close) OVER (PARTITION BY Ticker ORDER BY Date)) AS d_ret
            FROM history
        ),
        business_days AS (
            SELECT generate_series::DATE AS date_value
            FROM generate_series(
                (SELECT MIN(Date) FROM history)::TIMESTAMP, 
                (SELECT MAX(Date) FROM history)::TIMESTAMP, 
                INTERVAL 1 DAY
            )
            WHERE date_part('dow', generate_series) BETWEEN 1 AND 5
        ),
        final_grid AS (
            SELECT 
                bd.date_value,
                dr.Ticker,
                dr.Close,
                dr.d_ret,
                LAST_VALUE(dr.Close IGNORE NULLS) OVER (
                    PARTITION BY dr.Ticker 
                    ORDER BY bd.date_value
                ) AS filled_close,
                MIN(dr.Date) OVER (PARTITION BY dr.Ticker) AS first_trade_date
            FROM business_days bd
            CROSS JOIN (SELECT DISTINCT Ticker FROM history) tickers
            LEFT JOIN daily_ret dr 
                ON bd.date_value = dr.Date 
                AND tickers.Ticker = dr.Ticker
        ), ffill_matrix AS (
            SELECT 
                date_value AS Date,
                Ticker,
                filled_close AS Close,
                d_ret
            FROM final_grid
            WHERE date_value >= first_trade_date
            ORDER BY Date
        ), portfolio_value AS (
            SELECT ffill_matrix.Date, ffill_matrix.Ticker, 
                (ffill_matrix.Close * port.total_shares_g) AS share_value
            FROM ffill_matrix
            JOIN portfolio_statement AS port
                ON ffill_matrix.Ticker = port.l_ticker 
        ), pvals AS (
            SELECT 
                Date, 
                sum(share_value) AS Close
            FROM portfolio_value
            GROUP BY Date
        ), portfolio_stats AS (
            SELECT 
                Date,
                Close,
                ln(Close / lag(Close) OVER (ORDER BY Date)) AS d_ret,
            FROM pvals
        ) SELECT *,
            stddev_samp(d_ret) OVER (ORDER BY Date RANGE BETWEEN INTERVAL 1 YEAR PRECEDING AND CURRENT ROW) * sqrt(252) AS y1_vol,
            stddev_samp(d_ret) OVER (ORDER BY Date RANGE BETWEEN INTERVAL 1 MONTH PRECEDING AND CURRENT ROW) * sqrt(30) AS m1_vol
        FROM portfolio_stats;
    '''