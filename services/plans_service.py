from models.plan_types import PlanTypes
from sqlalchemy import asc
from db import Session
import sentry_sdk


def get_plan_types():
    session = Session()
    try:
        plan_types = session.query(PlanTypes).order_by(asc(PlanTypes.name)).all()
        plan_type_data = []
        for plan_type in plan_types:
            features = plan_type.features
            plan_type_dict = {
                'id': plan_type.id,
                'name': plan_type.name,
                'price': plan_type.price,
                'trial': plan_type.trial,
                'price_id': plan_type.price_id,
                'prod_id': plan_type.prod_id,
                'features': {
                    'robusto': plan_type.features.robusto,
                    'solido': plan_type.features.solido,
                    'vitale': plan_type.features.vitale,
                    'sicuro': plan_type.features.sicuro,
                    'tenace': plan_type.features.tenace,
                    'onore': plan_type.features.onore,
                    'determinato': plan_type.features.determinato,
                    'constante': plan_type.features.constante,
                    'intenso': plan_type.features.intenso,
                    'energico': plan_type.features.energico,
                    'description': plan_type.features.description,
                    'info1': plan_type.features.info1,
                    'info2': plan_type.features.info2,
                    'info3': plan_type.features.info3
                }
            }
            plan_type_data.append(plan_type_dict)
        return plan_type_data
    except Exception:
        raise
    finally:
        session.close()

def get_plan_types_by_price_id(price_id: str):
    plan_type_dict = None
    session = Session()
    try:
        plan = session.query(PlanTypes).filter(PlanTypes.price_id==price_id).first()
        if not plan:
            print('no plan found')
        else:
            plan_type_dict = {
                'id': plan.id,
                'name': plan.name,
                'price': plan.price,
                'price_id': plan.price_id,
                'prod_id': plan.prod_id,
            }
        return plan_type_dict
    except Exception:
        raise
    finally:
        session.close()