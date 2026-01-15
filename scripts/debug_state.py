import asyncio
import sys
import os

# Add project root to path
sys.path.append(os.getcwd())

from app.main import app
from app.core.database import db_manager
from starlette.middleware.cors import CORSMiddleware
from sqlalchemy import text

async def debug_system():
    print("=== MIDDLEWARE STACK INSPECTION ===")
    # FastAPI/Starlette stores middleware in app.user_middleware
    # Expected: TenantMiddleware (Inner), CORSMiddleware (Outer)
    # Note: user_middleware is a list of Middleware objects. 
    # The list order in user_middleware corresponds to the order they are added.
    # The LAST added is at the END of the list.
    # Execution order is REVERSE of list order.
    
    for i, mw in enumerate(app.user_middleware):
        print(f"[{i}] {mw.cls.__name__}")
        if mw.cls.__name__ == "CORSMiddleware":
            print(f"    - Allow Origins: {mw.options.get('allow_origins')}")
            print(f"    - Allow Credentials: {mw.options.get('allow_credentials')}")
            
    print("\n=== DATABASE CONNECTION TEST ===")
    try:
        from app.core.config import settings
        print(f"Connecting to: {settings.DATABASE_URL.split('@')[1]}") # Mask password
        
        db_manager.init(settings.DATABASE_URL)
        async with db_manager.get_session() as session:
            result = await session.execute(text("SELECT 1"))
            val = result.scalar()
            print(f"✅ DB Connection Successful! Result: {val}")
            
    except Exception as e:
        print(f"❌ DB Connection Failed: {e}")
        import traceback
        traceback.print_exc()

if __name__ == "__main__":
    asyncio.run(debug_system())
