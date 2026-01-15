"""
HospiGlobal - Create All Tables Script
========================================
Creates all database tables by executing the SQL schema file.

Usage:
    cd backend
    python -m scripts.create_all_tables
"""

import asyncio
import sys
import os
from pathlib import Path

# Add backend to path for imports
backend_dir = Path(__file__).parent.parent
sys.path.insert(0, str(backend_dir))

from dotenv import load_dotenv
load_dotenv()

from sqlalchemy.ext.asyncio import create_async_engine
from sqlalchemy import text


def get_database_url():
    """Get database URL from environment, convert to async if needed."""
    url = os.getenv("DATABASE_URL")
    if not url:
        raise ValueError("DATABASE_URL not set in environment")
    
    # Convert postgresql:// to postgresql+asyncpg://
    if url.startswith("postgresql://") and "+asyncpg" not in url:
        url = url.replace("postgresql://", "postgresql+asyncpg://")
    
    print(f"📦 Using database: {url.split('@')[1] if '@' in url else url}")
    return url


def load_schema():
    """Load the SQL schema file."""
    schema_path = Path(__file__).parent / "schema.sql"
    if not schema_path.exists():
        raise FileNotFoundError(f"Schema file not found: {schema_path}")
    
    with open(schema_path, "r", encoding="utf-8") as f:
        return f.read()


async def main():
    """Create all database tables."""
    print("=" * 60)
    print("🏗️  HospiGlobal - Create All Tables")
    print("=" * 60)
    
    try:
        url = get_database_url()
        schema_sql = load_schema()
        
        # Create engine with autocommit for DDL statements
        engine = create_async_engine(
            url, 
            echo=False,
            isolation_level="AUTOCOMMIT"
        )
        
        print("\n📋 Loading schema.sql...")
        
        # Split by semicolon but be smarter about it
        # We split on ;\n to avoid splitting inside strings
        raw_statements = schema_sql.split(';\n')
        statements = []
        
        for stmt in raw_statements:
            stmt = stmt.strip()
            # Skip empty statements and comment-only statements
            if not stmt:
                continue
            lines = [l for l in stmt.split('\n') if l.strip() and not l.strip().startswith('--')]
            if not lines:
                continue
            statements.append(stmt)
        
        print(f"   Found {len(statements)} SQL statements")
        
        async with engine.connect() as conn:
            print("\n📋 Executing statements...")
            
            success_count = 0
            error_count = 0
            
            for i, stmt in enumerate(statements):
                try:
                    await conn.execute(text(stmt))
                    success_count += 1
                    
                    # Progress indicator
                    if (i + 1) % 20 == 0:
                        print(f"   ... {i + 1}/{len(statements)} done")
                        
                except Exception as e:
                    error_str = str(e).lower()
                    # Ignore "already exists" and "duplicate" errors
                    if "already exists" in error_str or "duplicate" in error_str:
                        success_count += 1
                    else:
                        error_count += 1
                        # Print actual errors (not expected ones)
                        print(f"   ⚠️ Statement {i+1}: {str(e)[:120]}")
            
            print(f"\n   ✅ {success_count} statements executed successfully")
            if error_count > 0:
                print(f"   ⚠️ {error_count} statements had issues")
        
        await engine.dispose()
        
        print("\n" + "=" * 60)
        print("✅ Database schema created successfully!")
        print("=" * 60)
        print("\n📌 Next step: Run 'python -m scripts.seed_reference_data'")
        
    except Exception as e:
        print(f"\n❌ Error: {e}")
        import traceback
        traceback.print_exc()
        raise


if __name__ == "__main__":
    asyncio.run(main())
