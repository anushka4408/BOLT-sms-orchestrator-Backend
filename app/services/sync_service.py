# app/services/sync_service.py
import json
from datetime import datetime
from app.utils.tz_utils import localize_to_ist

class SFSyncService:
    @staticmethod
    def map_to_sf_payload(log_record, trigger_data, record_data):
        """
        Maps local SMS log data to the Salesforce Custom Object (hffc_SMS_History__c).
        Ensures timestamps are IST-aware for accurate reporting in Salesforce.
        """
        
        # Ensure the timestamp has the correct IST offset (+05:30)
        # Salesforce will read the offset and display it based on the SF User's timezone
        sent_on_ist = localize_to_ist(log_record.created_at).isoformat()

        return {
            # --- Business Identity ---
            "Name__c": record_data.get("Name", f"SYNC-{log_record.id}"), 
            
            # --- Object Metadata ---
            "ObjectType__c": trigger_data.sf_object, 
            "Object_Record_ID__c": log_record.sf_record_id,
            
            # --- Template Info ---
            "SMS_Template__c": trigger_data.template.name if trigger_data.template else "Manual",
            
            # --- SMS Content & Status ---
            "Mobile_Number__c": log_record.phone_number,
            "SMSText__c": log_record.message_body,
            "Sent_Status__c": "Success" if log_record.status == "SENT" else "Failed",
            "Delivery_Status__c": "Undelivered",
            "Message_Type__c": "SMS-Outgoing",
            "Source__c": "System Generated",
            "SenderId__c": record_data.get("SenderId__c", "HFFCIN"),
            
            # --- Technical Links ---
            "Response__c": json.dumps(log_record.gateway_response) if log_record.gateway_response else None,
            "SMS_Sent_On__c": sent_on_ist,
            "External_ID__c": str(log_record.id), 
        }

    @staticmethod
    def push_to_salesforce(sf_client, payload):
        """
        Executes the create call against the hffc_SMS_History__c object.
        Returns: Salesforce Response Dict {success: bool, id: str, errors: list}
        """
        try:
            return sf_client.hffc_SMS_History__c.create(payload)
        except Exception as e:
            # Re-raise to be caught by the orchestrator/retry_worker
            print(f"❌ Salesforce API Error: {str(e)}")
            raise e

    # @staticmethod
    # def push_to_salesforce(sf_client, payload):
    #     """TEMPORARY: Force failure to test Retry Worker"""
    #     raise Exception("SIMULATED_SF_DOWNTIME: Connection refused")


# BEFORE TIMEZONE UPDATE
# # app/services/sync_service.py
# from datetime import datetime, timezone
# import json
# # app/services/sync_service.py

# class SFSyncService:
#     @staticmethod
#     def map_to_sf_payload(log_record, trigger_data, record_data):
#         """
#         log_record: The SMSLog instance
#         trigger_data: The SMSTrigger instance (contains .sf_object and .template)
#         record_data: The raw dictionary from Salesforce SOQL
#         """
#         return {
#             # --- Business Identity ---
#             # Use the Lead/Contact name if available in the SOQL, otherwise fallback to local ID
#             "Name__c": record_data.get("Name", f"SYNC-{log_record.id}"), 
            
#             # --- Object Metadata ---
#             "ObjectType__c": trigger_data.sf_object,  # Fix: Lead/Contact/etc.
#             "Object_Record_ID__c": log_record.sf_record_id,
            
#             # --- Template Info ---
#             # Fix: Pull the name of the template used in our system
#             "SMS_Template__c": trigger_data.template.name if trigger_data.template else "Manual",
            
#             # --- SMS Content & Status ---
#             "Mobile_Number__c": log_record.phone_number,
#             "SMSText__c": log_record.message_body,
#             "Sent_Status__c": "Success" if log_record.status == "SENT" else "Failed",
#             "Delivery_Status__c": "Undelivered",
#             "Message_Type__c": "SMS-Outgoing",
#             "Source__c": "System Generated",
#             "SenderId__c": record_data.get("SenderId__c", "HFFCIN"),
            
#             # --- Technical Links ---
#             "Response__c": json.dumps(log_record.gateway_response),
#             "SMS_Sent_On__c": log_record.created_at.isoformat(),
#             "External_ID__c": str(log_record.id), 
#         }
#     @staticmethod
#     def push_to_salesforce(sf_client, payload):
#         """Executes the create call against the SF Object."""
#         return sf_client.hffc_SMS_History__c.create(payload)
#     # @staticmethod
#     # def push_to_salesforce(sf_client, payload):
#     #     """TEMPORARY: Force failure to test Retry Worker"""
#     #     raise Exception("SIMULATED_SF_DOWNTIME: Connection refused")