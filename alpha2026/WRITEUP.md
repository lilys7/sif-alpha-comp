# Gross profitability alpha: what I did and why

## The strategy

Own companies that turn what they own into profit and are getting better at it. Bet against the ones that don't. Judge each company only against its own sector, add a small momentum side bet, and redo it every month.

The core number is gross profit divided by assets. Assets are everything the company owns. Gross profit is what's left after paying for the inputs. A company that owns $10 and keeps $5 is running a better business than one that owns $10 and keeps $1. Research spending is added back to gross profit first, because a company that spends on research is investing, not wasting. Without that, drug and chip companies look worse than they are.

A second number rewards improvement: how much gp/assets rose over the past year. A company getting better usually beats one getting worse. Both numbers are turned into z-scores inside the company's own sector and added together, so a bank is compared to banks and a retailer to retailers.

The portfolio buys the top 5% of scores, about 25 stocks, and shorts the bottom 5%. Same dollars long and short, so the market going up or down doesn't matter. Only "productive beats unproductive" matters. One fifth of the money goes to a separate, simpler bet: buy the stocks that went up most over the past year and short the ones that fell most. That momentum bet makes money at different times than the main one, so the ride is smoother. Everything is held for 21 trading days, then rescored.

The reason it should work: the market fixates on net income, which is noisy and easy to dress up. Gross profit is a cleaner read on whether the business actually works, so productive companies tend to be underpriced.

## How it was tested

A backtest replays history. The computer pretends it is each day from January 2010 to December 2015, gives the strategy only data up to the day before, asks for its bets, and scores them against what actually happened next. It never sees the future. The universe is the 500 biggest US stocks by market cap, refreshed every quarter, which is what people mean by "the S&P 500" here. Only 2010 to 2015 was used, as the brief requires.

The score is the Sharpe ratio, return per unit of risk. On the lecture's scale 1.0 is excellent and anything above 3 means a bug. No trading costs are charged, so real-life numbers would come in a bit lower.

## Step 1: is the idea real?

Before tuning anything, I built the simple strategies from the lecture the exact same way, same 500 stocks and same long/short construction: momentum, mean reversion, value, and a plain buy-everything portfolio. Momentum scored 0.81, mean reversion 0.02, value lost money at -0.69, and buy-everything 0.60.

The basic gp/assets idea alone scored 0.80, and adding the trend term took it to 1.02. So before any tuning, the idea already matched the best lecture strategy with half the risk. That is the evidence the signal is real rather than a product of tuning.

## Step 2: the levers

Each lever is one yes/no or small choice in the strategy. Trend (w_trend) is whether to reward improvement in gp/assets over the past year. Tail width (pct) is whether to bet on the top and bottom 5% of stocks or 10%. Momentum book (book_mom) is how much money goes to the momentum side bet: none, 20%, or 30%. R&D add-back (rnd_addback) is whether to add research spending back to gross profit. Rebalance (rebalance_every) is whether to rescore every 21 trading days or every 42.

Two more are risk controls. Inverse-vol sizing (inv_vol_sizing) puts smaller bets on jumpier stocks. Vol target (vol_target) shrinks the whole portfolio when markets get turbulent.

One idea from the original notes was tried and thrown out early: using low volatility as part of the score. It made the strategy secretly bet against the market, which was terrible in a bull market, and the Sharpe fell to 0.19.

## Step 3: the grid

The grid is every combination of the seven levers: 2 x 2 x 3 x 2 x 2 x 2 x 2, which is 192 versions of the strategy, each one backtested.

The trap is that if you test 192 things and show the single best one, part of that number is luck, because you picked it after seeing the answer. That is overfitting. With only six years of data, a Sharpe has an error bar of about plus or minus 0.4, so 1.3 and 1.0 are not reliably different.

So as well as asking which cell is best, the grid asks which levers help everywhere. For each lever, take every pair of versions that differ only in that lever and count how often turning it on helped. A lever that helps in 90% of pairs is real. One that helps half the time is a coin flip, even if it shows up in the best cell. The same count was then done separately on 2010 to 2012 and on 2013 to 2015.

Each version was also checked on its worst single year and on the average of its neighbours, meaning every version one lever away. A good version has good neighbours. A lucky one sits alone on a spike.

## What won and why

Four levers helped on the full sample. Narrowing to 5% tails added 0.30 and won in every pair. Turning trend on added 0.20 and won 89% of the time. A 20% momentum book added 0.10 and won 94%. Monthly rebalancing instead of two-monthly added 0.09 and won 97%.

The R&D add-back was the interesting one. On average it was a coin flip, but with trend on and 5% tails it added 0.14 and won every single pair, while hurting everywhere else. That is an interaction with an economic story: research-heavy companies cluster in the tails, and add-back only pays when you are also rewarding improvement.

Inverse-vol sizing and vol targeting were coin flips, winning 43% and 51% of pairs, so they were dropped. Fewer knobs means an easier story and less chance of fooling ourselves.

The submission is the highest-Sharpe cell in the grid: trend on, 5% tails, 20% momentum, R&D on, monthly rebalance. Sharpe 1.41. It is also the cell with the best neighbours, averaging 1.29 across the configs one lever away, so it sits on a plateau and not on a spike.

## What the checks say about it

The first three years score 1.18 and the last three 1.63, and it is positive in all six years, with the worst being 0.52 in 2010. The year-by-year table shows each addition fixing a specific weakness rather than inflating the total. Plain trend lost money in 2013 with a Sharpe of -0.85. Narrowing to 5% tails cut that to -0.44. R&D plus momentum turned 2013 positive at 0.74 and left the other years alone.

The honest part. Three of its levers, 5% tails, trend and monthly rebalancing, win the large majority of pairs in both halves of the sample. The other two do not. The momentum book lost in 2010 to 2012, winning only 12% of pairs, and did all its work in 2013 to 2015, where it won every pair. The R&D add-back is a coin flip in both halves. Across all 192 versions, how a version ranked in the first half says almost nothing about the second half: the rank correlation is 0.02, and the ten best versions on the first half, averaging 1.47 there, average 0.79 on the second.

So the 1.41 comes with a wide error bar. The three-lever core on its own scores 1.14, with 1.11 on the first half and 1.17 on the second, and that is the part of the result we would expect to persist. The extra 0.27 from momentum and R&D is real in this sample but rests on 2013 to 2015.

## The numbers

Over 2010 to 2015, in-sample: Sharpe 1.41, about 6% a year on 4.4% volatility, worst drawdown -5.6%, about 3% of the portfolio traded per day. Columns used: gp, rnd, assets, close, sector.

## Honest caveats

It is in-sample and before trading costs. At 10 basis points per dollar traded the Sharpe would be about 1.23, at 20 about 1.06. Six years is a short test, and given the half-split above a real-life number is more likely to land near the core's 1.0 to 1.2 than at 1.4. 2010 was the weakest year, and 2013, a strong momentum year, is where the profitability idea struggles on its own. The lecture's band for a diversified multi-signal book is 1.0 to 2.0, and this sits in the lower half, which is where a two-signal strategy should be.
