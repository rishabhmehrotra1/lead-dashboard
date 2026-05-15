# Lead Source Intelligence Dashboard

An interactive Python dashboard built with **Dash & Plotly** that helps carrier account managers decide which lead sources to **scale** and which to **cut** — backed by data-driven composite scoring across 700 leads.

![Python](https://img.shields.io/badge/Python-3.10+-blue?logo=python&logoColor=white)
![Dash](https://img.shields.io/badge/Dash-2.18-00d4ff?logo=plotly&logoColor=white)
![Plotly](https://img.shields.io/badge/Plotly-5.24-7c4dff?logo=plotly&logoColor=white)

---

## 📌 Problem Statement

Given a CSV with 500+ rows of lead data — source, timestamp, form completion time, geography, phone validity flag, and carrier acceptance status — build a dashboard that helps a carrier account manager decide which lead sources to scale and which to cut.

---

## 🚀 How to Run

### Prerequisites

- Python 3.10 or higher installed on your machine

### Setup & Launch

```bash
# 1. Navigate to the project directory
cd /path/to/Assignment

# 2. Create a virtual environment (first time only)
python3 -m venv venv

# 3. Activate the virtual environment
source venv/bin/activate        # macOS / Linux
# venv\Scripts\activate         # Windows

# 4. Install dependencies (first time only)
pip install -r requirements.txt

# 5. Run the dashboard
python dashboard.py
```

The dashboard will start at **http://127.0.0.1:8050** — open this URL in your browser.

---

## 📊 What the Dashboard Shows

### 1. KPI Summary Cards

Five high-level metrics displayed at the top for an instant pulse check:

| Metric | What It Tells You |
|--------|-------------------|
| **Total Leads** | Total number of leads in the dataset (or filtered view) |
| **Acceptance Rate** | % of leads accepted by the carrier |
| **Quality Lead Rate** | % of leads that pass all quality checks (valid phone, not a bot, form time ≥ 15s) |
| **Bot / Fake Rate** | % of leads flagged as bots or fake submissions |
| **Avg Form Time** | Average time (seconds) taken to complete the lead form |

### 2. Executive Insights

An auto-generated narrative summary that highlights:
- The **best and worst performing** lead sources
- Which sources to **scale** (invest more) and which to **cut** (stop spending)
- A deep-dive callout on the most problematic source with specific quality issues

### 3. Source Scorecard & Recommendations Table

A comprehensive comparison table ranking all 6 lead sources by:
- Lead volume, acceptance rate, quality rate
- Bot rate, invalid phone rate, average form time
- **Composite Score** (0–100) combining all signals
- Clear **action badges**: 🟢 SCALE · 🟡 MONITOR · 🔴 CUT

### 4. Interactive Charts (10 Visualizations)

| Chart | Purpose |
|-------|---------|
| **Composite Quality Score** | Horizontal bar chart ranking sources by overall score |
| **Carrier Acceptance Rate** | Color-coded bar chart (green/yellow/red thresholds) |
| **Lead Quality Breakdown** | Grouped bars comparing quality %, bot %, and invalid phone % per source |
| **Overall Acceptance Distribution** | Donut chart showing Accepted / Rejected / Pending split |
| **Form Completion Time Distribution** | Box plots per source with a 15-second bot threshold line |
| **Volume vs. Acceptance Rate** | Bubble chart plotting lead count against acceptance rate |
| **Acceptance Rate Trend Over Time** | Monthly line chart tracking each source's performance over time |
| **Acceptance Rate by Hour of Day** | Line chart revealing which hours produce the best/worst leads |
| **Geographic Intelligence** | Treemap showing volume and acceptance rate by state × source |

### 5. Interactive Filters

Two dropdown filters at the top allow you to slice data by:
- **Source** — select one or more lead sources to isolate
- **State** — select one or more geographic states

All KPIs, insights, and charts update dynamically based on the active filters.

---

## 🧠 Scoring Methodology

The **Composite Score** (0–100) is a weighted blend of four quality signals:

| Signal | Weight | Rationale |
|--------|--------|-----------|
| Carrier Acceptance Rate | **45%** | Direct measure of carrier profitability and trust |
| Quality Lead Rate | **30%** | Validates lead legitimacy (not a bot, valid phone, proper form time) |
| Inverse Bot Rate | **15%** | Penalizes sources sending automated/fake submissions |
| Inverse Invalid Phone Rate | **10%** | Phone validity affects downstream conversion and contact rates |

### Recommendation Thresholds

| Action | Criteria |
|--------|----------|
| 🟢 **SCALE** | Composite score ≥ 65 **and** acceptance rate ≥ 55% |
| 🟡 **MONITOR** | Composite score ≥ 45 **and** acceptance rate ≥ 35% |
| 🔴 **CUT** | Everything else — low quality erodes carrier trust |

---

## 🔍 Quality Detection Logic

### Bot / Fake Lead Detection

A lead is flagged as a **bot or fake** if any of the following are true:
- **Form completion time < 15 seconds** — real humans don't fill insurance forms in under 15 seconds
- **Fake name patterns** — names like "Test User", "John Doe", "Aaa Bbb" indicate test/junk submissions

### Phone Validation

A phone number is flagged as **invalid** if:
- It doesn't match the Indian mobile format (10 digits starting with 6–9)
- All digits are the same (e.g., `9999999999`)
- It's a known placeholder (e.g., `9876543210`, `9000000000`)

---

## 📁 Project Structure

```
Assignment/
├── dashboard.py                    # Main dashboard application
├── assignment(Sheet1).csv          # Input lead data (700 rows)
├── requirements.txt                # Python dependencies
├── README.md                       # This file
└── venv/                           # Virtual environment (created during setup)
```

---

## 🛠 Tech Stack

| Component | Technology |
|-----------|-----------|
| **Language** | Python 3 |
| **Web Framework** | Dash 2.18 |
| **Charting** | Plotly 5.24 |
| **Data Processing** | Pandas 2.2, NumPy 2.1 |
| **Server** | Flask (bundled with Dash) |

---

## 📈 Key Findings

| Source | Leads | Accept % | Bot % | Score | Verdict |
|--------|-------|----------|-------|-------|---------|
| OrganicSEO | 69 | 76.8% | 0.0% | 89.1 | 🟢 SCALE |
| PolicyBazaar_Direct | 156 | 70.5% | 4.5% | 83.9 | 🟢 SCALE |
| GoogleAds_Search | 133 | 60.9% | 3.8% | 80.0 | 🟢 SCALE |
| MetaAds_Retarget | 101 | 49.5% | 10.9% | 71.7 | 🟡 MONITOR |
| AffiliateNet_IN | 112 | 25.0% | 20.5% | 56.0 | 🔴 CUT |
| src_quality_tier_2 | 129 | 17.1% | 30.2% | 46.8 | 🔴 CUT |

**Bottom line:** Scale the top 3 sources for profitable growth. Cut `src_quality_tier_2` immediately — it has the highest bot rate (30.2%) and lowest acceptance (17.1%), actively damaging carrier relationships.
