import duckdb 
from pathlib import Path
import os 
from dotenv import load_dotenv


load_dotenv()

BASE_DIR = Path(__file__).parents[2]
DATA_DIR = Path(os.getenv('DATA_DIR')) / 'processed'

class LoadStoreData:
    def load_csv(self, file_path:str, name:str): 

        new_name = f'{DATA_DIR}{name}.parquet'

        with duckdb.connect(':memory:') as con:

            con.read_csv(str(file_path), null_padding=True).to_parquet(new_name)
            con.close()

        return new_name