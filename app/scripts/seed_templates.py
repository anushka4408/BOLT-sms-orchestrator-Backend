# # app/scripts/seed_templates.py
# app/scripts/seed_templates.py
# NEW TEMPLATES(27/02/2026)
from sqlalchemy.orm import Session
from app.database import SessionLocal
from app.models import SMSTemplate, SMSTemplateVariable

def seed_templates():
    db: Session = SessionLocal()

    templates = [
        {
            "name": "Digital Welcome SMS",
            "body": "Dear {{first_name}}, Thank you for choosing HomeFirst. We will get back to you shortly or you can reach out to us on 08880649911 - HomeFirst",
            "vars": ["first_name"]
        },
        {
            "name": "Non-Digital Welcome SMS",
            "body": "Dear {{first_name}}, Thank you for choosing HomeFirst. We will get back to you shortly. – HomeFirst",
            "vars": ["first_name"]
        },
        {
            "name": "Follow-up SMS",
            "body": "Dear {{first_name}}, Thank you for choosing HomeFirst. We tried reaching you. Please contact us on 180030008425 - HomeFirst. www.bit.ly/2lSktsj",
            "vars": ["first_name"]
        },
        {
            "name": "Regret SMS",
            "body": "Dear {{first_name}}, Apologies that we are unable to proceed with your loan application - HomeFirst.",
            "vars": ["first_name"]
        },
        {
            "name": "Bureau Consent SMS",
            "body": "Dear {{first_name}}, Greetings from Home First Finance. This is to inform you that, in order to process your home loan inquiry, HomeFirst shall obtain your credit score to assess your creditworthiness. Additionally, we will validate your KYC, income-related documents, and banking information to authenticate the provided documents. If you prefer that we do not obtain your credit score, please contact us at +91-8880549911. If we do not receive any communication from you, we will consider it as your deemed consent. HomeFirst",
            "vars": ["first_name"]
        },
        {
            "name": "Birthday SMS",
            "body": "Dear {{first_name}}, HomeFirst wishes you a very Happy Birthday today! May you have a great year and a wonderful life ahead! Enjoy your day! HomeFirst.",
            "vars": ["first_name"]
        },
        {
            "name": "Perfios Bank Statement SMS",
            "body": "Greetings and thank you for giving us a chance to serve you better. {{perfois_url}} Please click the link and authorize us to fetch the bank account statement for you. HomeFirst",
            "vars": ["perfois_url"]
        }
    ]

    try:
        for t in templates:
            existing = db.query(SMSTemplate).filter(SMSTemplate.name == t["name"]).first()
            if existing:
                print(f"Skip: {t['name']} already exists.")
                continue

            template = SMSTemplate(
                name=t["name"],
                body=t["body"],
                is_approved=True,
                created_by="SYSTEM_SEED"
            )
            db.add(template)
            db.flush()  # To get the template.id

            for var in t["vars"]:
                variable = SMSTemplateVariable(
                    template_id=template.id,
                    variable_name=var,
                    placeholder="{{" + var + "}}"
                )
                db.add(variable)

        db.commit()
        print("✅ Salesforce templates seeded successfully.")

    except Exception as e:
        db.rollback()
        print(f"❌ Seeding failed: {str(e)}")

    finally:
        db.close()

if __name__ == "__main__":
    seed_templates()













# OLD TEMPLATES(22/02/2026)
# from sqlalchemy.orm import Session
# from app.database import SessionLocal
# from app.models import SMSTemplate, SMSTemplateVariable

# def seed_templates():
#     db: Session = SessionLocal()

#     templates = [
#         {
# #id=4

#             "name": "Customer Research Update",
#             "body": "Dear {{customer_name}}, Thank you for your continued association with us. In order to serve our customers better we are conducting a survey. - HomeFirst.",
#             "vars": ["customer_name"]
#         },
# #id=5

#         {
#             "name": "DigiLocker Consent v1",
#             "body": "Dear {{customer_name}}, Greetings, please complete KYC via {{kyc_link}}. Regards, Home First.",
#             "vars": ["customer_name", "kyc_link"]
#         },
# #id=6

#         {
#             "name": "Bulk Rate Reduction - EMI v1",
#             "body": "Dear Customer, interest for Loan Account {{loan_account_no}} will be reduced by {{reduction_percentage}}% from {{effective_date}}. - HomeFirst",
#             "vars": ["loan_account_no", "reduction_percentage", "effective_date"]
#         },
# #id=7

#         {
#             "name": "Lead Welcome (Digital)",
#             "body": "Dear {{first_name}}, Thank you for choosing HomeFirst. We will get back to you shortly. - HomeFirst",
#             "vars": ["first_name"]
#         },
# #id=8
#         {
#             "name": "Lead Regret",
#             "body": "Dear {{first_name}}, Apologies that we are unable to proceed with your loan application - HomeFirst.",
#             "vars": ["first_name"]
#         },
# #id=9
#         {
#             "name": "Lead Follow Up",
#             "body": "Dear {{first_name}}, Thank you for choosing HomeFirst. We tried reaching you. Please contact us on 180030008425 - HomeFirst.",
#             "vars": ["first_name"]
#         }
#     ]

#     try:
#         for t in templates:
#             existing = db.query(SMSTemplate).filter(SMSTemplate.name == t["name"]).first()
#             if existing:
#                 print(f"⏭️ Skipping existing template: {t['name']}")
#                 continue

#             template = SMSTemplate(
#                 name=t["name"],
#                 body=t["body"],
#                 is_approved=True,
#                 created_by="SYSTEM"
#             )
#             db.add(template)
#             db.flush()

#             for var in t["vars"]:
#                 db.add(
#                     SMSTemplateVariable(
#                         template_id=template.id,
#                         variable_name=var,
#                         placeholder="{{" + var + "}}"
#                     )
#                 )

#         db.commit()
#         print("✅ Templates seeded successfully")

#     except Exception as e:
#         db.rollback()
#         print("❌ Seeding failed:", e)

#     finally:
#         db.close()

# if __name__ == "__main__":
#     seed_templates()