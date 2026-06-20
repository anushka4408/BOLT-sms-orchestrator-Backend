# app/services/salesforce_service.py
import os
import re
from simple_salesforce import Salesforce

# Optimization: Bulk API threshold
BULK_THRESHOLD = 2000 # Set to 2000 for production

def get_sf_client():
    return Salesforce(
        username=os.getenv("SF_USERNAME"),
        password=os.getenv("SF_PASSWORD"),
        security_token=os.getenv("SF_SECURITY_TOKEN", ""),
        consumer_key=os.getenv("SF_CLIENT_ID"),
        consumer_secret=os.getenv("SF_CLIENT_SECRET"),
        domain='test' 
    )

def execute_soql_query(soql: str):
    sf = get_sf_client()
    
    match = re.search(r"FROM\s+(\w+)", soql, re.IGNORECASE)
    sobject = match.group(1) if match else "Lead"
    
    from_index = soql.lower().find("from")
    count_query = f"SELECT count() {soql[from_index:]}"
    total_records = sf.query(count_query)['totalSize']
    
    print(f"📊 Total records found: {total_records}")

    if total_records > BULK_THRESHOLD:
        print(f"🚀 Volume > {BULK_THRESHOLD}: Switching to Bulk API 2.0")
        
        # Use bulk.query without the lazy parameter
        # This returns all results as a single list for Bulk 2.0
        results = sf.bulk.__getattr__(sobject).query(soql)
        
        # Manually chunk the results into batches of 1000 
        # to stay compatible with the Orchestrator's 'for batch in batches' loop
        batch_size = 1000
        print(f"📦 Chunking {len(results)} records into batches of {batch_size}")
        return [results[i:i + batch_size] for i in range(0, len(results), batch_size)]
    
    else:
        print("🔗 Volume low: Using Standard REST API")
        res = sf.query_all(soql)
        return [res.get("records", [])]

# import requests
# import os

# LOGIN_URL = "https://test.salesforce.com/services/oauth2/token"
# API_VERSION = "v58.0"


# def authenticate():
#     payload = {
#         "grant_type": "password",
#         "client_id": os.getenv("SF_CLIENT_ID"),
#         "client_secret": os.getenv("SF_CLIENT_SECRET"),
#         "username": os.getenv("SF_USERNAME"),
#         "password": os.getenv("SF_PASSWORD"),
#     }

#     response = requests.post(LOGIN_URL, data=payload)

#     if response.status_code != 200:
#         raise Exception(f"SF Auth Failed: {response.text}")

#     data = response.json()
#     return data["access_token"], data["instance_url"]


# def execute_soql_query(soql: str):
#     access_token, instance_url = authenticate()

#     headers = {
#         "Authorization": f"Bearer {access_token}",
#         "Content-Type": "application/json",
#     }

#     query_url = f"{instance_url}/services/data/{API_VERSION}/query/"

#     response = requests.get(query_url, headers=headers, params={"q": soql})

#     if response.status_code != 200:
#         raise Exception(f"SOQL Query Failed: {response.text}")

#     return response.json().get("records", [])






















# import requests
# from datetime import datetime, timezone
# from simple_salesforce import Salesforce
# from app.database import SessionLocal
# from app.models import SalesforceToken
# import os

# # Env variables from your Salesforce Connected App
# SF_CLIENT_ID = os.getenv("SF_CLIENT_ID")
# SF_CLIENT_SECRET = os.getenv("SF_CLIENT_SECRET")
# SF_REDIRECT_URI = os.getenv("SF_REDIRECT_URI")

# def refresh_sf_token(db_token: SalesforceToken):
#     """Refreshes the Access Token using the Refresh Token"""
#     url = "https://login.salesforce.com/services/oauth2/token"
#     payload = {
#         'grant_type': 'refresh_token',
#         'client_id': SF_CLIENT_ID,
#         'client_secret': SF_CLIENT_SECRET,
#         'refresh_token': db_token.refresh_token
#     }
    
#     response = requests.post(url, data=payload)
#     if response.status_code != 200:
#         raise Exception(f"Failed to refresh SF token: {response.text}")
    
#     data = response.json()
    
#     # Update the record in DB
#     db_token.access_token = data['access_token']
#     db_token.issued_at = datetime.now(timezone.utc)
#     return db_token

# def get_sf_client():
#     """Returns an authenticated Salesforce client, refreshing if necessary"""
#     db = SessionLocal()
#     try:
#         # Get the first available token (assuming single org for now)
#         db_token = db.query(SalesforceToken).first()
#         if not db_token:
#             raise Exception("No Salesforce credentials found. Please run initial OAuth.")

#         try:
#             # Attempt to connect with current token
#             sf = Salesforce(
#                 instance_url=db_token.instance_url,
#                 session_id=db_token.access_token
#             )
#             # Simple "ping" to verify token
#             sf.limits() 
#             return sf
#         except Exception:
#             # If ping fails, refresh and try again
#             updated_token = refresh_sf_token(db_token)
#             db.add(updated_token)
#             db.commit()
            
#             return Salesforce(
#                 instance_url=updated_token.instance_url,
#                 session_id=updated_token.access_token
#             )
#     finally:
#         db.close()