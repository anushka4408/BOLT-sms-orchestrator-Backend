# test_templates.py

from app.database import SessionLocal
from app.models import SMSTemplate
from app.services.salesforce_service import execute_soql_query
from app.utils.template_engine import render_template

def test_template(template_name: str, soql: str, binding_field: str):
    db = SessionLocal()

    template = db.query(SMSTemplate).filter(SMSTemplate.name == template_name).first()
    if not template:
        print(f"❌ Template not found: {template_name}")
        return

    print(f"\n--- Testing Template: {template_name} ---")
    print("SOQL:", soql)

    records = execute_soql_query(soql)
    print(f"Records fetched: {len(records)}")

    fake_bindings = [
        type("B", (), {"template_variable": "first_name", "sf_field_path": binding_field})
    ]

    for r in records[:]:  # print only first 3
        msg = render_template(template.body, r, fake_bindings)
        print("Phone:", r.get("MobilePhone"))
        print("Rendered:", msg)
        print("-----")

    db.close()

if __name__ == "__main__":
    
    test_template(
        template_name="Lead Welcome (Digital)",
        soql="""
        SELECT Id, Name, MobilePhone, Status, Hidden__c, CreatedBy.Name 
        FROM Lead 
        
        """,
        binding_field="Name"
    )