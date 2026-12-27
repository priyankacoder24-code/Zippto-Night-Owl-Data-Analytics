"""
Zippto Night Owl reproducible analysis pipeline.
Run from repository root: python src/analysis_pipeline.py
Requires pandas, numpy, matplotlib, openpyxl.
"""
from pathlib import Path
import json
import pandas as pd
import numpy as np
import matplotlib.pyplot as plt

ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
OUT = ROOT / "data" / "processed"
REPORTS = ROOT / "outputs"
CHARTS = ROOT / "visualizations"
for p in (OUT, REPORTS, CHARTS): p.mkdir(parents=True, exist_ok=True)

orders = pd.read_csv(RAW / "orders.csv")
stores = pd.read_csv(RAW / "stores.csv")
assign = pd.read_csv(RAW / "experiment_assignment.csv")
rider_costs = pd.read_csv(RAW / "cost_rider_by_hour.csv").set_index("hour")["rider_cost_per_order"]
costs = json.loads((RAW / "cost_sheet.json").read_text(encoding="utf-8"))

# The legacy_pos source is UTC (Z suffix / source metadata); app timestamps are IST.
orders["created_ist"] = pd.NaT
utc_mask = orders["source_system"].eq("legacy_pos")
orders.loc[utc_mask, "created_ist"] = (
    pd.to_datetime(orders.loc[utc_mask, "created_at"], utc=True)
      .dt.tz_convert("Asia/Kolkata").dt.tz_localize(None)
)
orders.loc[~utc_mask, "created_ist"] = pd.to_datetime(
    orders.loc[~utc_mask, "created_at"], errors="coerce"
)

# Store dimension is the canonical source for city spelling.
store_city = stores.set_index("store_id")["city"].to_dict()
orders["city"] = orders["store_id"].map(store_city).fillna(
    orders["city"].astype(str).str.strip().str.title()
)

raw_rows = len(orders)
# Exact duplicate rows are measured on the untouched raw CSV, before city normalization.
exact_duplicate_rows = int(pd.read_csv(RAW / "orders.csv").duplicated().sum())
# order_id is the transaction key; keep one row per order after timestamp normalization.
orders = orders.sort_values(["order_id", "source_system"]).drop_duplicates("order_id", keep="first")
duplicate_rows_removed = raw_rows - len(orders)
orders = orders.loc[~orders["is_test"].astype(bool)].copy()
orders["hour_ist"] = orders["created_ist"].dt.hour
orders["order_date_ist"] = orders["created_ist"].dt.strftime("%Y-%m-%d")
orders["period"] = np.where(orders["hour_ist"].between(0, 3), "Night", "Day")

delivered = orders.loc[orders["status"].eq("DELIVERED")].copy()
refunds = orders.loc[orders["status"].eq("REFUNDED")].copy()
refunds["parent_order_id"] = refunds["order_id"].str.replace(r"-R$", "", regex=True)
parents = delivered.set_index("order_id")[["created_ist", "city", "customer_id", "store_id"]]
refunds = refunds.join(parents, on="parent_order_id", rsuffix="_parent")
if refunds["created_ist_parent"].isna().any():
    raise ValueError("Some refund rows do not map to a delivered parent order.")
refunds["period_parent"] = np.where(
    refunds["created_ist_parent"].dt.hour.between(0, 3), "Night", "Day"
)

launch = pd.Timestamp("2026-09-28 00:00:00")
since = delivered.loc[delivered["created_ist"].ge(launch)].copy()
since["period"] = np.where(since["created_ist"].dt.hour.between(0, 3), "Night", "Day")
refund_since = refunds.loc[refunds["created_ist_parent"].ge(launch)].copy()
refund_since["period"] = refund_since["period_parent"]

# Q1
q1 = len(delivered)
# Q2: refund rows have negative GMV; attribute refunds to the original order's city and period.
city_gmv = since.groupby("city")["gmv"].sum().rename("delivered_gmv")
city_refunds = refund_since.groupby("city_parent")["gmv"].sum().rename("refund_gmv_negative")
city_net = pd.concat([city_gmv, city_refunds], axis=1).fillna(0)
city_net["net_gmv"] = city_net["delivered_gmv"] + city_net["refund_gmv_negative"]
city_net = city_net.sort_values("net_gmv", ascending=False)
# Q3-Q5
since["hour"] = since["created_ist"].dt.hour
since["on_time"] = since["delivered_minutes"].le(since["promised_minutes"])
since["rider_cost"] = since["hour"].map(rider_costs)
since["net_revenue_before_refunds"] = costs["gross_margin_on_goods"] * (
    since["gmv"] - since["discount"]
) + since["delivery_fee"]
since["packaging_cost"] = costs["packaging_cost_per_order"]
volume = since.groupby("period").agg(orders=("order_id", "nunique"), gmv=("gmv", "sum"))
volume["aov"] = volume["gmv"] / volume["orders"]
on_time = since.groupby("period")["on_time"].mean() * 100
night = since.loc[since["period"].eq("Night")].copy()
day = since.loc[since["period"].eq("Day")].copy()
night_share = len(night) / len(since) * 100
# Q6: Refunds reduce the goods-margin component; delivery fee is not refunded in refund rows.
refund_gmv_by_period = refund_since.groupby("period")["gmv"].sum()  # negative values
night_refund_abs = abs(refund_gmv_by_period.get("Night", 0))
day_refund_abs = abs(refund_gmv_by_period.get("Day", 0))
last_night_date = since["created_ist"].max().normalize()
night_dates = len(pd.date_range(launch, last_night_date, freq="D"))
night_stores = stores.loc[stores["night_enabled"].astype(bool)].copy()
store_night_cost = (
    len(night_stores) * night_dates *
    costs["night_store_cost_per_store_per_night_inr"]
)
night_contribution_total = (
    (night["net_revenue_before_refunds"] - night["rider_cost"] - night["packaging_cost"]).sum()
    - store_night_cost
)
day_contribution_total = (
    (day["net_revenue_before_refunds"] - day["rider_cost"] - day["packaging_cost"]).sum()
)
night_cm = night_contribution_total / len(night)
day_cm = day_contribution_total / len(day)
# Q7 city allocation includes every enabled store-night in each city, including no-order nights.
city_night = night.groupby("city").agg(
    orders=("order_id", "nunique"),
    net_revenue=("net_revenue_before_refunds", "sum"),
    rider_cost=("rider_cost", "sum"),
    packaging_cost=("packaging_cost", "sum")
)
stores_per_city = night_stores.groupby("city").size()
city_night["store_cost"] = city_night.index.map(stores_per_city).fillna(0) * night_dates * costs["night_store_cost_per_store_per_night_inr"]
night_refunds_city = (
    refund_since.loc[refund_since["period"].eq("Night")]
    .groupby("city_parent")["gmv"].sum().abs()
)
city_night["refund_gmv"] = city_night.index.map(night_refunds_city).fillna(0)
city_night["contribution_per_order"] = (
    city_night["net_revenue"] - city_night["rider_cost"] -
    city_night["packaging_cost"] - city_night["store_cost"]
) / city_night["orders"]
# Q8
night_customer_orders = night.groupby("customer_id")["order_id"].nunique()
repeat_rate = night_customer_orders.ge(2).sum() / night_customer_orders.ge(1).sum() * 100
# Q9
refund_rate = (
    refund_since.assign(refunded_gmv=refund_since["gmv"].abs())
    .groupby("period")["refunded_gmv"].sum()
    / since.groupby("period")["gmv"].sum() * 100
)
# Q10-11
q10 = duplicate_rows_removed
q11 = int(utc_mask.sum())
# Q12: all assigned users are denominator, including users with zero night orders.
night_orders_customer = night.groupby("customer_id").size().rename("night_orders")
experiment = assign.merge(night_orders_customer, on="customer_id", how="left")
experiment["night_orders"] = experiment["night_orders"].fillna(0)
experiment_summary = experiment.groupby("experiment_group").agg(
    assigned_users=("customer_id", "nunique"), night_orders=("night_orders", "sum")
)
experiment_summary["orders_per_user"] = experiment_summary["night_orders"] / experiment_summary["assigned_users"]
lift = (
    experiment_summary.loc["free_delivery", "orders_per_user"] /
    experiment_summary.loc["control", "orders_per_user"] - 1
) * 100

answers = [
    (1, "Delivered orders after cleaning", q1, "COUNT delivered rows after de-duplication and test exclusion"),
    (2, "Net GMV by city (INR)", city_net["net_gmv"].to_dict(), "Delivered GMV plus linked negative refund GMV by original-order city"),
    (3, "Night order share (%)", night_share, "Night delivered orders / all delivered orders since launch * 100"),
    (4, "Night AOV (INR)", volume.loc["Night", "aov"], "Night delivered GMV / night delivered orders"),
    (4, "Day AOV (INR)", volume.loc["Day", "aov"], "Day delivered GMV / day delivered orders"),
    (5, "Night on-time (%)", on_time["Night"], "Delivered within promised minutes / night delivered orders * 100"),
    (5, "Day on-time (%)", on_time["Day"], "Delivered within promised minutes / day delivered orders * 100"),
    (6, "Night contribution margin/order (INR)", night_cm, "Official net revenue (22% × (GMV − discount) + delivery fee) - rider - packaging - all eligible store-night costs"),
    (6, "Day contribution margin/order (INR)", day_cm, "Official net revenue (22% × (GMV − discount) + delivery fee) - rider - packaging"),
    (7, "Most negative night contribution city", city_night["contribution_per_order"].idxmin(), "City with lowest city-level night contribution per order"),
    (8, "Night repeat rate (%)", repeat_rate, "Customers with 2+ night orders / customers with at least 1 night order * 100"),
    (9, "Night refund rate (%)", refund_rate["Night"], "Absolute linked refund GMV / delivered GMV * 100"),
    (9, "Day refund rate (%)", refund_rate["Day"], "Absolute linked refund GMV / delivered GMV * 100"),
    (10, "Duplicate order rows removed", q10, "Raw row count minus unique order_id count"),
    (11, "Raw UTC timestamp rows", q11, "Rows where source_system is legacy_pos"),
    (12, "Night orders/user: free delivery", experiment_summary.loc["free_delivery", "orders_per_user"], "Night orders / all assigned users in free_delivery group"),
    (12, "Night orders/user: control", experiment_summary.loc["control", "orders_per_user"], "Night orders / all assigned users in control group"),
    (12, "Experiment lift (%)", lift, "((free orders/user)/(control orders/user)-1)*100"),
]
answer_df = pd.DataFrame(answers, columns=["Question", "Metric", "Answer", "Calculation"])
# outputs
delivered.to_csv(OUT / "cleaned_delivered_orders.csv", index=False)
orders.to_csv(OUT / "cleaned_orders.csv", index=False)
refunds.to_csv(OUT / "cleaned_refunds_linked.csv", index=False)
since.to_csv(OUT / "delivered_orders_since_launch.csv", index=False)
answer_df.to_csv(REPORTS / "12_business_answers.csv", index=False)
answer_df.to_excel(REPORTS / "12_business_answers.xlsx", index=False)
city_net.reset_index().to_csv(REPORTS / "city_net_gmv_ranking.csv", index=False)
city_night.reset_index().to_csv(REPORTS / "city_night_contribution.csv", index=False)
experiment_summary.reset_index().to_csv(REPORTS / "experiment_summary.csv", index=False)
cleaning = pd.DataFrame([
    ["Raw order rows", raw_rows], ["Unique order IDs", raw_rows-q10],
    ["Duplicate rows removed", q10], ["Exact duplicate rows in raw file", exact_duplicate_rows],
    ["Test rows excluded", int(pd.read_csv(RAW / "orders.csv")["is_test"].sum())],
    ["Delivered rows retained", len(delivered)], ["Refund rows retained", len(refunds)],
    ["UTC-stamped raw rows", q11], ["Unmatched refund parents", int(refunds["created_ist_parent"].isna().sum())]
], columns=["Check", "Count"])
cleaning.to_csv(REPORTS / "cleaning_summary.csv", index=False)
print(answer_df.to_string(index=False))
