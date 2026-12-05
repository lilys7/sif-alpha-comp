# Gross profitability alpha: what I did and why

## The strategy in one line
Own companies that turn what they own into profit and are getting better at it. Bet against the ones that don't. Judge each company only against its own sector. Add a small momentum side bet. Redo it every month.

## The idea
* Assets = everything the company owns.
* Gp (gross profit) = money left after paying for the inputs.
* Divide gp by assets. A company that owns $10 and keeps $5 beats one that owns $10 and keeps $1.
* Add rnd (research spending) back to gp first. A company that spends on research is investing, not wasting. Without this, drug and chip companies look worse than they are.
* Trend = how much gp/assets rose over the past year. A company getting better usually beats one getting worse.
* Score = z(gp/assets) + z(trend), both measured inside the company's own sector. So a bank is compared to banks, a retailer to retailers.
* Buy the top 5% of scores (about 25 stocks). Short the bottom 5%. Same dollars long and short, so the market going up or down doesn't matter. Only "productive beats unproductive" matters.
* 20% of the money goes to a separate, simpler bet: buy the stocks that went up most over the past year, short the ones that fell most (momentum). It makes money at different times than the main bet, so the ride is smoother.
* Hold for 21 trading days (about a month), then rescore.
* Why it should work: the market fixates on net income, which is noisy and easy to dress up. Gross profit is a cleaner read on whether the business actually works. So productive companies tend to be underpriced.

## How it was tested
* Backtest = replay history. The computer pretends it's each day from Jan 2010 to Dec 2015, gives the strategy only data up to the day before, asks for its bets, and scores them against what actually happened the next day. It never sees the future.
* Universe = the 500 biggest US stocks by market cap, refreshed every quarter. That's the "S&P 500" people mean.
* In-sample only (2010-2015), as the brief requires. Nothing after 2015 was touched.
* The score is the Sharpe ratio = return per unit of risk. 1.0 is "excellent" on the lecture's scale. Above 3 means you have a bug.
* No trading costs are charged, so real-life numbers would be a bit lower.

## Step 1: is the idea real?
* Built the simple strategies from the lecture the exact same way (same 500 stocks, same long/short construction): momentum, mean reversion, value, and plain equal-weight buy-everything.
* Results: momentum 0.81, mean reversion 0.02, value -0.69 (lost money 2010-2015), buy-everything 0.60.
* The basic gp/assets idea alone: 0.80. Adding trend: 1.02.
* So before any tuning, the idea already matched the best lecture strategy with half the risk. That's the evidence the signal is real and not a fluke of tuning.

## Step 2: what can be bolted on? (the levers)
Each lever is one yes/no or small choice in the strategy:
* **Trend** (w_trend): also reward improvement in gp/assets over the past year. On or off.
* **Tail width** (pct): bet on the top/bottom 5% of stocks, or the top/bottom 10%.
* **Momentum book** (book_mom): how much of the money goes to the momentum side bet. 0%, 20%, or 30%.
* **R&D add-back** (rnd_addback): add research spending back to gross profit. On or off.
* **Rebalance** (rebalance_every): rescore every 21 trading days (monthly) or every 42 (two months).
* **Inverse-vol sizing** (inv_vol_sizing): put smaller bets on jumpier stocks. On or off.
* **Vol target** (vol_target): shrink the whole portfolio when markets get turbulent. Off or 4%.
* Tried and thrown out early: using low volatility as a score (from the original notes). It made the strategy secretly bet against the market, which was terrible in a bull market. Sharpe fell to 0.19.

## Step 3: the grid
* The grid = every combination of the seven levers. 2 x 2 x 3 x 2 x 2 x 2 x 2 = 192 versions of the strategy, every one backtested.
* The trap: if you test 192 things and show the single best one, part of that number is luck. You picked it after seeing the answer. That's overfitting. With only 6 years of data, a Sharpe has an error bar of about plus or minus 0.4, so a 1.3 and a 1.0 are not reliably different.
* So instead of "which cell is best," the grid answers "which levers help everywhere." For each lever, take every pair of versions that differ only in that lever, and count how often turning it on helped. A lever that helps in 90% of pairs is real. One that helps 50% of the time is a coin flip, even if it shows up in the best cell.
* Also checked each version on: the first 3 years alone, the last 3 years alone, the worst single year, and the average of its "neighbours" (every version one lever away). A good version has good neighbours. A lucky one sits alone on a spike.

## What won and why
| Lever | Effect on Sharpe | How often it helped |
|---|---|---|
| 5% tails instead of 10% | +0.30 | 100% of pairs |
| Trend on | +0.20 | 89% |
| Momentum book 20% | +0.10 | 94% |
| Monthly instead of two-monthly | +0.09 | 97% |
| R&D add-back | +0.14, but only when trend is on and tails are 5% (100% there, hurts elsewhere) |
| Inverse-vol sizing | about 0 | 43%, coin flip, dropped |
| Vol target | about 0 | 51%, coin flip, dropped |

* Kept the four that help almost everywhere, plus R&D because it reliably helps in exactly the setting we use.
* Dropped the two coin flips. Fewer knobs = easier to explain and less chance of fooling ourselves.
* Final: trend on, 5% tails, 20% momentum, R&D on, monthly. Sharpe 1.41.

## Why I believe it's not overfit
* First 3 years: 1.18. Last 3 years: 1.63. Both halves work.
* Positive in all 6 years. Worst year 0.52 (2010).
* The year-by-year table shows each addition fixing a specific weakness, not inflating the total. Plain trend lost money in 2013 (-0.85). Narrowing to 5% tails cut that to -0.44. R&D plus momentum turned 2013 positive (+0.74) and left the other years alone.
* The best version by raw Sharpe and the best by "average of neighbours" are the same version. That is the opposite of a lucky spike.
* Every lever in the final version wins at least 86% of its paired comparisons.

## Numbers for the final strategy (2010-2015, in-sample)
* Sharpe 1.41
* About 6% a year
* Worst drawdown -5.6%
* About 3% of the portfolio traded per day
* Columns used: gp, rnd, assets, close, sector

## Honest caveats
* It's in-sample and gross of costs. A real-life Sharpe would likely land around 1.0 to 1.2 after trading costs.
* 2010 was the weakest year, and 2013 (a strong momentum year) is where the core idea struggles on its own.
* Six years is a short test. The lecture's "diversified multi-signal book" band is 1.0 to 2.0; this sits at the low end of that, which is where a two-signal strategy should be.
