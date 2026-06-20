# # # # # app/utils/template_engine.py

def render_template(template_body: str, record: dict, bindings: list):
    """
    Replaces {{variable}} placeholders with Salesforce data.
    Supports nested field paths like 'CreatedBy.Name'.
    Fails fast with a clear error if SOQL is missing required fields.
    """
    message = template_body

    for binding in bindings:
        variable = binding.template_variable
        sf_field_path = binding.sf_field_path

        parts = sf_field_path.split(".")
        value = record

        for part in parts:
            if isinstance(value, dict) and part in value:
                value = value.get(part)
            else:
                raise Exception(
                    f"Missing field '{sf_field_path}' in Salesforce record. "
                    f"Ensure it is included in SOQL SELECT."
                )

        placeholder = f"{{{{{variable}}}}}"
        message = message.replace(placeholder, str(value if value is not None else ""))

    return message



# # # # # def render_template(template_body: str, record: dict, bindings: list):
# # # # #     """
# # # # #     Renders a template by replacing placeholders with SF data.
# # # # #     Handles nested fields like 'Owner.Name' or 'Account.Industry'.
# # # # #     """
# # # # #     message = template_body

# # # # #     for binding in bindings:
# # # # #         variable = binding.template_variable
# # # # #         sf_field_path = binding.sf_field_path  # e.g., "Account.Name"

# # # # #         # Logic to traverse nested dictionary for relationship fields
# # # # #         parts = sf_field_path.split('.')
# # # # #         value = record
# # # # #         for part in parts:
# # # # #             if isinstance(value, dict):
# # # # #                 value = value.get(part, "")
# # # # #             else:
# # # # #                 value = ""
# # # # #                 break
        
# # # # #         # Replace {{variable}} with the value
# # # # #         message = message.replace(f"{{{{{variable}}}}}", str(value if value is not None else ""))

# # # # #     return message
# # # # # app/utils/template_engine.py

# # # # def render_template(template_body: str, record: dict, bindings: list):
# # # #     message = template_body

# # # #     for binding in bindings:
# # # #         variable = binding.template_variable
# # # #         sf_field_path = binding.sf_field_path

# # # #         parts = sf_field_path.split('.')
# # # #         value = record
# # # #         for part in parts:
# # # #             if isinstance(value, dict) and part in value:
# # # #                 value = value.get(part)
# # # #             else:
# # # #                 raise Exception(f"Missing field '{sf_field_path}' in Salesforce record: {record}")

# # # #         message = message.replace(f"{{{{{variable}}}}}", str(value if value is not None else ""))

# # # #     return message

# # # def render_template(template_body: str, record: dict, bindings: list):
# # #     message = template_body

# # #     for binding in bindings:
# # #         variable = binding.template_variable
# # #         sf_field_path = binding.sf_field_path

# # #         parts = sf_field_path.split(".")
# # #         value = record

# # #         for part in parts:
# # #             if isinstance(value, dict) and part in value:
# # #                 value = value.get(part)
# # #             else:
# # #                 raise Exception(
# # #                     f"Missing field '{sf_field_path}' in Salesforce record. "
# # #                     f"Ensure it is included in SOQL SELECT."
# # #                 )

# # #         message = message.replace(f"{{{{{variable}}}}}", str(value or ""))

# # #     return message

# # from fastapi import APIRouter, Depends, HTTPException, status
# # from sqlalchemy.orm import Session
# # from datetime import datetime, timezone
# # from croniter import croniter

# # from app.database import get_db
# # from app.services.salesforce_service import execute_soql_query
# # from app.utils.template_engine import render_template
# # from app.models import (
# #     SMSTrigger, SMSTriggerRun, SMSLog, 
# #     TriggerTemplateBinding, SMSTemplate
# # )
# # from app.schemas import (
# #     TriggerCreate, TriggerResponse, 
# #     TriggerRunResponse, SMSLogResponse
# # )
# # from app.auth import require_admin
# # from app.workers.orchestrator import process_trigger

# # router = APIRouter(prefix="/triggers", tags=["Triggers"])

# # @router.post("/", response_model=TriggerResponse)
# # def create_trigger(
# #     request: TriggerCreate,
# #     db: Session = Depends(get_db),
# #     current_user=Depends(require_admin)
# # ):
# #     # 1. Fetch Template
# #     template = db.query(SMSTemplate).filter(SMSTemplate.id == request.template_id).first()
# #     if not template:
# #         raise HTTPException(status_code=404, detail="Template not found")

# #     # 2. Validate template variables vs bindings
# #     template_vars = {v.variable_name for v in template.variables}
# #     binding_vars = {b.template_variable for b in request.bindings}
# #     if template_vars != binding_vars:
# #         raise HTTPException(
# #             status_code=400,
# #             detail=f"Mapping mismatch. Template expects {template_vars}, got {binding_vars}"
# #         )

# #     # 3. Validate SOQL contains all required fields (case-insensitive check)
# #     soql_upper = request.soql.upper()
# #     if request.phone_field.upper() not in soql_upper:
# #         raise HTTPException(status_code=400, detail=f"Phone field '{request.phone_field}' must be in SOQL SELECT")

# #     for b in request.bindings:
# #         # Check base field (e.g., if 'CreatedBy.Name', check for 'CreatedBy' in SOQL)
# #         base_field = b.sf_field_path.split(".")[0].upper()
# #         if base_field not in soql_upper:
# #             raise HTTPException(status_code=400, detail=f"Mapped field '{b.sf_field_path}' must be in SOQL SELECT")

# #     # 4. Validate Cron & Set Initial Next Run
# #     try:
# #         cron = croniter(request.schedule_cron, datetime.now(timezone.utc))
# #         next_run = cron.get_next(datetime)
# #     except Exception:
# #         raise HTTPException(status_code=400, detail="Invalid cron expression")

# #     # 5. Atomic DB Insertion
# #     try:
# #         trigger = SMSTrigger(
# #             **request.dict(exclude={"bindings"}),
# #             created_by=current_user.id,
# #             next_run_at=next_run
# #         )
# #         db.add(trigger)
# #         db.flush() # Secure ID

# #         for b in request.bindings:
# #             db.add(TriggerTemplateBinding(trigger_id=trigger.id, **b.dict()))

# #         db.commit()
# #         db.refresh(trigger)
# #         return trigger
# #     except Exception as e:
# #         db.rollback()
# #         raise HTTPException(status_code=500, detail=str(e))

# # @router.post("/{trigger_id}/test-run")
# # def test_run_trigger(trigger_id: int, db: Session = Depends(get_db), current_user=Depends(require_admin)):
# #     trigger = db.query(SMSTrigger).filter(SMSTrigger.id == trigger_id).first()
# #     if not trigger:
# #         raise HTTPException(status_code=404, detail="Trigger not found")

# #     records = execute_soql_query(trigger.soql)
# #     preview = []

# #     for r in records[:5]:
# #         try:
# #             rendered = render_template(trigger.template.body, r, trigger.bindings)
# #             preview.append({
# #                 "sf_id": r.get("Id"),
# #                 "phone": r.get(trigger.phone_field),
# #                 "rendered_message": rendered
# #             })
# #         except Exception as e:
# #             preview.append({"sf_id": r.get("Id"), "error": str(e)})

# #     return {"records_fetched": len(records), "preview": preview}

# def render_template(template_body: str, record: dict, bindings: list):
#     """
#     Replaces {{variable}} placeholders with Salesforce data.
#     Supports nested field paths (e.g., 'CreatedBy.FirstName').
#     """
#     message = template_body

#     for binding in bindings:
#         variable = binding.template_variable
#         sf_field_path = binding.sf_field_path

#         # Traverse nested dictionary for relationship fields
#         parts = sf_field_path.split(".")
#         value = record

#         try:
#             for part in parts:
#                 if isinstance(value, dict) and part in value:
#                     value = value.get(part)
#                 else:
#                     # Explicit error if the field wasn't included in the SOQL query
#                     raise KeyError(f"Field '{sf_field_path}' missing in SF record. Check SOQL SELECT.")
            
#             # Stringify the value; default to empty string if None
#             placeholder = f"{{{{{variable}}}}}"
#             message = message.replace(placeholder, str(value if value is not None else ""))
            
#         except Exception as e:
#             raise Exception(f"Template Rendering Error: {str(e)}")

#     return message