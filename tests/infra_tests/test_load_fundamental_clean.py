import pytest
import pandas as pd
import infrastructure.database.load_fundamental_clean as lf


def test_single_day():
    data = pd.DataFrame({'Ticker': ['MSFT', 'AAPL'],
                         'taxexp': [1, 2], 'netinc': [1, 1], 'depamor': [3, 3]}).set_index(['Ticker'])

    result = lf.calculate_factors(data)

    print(result)
