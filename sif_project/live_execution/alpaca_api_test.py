import alpaca_trade_api as tradeapi
import alpaca_trade_api.entity
import pandas as pd

api = tradeapi.REST('PKZDFVB46DXO70K9E0TI', 'Kl08FpKUJkCmvIDor84XuyP4axk3KK65ZhFPbsKN', base_url='https://paper-api.alpaca.markets')
account = api.get_account()
tsla_pos = api.get_position('TSLA')
print(tsla_pos)
print(type(tsla_pos))
print(tsla_pos.qty)
print(tsla_pos.symbol)
print(type(api.submit_order(symbol='TSLA', side='buy', type='market', qty='10', time_in_force='day')))
# print(api.list_orders())
# print(api.list_positions())
print(api.get_account())
# Kl08FpKUJkCmvIDor84XuyP4axk3KK65ZhFPbsKN
#
# PKZDFVB46DXO70K9E0TI
#
# https://paper-api.alpaca.markets