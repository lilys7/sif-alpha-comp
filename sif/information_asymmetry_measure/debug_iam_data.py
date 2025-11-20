# debug_iam_data.py
#
# Run this from this directory:
#   conda activate sif
#   python debug_iam_data.py

import datetime as dt

import pandas as pd
import psycopg2

from sif.configs.db_config import CONNECTION_PARAMS
from sif.information_asymmetry_measure.data import load_equity_panel


def main() -> None:
    print("DEBUG FILE IS RUNNING")
    print("=== Loading equity panel via load_equity_panel() ===")

    # SMALL test slice: 3 tickers, 1 month
    start = dt.date(2016, 1, 1)
    end = dt.date(2016, 1, 31)
    tickers = ["AAPL", "MSFT", "GOOG"]

    df = load_equity_panel(start_date=start, end_date=end, tickers=tickers)
    print("DataFrame type:", type(df))
    print("Shape:", df.shape)
    print()

    with pd.option_context("display.max_rows", 10, "display.max_columns", 10):
        print("Head:")
        print(df.head())

    print("\nIndex names:", df.index.names)
    print("Columns:", list(df.columns))

    print("\n=== Checking DB directly ===")
    conn = psycopg2.connect(**CONNECTION_PARAMS)
    cur = conn.cursor()

    # Use a lightweight query
    cur.execute("SELECT date, ticker FROM equity_raw LIMIT 5;")
    sample = cur.fetchall()
    print("Sample rows from equity_raw:", sample)

    conn.close()


if __name__ == "__main__":
    main()
