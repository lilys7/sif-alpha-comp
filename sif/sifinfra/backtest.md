# Running Backtesting Script on an Alpha
From the infrastructure directory, run `python backtest.py` with the following arguments:

| Name | Shorthand | Description | Type | Default Value |
| --- | --- | --- | --- | --- |
| `--alpha-file` | `-a` | File path to read alpha from (see below)| Relative/Absolute path | None (Required or `--alpha-folder`) |
| `--alpha-folder` | `-A` | Folder to read all alphas from (see below) | Relative/Absolute path | None (Required or `--alpha-file`) |
| `--start` | `-s` | Date to start backtesting. | Date (mm/dd/yyyy) | 365 days ago |
| `--end ` | `-e` | Date to end backtesting | Date(mm/dd/yyyy) | Today |
| `--local-data` | `-l` | Numpy data from disk, used to skip API calling | Relative/Absolute Path | None (pull from API)
| `--rebalance-dates` | `-d` | Dates on which to recompute tickers | string or month/day tuples: (1,1),(7,1),(8,1) | Q |
| `--max-lookback` | `-m` | Max number of trading days lookback to enforce | int | As specified in alpha |
| `--universe-size` | `-u` | Number of tickers to include at any given date | int | As specified in alpha |
| `--save-holdings` | `-o` | File name pattern to save holdings to (see below) | Relative/Absolute path | holdings |
| `--save-returns` | `-r` | CSV file to save returns data to | Relative/Absolute path | returns.csv |
| `--no-save` |  | Disables saving to CSV's. Note that when `-o` or `-r` is specified, that file will still be written | |
| `--verbose` | `-v` | Logging level. (None: 0, Debug: 1, Info: 2, Warning: 3, Error: 4, Critical: 5) | int | 2 |

## Output
The script will print a tuple: First entry is returns for the given alphas, and the second is holdings.
### `--save-holdings`
If specified, every backtested alpha will get **it's own file** as: `FILE_NAME-ALPHA_NAME.csv` where FILE_NAME is 
specified by CLI and ALPHA-NAME is the name of the alpha

Data is of the form: 
```
,Stock1,Stock2,Stock3,...
YYYY-MM-DD,holdings1,holdings2,holdings3,...
...
```

### `--save-returns`
If specified, a csv file will be created containing daily returns in the following form:
```
,Alpha1,Alpha2,...
YYYY-MM-DD,Alpha1DailyReturn,Alpha2DailyReturn,...
...
```

## Notes
### `alpha-file`/`alpha-folder`
Can be added several times to backtest multiple alphas at a time more efficiently.
e.g. `-a alpha1.py -a alpha2.py -a alpha3.py -A sample_alphas/`.

When specifying multiple alphas, the backtesting variables (`max-lookback`, `universe-size`)
will be set to the broadest possible range out of all the alphas (e.g. largest lookback/universe size),
unless overwritten in the command.

## Sample Calls
```
python infrastructure/backtest.py -a infrastructure/sample_alpha_pool/buzywhqvvj.py
```
```
python infrastructure/backtest.py -a infrastructure/sample_alpha_pool/buzywhqvvj.py -a infrastructure/sample_alpha_pool/coldhffvep.py -s 01/01/2019 -e 10/20/2020
```
```
python infrastructure/backtest.py -a infrastructure/sample_alpha_pool/buzywhqvvj.py -d (1,1),(6,1)(9,1)
```
```
python infrastructure/backtest.py -a infrastructure/sample_alpha_pool/buzywhqvvj.py -o holdings -r results.csv
```


