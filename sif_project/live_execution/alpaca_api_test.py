import alpaca_trade_api as tradeapi
import pandas as pd

api = tradeapi.REST('PKZDFVB46DXO70K9E0TI', 'Kl08FpKUJkCmvIDor84XuyP4axk3KK65ZhFPbsKN', base_url='https://paper-api.alpaca.markets')
account = api.get_account()
print(api.get_position('TSLA'))
# api.submit_order(symbol='TSLA', side='sell', type='market', qty='5', time_in_force='day')
print(api.list_orders())
# Kl08FpKUJkCmvIDor84XuyP4axk3KK65ZhFPbsKN
#
# PKZDFVB46DXO70K9E0TI
#
# https://paper-api.alpaca.markets