# Order-Flow Modelling of TotalEnergies — PCA & VAR on the Limit Order Book

Predicting limit-order-book (LOB) dynamics from its own recent past: the order
flow between two significant price moves is summarised into 8 variables,
compressed with **Principal Component Analysis (PCA)**, and modelled with a
**Vector Autoregression (VAR)** — then stress-tested with transaction-cost,
price-signal, and volatility/risk analyses.

> **Headline result.** On 6 months of TotalEnergies tick data, **order flows and
> event durations are predictable one step ahead** (positive out-of-sample R²),
> while **returns are not** (test R² ≈ 0) — an empirical signature of an
> **efficient market**.

<p align="center">
  <img src="figures/05_r2_central_result.png" width="92%"
       alt="Out-of-sample R²: order flows and durations are predictable, returns are not"><br>
  <em>One-step-ahead R² per variable and per PCA mode (in-sample vs test). Flows and Δt are
  predictable out-of-sample; the return <code>r</code> is not.</em>
</p>

📄 **[Read the project report / briefing (PDF)](report/Order-Flow-Modelling-TotalEnergies.pdf)** — a slide-by-slide walkthrough of the method and findings.

Academic group project ("Groupe 1 — EI"), adapting Chapter 3 of S. Elomari,
*Modelling of the Limit Order Book* (Institut Polytechnique de Paris, 2024), applied to TotalEnergies (TOTF).

*Maintained by **Alice Lemaire** — contribution: modelling & validation (de-seasonalisation, binning,
train/validation/test split, model validation). [Full team below](#team--contributions).*

---

## What this project is

This repository is an **empirical order-flow model of a real limit order book**: it
reconstructs the order flow tick by tick, compresses it with PCA, fits a VAR, and then
quantifies execution costs, price signals and risk.

It originated in a course on **calibrating agent-based models (ABM) of financial markets**.
A market ABM is judged by whether its simulated tape reproduces the *stylised facts* of real
data — heavy tails, volatility clustering, long memory of the flow, square-root price impact,
market efficiency. This project delivers the empirical, data-side half of that programme: it
**measures those stylised facts on TotalEnergies and builds a statistical model of the real
order flow** — the calibration *targets* a market ABM would be matched against. (There are no
simulated agents in the notebook itself.)

---

## Data

| Field | Value |
|---|---|
| Instrument | TotalEnergies (TOTF) — limit order book, 5 levels per side, + trades |
| Period | 14 Apr → 10 Oct 2014 (126 trading days) |
| Size | ≈ 50M book snapshots, ≈ 617k trades (book updates ~80× more often than trades) |
| Regime | mildly declining (≈ −9%), relatively calm vs the 2014–2017 history |

The raw tick data is **proprietary and not redistributable**, so it is **not included**
in this repository (`data/` is git-ignored). The notebook is committed **with all of its
outputs**, so every figure and number can be read directly on GitHub without the data.

To run it yourself, you have two options (see [How to run](#how-to-run)):
1. **synthetic data** — a generator ships with the repo so the whole pipeline runs out of the box;
2. **your own data** — drop two CSVs matching the expected schema into `data/`.

---

## Pipeline

```text
Limit Order Book (5 levels) + Trades
      │  Lee-Ready trade classification; flows keyed per price level (0.005 half-tick grid);
      ▼  executions removed from cancellations (no double-counting)
6 order flows  ──►  events = significant price changes (new bid ≥ old ask)
      │
      ▼
state vector Xₙ = (Δt, 6 flow volumes, return r in ticks), per day
      │  intraday de-seasonalisation ──► per-day binning ──► Yeo-Johnson + standardise
      ▼  ──► per-day stationarity (ADF / KPSS)
PCA  (microstructure modes)
      │
      ▼
VAR  (AIC/BIC/HQIC reported, lag p chosen on a validation set, refit on train+val)
      │
      ▼
Diagnostics (stability, Ljung-Box, residual ACF/PACF) ──► test-set R² ──► Impulse responses
      │
      ▼
Execution & risk add-ons:  Transaction-Cost Analysis · Price signals (OBI, microprice, Kyle's λ) · Volatility & VaR
```

---

## Methods

| Step | Technique |
|---|---|
| Trade side | **Lee-Ready (1991)** quote test + tick-test tie-break |
| Order flow | limit / cancel / market, per side, reconstructed **per price level** with execution↔cancellation de-duplication |
| Events | *significant price change* (a directional move of ≥ 1 tick), state vector `Xₙ` (8 variables) |
| Stylised facts | bid-ask bounce, volatility clustering, long memory (ACF), **square-root market impact** (slope fitted, not assumed), heavy tails (CCDF) |
| Pre-processing | intraday de-seasonalisation, per-day binning (lag `N` chosen by an autocorrelation scan), **Yeo-Johnson** + standardisation (fit on train only) |
| Stationarity | **ADF** and **KPSS**, tested **per day** (not just pooled) |
| Dimensionality | **PCA** on the standardised variables (≈ 60% variance in mode 1; first 3 modes ≈ 89%) |
| Dynamics | **VAR**: information criteria reported, but `p` chosen on **validation R²**, then refit on train+val |
| Validation | companion-eigenvalue stability, Ljung-Box (+ magnitude), residual ACF/PACF, **out-of-sample R²** |
| Execution | **TCA**: quoted/effective spread, slippage by walking the book, spread resilience |
| Signals | order-book imbalance (OBI), **microprice**, **Kyle's λ** (linear price impact) |
| Risk | realized-volatility **signature plot**, intraday vol U-profile, clustering, empirical **VaR** & regimes |

---

## Key results

**The flow is predictable, the price is not.** One step ahead, the order-flow volumes
and durations have a clearly positive out-of-sample R²; the return `r` sits at ≈ 0
(see the figure at the top). The book *does* carry short-horizon information — order-book
imbalance and the microprice tilt the odds of the next move — but the edge is **smaller
than the half-spread**, so it cannot be monetised: market efficiency, explained at the
microstructure level.

**By the numbers** (full 6-month sample — details in the [report](report/Order-Flow-Modelling-TotalEnergies.pdf)):

| Metric | Result |
|---|---|
| Events → bins | 699k events → **17,537 bins** (40 events/bin, ~97% reduction) |
| PCA | mode 1 ≈ **60%** of variance; first 3 modes ≈ **89%** |
| VAR order | AIC→12, BIC→4, HQIC→5; **chosen p = 12** on validation; stable (max \|λ\| = 0.963) |
| Predictability | flows & Δt up to **~28%** out-of-sample R²; return `r` ≈ **0** |
| Execution | ~**2,500 shares** trade for < 1 tick of slippage; widened spreads heal in **~40 s** (median) |
| Signals | order-book imbalance bends P(up) from **37% → 64%**; microprice calls the next move correctly **69%** of the time; Kyle's λ ≈ **160 shares / tick** — each edge smaller than the 0.50-tick half-spread |
| Risk | realised vol reliable from **~1 min** (1 s overstates it by ~125%); 1-day **VaR₉₉ ≈ 4.7%** |

<p align="center">
  <img src="figures/03_pca_scree.png" width="46%" alt="PCA scree plot">
  <img src="figures/04_pca_loadings.png" width="46%" alt="PCA loadings">
</p>
<p align="center"><em>PCA — a few modes capture most of the microstructure variance; the loadings
separate an "activity" mode from a bid/ask "imbalance" mode.</em></p>

<p align="center">
  <img src="figures/02_market_impact_sqrt_law.png" width="46%" alt="Square-root market impact">
  <img src="figures/08_orderbook_imbalance_signal.png" width="46%" alt="Order-book imbalance signal">
</p>
<p align="center"><em>Left: concave (≈ square-root) price impact of executed volume.
Right: order-book imbalance predicts the next move — but the edge lives inside the spread.</em></p>

<p align="center">
  <img src="figures/07_tca_slippage.png" width="46%" alt="Slippage vs trade size">
  <img src="figures/09_volatility_signature.png" width="46%" alt="Realized-volatility signature plot">
</p>
<p align="center"><em>Left: slippage stays near the half-spread up to a clip ceiling, then climbs
as the order eats deeper levels. Right: realized volatility is inflated by microstructure noise
below ~1 minute and stabilises above it.</em></p>

<p align="center">
  <img src="figures/06_impulse_response.png" width="60%" alt="Impulse response of the VAR">
</p>
<p align="center"><em>Impulse response: a one-off shock to the leading "activity" mode is absorbed within
a few bins — the estimated VAR is dynamically stable (max |λ| = 0.963).</em></p>

More figures (mid-price path, VaR & regimes) are in [`figures/`](figures/)
and rendered inline throughout the notebook.

---

## Repository structure

```
.
├── order_flow_modelling_totalenergies.ipynb   # the project — 16 sections, runs top to bottom
├── report/
│   └── Order-Flow-Modelling-TotalEnergies.pdf  # slide-by-slide briefing of method & findings
├── scripts/
│   └── make_synthetic_data.py                  # fabricate schema-compatible demo data
├── figures/                                    # key figures (exported from the notebook)
├── requirements.txt
├── LICENSE
└── data/                                        # (git-ignored) put your CSVs here, or generate them
```

---

## How to run

```bash
# 1. environment
python -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\activate
pip install -r requirements.txt

# 2a. quickest: generate synthetic, schema-compatible data
python scripts/make_synthetic_data.py            # or --quick for a tiny, fast dataset

# 3. run it
jupyter lab        # open the notebook and "Run All"
```

The notebook locates its inputs automatically (it searches `data/` and nearby folders),
so once the two CSVs exist it just works. For a faster first pass, set `BOOK_NROWS` to a
small number in the **Setup** cell.

**Using your own data.** Place two gzipped CSVs in `data/` with these columns:
- book — `date`, `time`, `bid_1..bid_5`, `ask_1..ask_5`, `bidQ_1..bidQ_5`, `askQ_1..askQ_5`
- trades — `date`, `time`, `trade.price`, `trade.volume`

Name them exactly `TOTF_book_2014-04-13_to_2014-10-12.csv.gz` and `TOTF_trade_2014_2017.csv.gz`
(the Setup cell looks them up by exact name), or set `BOOK_FILE` / `TRADE_FILE` in the Setup cell
to your own filenames.

> The synthetic data exists **only to prove the code runs** — its numbers are random and
> carry no economic meaning. The committed figures and conclusions come from the real data.

---

## Limitations & next steps

- The test-set R² is a **lower bound**: Ljung-Box still rejects perfectly white residuals
  (small residual long memory of the flow), even though its magnitude is tiny.
- Binning discards most observations and still leaves a small residual bid-ask bounce
  (ρ ≈ −0.03). A **volume/trade clock** or a microstructure-noise model (Roll, Hasbrouck
  state-space) would reduce it while keeping more data.
- The window is a **calm, mildly declining** 6 months — conclusions should not be
  over-generalised to stressed or strongly trending regimes.
- Natural extensions: non-linear flow models (kernel PCA, neural nets) and a direct test
  of the flow→price link at the event scale.

---

## Team & contributions

A five-person group project ("Groupe 1 — EI"). The
[report](report/Order-Flow-Modelling-TotalEnergies.pdf) walks through every step and finding.

| Member | Focus | Sections |
|---|---|---|
| Azer Daly | Data & order-flow reconstruction | 1–2 |
| **Alice Lemaire** | **Modelling & validation** — de-seasonalisation, binning, train/val/test split, model validation | **3** |
| Akram Merik | Execution economics (TCA) | 4 |
| Nacim Iltache | Price signals & information | 5 |
| Cesar Bouygues | Volatility, risk & synthesis | 6–7 |

*Repository maintained by Alice Lemaire.*

## Reference

S. Elomari, *Modelling of the Limit Order Book: From Statistical Methods to Machine Learning
Techniques*, Institut Polytechnique de Paris, 2024 —
[HAL tel-04966271](https://hal.science/tel-04966271). The pipeline (order flow → PCA → VAR)
adapts Chapter 3.

## License

Code released under the **MIT License** (see [`LICENSE`](LICENSE)) — it covers the **code only**;
the TotalEnergies tick data is proprietary and is not part of this repository.
