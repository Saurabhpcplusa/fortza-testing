from models.faqs import FAQ
from sqlalchemy import asc
from db import Session
import sentry_sdk

def get_faqs():
    session = Session()    
    try:
        faqs = session.query(FAQ).order_by(asc(FAQ.question)).all()
        faq_data = [{'id': faq.id, 'question': faq.question, 'answer': faq.answer, 'is_list': faq.is_list} for faq in faqs]
        return faq_data
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
