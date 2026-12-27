# Zippto Night Owl Interactive Dashboard

A ready-to-run Streamlit dashboard prepared from the project's consolidated analysis findings.

## Run locally
1. Install Python 3.10 or newer.
2. Open a terminal in this folder.
3. Run: `pip install -r requirements.txt`
4. Run: `streamlit run dashboard_app.py`

## Data files
For detailed city, customer, refund and experiment tables, keep the project's CSV outputs in the same folder as the app or under `outputs/`:
- `city_net_gmv_ranking.csv`
- `city_night_contribution.csv`
- `night_customer_summary.csv`
- `refund_fact.csv`
- `experiment_summary.csv`

The app also displays the project's consolidated headline findings if detailed CSVs are not present.

## Important
This is a Streamlit dashboard, not a native Power BI `.pbix` file. It can be deployed using Streamlit Community Cloud and the public GitHub repository.
