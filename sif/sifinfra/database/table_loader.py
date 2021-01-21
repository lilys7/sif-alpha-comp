import pandas as pd
from sqlalchemy import create_engine
from tqdm import tqdm

engine = create_engine("postgresql://backtesting:SIF_Research_Backtesting@142.93.116.14:5431/sif_infra")


def write_table(file_path, table_name, chunksize=10000, quiet=False, progress=True):
    """Reads data from csv file and writes it to given table on Droplet database
    Args:
        file_path: path to csv
        table_name: name of table to insert data into
        chunksize: How many rows to write at a time
        quiet: Default False, will print updates as data chunks are written to database.
               If True, will not output anything to stdout
        progress: Flag for tqdm progress

    Returns:
        Returns 0 on success, errors out otherwise
    """
    if not quiet:
        print("writing...")
    for chunk in tqdm(pd.read_csv(file_path, chunksize=chunksize), disable=not progress):
        cols = [c.lower() for c in chunk.columns]
        chunk.columns = cols
        chunk.to_sql(table_name, engine, if_exists="append", index=False)
        if not quiet:
            print("chunk written!")
    if not quiet:
        print("done!")
    return 0
