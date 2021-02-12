"""Command line interface for backtesting an alpha. See backtest.md for more extensive documentation."""
import argparse
import ast
import logging
from datetime import datetime, timedelta
from functools import reduce
from pathlib import Path

from sif.sifinfra.alpha_engine import load_all_alphas, load_alphas
from sif.sifinfra.backtesters.full_backtesters import FullMultipleBacktester

if __name__ == '__main__':
    parser = argparse.ArgumentParser(description='Run backtest on a single alpha')
    parser.add_argument('--alpha-file', '-a', action='append', default=[],
                        help='Relative or absolute path to alpha file')
    parser.add_argument('--alpha-folder', '-A', action='append', default=[],
                        help='Relative or absolute path to folder containing alpha files')
    parser.add_argument('--start', '-s', type=lambda s: datetime.strptime(s, '%m/%d/%Y'),
                        default=datetime.now() - timedelta(days=365),
                        help='Date (mm/dd/yyyy) to start backtesting at')
    parser.add_argument('--end', '-e', type=lambda s: datetime.strptime(s, '%m/%d/%Y'), default=datetime.now(),
                        help='Date (mm/dd/yyyy) to end backtesting at')
    parser.add_argument('--local-data', '-l', type=str,
                        help="Relative or absolute path to local data instead of calling API"
                             "(Use only if you know what you're doing)")
    # If value is a string, leave it be, otherwise convert it into a list of tuples.
    parser.add_argument('--rebalance-dates', '-d', type=lambda s: ast.literal_eval("[%s]" % s) if ',' in s else s,
                        default="Q", help='List of month/day tuples OR resampling key to recompute tickers on')
    parser.add_argument('--max-lookback', '-m', type=int, help='Max lookback size of the given alpha')
    parser.add_argument('--universe-size', '-u', type=int, help='Number of tickers to include at any given date')
    parser.add_argument('--save-holdings', '-o', type=str, help='CSV to save holdings to')
    parser.add_argument('--save-returns', '-r', type=str, help='CSV to save returns data to')
    parser.add_argument('--no-save', action='store_true', default=False,
                        help='Add flag to disable saving CSV\'s by default (will save if -o or -r are explicitly '
                             'written')
    parser.add_argument('--verbose', '-v', type=int,
                        default=2,
                        choices=range(6),
                        help='Logging level. (Debug: 1, Info: 2, Warning: 3, Error: 4, Critical: 5). Default: 2')
    args = parser.parse_args()

    # Set Logging level
    logger = logging.getLogger()
    logger.setLevel(args.verbose * 10)

    def flatten(a):
        return [j for i in a for j in i]

    # Variables independent of alpha file contents
    alphas = flatten([load_alphas(Path(i)) for i in args.alpha_file] +
                     flatten([load_all_alphas(Path(i)) for i in args.alpha_folder]))
    if len(alphas) == 0:
        raise Exception('No alphas detected. Please ensure you are providing alpha file(s) and/or folder(s).')
    alpha_names = list(map(lambda s: s.name, alphas))
    start_day = args.start
    end_day = args.end
    rebalance_dates = args.rebalance_dates

    # Variables present in alpha (but overwritten by CLI arguments)
    max_lookback = max([i.lookback for i in alphas]) if args.max_lookback is None else args.max_lookback
    universe_size = max([i.universe_size for i in alphas]) if args.universe_size is None else args.universe_size
    factors = list(reduce(lambda s, e: s | set(e), [i.factor_list for i in alphas], set()))

    if args.local_data is None:
        backtester = FullMultipleBacktester(start_day, end_day, rebalance_dates, max_lookback,
                                            universe_size=universe_size, factors=factors)
    else:
        backtester = FullMultipleBacktester.from_local(args.local_data)

    results = backtester.backtest(alphas, processes=None)

    def save_files(holdings_format, returns_file):
        """Enables using the --no-save flag with --save-holdings/returns"""
        if holdings_format is not None:
            for i in range(0, len(alphas)):
                results[1][i].to_csv(f'{holdings_format}-{alpha_names[i]}.csv')
        if returns_file is not None:
            results[0].to_csv(returns_file)

    if args.no_save:
        save_files(args.save_holdings, args.save_returns)
    else:
        save_files('holdings' if args.save_holdings is None else args.save_holdings,
                   'returns.csv' if args.save_returns is None else args.save_returns)

    exit(0)
