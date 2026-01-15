import subprocess
import json
import time

def run(cmd):
    print(f"Running: {' '.join(cmd)}")
    res = subprocess.run(cmd, capture_output=True, text=True)
    if res.returncode != 0:
        print(f"Error: {res.stderr}")
    return res

POOL_ID = "us-east-1_d38ej4HoB"
CLIENT_ID = "508t143i06obua4qaa8bagfjo4"
USER = "testuser@example.com"
PASS = "SecurePass123!"

# 1. Create User
run(["aws", "cognito-idp", "admin-create-user", "--user-pool-id", POOL_ID, "--username", USER, "--no-cli-pager"])

# 2. Set Password
run(["aws", "cognito-idp", "admin-set-user-password", "--user-pool-id", POOL_ID, "--username", USER, "--password", PASS, "--permanent", "--no-cli-pager"])

# 3. Get Token
res = run([
    "aws", "cognito-idp", "admin-initiate-auth",
    "--user-pool-id", POOL_ID, 
    "--client-id", CLIENT_ID, 
    "--auth-flow", "ADMIN_NO_SRP_AUTH", 
    "--auth-parameters", f"USERNAME={USER},PASSWORD={PASS}", 
    "--output", "json",
    "--no-cli-pager"
])

if res.returncode == 0:
    data = json.loads(res.stdout)
    with open("token.json", "w", encoding="utf-16") as f:
        json.dump(data, f)
    print("✅ Token saved.")
else:
    print("❌ Failed to get token.")
