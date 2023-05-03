from fredapi import Fred
import pandas as pd
import numpy as np
import os
from typing import Optional

class MacroUtils:
    
    def __init__(self):
        """
        Uses given or default API key to create connection to the Fred API.
        If the API key ever expires, go to https://fred.stlouisfed.org/docs/api/api_key.html
        and request new API key. You will need to create an account but it
        should not be too difficult.
        
        Instance Variables:
            - fred: 
                Any API calls are through this variable.
            - freq_dict:
                Stores the frequency aliases in pandas for easy cleaning
                and manipulation of data. Not all indicators on the FRED
                are collected on the same frequency.
        """
        
        # API connection
        self.fred = Fred(api_key = os.environ["FREDAPIKEY"])
        
        # dictionary to translate frequency inferences from pandas
        self.freq_dict = {
            'B': 'business day frequency',
            'C': 'custom business day frequency',
            'D': 'calendar day frequency',
            'W': 'weekly frequency',
            'M': 'month end frequency',
            'SM': 'semi-month end frequency (15th and end of month)',
            'BM': 'business month end frequency',
            'CBM': 'custom business month end frequency',
            'MS': 'month start frequency',
            'SMS': 'semi-month start frequency (1st and 15th)',
            'BMS': 'business month start frequency',
            'CBMS': 'custom business month start frequency',
            'Q': 'quarter end frequency',
            'BQ': 'business quarter end frequency',
            'QS': 'quarter start frequency',
            'BQS': 'business quarter start frequency',
            'A': 'year end frequency',
            'Y': 'year end frequency',
            'BA': 'business year end frequency',
            'BY': 'business year end frequency',
            'AS': 'year start frequency',
            'YS': 'year start frequency',
            'BAS': 'business year start frequency',
            'BYS': 'business year start frequency',
            'BH': 'business hour frequency',
            'H': 'hourly frequency',
            'T': 'minutely frequency',
            'S': 'secondly frequency',
            'L': 'milliseconds',
            'ms': 'milliseconds',
            'U': 'microseconds',
            'us': 'microseconds',
            'N': 'nanoseconds'
        }


    def get_indicator_data(self, indicator: tuple):
        """Creates simple dataframe with the indicator requested.

        The indicators that are available are detailed on the Fred website:
        https://fred.stlouisfed.org/

        Args:
            indicator: tuplle where first element = indicator id (found on Fred website)
                       and second element = the name you want to give the indicator in the
                       returned dataframe.
                        
                        ex.
                        indicator = ('CPIAUCSL', 'cpi')

        Returns:
            A tuple pair with the dataframe at index 0 and the dataframe
            of the frequency of data collection of each indicator that was requested
            at index 1.
            
            The frequency table is based on a pandas inference function. If there
            are any discrepencies, check the indicator in question on Fred website
            as the frequency of data collection is also detailed there.
        """
        
        # API request for specified indicator
        try:
            indicator_series = self.fred.get_series_latest_release(indicator[0])
        except ValueError:
            raise Exception("Indicator, {}, does not exist".format(indicator[0]))
        
        # series to dataframe
        data = indicator_series.to_frame(name = indicator[1])
                
        # infering frequency of specified indicator
        freq_inf = pd.infer_freq(data.index).split("-")

        # storing frequency of indicator in tuple
        freq = (
            freq_inf,
            (
                self.freq_dict[freq_inf[0]] 
                if len(freq_inf) == 1 
                else "{} starting {}".format(self.freq_dict[freq_inf[0]], freq_inf[1])
            )
        )
                                                                                
        return (data, (indicator[1], freq))

    
    def get_multiple_indicators_data(self, indicators: dict):
        """Creates clean dataframe with all of the indicators at the 
           requested frequency (default is daily). 

        The indicators that are available are detailed on the Fred website:
        https://fred.stlouisfed.org/

        Args:
            indicators: dictionary where key = indicator id (found on Fred website)
                        and value = the name you want to give the indicator in the
                        returned dataframe.
                        
                        ex.
                        indicators = {
                            'CPIAUCSL': 'cpi', 
                            'REAINTRATREARAT10Y': 'real_interest_rate', 
                            'UNRATE': 'unemployment_rate',
                            'GDP': 'nominal_gdp',
                            'GNPCA': 'real_gdp'
                        }
            frequency:  optional string that specifies the frequency of datetimes in
                        the final dataframe. Possible frequency aliases are detailed
                        in self.freq_dict dictionary.

        Returns:
            A tuple pair with the combined dataframe at index 0 and the dataframe
            of the frequency of data collection of each indicator that was requested
            at index 1.
            
            The combined dataframe fills missing values with np.na because not all
            indicators on the Fred website have the same range and frequency of 
            observations.
            
            The frequency table is based on a pandas inference function. If there
            are any discrepencies, check the indicator in question on Fred website
            as the frequency of data collection is also detailed there.
        """

        # setting frequency to days
        frequency = 'D'

        # raises error if specified frequency does not exist
        if frequency.split("-")[0] not in self.freq_dict.keys():
            r = "Frequency, {}, does not exist. ".format(frequency)
            r += "Check self.freq_dict for possible frequency aliases."
            raise Exception(r)
        
        # stores resulting series from API request
        series_list = []

        # stores indicator and the frequency at which data is recorded
        freq_table = {"indicator": [], "freq": []}

        # goes through each requested indicator
        for indicator in indicators.keys():

            # API request for specified indicator
            try:
                indicator_series = self.fred.get_series_latest_release(indicator)
            except ValueError:
                raise Exception("Indicator, {}, does not exist".format(indicator))


            # storing series in a list for concatenation later 
            series_list.append(indicator_series)

            # infering frequency of specified indicator
            indicator_freq_inf = pd.infer_freq(indicator_series.index).split("-")

            # storing frequency of indicator in dictionary
            freq_table["indicator"].append(indicators[indicator])
            freq_translation = (
                indicator_freq_inf, 
                (
                    self.freq_dict[indicator_freq_inf[0]] 
                    if len(indicator_freq_inf) == 1 
                    else "{} starting {}".format(self.freq_dict[indicator_freq_inf[0]], indicator_freq_inf[1]) 
                )
            )
            freq_table["freq"].append(freq_translation)

        # concatenating the various indicators into one df
        combined = pd.concat(series_list, axis=1)
        
        # cleaning, aligning, and foward filling data based on the various data collection frequencies
        combined.columns = indicators.values()
        start = combined.index.min()
        end = combined.index.max()
        new_index = pd.date_range(start=start, end=end, freq=frequency)
        combined = combined.reindex(new_index)
        combined = combined.fillna(method='ffill')

        # frequency table to df
        freq_table = pd.DataFrame(freq_table)

        # returns combined df with each requested indicator 
        # and freq table detailing frequency of data collection
        return (combined, freq_table)
        