from sqlalchemy.orm import Session
from sqlalchemy import select
from db.models import NotificationTemplate, Resident

class TemplateResolutionResult:
    def __init__(self, content: str, requested_language: str, selected_language: str, fallback_used: bool):
        self.content = content
        self.requested_language = requested_language
        self.selected_language = selected_language
        self.fallback_used = fallback_used

class TemplateService:
    @staticmethod
    def resolve_template(db: Session, template_key: str, resident: Resident, **kwargs) -> TemplateResolutionResult:
        """
        Resolves the appropriate template for a resident based on their preferred language.
        Falls back to 'en' if the template doesn't exist for their language.
        """
        requested_language = resident.language or 'en'
        
        # Try to find the exact language template
        stmt = select(NotificationTemplate).where(
            NotificationTemplate.template_key == template_key,
            NotificationTemplate.language == requested_language
        )
        template = db.execute(stmt).scalar_one_or_none()
        
        fallback_used = False
        selected_language = requested_language

        if not template and requested_language != 'en':
            # Fallback to English
            fallback_used = True
            selected_language = 'en'
            stmt_en = select(NotificationTemplate).where(
                NotificationTemplate.template_key == template_key,
                NotificationTemplate.language == 'en'
            )
            template = db.execute(stmt_en).scalar_one_or_none()

        if not template:
            # Absolute fallback if even English is missing (should not happen in prod)
            content = "Reminder: You have an upcoming appointment."
        else:
            content = template.content

        # Simple string formatting (no LLMs required)
        try:
            formatted_content = content.format(**kwargs)
        except KeyError:
            # If kwargs are missing keys, return raw or handle gracefully
            formatted_content = content
            
        return TemplateResolutionResult(
            content=formatted_content,
            requested_language=requested_language,
            selected_language=selected_language,
            fallback_used=fallback_used
        )
