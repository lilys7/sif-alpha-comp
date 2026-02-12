# Research Proposal  
## Liquidity-Based Information Asymmetry Alpha

---

## 1. Purpose

The purpose of this project is to develop an explainable alpha signal that detects rising information asymmetry and liquidity stress before large negative price events.

Using Silicon Valley Bank (SVB) as an initial case study, this research aims to:

- Identify microstructure indicators that precede sharp drawdowns  
- Construct a systematic liquidity stress index  
- Evaluate its predictive power for short-term downside risk  
- Extend the signal into a cross-sectional tradable factor  

The ultimate goal is to develop a systematic early-warning signal that contributes to alpha generation and portfolio risk management.

---

## 2. Background / Motivation

Major price collapses are often preceded by measurable changes in market microstructure. Before a sharp decline, markets may exhibit:

- Widening bid-ask spreads  
- Increasing price impact (illiquidity)  
- Abnormal trading volume  
- Rising credit spreads  

These changes reflect increasing information asymmetry — when informed traders act before the broader market adjusts.

The SVB Proof-of-Concept: In the case of Silicon Valley Bank, liquidity and credit stress were visible before the equity price collapsed. This research formalizes that predictive lead time into a systematic, testable Alpha Signal for downside protection and risk management.

This research formalizes that intuition into a measurable and testable alpha signal.

---

## 3. Detailed Description

### 3.1 Research Questions

1. Do liquidity metrics predict short-term negative returns?  
2. Does credit stress lead equity drawdowns?  
3. Can these signals be combined into a systematic alpha factor?  

---

### 3.2 Data & Features

We use daily equity and liquidity data, including:

#### Price & Returns
- `price` – Daily closing price  
- `ret` – Daily return  

---

#### Trading Activity
- `vol_shares` – Total shares traded  
- `dollar_vol` – Dollar volume (price × volume)  
- `vol20` – 20-day average volume baseline  
- `abn_volume` – Abnormal volume relative to recent history  

Abnormal volume may indicate informed trading or stress-driven repositioning.

---

#### Liquidity Measures
- `qspread` – Bid-ask spread in dollars  
- `qspread_pct` – Spread as a percentage of price  

Wider spreads indicate higher trading costs and increased uncertainty.

- `amihud` – Amihud illiquidity measure (|return| / dollar volume)  
- `amihud20` – 20-day rolling average of Amihud  

Higher values imply greater price impact and reduced liquidity.

---

#### Credit Risk
- `cs_spread` – Credit spread proxy (e.g., CDS spread or bond yield spread over Treasuries)  
  Measures perceived default or funding risk.

- `cs_spread20` – 20-day rolling average of credit spread  

Rising credit spreads indicate deteriorating financial health.

---

#### Distress Labels
- `DLSTCD` – Delisting code  
- `DLPRC` – Delisting price  
- `DLRET` – Delisting return  

Used to label extreme distress events but not as predictive features.

---

### 3.3 Signal Construction

We construct three interpretable components:

#### 1. Liquidity Stress Score (LSS)

```
LSS = z(qspread_pct) + z(amihud)
```

Captures market maker withdrawal and fragile liquidity.

---

#### 2. Informed Flow Score (IFS)

```
IFS = z(abn_volume) + z(qspread_pct)
```

Captures abnormal trading occurring during widening spreads.

---

#### 3. Credit Divergence Score (CDS)

```
CDS = z(cs_spread) − z(|recent equity return|)
```

Captures credit stress not yet reflected in equity price.

---

#### Composite Signal

```
IAI = LSS + IFS + CDS
```

High IAI values indicate fragile market conditions and elevated downside risk.

---

### 3.4 Validation Strategy

We test whether high signal values predict:

- Lower next-day returns  
- Lower 5-day and 10-day returns  
- Higher probability of large drawdowns  

Statistical methods include:

- Conditional return analysis  
- Decile sorting  
- Logistic regression for crash prediction  
- ROC/AUC evaluation  

---

## 4. Deliverables

### Mid-Semester Deliverables

- Cleaned and documented SVB dataset  
- Feature engineering notebook  
- Exploratory Data Analysis notebook  
- Construction of LSS, IFS, CDS, and IAI  
- Statistical validation results  
- 3–5 page written interim report  
- Mid-semester presentation slides  

**Goal:** Demonstrate whether liquidity stress predicts downside risk in SVB.

---

### End-of-Semester Deliverables

- Cross-sectional extension to financial sector  
- Portfolio construction framework (long/short deciles)  
- Backtest results (Sharpe ratio, drawdown, turnover)  
- Risk attribution vs standard factors  
- Robustness and out-of-sample tests  
- Final research maybe a submission to the semi-retired SIF blog??
- Final presentation deck  

**Goal:** Deliver a fully evaluated systematic alpha factor.

---

