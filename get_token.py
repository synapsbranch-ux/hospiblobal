import subprocess
import json

cmd = [
    "aws", "cognito-idp", "admin-initiate-auth",
    "--user-pool-id", "us-east-1_d38ej4HoB",
    "--client-id", "508t143i06obua4qaa8bagfjo4",
    "--auth-flow", "ADMIN_NO_SRP_AUTH",
    "--auth-parameters", "USERNAME=testuser@example.com,PASSWORD=SecurePass123!",
    "--output", "json"
]

try:
    print(f"Running command: {' '.join(cmd)}")
    result = subprocess.run(cmd, capture_output=True, text=True)
    
    if result.returncode != 0:
        print("❌ Error:", result.stderr)
    else:
        # Verify JSON
        data = json.loads(result.stdout)
        with open("token.json", "w", encoding="utf-16") as f: # Match test script encoding expectation
            json.dump(data, f)
        print("✅ Token saved to token.json")
        
except Exception as e:
    print(f"❌ Exception: {e}")
