"""
Lead Source Quality Dashboard
─────────────────────────────
Helps carrier account managers decide which lead sources to scale vs. cut.
Built with Dash + Plotly for interactive analysis.
"""

import pandas as pd
import numpy as np
import plotly.express as px
import plotly.graph_objects as go
from plotly.subplots import make_subplots
from dash import Dash, html, dcc, dash_table, Input, Output, callback
import re
import os

# ─────────────────────── DATA LOADING & CLEANING ───────────────────────

CSV_PATH = os.path.join(os.path.dirname(__file__), "assignment(Sheet1).csv")
df = pd.read_csv(CSV_PATH)

# Parse timestamps
df["timestamp"] = pd.to_datetime(df["timestamp"], format="%d/%m/%y %H:%M", errors="coerce")
df["month"] = df["timestamp"].dt.to_period("M").astype(str)

# ─── Phone validity heuristic ───
# Indian mobile: 10 digits starting with 6-9, not all same digit, not 9876543210
def phone_is_valid(phone):
    s = str(phone).strip()
    if not re.fullmatch(r"[6-9]\d{9}", s):
        return False
    if len(set(s)) == 1:          # all same digit e.g. 9999999999
        return False
    if s == "9876543210":          # placeholder
        return False
    if s == "9000000000":          # placeholder
        return False
    return True

df["phone_valid"] = df["phone_number"].apply(phone_is_valid)

# ─── Bot / fake lead heuristic ───
FAKE_NAMES = {"aaa bbb", "test user", "john doe"}
df["is_fake_name"] = df["lead_name"].str.lower().str.strip().isin(FAKE_NAMES)
df["is_bot"] = (
    (df["form_completion_time_sec"] < 15) |
    df["is_fake_name"]
)

# Derived quality flag
df["quality_lead"] = (
    ~df["is_bot"] &
    df["phone_valid"] &
    df["form_completion_time_sec"].notna() &
    (df["form_completion_time_sec"] >= 15)
)

# Acceptance binary
df["accepted"] = df["carrier_acceptance_status"] == "Accepted"
df["rejected"] = df["carrier_acceptance_status"] == "Rejected"
df["pending"]  = df["carrier_acceptance_status"] == "Pending"

# ─────────────────────── SOURCE-LEVEL AGGREGATION ──────────────────────

def build_source_stats(data):
    stats = data.groupby("source").agg(
        total_leads       = ("lead_id", "count"),
        accepted          = ("accepted", "sum"),
        rejected          = ("rejected", "sum"),
        pending           = ("pending", "sum"),
        quality_leads     = ("quality_lead", "sum"),
        bot_leads         = ("is_bot", "sum"),
        invalid_phones    = ("phone_valid", lambda x: (~x).sum()),
        avg_form_time     = ("form_completion_time_sec", "mean"),
        median_form_time  = ("form_completion_time_sec", "median"),
    ).reset_index()

    stats = stats.copy()
    stats.loc[:, "acceptance_rate"]  = (stats["accepted"] / stats["total_leads"] * 100).round(1)
    stats.loc[:, "quality_rate"]     = (stats["quality_leads"] / stats["total_leads"] * 100).round(1)
    stats.loc[:, "bot_rate"]         = (stats["bot_leads"] / stats["total_leads"] * 100).round(1)
    stats.loc[:, "invalid_phone_rate"] = (stats["invalid_phones"] / stats["total_leads"] * 100).round(1)
    stats.loc[:, "avg_form_time"]    = stats["avg_form_time"].round(1)
    stats.loc[:, "median_form_time"] = stats["median_form_time"].round(1)

    # Composite score (0-100): weights acceptance heavily
    stats.loc[:, "composite_score"] = (
        stats["acceptance_rate"] * 0.45 +
        stats["quality_rate"] * 0.30 +
        (100 - stats["bot_rate"]) * 0.15 +
        (100 - stats["invalid_phone_rate"]) * 0.10
    ).round(1)

    # Recommendation
    def recommend(row):
        if row["composite_score"] >= 65 and row["acceptance_rate"] >= 55:
            return "🟢 SCALE"
        elif row["composite_score"] >= 45 and row["acceptance_rate"] >= 35:
            return "🟡 MONITOR"
        else:
            return "🔴 CUT"
    stats.loc[:, "recommendation"] = stats.apply(recommend, axis=1)

    return stats.sort_values("composite_score", ascending=False)

source_stats = build_source_stats(df)

# ─────────────────────── COLOR PALETTE ─────────────────────────────────

COLORS = {
    "bg":           "#0f0f1a",
    "card":         "#1a1a2e",
    "card_border":  "#2d2d4a",
    "accent":       "#00d4ff",
    "accent2":      "#7c4dff",
    "green":        "#00e676",
    "yellow":       "#ffab00",
    "red":          "#ff5252",
    "text":         "#e0e0e0",
    "text_muted":   "#888",
    "surface":      "#16213e",
}

SOURCE_COLORS = {
    "GoogleAds_Search":    "#4285f4",
    "PolicyBazaar_Direct": "#00c853",
    "MetaAds_Retarget":    "#e040fb",
    "OrganicSEO":          "#ffab00",
    "AffiliateNet_IN":     "#ff6e40",
    "src_quality_tier_2":  "#ff5252",
}

PLOTLY_TEMPLATE = "plotly_dark"

# ─────────────────────── CHART BUILDERS ────────────────────────────────

def make_kpi_cards(data):
    total = len(data)
    acc_rate = data["accepted"].mean() * 100
    quality_rate = data["quality_lead"].mean() * 100
    bot_rate = data["is_bot"].mean() * 100
    avg_form = data["form_completion_time_sec"].mean()

    cards = [
        ("Total Leads",       f"{total:,}",           COLORS["accent"]),
        ("Acceptance Rate",   f"{acc_rate:.1f}%",      COLORS["green"] if acc_rate >= 50 else COLORS["yellow"]),
        ("Quality Lead Rate", f"{quality_rate:.1f}%",  COLORS["green"] if quality_rate >= 60 else COLORS["yellow"]),
        ("Bot / Fake Rate",   f"{bot_rate:.1f}%",      COLORS["red"] if bot_rate >= 20 else COLORS["green"]),
        ("Avg Form Time",     f"{avg_form:.0f}s",      COLORS["accent2"]),
    ]
    return cards


def fig_source_scorecard(stats):
    fig = go.Figure()
    stats_sorted = stats.sort_values("composite_score", ascending=True)
    colors = [SOURCE_COLORS.get(s, "#888") for s in stats_sorted["source"]]

    fig.add_trace(go.Bar(
        y=stats_sorted["source"],
        x=stats_sorted["composite_score"],
        orientation="h",
        marker_color=colors,
        text=stats_sorted["composite_score"].apply(lambda x: f"{x:.0f}"),
        textposition="outside",
        textfont=dict(color="white", size=14),
    ))
    fig.update_layout(
        title=dict(text="Composite Quality Score by Source", font=dict(size=18)),
        template=PLOTLY_TEMPLATE,
        paper_bgcolor=COLORS["card"],
        plot_bgcolor=COLORS["card"],
        xaxis=dict(title="Score (0-100)", range=[0, 105], gridcolor="#2d2d4a"),
        yaxis=dict(title=""),
        height=380,
        margin=dict(l=20, r=30, t=50, b=30),
    )
    return fig


def fig_acceptance_by_source(stats):
    fig = go.Figure()
    stats_sorted = stats.sort_values("acceptance_rate", ascending=True)
    colors = []
    for v in stats_sorted["acceptance_rate"]:
        if v >= 55:
            colors.append(COLORS["green"])
        elif v >= 35:
            colors.append(COLORS["yellow"])
        else:
            colors.append(COLORS["red"])

    fig.add_trace(go.Bar(
        y=stats_sorted["source"],
        x=stats_sorted["acceptance_rate"],
        orientation="h",
        marker_color=colors,
        text=stats_sorted["acceptance_rate"].apply(lambda x: f"{x:.1f}%"),
        textposition="outside",
        textfont=dict(color="white", size=13),
    ))
    fig.update_layout(
        title=dict(text="Carrier Acceptance Rate by Source", font=dict(size=18)),
        template=PLOTLY_TEMPLATE,
        paper_bgcolor=COLORS["card"],
        plot_bgcolor=COLORS["card"],
        xaxis=dict(title="Acceptance %", range=[0, 105], gridcolor="#2d2d4a"),
        yaxis=dict(title=""),
        height=380,
        margin=dict(l=20, r=30, t=50, b=30),
    )
    return fig


def fig_quality_breakdown(stats):
    fig = go.Figure()
    stats_sorted = stats.sort_values("composite_score", ascending=False)
    fig.add_trace(go.Bar(name="Quality Rate %", x=stats_sorted["source"], y=stats_sorted["quality_rate"],
                         marker_color=COLORS["green"], opacity=0.85))
    fig.add_trace(go.Bar(name="Bot Rate %", x=stats_sorted["source"], y=stats_sorted["bot_rate"],
                         marker_color=COLORS["red"], opacity=0.85))
    fig.add_trace(go.Bar(name="Invalid Phone %", x=stats_sorted["source"], y=stats_sorted["invalid_phone_rate"],
                         marker_color=COLORS["yellow"], opacity=0.85))
    fig.update_layout(
        title=dict(text="Lead Quality Breakdown by Source", font=dict(size=18)),
        barmode="group",
        template=PLOTLY_TEMPLATE,
        paper_bgcolor=COLORS["card"],
        plot_bgcolor=COLORS["card"],
        yaxis=dict(title="Percentage %", gridcolor="#2d2d4a"),
        xaxis=dict(title=""),
        height=400,
        margin=dict(l=20, r=20, t=50, b=30),
        legend=dict(orientation="h", y=1.12, x=0.5, xanchor="center"),
    )
    return fig


def fig_form_time_distribution(data):
    valid = data[data["form_completion_time_sec"].notna() & (data["form_completion_time_sec"] > 0)]
    fig = px.box(
        valid, x="source", y="form_completion_time_sec", color="source",
        color_discrete_map=SOURCE_COLORS,
        title="Form Completion Time Distribution",
    )
    fig.add_hline(y=15, line_dash="dash", line_color=COLORS["red"],
                  annotation_text="Bot threshold (15s)", annotation_font_color=COLORS["red"])
    fig.update_layout(
        template=PLOTLY_TEMPLATE,
        paper_bgcolor=COLORS["card"],
        plot_bgcolor=COLORS["card"],
        yaxis=dict(title="Seconds", gridcolor="#2d2d4a"),
        xaxis=dict(title=""),
        showlegend=False,
        height=400,
        margin=dict(l=20, r=20, t=50, b=30),
    )
    return fig


def fig_monthly_trend(data):
    monthly = data.groupby(["month", "source"]).agg(
        acceptance_rate=("accepted", "mean")
    ).reset_index()
    monthly["acceptance_rate"] = (monthly["acceptance_rate"] * 100).round(1)

    fig = px.line(
        monthly, x="month", y="acceptance_rate", color="source",
        color_discrete_map=SOURCE_COLORS,
        markers=True,
        title="Acceptance Rate Trend Over Time",
    )
    fig.update_layout(
        template=PLOTLY_TEMPLATE,
        paper_bgcolor=COLORS["card"],
        plot_bgcolor=COLORS["card"],
        yaxis=dict(title="Acceptance %", gridcolor="#2d2d4a"),
        xaxis=dict(title="Month"),
        height=400,
        margin=dict(l=20, r=20, t=50, b=30),
        legend=dict(orientation="h", y=1.15, x=0.5, xanchor="center"),
    )
    return fig


def fig_volume_vs_quality(stats):
    fig = px.scatter(
        stats, x="total_leads", y="acceptance_rate", size="total_leads",
        color="source", color_discrete_map=SOURCE_COLORS,
        text="source",
        title="Volume vs. Acceptance Rate (Bubble = Lead Count)",
    )
    fig.update_traces(textposition="top center", textfont=dict(size=11))
    fig.add_hline(y=50, line_dash="dot", line_color=COLORS["text_muted"],
                  annotation_text="50% acceptance", annotation_font_color=COLORS["text_muted"])
    fig.update_layout(
        template=PLOTLY_TEMPLATE,
        paper_bgcolor=COLORS["card"],
        plot_bgcolor=COLORS["card"],
        xaxis=dict(title="Total Leads", gridcolor="#2d2d4a"),
        yaxis=dict(title="Acceptance Rate %", gridcolor="#2d2d4a"),
        showlegend=False,
        height=420,
        margin=dict(l=20, r=20, t=50, b=30),
    )
    return fig


def fig_geo_heatmap(data):
    geo = data.groupby(["state", "source"]).agg(
        count=("lead_id", "count"),
        acc_rate=("accepted", "mean"),
    ).reset_index()
    geo["acc_rate"] = (geo["acc_rate"] * 100).round(1)

    fig = px.treemap(
        geo, path=["source", "state"], values="count", color="acc_rate",
        color_continuous_scale=["#ff5252", "#ffab00", "#00e676"],
        range_color=[0, 100],
        title="Geography × Source: Volume & Acceptance",
    )
    fig.update_layout(
        template=PLOTLY_TEMPLATE,
        paper_bgcolor=COLORS["card"],
        height=500,
        margin=dict(l=10, r=10, t=50, b=10),
        coloraxis_colorbar=dict(title="Acc %"),
    )
    return fig


def fig_acceptance_pie(data):
    status_counts = data["carrier_acceptance_status"].value_counts().reset_index()
    status_counts.columns = ["status", "count"]
    color_map = {"Accepted": COLORS["green"], "Rejected": COLORS["red"], "Pending": COLORS["yellow"]}
    fig = px.pie(
        status_counts, names="status", values="count",
        color="status", color_discrete_map=color_map,
        title="Overall Acceptance Distribution",
        hole=0.5,
    )
    fig.update_layout(
        template=PLOTLY_TEMPLATE,
        paper_bgcolor=COLORS["card"],
        height=380,
        margin=dict(l=20, r=20, t=50, b=20),
    )
    return fig


def fig_hour_pattern(data):
    data_copy = data.copy()
    data_copy["hour"] = data_copy["timestamp"].dt.hour
    hourly = data_copy.groupby(["hour", "source"]).agg(
        acc_rate=("accepted", "mean"),
    ).reset_index()
    hourly["acc_rate"] = (hourly["acc_rate"] * 100).round(1)

    fig = px.line(
        hourly, x="hour", y="acc_rate", color="source",
        color_discrete_map=SOURCE_COLORS,
        title="Acceptance Rate by Hour of Day",
        markers=True,
    )
    fig.update_layout(
        template=PLOTLY_TEMPLATE,
        paper_bgcolor=COLORS["card"],
        plot_bgcolor=COLORS["card"],
        xaxis=dict(title="Hour (0-23)", dtick=2, gridcolor="#2d2d4a"),
        yaxis=dict(title="Acceptance %", gridcolor="#2d2d4a"),
        height=400,
        margin=dict(l=20, r=20, t=50, b=30),
        legend=dict(orientation="h", y=1.15, x=0.5, xanchor="center"),
    )
    return fig


# ─────────────────────── DASH APP ──────────────────────────────────────

app = Dash(__name__, title="Lead Source Intelligence Dashboard")
server = app.server

# CSS injection
app.index_string = '''<!DOCTYPE html>
<html>
<head>
    {%metas%}
    <title>{%title%}</title>
    {%favicon%}
    {%css%}
    <link href="https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700;800&display=swap" rel="stylesheet">
    <style>
        * { margin: 0; padding: 0; box-sizing: border-box; }
        body {
            font-family: 'Inter', -apple-system, sans-serif;
            background: ''' + COLORS["bg"] + ''';
            color: ''' + COLORS["text"] + ''';
            min-height: 100vh;
        }
        .kpi-grid {
            display: grid;
            grid-template-columns: repeat(5, 1fr);
            gap: 16px;
            margin-bottom: 24px;
        }
        .kpi-card {
            background: ''' + COLORS["card"] + ''';
            border: 1px solid ''' + COLORS["card_border"] + ''';
            border-radius: 16px;
            padding: 24px 20px;
            text-align: center;
            transition: transform 0.2s ease, box-shadow 0.2s ease;
        }
        .kpi-card:hover {
            transform: translateY(-4px);
            box-shadow: 0 8px 32px rgba(0, 212, 255, 0.15);
        }
        .kpi-label {
            font-size: 12px;
            font-weight: 500;
            text-transform: uppercase;
            letter-spacing: 1.5px;
            color: ''' + COLORS["text_muted"] + ''';
            margin-bottom: 8px;
        }
        .kpi-value {
            font-size: 32px;
            font-weight: 700;
        }
        .chart-card {
            background: ''' + COLORS["card"] + ''';
            border: 1px solid ''' + COLORS["card_border"] + ''';
            border-radius: 16px;
            padding: 8px;
            margin-bottom: 20px;
        }
        .grid-2 {
            display: grid;
            grid-template-columns: 1fr 1fr;
            gap: 20px;
        }
        .grid-3 {
            display: grid;
            grid-template-columns: 1fr 1fr 1fr;
            gap: 20px;
        }
        .header {
            padding: 32px 40px 12px;
            display: flex;
            align-items: center;
            justify-content: space-between;
        }
        .header h1 {
            font-size: 28px;
            font-weight: 800;
            background: linear-gradient(135deg, #00d4ff, #7c4dff);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
            letter-spacing: -0.5px;
        }
        .header-sub {
            font-size: 13px;
            color: ''' + COLORS["text_muted"] + ''';
            font-weight: 400;
        }
        .main-content { padding: 12px 40px 40px; }
        .section-title {
            font-size: 18px;
            font-weight: 700;
            margin: 28px 0 14px 0;
            padding-left: 12px;
            border-left: 3px solid #7c4dff;
            color: #fff;
        }
        .rec-table {
            width: 100%;
            border-collapse: collapse;
            font-size: 14px;
        }
        .rec-table th {
            background: #16213e;
            padding: 12px 16px;
            text-align: left;
            font-weight: 600;
            color: #aaa;
            text-transform: uppercase;
            font-size: 11px;
            letter-spacing: 1px;
            border-bottom: 2px solid #2d2d4a;
        }
        .rec-table td {
            padding: 14px 16px;
            border-bottom: 1px solid #1e1e3a;
            color: #ddd;
        }
        .rec-table tr:hover td {
            background: rgba(0, 212, 255, 0.05);
        }
        .badge-scale {
            background: rgba(0, 230, 118, 0.15);
            color: #00e676;
            padding: 4px 12px;
            border-radius: 20px;
            font-weight: 600;
            font-size: 12px;
        }
        .badge-monitor {
            background: rgba(255, 171, 0, 0.15);
            color: #ffab00;
            padding: 4px 12px;
            border-radius: 20px;
            font-weight: 600;
            font-size: 12px;
        }
        .badge-cut {
            background: rgba(255, 82, 82, 0.15);
            color: #ff5252;
            padding: 4px 12px;
            border-radius: 20px;
            font-weight: 600;
            font-size: 12px;
        }
        .filter-bar {
            display: flex;
            align-items: center;
            gap: 16px;
            margin-bottom: 20px;
            flex-wrap: wrap;
        }
        .filter-bar label {
            font-size: 13px;
            font-weight: 600;
            color: #aaa;
            text-transform: uppercase;
            letter-spacing: 1px;
        }
        .Select-control, .Select-menu-outer {
            background: #16213e !important;
        }
        .insight-box {
            background: linear-gradient(135deg, rgba(124,77,255,0.08), rgba(0,212,255,0.08));
            border: 1px solid #2d2d4a;
            border-radius: 12px;
            padding: 20px 24px;
            margin: 16px 0 24px;
            font-size: 14px;
            line-height: 1.8;
        }
        .insight-box strong { color: #00d4ff; }
        @media (max-width: 1200px) {
            .kpi-grid { grid-template-columns: repeat(3, 1fr); }
            .grid-2 { grid-template-columns: 1fr; }
            .grid-3 { grid-template-columns: 1fr; }
        }
        @media (max-width: 768px) {
            .kpi-grid { grid-template-columns: repeat(2, 1fr); }
            .header { padding: 20px; }
            .main-content { padding: 12px 20px; }
        }
    </style>
</head>
<body>
    {%app_entry%}
    <footer>{%config%}{%scripts%}{%renderer%}</footer>
</body>
</html>'''


def generate_insights(stats):
    best = stats.iloc[0]  # highest composite score
    worst = stats.iloc[-1]
    scale_sources = stats[stats["recommendation"].str.contains("SCALE")]["source"].tolist()
    cut_sources   = stats[stats["recommendation"].str.contains("CUT")]["source"].tolist()

    insights = []
    insights.append(f"<strong>Best performing source:</strong> {best['source']} with a composite score of {best['composite_score']} "
                    f"and {best['acceptance_rate']}% carrier acceptance rate.")
    insights.append(f"<strong>Worst performing source:</strong> {worst['source']} with a composite score of {worst['composite_score']} "
                    f"and {worst['acceptance_rate']}% acceptance.")

    if cut_sources:
        insights.append(f"<strong>Recommended to cut:</strong> {', '.join(cut_sources)} — high bot rates, low acceptance, "
                        f"or invalid phone numbers erode carrier trust.")
    if scale_sources:
        insights.append(f"<strong>Recommended to scale:</strong> {', '.join(scale_sources)} — strong acceptance rates "
                        f"and clean lead quality signal profitable growth potential.")

    # src_quality_tier_2 deep-dive
    sqt2 = stats[stats["source"] == "src_quality_tier_2"]
    if not sqt2.empty:
        sqt2 = sqt2.iloc[0]
        insights.append(f"<strong>⚠ src_quality_tier_2 deep-dive:</strong> {sqt2['bot_rate']}% bot/fake rate, "
                        f"{sqt2['invalid_phone_rate']}% invalid phones, only {sqt2['acceptance_rate']}% acceptance. "
                        f"This source has systemic quality issues and should be paused immediately.")

    return "<br>".join(insights)


ALL_SOURCES = sorted(df["source"].unique().tolist())
ALL_STATES  = sorted(df["state"].dropna().unique().tolist())

app.layout = html.Div([
    # Header
    html.Div([
        html.Div([
            html.H1("Lead Source Intelligence"),
            html.Div("Carrier Account Manager Dashboard — Scale Winners, Cut Losers", className="header-sub"),
        ]),
        html.Div([
            html.Div(f"{len(df)} leads  •  {df['source'].nunique()} sources  •  {df['state'].nunique()} states",
                     style={"fontSize": "13px", "color": COLORS["text_muted"]}),
        ])
    ], className="header"),

    html.Div([
        # Filter bar
        html.Div([
            html.Label("Filter by Source:"),
            dcc.Dropdown(
                id="source-filter",
                options=[{"label": s, "value": s} for s in ALL_SOURCES],
                value=[],
                multi=True,
                placeholder="All Sources",
                style={"minWidth": "300px", "backgroundColor": COLORS["surface"], "color": "#fff"},
            ),
            html.Label("Filter by State:"),
            dcc.Dropdown(
                id="state-filter",
                options=[{"label": s, "value": s} for s in ALL_STATES],
                value=[],
                multi=True,
                placeholder="All States",
                style={"minWidth": "250px", "backgroundColor": COLORS["surface"], "color": "#fff"},
            ),
        ], className="filter-bar"),

        # KPI cards
        html.Div(id="kpi-cards", className="kpi-grid"),

        # AI insights
        html.Div("Executive Insights", className="section-title"),
        html.Div(id="insights-box", className="insight-box"),

        # Recommendation Table
        html.Div("Source Scorecard & Recommendations", className="section-title"),
        html.Div(id="rec-table", className="chart-card", style={"padding": "16px", "overflowX": "auto"}),

        # Row: Composite Score + Acceptance Rate
        html.Div("Source Performance Overview", className="section-title"),
        html.Div([
            html.Div([dcc.Graph(id="chart-score")], className="chart-card"),
            html.Div([dcc.Graph(id="chart-acceptance")], className="chart-card"),
        ], className="grid-2"),

        # Quality Breakdown + Pie
        html.Div("Quality & Acceptance Distribution", className="section-title"),
        html.Div([
            html.Div([dcc.Graph(id="chart-quality")], className="chart-card"),
            html.Div([dcc.Graph(id="chart-pie")], className="chart-card"),
        ], className="grid-2"),

        # Form time + Volume vs Quality
        html.Div("Lead Behavior Analysis", className="section-title"),
        html.Div([
            html.Div([dcc.Graph(id="chart-formtime")], className="chart-card"),
            html.Div([dcc.Graph(id="chart-bubble")], className="chart-card"),
        ], className="grid-2"),

        # Trends
        html.Div("Temporal Patterns", className="section-title"),
        html.Div([
            html.Div([dcc.Graph(id="chart-trend")], className="chart-card"),
            html.Div([dcc.Graph(id="chart-hour")], className="chart-card"),
        ], className="grid-2"),

        # Geo
        html.Div("Geographic Intelligence", className="section-title"),
        html.Div([dcc.Graph(id="chart-geo")], className="chart-card"),

    ], className="main-content"),
])


@callback(
    Output("kpi-cards", "children"),
    Output("insights-box", "children"),
    Output("rec-table", "children"),
    Output("chart-score", "figure"),
    Output("chart-acceptance", "figure"),
    Output("chart-quality", "figure"),
    Output("chart-pie", "figure"),
    Output("chart-formtime", "figure"),
    Output("chart-bubble", "figure"),
    Output("chart-trend", "figure"),
    Output("chart-hour", "figure"),
    Output("chart-geo", "figure"),
    Input("source-filter", "value"),
    Input("state-filter", "value"),
)
def update_dashboard(sources, states):
    filtered = df.copy()
    if sources:
        filtered = filtered[filtered["source"].isin(sources)]
    if states:
        filtered = filtered[filtered["state"].isin(states)]

    stats = build_source_stats(filtered)

    # KPI cards
    kpi_data = make_kpi_cards(filtered)
    kpi_children = [
        html.Div([
            html.Div(label, className="kpi-label"),
            html.Div(value, className="kpi-value", style={"color": color}),
        ], className="kpi-card")
        for label, value, color in kpi_data
    ]

    # Insights
    insights_html = generate_insights(stats) if len(stats) > 0 else "No data for selected filters."
    insights = dcc.Markdown(insights_html, dangerously_allow_html=True, style={"color": COLORS["text"]})

    # Recommendation table
    table_rows = []
    for _, row in stats.iterrows():
        rec = row["recommendation"]
        if "SCALE" in rec:
            badge_class = "badge-scale"
        elif "MONITOR" in rec:
            badge_class = "badge-monitor"
        else:
            badge_class = "badge-cut"

        table_rows.append(html.Tr([
            html.Td(row["source"], style={"fontWeight": "600"}),
            html.Td(f"{row['total_leads']}"),
            html.Td(f"{row['acceptance_rate']}%"),
            html.Td(f"{row['quality_rate']}%"),
            html.Td(f"{row['bot_rate']}%"),
            html.Td(f"{row['invalid_phone_rate']}%"),
            html.Td(f"{row['avg_form_time']}s"),
            html.Td(f"{row['composite_score']}"),
            html.Td(html.Span(rec, className=badge_class)),
        ]))

    rec_table = html.Table([
        html.Thead(html.Tr([
            html.Th("Source"), html.Th("Leads"), html.Th("Accept %"),
            html.Th("Quality %"), html.Th("Bot %"), html.Th("Bad Phone %"),
            html.Th("Avg Time"), html.Th("Score"), html.Th("Action"),
        ])),
        html.Tbody(table_rows),
    ], className="rec-table")

    return (
        kpi_children,
        insights,
        rec_table,
        fig_source_scorecard(stats),
        fig_acceptance_by_source(stats),
        fig_quality_breakdown(stats),
        fig_acceptance_pie(filtered),
        fig_form_time_distribution(filtered),
        fig_volume_vs_quality(stats),
        fig_monthly_trend(filtered),
        fig_hour_pattern(filtered),
        fig_geo_heatmap(filtered),
    )


if __name__ == "__main__":
    print("\n🚀 Lead Source Intelligence Dashboard")
    print("─" * 45)
    print(f"📊 Loaded {len(df)} leads from {df['source'].nunique()} sources")
    print(f"🌐 Open: http://127.0.0.1:8050")
    print("─" * 45 + "\n")
    # app.run(debug=False, port=8050)
    port = int(os.environ.get("PORT", 10000))
    app.run(host="0.0.0.0", port=port, debug=False)
