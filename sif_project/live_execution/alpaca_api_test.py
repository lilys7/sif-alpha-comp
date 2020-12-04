import alpaca_trade_api as tradeapi
import alpaca_trade_api.entity
import pandas as pd

api = tradeapi.REST('PKZDFVB46DXO70K9E0TI', 'Kl08FpKUJkCmvIDor84XuyP4axk3KK65ZhFPbsKN', base_url='https://paper-api.alpaca.markets')
# account = api.get_account()
# tsla_pos = api.get_position('TSLA')
# print(tsla_pos)
# print(type(tsla_pos))
# print(tsla_pos.qty)
# print(tsla_pos.symbol)
# # print(type(api.submit_order(symbol='TSLA', side='buy', type='market', qty='10', time_in_force='day')))
# print(api.list_orders())
# # print(api.list_positions())
# print(api.get_account())
#
# account_info = api.get_account()
# cash_balance = float(account_info.cash)
# print(type(cash_balance))
# equity_balance = float(account_info.equity) - cash_balance
# print(equity_balance)

# orders = api.list_orders(status='all', limit=500)
# for order in orders:
#     if order.symbol == 'TSLA':
#         # TODO: How are we handling this date (in terms of type (datetime?) and whether we want to deal
#         #  with timezones)
#         print(order.created_at)
print(api.get_last_trade(symbol='TSLA').price)
# Kl08FpKUJkCmvIDor84XuyP4axk3KK65ZhFPbsKN
#
# PKZDFVB46DXO70K9E0TI
#
# https://paper-api.alpaca.markets