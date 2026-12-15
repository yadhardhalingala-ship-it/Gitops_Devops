import os
import requests
from requests.auth import HTTPBasicAuth
from dotenv import load_dotenv

load_dotenv(override=True)

username = os.getenv("SN_USERNAME")
password = os.getenv("SN_PASSWORD")

url = "https://dev434244.service-now.com/api/now/table/incident"

request = requests.Request(
    "GET",
    url,
    auth=HTTPBasicAuth(username, password)
)

prepared = request.prepare()

print("Username loaded:", bool(username))
print("Password loaded:", bool(password))
print(
    "Authorization header attached:",
    prepared.headers.get("Authorization", "").startswith("Basic ")
)

session = requests.Session()
response = session.send(prepared, timeout=30, allow_redirects=False)

print("HTTP status:", response.status_code)
print("Response:", response.text[:500])
print("Redirect location:", response.headers.get("Location"))