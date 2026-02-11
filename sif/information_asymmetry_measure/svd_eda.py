# compile 'python3 svd_eda.py'
import matplotlib
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

matplotlib.use("Agg")

# ------------------------------------------------------------
# 0) Load + basic cleaning
# ------------------------------------------------------------
PATH = "data/raw/svb_crsp_dsf.csv"  # change if needed
df = pd.read_csv(PATH)

# Convert date + sort
df["date"] = pd.to_datetime(df["date"])
df = df.sort_values("date").reset_index(drop=True)

# CRSP note:
# PRC is sometimes stored as negative (bid/ask convention). Use abs for analysis.
df["price"] = df["PRC"].abs()

# Handle missingness
# (In your file, last day(s) may have missing PRC due to delisting encoding; we'll keep rows but be careful.)
df["ret"] = df["RET"]
df["vol_shares"] = df["VOL"]

# Shares outstanding is in thousands in CRSP daily stock file (SHROUT is in thousands).
# Your values look like ~59,000 which corresponds to ~59M shares.
# just how many shares are there
df["shares"] = df["SHROUT"] * 1000

# Market cap (approx)
df["mkt_cap"] = df["price"] * df["shares"]

# Dollar volume (liquidity proxy)
# plenty of ways to measure liquidty
df["dollar_vol"] = df["price"] * df["vol_shares"]

# ------------------------------------------------------------
# 1) Quick sanity check / "what are we analyzing?"
# ------------------------------------------------------------
print("Rows:", len(df))
print("Date range:", df["date"].min(), "→", df["date"].max())
print("Ticker:", df["TICKER"].dropna().unique())

print("\nMissingness (top):")
print(
    df[["price", "ret", "vol_shares", "BIDLO", "ASKHI", "mkt_cap"]]
    .isna()
    .mean()
    .sort_values(ascending=False)
    .head(10)
)

# ------------------------------------------------------------
# 2) Price level plot (macro picture)
# ------------------------------------------------------------
plt.figure()
plt.plot(df["date"], df["price"])
plt.title("SVB Price (CRSP PRC abs)")
plt.xlabel("Date")
plt.ylabel("Price ($)")
plt.xticks(rotation=45)
plt.tight_layout()
plt.savefig("plots/01_price.png", dpi=150)
plt.close()

# Comment:
# For SVB, you should visually see:
# - a grinding downtrend through 2022
# - then an air-pocket / collapse in early March 2023
# This is a classic "slow deterioration -> sudden confidence break" dynamic.

# ------------------------------------------------------------
# 3) Returns: distribution + time series
# ------------------------------------------------------------
plt.figure()
plt.plot(df["date"], df["ret"])
plt.title("Daily Returns (RET)")
plt.xlabel("Date")
plt.ylabel("Return")
plt.xticks(rotation=45)
plt.tight_layout()
plt.savefig("plots/02_returns_timeseries.png", dpi=150)
plt.close()

# Histogram of returns (fat tails clue)
rets = df["ret"].dropna()

plt.figure()
plt.hist(rets, bins=60)
plt.title("Return Histogram (look for fat left tail)")
plt.xlabel("Daily return")
plt.ylabel("Count")
plt.tight_layout()
plt.savefig("plots/03_returns_hist.png", dpi=150)
plt.close()

print("Length of rets:", len(rets))
print("First few:", rets.head())

# Summary stats
print("\nReturn summary:")
print(rets.describe())
print("Skew:", rets.skew())
print("Kurtosis (excess):", rets.kurtosis())

# IAM clue:
# "Fat tails" and negative skew often co-move with liquidity stress:
# in crisis regimes, small info events can cause large price moves
# because order books thin out and informed/uninformed imbalance rises.

# ------------------------------------------------------------
# 4) Cumulative return + drawdowns (crisis visualization)
# ------------------------------------------------------------
df["cum_ret"] = (1 + df["ret"].fillna(0)).cumprod()

plt.figure()
plt.plot(df["date"], df["cum_ret"])
plt.title("Cumulative Return (1$ invested)")
plt.xlabel("Date")
plt.ylabel("Growth of $1")
plt.xticks(rotation=45)
plt.tight_layout()
plt.savefig("plots/04_cum_return.png", dpi=150)
plt.close()

# Drawdown
df["cum_max"] = df["cum_ret"].cummax()
df["drawdown"] = df["cum_ret"] / df["cum_max"] - 1

plt.figure()
plt.plot(df["date"], df["drawdown"])
plt.title("Drawdown (peak-to-trough)")
plt.xlabel("Date")
plt.ylabel("Drawdown")
plt.xticks(rotation=45)
plt.tight_layout()
plt.savefig("plots/05_drawdown.png", dpi=150)
plt.close()

print("\nMax drawdown:", df["drawdown"].min())

# IAM clue:
# Big drawdowns often coincide with:
# - widening spreads
# - rising Amihud illiquidity (price impact per dollar traded)
# - spikes in abnormal volume (panic + information events)

# ------------------------------------------------------------
# 5) Rolling volatility (regime shift detector)
# ------------------------------------------------------------
# Rolling volatility (20-day, annualized-ish using sqrt(252))
df["vol20"] = df["ret"].rolling(20).std() * np.sqrt(252)

plt.figure()
plt.plot(df["date"], df["vol20"])
plt.title("Rolling 20D Volatility (annualized)")
plt.xlabel("Date")
plt.ylabel("Volatility")
plt.xticks(rotation=45)
plt.tight_layout()
plt.savefig("plots/06_vol20.png", dpi=150)
plt.close()

# ------------------------------------------------------------
# 6) Volume + abnormal volume (attention / info flow proxy)
# ------------------------------------------------------------
plt.figure()
plt.plot(df["date"], df["vol_shares"])
plt.title("Daily Share Volume")
plt.xlabel("Date")
plt.ylabel("Shares")
plt.xticks(rotation=45)
plt.tight_layout()
plt.savefig("plots/07_volume.png", dpi=150)
plt.close()

# Abnormal volume: compare to rolling median (robust to spikes)
df["vol_med20"] = df["vol_shares"].rolling(20).median()
df["abn_volume"] = df["vol_shares"] / df["vol_med20"]

plt.figure()
plt.plot(df["date"], df["abn_volume"])
plt.title("Abnormal Volume (VOL / 20D rolling median)")
plt.xlabel("Date")
plt.ylabel("Abnormal vol")
plt.xticks(rotation=45)
plt.tight_layout()
plt.savefig("plots/08_abn_volume.png", dpi=150)
plt.close()

# IAM clue:
# Abnormal volume is often interpreted as:
# - information arrival (earnings, news)
# - disagreement (heterogeneous beliefs)
# - forced liquidation (margin calls, bank run dynamics)
# In crises, abnormal volume and spreads frequently explode together.

# ------------------------------------------------------------
# 7) Bid/Ask microstructure proxies (quoted spread)
# ------------------------------------------------------------
# In your file, BIDLO and ASKHI look like daily low bid and daily high ask.
# We'll use them as a "quoted spread range" proxy.
df["bid"] = df["BIDLO"]
df["ask"] = df["ASKHI"]

# Quoted spread and relative spread (% of mid)
df["mid_quote"] = (df["bid"] + df["ask"]) / 2
df["qspread"] = df["ask"] - df["bid"]
df["qspread_pct"] = df["qspread"] / df["mid_quote"]

plt.figure()
plt.plot(df["date"], df["qspread_pct"])
plt.title("Quoted Spread % (ASKHI - BIDLO) / mid")
plt.xlabel("Date")
plt.ylabel("Spread %")
plt.xticks(rotation=45)
plt.tight_layout()
plt.savefig("plots/09_qspread_pct.png", dpi=150)
plt.close()

# IAM clue:
# Wider spreads typically imply:
# - dealers / liquidity providers demand compensation for adverse selection
# - market makers protect against informed trading
# In IAM language: widening spread can be a direct signature of rising info asymmetry.

# ------------------------------------------------------------
# 8) Amihud Illiquidity (classic price impact proxy)
# ------------------------------------------------------------
# Amihud (2002): |ret| / dollar volume
# Higher => bigger price moves per $ traded => worse liquidity / higher impact.
# Add small epsilon to avoid divide by zero.
eps = 1e-9
df["amihud"] = df["ret"].abs() / (df["dollar_vol"] + eps)

# Smooth it because daily Amihud is noisy
df["amihud20"] = df["amihud"].rolling(20).median()

plt.figure()
plt.plot(df["date"], df["amihud20"])
plt.title("Amihud Illiquidity (20D median)")
plt.xlabel("Date")
plt.ylabel("|ret| / $volume")
plt.xticks(rotation=45)
plt.tight_layout()
plt.savefig("plots/10_amihud20.png", dpi=150)
plt.close()

# IAM clue:
# If you see Amihud rising materially into the crash:
# it suggests liquidity is deteriorating BEFORE the visible collapse,
# consistent with growing information risk + thinning order books.

# ------------------------------------------------------------
# 9) Corwin–Schultz spread estimate (IAM proxy from highs/lows)
# ------------------------------------------------------------
# This is used a lot in IAM papers because it estimates effective spread using only high/low prices.
# It's not perfect, but it’s powerful when quote data is limited.
#
# Reference idea:
# - Use two-day high/low ranges to infer spread component vs volatility component.

# Your file has BIDLO/ASKHI; you also have PRC but not explicit high/low trade prices.
# We'll treat BIDLO/ASKHI as "low/high" proxies (imperfect, but usable as a toy).
# If you had actual daily HIGH/LOW trade prices, you'd use those instead.

high = df["ask"]
low = df["bid"]

# Corwin–Schultz components
# (Guard against invalid values like low<=0)
valid = (high > 0) & (low > 0)
df["cs_spread"] = np.nan

H = high[valid]
L = low[valid]

# helper series with lag
H1 = H.shift(1)
L1 = L.shift(1)

# beta and gamma (as in Corwin-Schultz)
beta = (np.log(H / L)) ** 2 + (np.log(H1 / L1)) ** 2
gamma = (np.log(np.maximum(H, H1) / np.minimum(L, L1))) ** 2

# alpha (spread-related term)
# constants from the paper
k = 3 - 2 * np.sqrt(2)
alpha = (np.sqrt(2 * beta) - np.sqrt(beta)) / k - np.sqrt(gamma / k)

# Spread estimate S = 2*(exp(alpha)-1)/(exp(alpha)+1)
S = 2 * (np.exp(alpha) - 1) / (np.exp(alpha) + 1)

df.loc[valid, "cs_spread"] = S

df["cs_spread20"] = df["cs_spread"].rolling(20).median()

plt.figure()
plt.plot(df["date"], df["cs_spread20"])
plt.title("Corwin–Schultz Spread Estimate (20D median) [proxy]")
plt.xlabel("Date")
plt.ylabel("Estimated spread")
plt.xticks(rotation=45)
plt.tight_layout()
plt.savefig("plots/11_cs_spread20.png", dpi=150)
plt.close()

# IAM clue:
# Corwin–Schultz is explicitly used in IAM work:
# higher estimated spreads -> higher trading costs / adverse selection.
# If it trends upward into the SVB event, that's a quantitative "early warning."

# ------------------------------------------------------------
# 10) Event window: zoom around the crash
# ------------------------------------------------------------
# SVB crisis concentrated around early March 2023.
# Let's pick a window around March 1 → March 15 (adjust as you like).
event_start = pd.Timestamp("2023-03-01")
event_end = pd.Timestamp("2023-03-15")

w = df[(df["date"] >= event_start) & (df["date"] <= event_end)].copy()

print("\nEvent window rows:", len(w))
print(
    w[
        [
            "date",
            "price",
            "ret",
            "vol_shares",
            "qspread_pct",
            "amihud",
            "DLSTCD",
            "DLPRC",
            "DLRET",
        ]
    ].head(20)
)

plt.figure()
plt.plot(w["date"], w["price"])
plt.title("Event Window Price (March 2023)")
plt.xlabel("Date")
plt.ylabel("Price")
plt.xticks(rotation=45)
plt.tight_layout()
plt.savefig("plots/12_event_price.png", dpi=150)
plt.close()

plt.figure()
plt.plot(w["date"], w["vol_shares"])
plt.title("Event Window Volume (March 2023)")
plt.xlabel("Date")
plt.ylabel("Shares")
plt.xticks(rotation=45)
plt.tight_layout()
plt.savefig("plots/13_event_volume.png", dpi=150)
plt.close()

plt.figure()
plt.plot(w["date"], w["qspread_pct"])
plt.title("Event Window Spread % (March 2023)")
plt.xlabel("Date")
plt.ylabel("Spread %")
plt.xticks(rotation=45)
plt.tight_layout()
plt.savefig("plots/14_event_spread.png", dpi=150)
plt.close()

# IAM clue:
# In many crises, the sequence is:
# - spreads widen first (liquidity providers fear adverse selection)
# - then volatility explodes
# - then volume spikes (panic + forced deleveraging)
# SVB is a real-world example you can narrate like that.

# ------------------------------------------------------------
# 11) Pre-crisis vs crisis comparison (simple regime split)
# ------------------------------------------------------------
# Define "crisis regime" as last ~30 trading days
df["t_index"] = np.arange(len(df))
cut = len(df) - 30

pre = df[df["t_index"] < cut]
cri = df[df["t_index"] >= cut]


def summarize(block, name):
    out = {
        "period": name,
        "n": len(block),
        "avg_ret": block["ret"].mean(),
        "ret_vol": block["ret"].std(),
        "avg_spread_pct": block["qspread_pct"].mean(),
        "avg_amihud": block["amihud"].mean(),
        "median_abn_vol": block["abn_volume"].median(),
        "avg_dollar_vol": block["dollar_vol"].mean(),
    }
    return out


summary = pd.DataFrame([summarize(pre, "pre_last30"), summarize(cri, "last30_crisis")])
print("\nRegime comparison:")
print(summary)

# IAM clue:
# If crisis regime shows:
# - higher spread_pct
# - higher Amihud
# - higher abnormal volume
# then you have a clean IAM narrative:
# "information risk rises -> liquidity providers back off -> trading gets costly -> price becomes fragile"

# ------------------------------------------------------------
# 12) Correlation snapshot among IAM-like metrics
# ------------------------------------------------------------
cols = [
    "ret",
    "vol_shares",
    "dollar_vol",
    "qspread_pct",
    "amihud",
    "abn_volume",
    "vol20",
]
corr = df[cols].dropna().corr()

print("\nCorrelation matrix (selected IAM-ish features):")
print(corr)

# Optional: visualize correlation matrix (matplotlib only)
plt.figure()
plt.imshow(corr.values, aspect="auto")
plt.title("Correlation Heatmap (selected features)")
plt.xticks(range(len(cols)), cols, rotation=45, ha="right")
plt.yticks(range(len(cols)), cols)
plt.colorbar()
plt.tight_layout()
plt.savefig("plots/15_corr_heatmap.png", dpi=150)
plt.close()

# ------------------------------------------------------------
# 13) Save a cleaned/features dataset for modeling
# ------------------------------------------------------------
# This is useful if you want to build IAM “alpha features” later.
out = df[
    [
        "date",
        "price",
        "ret",
        "vol_shares",
        "dollar_vol",
        "mkt_cap",
        "qspread",
        "qspread_pct",
        "amihud",
        "amihud20",
        "cs_spread",
        "cs_spread20",
        "abn_volume",
        "vol20",
        "DLSTCD",
        "DLPRC",
        "DLRET",
    ]
].copy()

out.to_csv("SVB_features.csv", index=False)
print("\nSaved: SVB_features.csv")
