import duckdb
import os 
from dotenv import load_dotenv
import portfolioanalyzer.database.main as database_fn
from pathlib import Path
import portfolioanalyzer.quant.main as quant

load_dotenv()

if __name__ == '__main__':

    db_name = os.getenv('DATABASE', 'PortfolioHistory.duckdb')
    with duckdb.connect(db_name) as connector_db:

        # databse
        database_fn.main_fn_db(connector_db)
        # quant
        quant.quant_fns(connector_db)

        connector_db.close()
