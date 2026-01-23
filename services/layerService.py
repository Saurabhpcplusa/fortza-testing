from models.user_info import UserInput,LayerDetails
from sqlalchemy import text
from db import Session
from env import SCHEMA_NAME
import sentry_sdk


def insertLayerDetails(data):
    session = Session()
    try:
        user_id = data[-1].get('user_id')
        if not user_id:
            return

        user = session.query(UserInput).filter_by(id=user_id).first()
        if user is None:
            return
        
        for layer in data[:-1]:  
            if 'GenAI_Vision' in layer:
                genai_layer = LayerDetails(
                    layer_name='GenAI Vision',
                    fatal=layer['Fatal'],
                    weight=float(layer['Weight']),
                    fraud_score=float(layer['Score']),
                    reason=layer['GenAI_Vision']['reason'],
                    summary=layer['GenAI_Vision']['Summary'],
                    user_id=user_id
                )
                session.add(genai_layer)

            if 'Fusion' in layer:
                # Handle Fusion Layer
                fusion_layer = LayerDetails(
                    layer_name='Fusion',
                    fatal=layer['Fatal'],
                    weight=float(layer['Weight']),
                    fraud_score=float(layer['Score']),
                    reason=layer['Fusion']['reason'],
                    summary=layer['Fusion']['Summary'],
                    user_id=user_id
                )
                session.add(fusion_layer)

            if 'layer' not in layer:
                # Handle other layers
                new_layer_details = LayerDetails(
                    layer_name=layer['Layer'],
                    fatal=layer['Fatal'],
                    weight=float(layer['Weight']),
                    fraud_score=float(layer['Score']),
                    reason=layer['Reason'],
                    summary=layer['Summary'],
                    user_id=user_id
                )
                session.add(new_layer_details)

        session.commit()
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def getLayerData(layerIds):
    session = Session()
    try:
        sql = text(f'''
            SELECT 
                id,
                layer_name,
                is_fatal,
                layer_key,
                layer_value,
                sort_order
            FROM {SCHEMA_NAME}.fortza_layers
            WHERE id = ANY(:layerIds)
        ''')
        result = session.execute(sql, {'layerIds': layerIds}).fetchall()

        if result:
            layer_data = [
                {
                    "id": row.id,
                    "layer_name": row.layer_name,
                    "is_fatal": row.is_fatal,
                    "layer_key": row.layer_key,
                    "layer_value": row.layer_value,
                    "sort_order": row.sort_order
                }
                for row in result
            ]
            return layer_data, 200
        else:
            return {"message": "No matching layers found"}, 404
    except Exception:
        raise
    finally:
        session.close()

def getLayerInfo():
    session = Session()
    try:
        sql = text(f"SELECT layer_name,details FROM {SCHEMA_NAME}.fortza_layers")
        result = session.execute(sql).fetchall()
        layer_data = [
            {
                "layer_name": row.layer_name,
                "details": row.details
            }
            for row in result
        ]
        return layer_data, 200
    except Exception:
        raise
    finally:
        session.close()
