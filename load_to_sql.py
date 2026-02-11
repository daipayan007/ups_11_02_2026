import pandas as pd
from sqlalchemy import create_engine

# Load CSV
df = pd.read_csv("load.csv")

# Create a clean numeric version of CarrierRate
if "CarrierRate" in df.columns:
    df["CarrierRate_CLEAN"] = (
        df["CarrierRate"]
        .astype(str)
        .str.replace("USD", "", regex=False)
        .str.replace("$", "", regex=False)
        .str.replace(",", "", regex=False)
        .str.strip()
    )

    df["CarrierRate_CLEAN"] = pd.to_numeric(
        df["CarrierRate_CLEAN"],
        errors="coerce"   # if bad value → becomes NaN
    )

# Create SQLite DB
engine = create_engine("sqlite:///mydatabase.db")

# Save table
df.to_sql("load_data", engine, if_exists="replace", index=False)

print("✅ Database recreated with clean numeric column.")
