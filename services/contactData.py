
from models.contactData import Industry, CompanySize
from db import Session
import sentry_sdk

def get_industries():
    session = Session()
    try:
        industries = session.query(Industry).all()
        industry_list = [{'id': industry.id, 'industry_name': industry.industry_name} for industry in industries]
        return ({
            'result': industry_list,
            'status': 'success',
            'message': 'Industries retrieved successfully'
        }, 200)
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()

def get_company_sizes():
    session = Session()
    try:
        company_sizes = session.query(CompanySize).all()
        size_list = [{'id': size.id, 'size_range': size.size_range} for size in company_sizes]
        return ({
            'result': size_list,
            'status': 'success',
            'message': 'Company sizes retrieved successfully'
        }, 200)
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()