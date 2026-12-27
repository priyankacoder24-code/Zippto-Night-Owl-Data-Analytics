# PostgreSQL instructions

1. Create a PostgreSQL database (for example `zippto_night_owl`).
2. Run `01_create_tables.sql` in pgAdmin Query Tool.
3. Import the four raw CSV files into `zippto.raw_orders`, `zippto.stores`, `zippto.rider_hour_cost`, and `zippto.experiment_assignment` respectively. Keep headers enabled.
4. Run `02_clean_and_analyze.sql`.
5. Execute the labelled Q1–Q12 SELECT statements and compare with `outputs/12_business_answers.csv`.

The SQL uses `legacy_pos` as the UTC source and interprets app timestamps as IST, consistent with the source metadata and `Z`-stamped examples. `order_id` is the transaction key; refunds use the `-R` suffix and are attributed to their parent delivered order.
