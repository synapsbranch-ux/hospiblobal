import requests
url = 'http://localhost:8000/auth/me'
headers = {'Origin': 'http://localhost:5173'}
try:
    r = requests.get(url, headers=headers, timeout=5)
    print('Status:', r.status_code)
    print('Access-Control-Allow-Origin:', r.headers.get('Access-Control-Allow-Origin'))
    print('Body:', r.text[:200])
except Exception as e:
    print('Error:', e)
