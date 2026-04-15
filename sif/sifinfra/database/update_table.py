import datetime
import time

import pandas as pd
import psycopg2
import quandl

from sif.configs.db_config import (CONNECTION_PARAMS, sharadar_api_key,
                                   table_info)
from sif.sifinfra.database.load_fundamental_clean import \
    update_fundamental_clean_day
from sif.sifinfra.logging.logging import write_log


def create_upsert_template(table_name, columns, prime_key):
    """Creates template for inserting new data into table

    Args:
        table_name: String identifying which table to use in template
        columns: List of strings, all columns names
        prime_key: List of strings, each item is a prime key

    Returns:
        String - upsert template
    """
    part1 = "INSERT INTO %s" % table_name
    part2 = "(" + ",".join(columns) + ")"
    part3 = "VALUES"
    part4 = "(" + ",".join(["%s" for i in range(len(columns))]) + ")"
    part5 = "ON CONFLICT (%s) DO UPDATE SET" % ",".join(prime_key)
    part6 = ','.join(
        f"{col}=EXCLUDED.{col}" for col in columns if col not in prime_key)
    return " ".join([part1, part2, part3, part4, part5, part6]) + ";"


def update_table(table_name_key, start_date, all_table_info=table_info, sharadar_api=sharadar_api_key):
    """Update datebase with data from quandl/sharadar

    logging - INFO: inserting row no. 1373, 0 affected: new match old, do nothing
                                            1 affected, unique primary key, insert
                                            2 affected, duplicated primary key, update

    Args:
        table_name_key: Name of table to pull from Sharadar
        start_date: Beginning date of data to pull. Will pull from start_date to present
        all_table_info: Dictionary of table names, columns, and primary keys
        sharadar_api: String, API key provided by Quandl.Sharadar

    Returns:
        Returns 0 on success, errors out otherwise
    """
    if table_name_key not in all_table_info.keys():
        raise (Exception("Invalid Table Name"))
    quandl.ApiConfig.api_key = sharadar_api

    # connect to the postgres server
    with psycopg2.connect(**CONNECTION_PARAMS) as cnx:

        yesterday = datetime.date.today() - datetime.timedelta(days=1)
        date_list = [each_date.strftime(
            "%Y-%m-%d") for each_date in pd.date_range(start_date, yesterday)]

        columns = all_table_info[table_name_key]["columns"]
        prime_key = all_table_info[table_name_key]["prime_keys"]
        database_table_name = all_table_info[table_name_key]["table_name"]
        quandl_api_name = all_table_info[table_name_key]["quandl_api_name"]
        write_log("Update" + database_table_name, 2, 6)

        # loops thru each day, gets data, creates SQL template, executes
        write_log("Updating {} days...".format(len(date_list)), 2, 6)
        for each_date in date_list:
            write_log("Updating date " + each_date, 2, 6)
            updated_data = quandl.get_table(
                quandl_api_name, lastupdated=each_date, paginate=True)
            write_log("Updated Data Shape: " + str(updated_data.shape), 2, 6)
            sql = create_upsert_template(
                database_table_name, columns, prime_key)
            updated_data = updated_data.replace({float('nan'): None})

            mycursor = cnx.cursor()
            counter_exist = 0
            counter_insert = 0
            counter_update = 0
            for each_row in updated_data.values:
                mycursor.execute(sql, tuple(each_row))
                if mycursor.rowcount == 0:
                    counter_exist += 1
                elif mycursor.rowcount == 1:
                    counter_insert += 1
                elif mycursor.rowcount == 2:
                    counter_update += 1
            cnx.commit()
            write_log("%s total %d rows, %d existed, %d new inserted, %d updated"
                      % (each_date, len(updated_data.values), counter_exist, counter_insert, counter_update), 2, 6)
        return 0


if __name__ == "__main__":
    write_log("Starting to update database...", 2, 6)
    last_date = datetime.date.today() - datetime.timedelta(days=2)
    write_log("Last update: " + str(last_date), 2, 6)
    start = time.time()
    update_table("sep", last_date)
    update_table("sf1", last_date)
    update_table("tickers", last_date)
    update_fundamental_clean_day(last_date)
    write_log("Database update complete. Time for completion: " +
              str(time.time() - start), 2, 6)
