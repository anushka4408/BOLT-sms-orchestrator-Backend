import re
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy.orm import Session
from typing import List

from app.database import get_db
from app.models import SMSTemplate, SMSTemplateVariable
from app.schemas import TemplateResponse, TemplateCreate  # Ensure TemplateCreate is in schemas.py
from app.auth import require_admin

router = APIRouter(prefix="/templates", tags=["Templates"])

@router.get("/", response_model=List[TemplateResponse])
def get_all_templates(
    approved_only: bool = Query(False),
    db: Session = Depends(get_db),
    current_user=Depends(require_admin)
):
    query = db.query(SMSTemplate)
    if approved_only:
        query = query.filter(SMSTemplate.is_approved == True)
    return query.order_by(SMSTemplate.created_at.desc()).all()

@router.get("/{template_id}", response_model=TemplateResponse)
def get_template_by_id(
    template_id: int,
    db: Session = Depends(get_db),
    current_user=Depends(require_admin)
):
    template = db.query(SMSTemplate).filter(SMSTemplate.id == template_id).first()
    if not template:
        raise HTTPException(status_code=404, detail="Template not found")
    return template

@router.post("/", response_model=TemplateResponse)
def create_template(
    payload: TemplateCreate,
    db: Session = Depends(get_db),
    current_user=Depends(require_admin)
):
    """
    Creates a new template and auto-extracts variables from {{brackets}}
    """
    try:
        new_template = SMSTemplate(
            name=payload.name,
            body=payload.body,
            created_by=current_user.email,
            is_approved=True
        )
        
        db.add(new_template)
        db.flush()  # Generate the ID for variables to use

        # Extract variables using Regex
        extracted_vars = re.findall(r"\{\{(.*?)\}\}", payload.body)
        unique_vars = list(set([v.strip() for v in extracted_vars if v.strip()]))

        for var_name in unique_vars:
            db_var = SMSTemplateVariable(
                template_id=new_template.id,
                variable_name=var_name,
                placeholder=f"{{{{{var_name}}}}}"
            )
            db.add(db_var)

        db.commit()
        db.refresh(new_template)
        return new_template

    except Exception as e:
        db.rollback()
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail=f"Failed to create template: {str(e)}"
        )