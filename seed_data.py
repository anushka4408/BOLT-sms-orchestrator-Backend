# from app.database import SessionLocal
# from app.models import (
#     SMSTemplate,
#     SMSTemplateVariable,
#     SMSTrigger,
#     TriggerTemplateBinding,
#     AppUser
# )
# from app.auth import hash_password

# db = SessionLocal()

# print("🌱 Seeding database...")

# # ==========================
# # 1️⃣ Create Admin (if not exists)
# # ==========================
# admin = db.query(AppUser).filter(AppUser.email == "admin@test.com").first()

# if not admin:
#     admin = AppUser(
#         email="admin2@test.com",
#         full_name="Admin2 User",
#         password_hash=hash_password("admin123"),
#         role="ADMIN"
#     )
#     db.add(admin)
#     db.commit()
#     db.refresh(admin)
#     print("✅ Admin created")
# else:
#     print("ℹ Admin already exists")

# # ==========================
# # 2️⃣ Create Templates
# # ==========================

# templates = [
#     {
#         "name": "Deal Closed",
#         "body": "Hi {{name}}, your deal worth ₹{{amount}} is closed successfully."
#     },
#     {
#         "name": "Birthday Wish",
#         "body": "Happy Birthday {{first_name}}! 🎉 Have a great year ahead!"
#     },
#     {
#         "name": "Payment Reminder",
#         "body": "Hello {{full_name}}, your payment of ₹{{amount}} is due on {{due_date}}."
#     }
# ]

# created_templates = []

# for t in templates:
#     existing = db.query(SMSTemplate).filter(SMSTemplate.name == t["name"]).first()
#     if not existing:
#         template = SMSTemplate(
#             name=t["name"],
#             body=t["body"],
#             created_by="SYSTEM"
#         )
#         db.add(template)
#         db.commit()
#         db.refresh(template)
#         created_templates.append(template)
#         print(f"✅ Template created: {t['name']}")
#     else:
#         created_templates.append(existing)
#         print(f"ℹ Template exists: {t['name']}")

# # ==========================
# # 3️⃣ Add Template Variables
# # ==========================

# for template in created_templates:

#     if template.name == "Deal Closed":
#         variables = [
#             ("name", "{{name}}"),
#             ("amount", "{{amount}}")
#         ]

#     elif template.name == "Birthday Wish":
#         variables = [
#             ("first_name", "{{first_name}}")
#         ]

#     elif template.name == "Payment Reminder":
#         variables = [
#             ("full_name", "{{full_name}}"),
#             ("amount", "{{amount}}"),
#             ("due_date", "{{due_date}}")
#         ]
#     else:
#         variables = []

#     for var_name, placeholder in variables:
#         exists = db.query(SMSTemplateVariable).filter(
#             SMSTemplateVariable.template_id == template.id,
#             SMSTemplateVariable.variable_name == var_name
#         ).first()

#         if not exists:
#             db.add(
#                 SMSTemplateVariable(
#                     template_id=template.id,
#                     variable_name=var_name,
#                     placeholder=placeholder
#                 )
#             )

#     db.commit()

# print("✅ Template variables added")

# # ==========================
# # 4️⃣ Create Dummy Triggers
# # ==========================

# for template in created_templates:

#     existing_trigger = db.query(SMSTrigger).filter(
#         SMSTrigger.name == f"{template.name} Trigger"
#     ).first()

#     if not existing_trigger:
#         trigger = SMSTrigger(
#             name=f"{template.name} Trigger",
#             sf_object="Contact",
#             soql="SELECT Id, Phone FROM Contact",
#             phone_field="Phone",
#             template_id=template.id,
#             trigger_type="STATE_BASED",
#             schedule_cron="*/5 * * * *",
#             writeback_enabled=False,
#             created_by=admin.id
#         )
#         db.add(trigger)
#         db.commit()
#         db.refresh(trigger)

#         print(f"✅ Trigger created: {trigger.name}")

# db.close()

# print("🎉 Database seeded successfully!")