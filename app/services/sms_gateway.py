# app/services/sms_gateway.py
import requests
import json

def send_sms(phone: str, message: str, idempotency_key: str = None):
    """
    Mock SMS Gateway using httpbin.
    Echoes back the request to verify idempotency keys and payloads.
    """
    # Using httpbin to simulate a real API endpoint
    url = "https://httpbin.org/post" 
    
    payload = {
        "to": phone,
        "message": message,
        "sender_id": "HFFCIN"
    }
    
    headers = {
        "Authorization": "Bearer MOCK_TOKEN_123",
        "Content-Type": "application/json"
    }
    
    # This is the key part for your resilience logic
    if idempotency_key:
        headers["Idempotency-Key"] = idempotency_key 

    try:
        # We use a timeout to simulate real network conditions
        response = requests.post(url, json=payload, headers=headers, timeout=10)
        
        if response.status_code in [200, 201]:
            resp_json = response.json()
            
            # httpbin returns the headers sent to it in the 'headers' key of the response
            # You can check this in your logs to see if 'Idempotency-Key' was present
            return {
                "status": "SENT",
                "provider": "Mock-HttpBin",
                # We'll use the idempotency key as the provider ID for tracking
                "provider_message_id": idempotency_key or "mock-id",
                "raw_response": resp_json
                # "status": "FAILED", "provider": "Mock", "raw_response": {"error": "Timeout"}
            }
        else:
            return {
                "status": "FAILED", 
                "provider": "Mock-HttpBin",
                "raw_response": {"error": f"HTTP {response.status_code}", "body": response.text}
            }
            
    except Exception as e:
        print(f"    ❌ Mock Gateway Connection Error: {e}")
        return {
            "status": "FAILED",
            "provider": "Mock-HttpBin",
            "raw_response": {"error": str(e)}
        }