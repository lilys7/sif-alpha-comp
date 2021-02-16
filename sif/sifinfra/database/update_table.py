import datetime
import logging
import time

import pandas as pd
import psycopg2
import quandl

from sif.configs.db_config import (CONNECTION_PARAMS, sharadar_api_key,
                                   table_info)
from sif.sifinfra.database.load_fundamental_clean import \
    update_fundamental_clean_day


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
    part6 = ','.join(f"{col}=EXCLUDED.{col}" for col in columns if col not in prime_key)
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
        date_list = [each_date.strftime("%Y-%m-%d") for each_date in pd.date_range(start_date, yesterday)]

        columns = all_table_info[table_name_key]["columns"]
        prime_key = all_table_info[table_name_key]["prime_keys"]
        database_table_name = all_table_info[table_name_key]["table_name"]
        quandl_api_name = all_table_info[table_name_key]["quandl_api_name"]
        logging.basicConfig(
            format="%(asctime)s - %(pathname)s[line:%(lineno)d] - %(levelname)s: %(message)s",
            level=logging.INFO,
            handlers=[logging.FileHandler("./log/" + database_table_name + ".log", mode="a"), logging.StreamHandler()],
        )
        logger = logging.getLogger("Update %s" % database_table_name)

        # loops thru each day, gets data, creates SQL template, executes
        print("Updating {} days...".format(len(date_list)))
        for each_date in date_list:
            print(each_date)
            updated_data = quandl.get_table(quandl_api_name, lastupdated=each_date, paginate=True)
            print("data shape: ", updated_data.shape)
            sql = create_upsert_template(database_table_name, columns, prime_key)
            updated_data = updated_data.replace({pd.np.nan: None})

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
            logger.info(
                "%s total %d rows, %d existed, %d new inserted, %d updated"
                % (each_date, len(updated_data.values), counter_exist, counter_insert, counter_update)
            )
        return 0


if __name__ == "__main__":
    print("updating, this may take a while...")
    last_date = datetime.date.today() - datetime.timedelta(days=2)
    print(last_date)
    start = time.time()
    update_table("sep", last_date)
    update_table("sf1", last_date)
    update_table("tickers", last_date)
    update_fundamental_clean_day(last_date)
    print("time:", time.time() - start)
    print("done!")
