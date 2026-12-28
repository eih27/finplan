"""Run Phase 1 end to end:  python -m src.data_processing.pipeline"""
from src.data_processing import build_database, clean, extract

if __name__ == "__main__":
    raw = extract.extract()
    print(f"Raw rows: {len(raw):,}")
    classified = clean.run(raw)
    print(f"Included: {classified['is_included'].sum():,}  Excluded (logged): {(~classified['is_included']).sum():,}")
    build_database.build(raw)
    print("Database ready.")
