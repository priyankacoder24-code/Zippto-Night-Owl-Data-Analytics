# Power BI setup

A genuine `.pbix` cannot be authored or validated in this Linux execution environment because Power BI Desktop is a Windows desktop application. This folder contains prepared model inputs, DAX measures, theme JSON, and this build guide.

1. Open Power BI Desktop.
2. Get Data → Text/CSV and import:
   - `data/processed/cleaned_delivered_orders.csv`
   - `outputs/refund_fact.csv`
   - `outputs/contribution_fact.csv`
   - `outputs/night_customer_summary.csv`
   - `outputs/city_net_gmv_ranking.csv`
   - `outputs/city_night_contribution.csv`
   - `outputs/experiment_summary.csv`
3. Rename the tables to `cleaned_delivered_orders`, `refund_fact`, `contribution_fact`, `night_customer_summary`, `city_net_gmv_ranking`, `city_night_contribution`, and `experiment_summary`.
4. Create relationships on city/customer/date where applicable. `contribution_fact` and `experiment_summary` are already aggregated output tables; use them for the corresponding KPI cards and visuals.
5. Import measures from `DAX_Measures.txt`.
6. Import `theme.json` using View → Themes → Browse for themes.
7. Build pages: Executive Overview, Night vs Day, Profitability, Customer Behaviour, Experiment.
8. Publish to Power BI Service if your account permits and use the published report link in the submission.

Do not submit screenshots as if they were a live Power BI report. This environment cannot create or verify a native `.pbix`. The project includes a Streamlit dashboard alternative in `dashboard_app.py` that can be run locally or deployed to Streamlit Community Cloud.
