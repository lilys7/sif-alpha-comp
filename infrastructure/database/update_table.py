"""
Original by Hao Wang
Modified for SIF
4/03/2020
PostgreSQL
"""
import quandl
import datetime
# import mysql.connector
import numpy as np
import pandas as pd
import logging
# from Quandl_Sharadar.Quandl_Sharadar_Settings import table_info, sharadar_api_key
# from MySQL.SQL_Code_Generator import create_upsert_template
import psycopg2
import time
import sys

sharadar_api_key = "hBQpsg7yfjdY1VBY26Jc"

CONNECTION_PARAMS = {
    'database': 'sif_infra',
    'user': 'backtesting',
    'password': 'SIF_Research_Backtesting',
    'host': '142.93.116.14',
    'port': '5431'
}

# DB info used by update_table
table_info ={
    'sf1': {
        # 'table_name': 'quandl_sharadar_core_us_fundamentals_sf1',
        'table_name': 'fundamental_raw',
        'quandl_api_name':'SHARADAR/SF1',
        'columns':['ticker','dimension','calendardate','datekey','reportperiod',
              'lastupdated','accoci','assets','assetsavg','assetsc','assetsnc',
              'assetturnover','bvps','capex','cashneq','cashnequsd','cor','consolinc',
              'currentratio','de','debt','debtc','debtnc','debtusd','deferredrev',
              'depamor','deposits','divyield','dps','ebit','ebitda','ebitdamargin',
              'ebitdausd','ebitusd','ebt','eps','epsdil','epsusd','equity','equityavg',
              'equityusd','ev','evebit','evebitda','fcf','fcfps','fxusd','gp','grossmargin',
              'intangibles','intexp','invcap','invcapavg','inventory','investments',
              'investmentsc','investmentsnc','liabilities','liabilitiesc','liabilitiesnc',
              'marketcap','ncf','ncfbus','ncfcommon','ncfdebt','ncfdiv','ncff','ncfi',
              'ncfinv','ncfo','ncfx','netinc','netinccmn','netinccmnusd','netincdis',
              'netincnci','netmargin','opex','opinc','payables','payoutratio','pb',
              'pe','pe1','ppnenet','prefdivis','price','ps','ps1','receivables',
              'retearn','revenue','revenueusd','rnd','roa','roe','roic','ros',
              'sbcomp','sgna','sharefactor','sharesbas','shareswa','shareswadil',
              'sps','tangibles','taxassets','taxexp','taxliabilities','tbvps','workingcapital'],
        'prime_keys':['ticker','dimension','datekey','reportperiod']},
    'tickers':{
        # 'table_name': 'quandl_sharadar_core_us_fundamentals_tickers',
        'table_name': 'metadata',
        'quandl_api_name': 'SHARADAR/TICKERS',
        'columns':['\"table\"', 'permaticker', 'ticker', 'name', 'exchange', 'isdelisted', # "table" is a keyword in postgres!
       'category', 'cusips', 'siccode', 'sicsector', 'sicindustry',
       'famasector', 'famaindustry', 'sector', 'industry', 'scalemarketcap',
       'scalerevenue', 'relatedtickers', 'currency', 'location', 'lastupdated',
       'firstadded', 'firstpricedate', 'lastpricedate', 'firstquarter','lastquarter', 'secfilings', 'companysite'],
        'prime_keys':['\"table\"','permaticker','ticker']
        },
    'sep':{
        # 'table_name': 'quandl_sharadar_equity_price',
        'table_name': 'equity_raw',
        'quandl_api_name': 'SHARADAR/SEP',
        'columns':['ticker', 'date', 'open', 'high', 'low', 'close', 'volume', 'dividends',
       'closeunadj', 'lastupdated'],
        'prime_keys':['ticker', 'date']
    }
}


# prepares SQL statement
def create_upsert_template(table_name, columns, prime_key):
    """
    :param table_name: String
    :param columns: List of string. All columns names
    :param prime_key: List of string, each item is a prime key
    :return:
    """
    part1 = "INSERT INTO %s" % (table_name)
    part2 = '(' + ','.join(columns) + ')'
    part3 = "VALUES"
    part4 = '(' + ','.join(['%s' for i in range(len(columns))]) + ')'
    # part5 = "ON DUPLICATE KEY UPDATE"
    part5 = "ON CONFLICT (%s) DO UPDATE SET" % ','.join(prime_key)
    # part6 = ','.join([columns[i] + '=VALUES(' + columns[i] + ')' for i in range(len(columns)) if
    #                   columns[i] not in prime_key])
    part6 = ','.join([columns[i] + '=EXCLUDED.' + columns[i] for i in range(len(columns)) if
                      columns[i] not in prime_key])
    return ' '.join([part1, part2, part3, part4, part5, part6]) + ';'




def update_table(table_name_key, start_date, all_table_info=table_info, sharadar_api=sharadar_api_key):
    """
    Update datebase
    logging - INFO: inserting row no. 1373, 0 affected: new match old, do nothing
                                            1 affected, unique primary key, insert
                                            2 affected, duplicated primary key, update
    :param table_name_key:
    :param start_date:
    :param all_table_info:
    :param sharadar_api: String, API key provided by Quandl.Sharadar
    :return: None
    """
    if table_name_key not in all_table_info.keys():
        raise(Exception('Invalid Table Name'))
    quandl.ApiConfig.api_key = sharadar_api

    # connect to the postgres server
    # cnx = mysql.connector.connect(user='root', password='', host='127.0.0.1', database='equity')
    with psycopg2.connect(**CONNECTION_PARAMS) as cnx:

        yesterday = datetime.date.today() - datetime.timedelta(days=1)
        date_list = [each_date.strftime("%Y-%m-%d") for each_date in pd.date_range(start_date, yesterday)]

        columns = all_table_info[table_name_key]['columns']
        prime_key = all_table_info[table_name_key]['prime_keys']
        database_table_name = all_table_info[table_name_key]['table_name']
        quandl_api_name = all_table_info[table_name_key]['quandl_api_name']
        logging.basicConfig(format='%(asctime)s - %(pathname)s[line:%(lineno)d] - %(levelname)s: %(message)s',
                            level=logging.INFO,
            handlers=[
            logging.FileHandler('./log/'+database_table_name+'.log',mode='a'),
            logging.StreamHandler()
        ])
        logger = logging.getLogger("Update %s" % database_table_name)

        #date_list = [start_date]
        # loops thru each day, gets data, creates SQL template, executes
        print('Updating {} days...'.format(len(date_list)))
        for each_date in date_list:
            print(each_date)
            updated_data = quandl.get_table(quandl_api_name, lastupdated=each_date, paginate=True)
            #updated_data = quandl.get_table(quandl_api_name, calendardate=each_date, paginate=True)
            print('data shape: ', updated_data.shape)
            sql = create_upsert_template(database_table_name, columns, prime_key)
            # print(sql)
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
            logger.info('%s total %d rows, %d existed, %d new inserted, %d updated' % (each_date, len(updated_data.values),
                                                        counter_exist, counter_insert, counter_update))

if __name__ == "__main__":
    print("updating, this may take a while...")
    last_date = datetime.date.today() - datetime.timedelta(days=2)
    #last_date = '2020-04-01'
    
    print(last_date)
    start = time.time()
    update_table('sep',last_date)
    update_table('sf1',last_date)
    update_table('tickers',last_date)
    print('time:', time.time()-start)
    print("done!")
