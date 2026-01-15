import os
from sqlalchemy import create_engine, inspect

# Hardcoded for direct access during analysis
DATABASE_URL = "postgresql://postgres:AacdXhglNmsMIuBjMZrbdgyEanbewfCz@yamabiko.proxy.rlwy.net:11270/railway"

def list_tables():
    # Synchronous SQLAlchemy for inspection
    sync_url = DATABASE_URL.replace("+asyncpg", "")
    
    try:
        engine = create_engine(sync_url)
        inspector = inspect(engine)
        tables = inspector.get_table_names()
        
        print(f"--- Found {len(tables)} tables in the database ---")
        for table in sorted(tables):
            print(table)
            
    except Exception as e:
        print(f"Error connecting to database: {e}")

if __name__ == "__main__":
    list_tables()
