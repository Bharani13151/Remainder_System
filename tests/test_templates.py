from core.templating import TemplateService
from db.models import Resident, NotificationTemplate

def test_language_fallback(db_session):
    # Setup Templates
    en_template = NotificationTemplate(template_key="test_msg", language="en", content="Hello {name}")
    db_session.add(en_template)
    db_session.commit()
    
    # Resident wants Spanish (es)
    resident = Resident(id="res_1", name="Maria", language="es", timezone="UTC")
    
    # Resolve
    result = TemplateService.resolve_template(db_session, "test_msg", resident, name="Maria")
    
    # Assert
    assert result.content == "Hello Maria"
    assert result.requested_language == "es"
    assert result.selected_language == "en"
    assert result.fallback_used is True

def test_language_exact_match(db_session):
    en_template = NotificationTemplate(template_key="test_msg", language="en", content="Hello {name}")
    es_template = NotificationTemplate(template_key="test_msg", language="es", content="Hola {name}")
    db_session.add_all([en_template, es_template])
    db_session.commit()
    
    resident = Resident(id="res_2", name="Maria", language="es", timezone="UTC")
    
    result = TemplateService.resolve_template(db_session, "test_msg", resident, name="Maria")
    
    assert result.content == "Hola Maria"
    assert result.requested_language == "es"
    assert result.selected_language == "es"
    assert result.fallback_used is False
