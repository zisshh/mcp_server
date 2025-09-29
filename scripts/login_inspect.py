import os
import sys
import asyncio

# Add parent directory to Python path to import college_deadlines_server
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from college_deadlines_server import automated_login

async def main():
    username = os.getenv("VTOP_USERNAME", "")
    password = os.getenv("VTOP_PASSWORD", "")
    base_url = os.getenv("VTOP_BASE_URL", "https://vtop.vit.ac.in")

    if not username or not password:
        print("Missing VTOP_USERNAME or VTOP_PASSWORD in environment.")
        return

    ok, msg = await automated_login(username, password, base_url)
    print(msg)

if __name__ == "__main__":
    asyncio.run(main())