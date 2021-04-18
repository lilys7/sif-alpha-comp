import sif.sifinfra.database.alpha_database as ad


def test_write_holdings_df(mocker, sample_holdings_nans):
    # Path Writing to server
    mocked_write_data = mocker.patch('sif.sifinfra.database.alpha_database.du.write_data')
    alpha_id = 1

    # Call function
    ad.write_holdings_df(sample_holdings_nans, alpha_id)

    # Create melted dataframe and drop NaN holdings rows
    melted_holdings = sample_holdings_nans.melt(id_vars=['date'])
    melted_holdings.columns = ['date', 'ticker', 'weight']
    melted_holdings['alpha_id'] = alpha_id
    melted_holdings.dropna(inplace=True)

    # Get arguments that mocked function was called with and assert correct without NaNs
    # Note: Cannot use mocked_func.assert_called_with because DataFrame == comparison is not supported
    called_holdings_df, table_name, _, _ = mocked_write_data.call_args.args
    assert (melted_holdings == called_holdings_df).all().all()
    assert table_name == "alpha_holdings"
