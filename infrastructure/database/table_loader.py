import pandas as pd
file_path = 'SHARADAR_SF1_017f04a0d2ef7cc409f920be72167ada.zip'
file_path = 'SHARADAR_SEP_5659e77b6ffc1f36d023b6a3987da31c.zip'
file_path = 'SHARADAR_SF1_017f04a0d2ef7cc409f920be72167ada.zip'

table_name = 'fundamental_raw'
#df = pd.read_csv(file_path)
#df.columns = [c.lower() for c in df.columns] #postgres doesn't like capitals or spaces

from sqlalchemy import create_engine

engine = create_engine('postgresql://backtesting:SIF_Research_Backtesting@142.93.116.14:5431/sif_infra')
#df.to_sql("fundamental_raw", engine)

print('writing...')
for chunk in pd.read_csv(file_path, chunksize=10000):
    cols = [c.lower() for c in chunk.columns]
    chunk.columns = cols
    chunk.to_sql(table_name, engine, if_exists='append', index=False)
    print('chunk written!')
print('done!')

