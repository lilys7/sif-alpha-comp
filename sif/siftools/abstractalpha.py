import dill as pkl


class AbstractAlpha:
    name = None
    lookback = None
    universe_size = None
    factor_list = None
    portfolio_id = 1

    def __init__(self):

        # Variables needed for helper functions
        self.holdings_lock = None

    def generate_day(self, day, data):
        """
        This is the function you need to write for your alpha

        :param data: dictionary keyed by factor names and values of numpy dimension (max_lookback x universe_size)
                     arrays with data with max_lookback days of the factor
        :param day: (int) integer index of the day in the backtest
        :return: A universe_size x 1 vector of holdings
        """
        raise NotImplementedError

    def lock_holdings(self, n):
        if self.holdings_lock is None:
            self.holdings_lock = n-1
            return True

        if self.holdings_lock == 0:
            self.holdings_lock = n-1
            return True
        else:
            self.holdings_lock -= 1
            return False

    def save(self, fname):
        """Saves current alpha object using dill library (based on pickle)

        Args:
            fname: filename to save the alpha object to.

        Returns:
            None
        """
        with open(fname, 'wb') as f:
            pkl.dump(self, f)

    @staticmethod
    def load(fname):
        """Loads Alpha object from a dill pickle file

        Args:
            fname: file location of pickled object

        Returns:
            AbstractAlpha Object
        """
        with open(fname, 'rb') as f:
            obj = pkl.load(f)
            if isinstance(obj, AbstractAlpha):
                return obj
            raise ValueError(f"{fname} is not an instance of AbstractAlpha.")


class HoldingsAwareAlpha(AbstractAlpha):
    """
    Subclass of AbstractAlpha for alphas that need full live position data
    (entry price, unrealized P&L, side) to make decisions.

    Runner detects this type and passes the live positions dict as a third
    argument to generate_day, so subclasses can implement entry/exit threshold
    logic, stop-losses, and conviction-based position sizing.

    ═══════════════════════════════════════════════════════════════════════════
    ALPACA TRADING RULES — runner enforces these automatically, but you should
    understand them when designing your alpha's signals and position sizing.
    ═══════════════════════════════════════════════════════════════════════════

    1. TOTAL EXPOSURE ≤ 1.0 (no leverage by default)
       The sum of absolute weight values must not exceed 1.0. Example: 10 longs
       at 5% each = 0.50 total long, 10 shorts at 5% each = 0.50 total short,
       sum of |weights| = 1.0. This is the hard limit Portfolio.rebalance()
       enforces — it will raise ValueError if you exceed it.
       → validate_weights() checks this before orders are submitted.

    2. SHORT SELLING — EASY TO BORROW (ETB) STOCKS ONLY
       Alpaca can only short stocks on their daily ETB list. Stocks frequently
       move between ETB and hard-to-borrow (HTB) overnight — there is no
       guarantee a stock shortable today is shortable tomorrow. If you assign
       a negative weight to a non-shortable stock, runner will zero it out and
       log a warning rather than crashing.
       → Do not rely on short positions in low-float or sub-$5 stocks.
       → ETB status is checked at runtime via the Alpaca assets API.

    3. SHORT SELLING — $2,000 MINIMUM ACCOUNT EQUITY
       Accounts with less than $2,000 equity cannot short or use margin at all.
       If the account drops below this threshold, runner removes all short
       weights before submitting orders.

    4. MINIMUM STOCK PRICE — AVOID SUB-$1 STOCKS
       There is no hard Alpaca rule, but penny stocks (price < $1) cause two
       practical problems:
         a) A 2% position in a $0.001 stock = tens of thousands of shares,
            creating outsized market impact in a real account.
         b) Sub-$1 stocks are almost always HTB and cannot be shorted.
       Subclasses should filter these out using data['close'][-1] before
       assigning any weight. The recommended minimum is $1.00.

    5. API RATE LIMIT — 200 REQUESTS PER MINUTE
       Portfolio.rebalance() already throttles to 30 orders/minute by default,
       well within the limit. If you increase orders_per_minute in your alpha,
       stay under 150 to leave headroom for balance and price lookups.

    6. NO FRACTIONAL SHORTING
       Alpaca does not support fractional share short orders. The execution API
       already uses math.floor() to convert dollar amounts to whole shares, so
       this is handled automatically. Do not pass notional short amounts that
       would round to 0 shares — the order will be silently skipped.

    7. OVERNIGHT HTB CANCELLATION
       If a stock you are short transitions from ETB to HTB overnight, Alpaca
       will automatically cancel the short position before market open. Your
       alpha will see this as a missing position in the next day's `positions`
       dict and should treat it as a flat position (no special handling needed).

    ═══════════════════════════════════════════════════════════════════════════
    RECOMMENDATIONS FOR ALPHA AUTHORS
    ═══════════════════════════════════════════════════════════════════════════
    - Filter data['close'][-1] < MIN_PRICE before assigning any weight.
    - Do not assume a short position will survive overnight — always re-evaluate
      from the positions dict each day rather than caching expected positions.
    - Keep individual position sizes small (≤ 2-3%) to avoid market impact and
      stay within the leverage constraint even after dollar-neutralisation.
    """

    # Recommended minimum stock price. Subclasses should respect this when
    # filtering candidates in generate_day using data['close'][-1].
    MIN_STOCK_PRICE = 1.00

    # Minimum account equity required by Alpaca for short selling.
    ALPACA_MIN_SHORT_EQUITY = 2000.0

    def generate_day(self, day, data, positions):
        """
        Args:
            day:       int — 0 for live trading
            data:      Dict[str, ndarray(lookback, universe_size)] — market factors
            positions: Dict[str, Position] — ticker → live Position from Alpaca.
                       A ticker absent from this dict means we hold nothing in it.
        Returns:
            universe_size weight vector (floats), same contract as AbstractAlpha.
            Positive = long, negative = short, 0 = no position.
            Sum of absolute values must not exceed portfolio leverage (default 1.0).
        """
        raise NotImplementedError

    @staticmethod
    def validate_weights(weights, tickers):
        """
        Checks the weight vector against static trading rules before orders
        are submitted. Runner calls this automatically — alpha authors do not
        need to call it manually, but can call it in tests.

        Args:
            weights: array-like of float, length == universe_size
            tickers: list of str, aligned to weights

        Returns:
            list of str — violation messages, empty if all checks pass.
        """
        import numpy as np
        w = np.asarray(weights, dtype=float)
        violations = []

        if len(w) != len(tickers):
            violations.append(
                f"Weight vector length {len(w)} does not match "
                f"universe size {len(tickers)}."
            )

        if not np.all(np.isfinite(w)):
            bad = [tickers[i] for i in range(len(w)) if not np.isfinite(w[i])]
            violations.append(
                f"Non-finite weights (NaN or inf) for: {bad}. "
                "These would be rejected by Alpaca."
            )

        total_exposure = float(np.abs(w).sum())
        if total_exposure > 1.0 + 1e-9:
            violations.append(
                f"Total exposure {total_exposure:.4f} exceeds 1.0. "
                "Portfolio.rebalance() will raise ValueError. "
                "Scale weights down so sum(|weights|) ≤ 1.0."
            )

        oversized = [
            (tickers[i], float(w[i])) for i in range(len(w)) if abs(w[i]) > 1.0
        ]
        if oversized:
            violations.append(
                f"Individual weights exceed 1.0 (full portfolio in one stock): "
                f"{oversized}. Alpaca will reject orders that exceed buying power."
            )

        return violations
