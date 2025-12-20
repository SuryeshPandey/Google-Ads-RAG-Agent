import psycopg2
import json
from decimal import Decimal

# -----------------------------
# DB CONNECTION
# -----------------------------
def get_conn():
    return psycopg2.connect(
        host="localhost",
        database="google_ads_data",
        user="postgres",
        password="your_password"
    )

# -----------------------------
# FLOAT COMPARISON
# -----------------------------
def almost_equal(a, b, tol=1e-6):
    if a is None and b is None:
        return True
    if a is None or b is None:
        return False
    return abs(float(a) - float(b)) <= tol

# -----------------------------
# RUN SQL & FETCH ONE ROW
# -----------------------------
def run_sql(sql, params=None):
    conn = get_conn()
    cur = conn.cursor()
    cur.execute(sql, params or [])
    row = cur.fetchone()
    cur.close()
    conn.close()
    return row


# ============================================================
# VALIDATION FUNCTIONS
# ============================================================

def validate_account_summary(facts, client, start, end):
    print("\n🔍 VALIDATING ACCOUNT SUMMARY")

    sql = """
    SELECT 
        SUM(impressions),
        SUM(clicks),
        SUM(cost),
        SUM(conversions),
        SUM(conversion_value)
    FROM google_ads_campaign_performance
    WHERE client_name = %s AND date BETWEEN %s AND %s;
    """

    db = run_sql(sql, [client, start, end])

    metrics = [
        ("impressions", db[0], facts["impressions"]),
        ("clicks", db[1], facts["clicks"]),
        ("spend", db[2], facts["spend"]),
        ("conversions", db[3], facts["conversions"]),
        ("revenue", db[4], facts["revenue"]),
    ]

    all_ok = True

    for name, db_val, fact_val in metrics:
        if almost_equal(db_val, fact_val):
            print(f"✓ {name} matches ({fact_val} vs {db_val})")
        else:
            print(f"❌ {name} MISMATCH ({fact_val} vs {db_val})")
            all_ok = False

    return all_ok


# ============================================================
# MASTER VALIDATOR API
# ============================================================

def validate_facts_json(facts_json, client, start_date, end_date):
    """
    This function will be called before the LLM writes the narrative.
    If validation fails → block LLM output.
    """

    print("\n==============================")
    print("  FACTS JSON VALIDATION START ")
    print("==============================\n")

    acct_ok = validate_account_summary(
        facts_json["account_summary"], client, start_date, end_date
    )

    # TODO next steps:
    # validate_campaign_summary()
    # validate_product_summary()
    # validate_asset_groups()
    # validate_network_summary()
    # validate_creative_summary()
    # validate_auction_summary()

    print("\n==============================")
    print("   VALIDATION COMPLETED       ")
    print("==============================")

    return acct_ok
