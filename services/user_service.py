
import hashlib
from models.user_info import User, UserDashboardReport, UserDashboardReportList,UserInput,Message, SalesforceBuild, SalesforceUser
from sqlalchemy import and_, func
from models.user_info import User,UserInput,Message
import os
import pytz  
from datetime import datetime
from models.build import Builds,BuildLayers,AppUsers
from sqlalchemy.sql import text
from layers.ai_prompt_layer import classify_customer_interaction
from controllers import fortressController
import json
import time 
import threading
from concurrent.futures import ThreadPoolExecutor, as_completed
from psycopg2 import errors
from sqlalchemy.exc import IntegrityError
import uuid
import pandas as pd
import csv
from sendgrid import SendGridAPIClient
from sendgrid.helpers.mail import Mail, To
import numpy as np
from scipy.stats import entropy
import requests
from db import Session
from env import SCHEMA_NAME, DATA_ENCRYPTION_KEY,ALLEMAILS
from services.salesforceService import addAppUserIdToBuild
import traceback
import sentry_sdk
import re
from pathlib import Path

def secure_filename(filename: str) -> str:
    """
    Sanitize a filename to make it safe for filesystem use.
    Replacement for werkzeug.utils.secure_filename for FastAPI.
    """
    # Remove any path components
    filename = os.path.basename(filename)
    # Replace spaces with underscores
    filename = filename.replace(' ', '_')
    # Remove any characters that aren't alphanumeric, underscore, hyphen, or dot
    filename = re.sub(r'[^a-zA-Z0-9._-]', '', filename)
    # Remove leading/trailing dots and spaces
    filename = filename.strip('. ')
    # If filename is empty after sanitization, use a default
    if not filename:
        filename = 'unnamed_file'
    return filename

def trigger_email_on_quota_exceed(user_email):
    session = Session()
    try:
        sql = text(f'''
            SELECT 
                COUNT(*) AS usage_count, 
                COALESCE(s.subscription_name, 'free') AS subscription_name,
                au.first_name,
                s.subscription_start_date,
                s.subscription_end_date
            FROM 
                {SCHEMA_NAME}.app_users au
            JOIN 
                {SCHEMA_NAME}.api_tracking at
                ON au.id = at.app_user_id
            LEFT JOIN 
                {SCHEMA_NAME}.subscription s
                ON au.sub = s.user_id
            WHERE 
                EXTRACT(MONTH FROM at.generated_at) = EXTRACT(MONTH FROM CURRENT_DATE) 
                AND EXTRACT(YEAR FROM at.generated_at) = EXTRACT(YEAR FROM CURRENT_DATE) 
                AND au.email = :email
            GROUP BY 
                COALESCE(s.subscription_name, 'free'),
                au.first_name,
                s.subscription_start_date,
                s.subscription_end_date;
        ''')

        # Fetch all rows
        response = session.execute(sql, {'email': user_email}).fetchall()

        # Define transaction limits for each subscription
        transaction = {
            'free': 100,
            'base': 5000,
            'mid': 50000,
            'summit': 100000,
            'demo': 300
        }

        # Step 2: Check if the email has been sent for the current month
        current_date = datetime.now().date()
        check_sql = text(f'''
            SELECT notification_date
            FROM {SCHEMA_NAME}.quota_notifications
            WHERE user_email = :email
        ''')
        result = session.execute(check_sql, {'email': user_email}).fetchone()
        
        # Check if the email has been sent for the current month
        if result and result[0].month == current_date.month:
            print("Email already sent this month.")
            return
        
        # Step 3: Process each row of usage data and check if email should be sent
        for row in response:
            # row[0] is usage_count, row[1] is subscription_name, row[2] is first_name
            usage_count = row[0]
            subscription_name = row[1]
            first_name = row[2]
            subscription_start_date = row[3]
            subscription_end_date = row[4]
            if(subscription_name.lower() == 'demo'):
                return
            # Calculate usage limit
            usage_limit = (100 * usage_count) / transaction[subscription_name.lower()]
            if usage_limit >= 80:
                # Send the email (You can uncomment the send_email function)
                # send_email(user_email)
                create_quota_warning_email(user_email, usage_limit, first_name, subscription_name, subscription_start_date, subscription_end_date)

                # Step 4: Update the quota notification table
                update_sql = text(f'''
                    INSERT INTO {SCHEMA_NAME}.quota_notifications (user_email, notification_date)
                    VALUES (:email, :date)
                    ON CONFLICT (user_email) DO UPDATE
                    SET notification_date = :date
                ''')
                session.execute(update_sql, {'email': user_email, 'date': current_date})
                session.commit()

                return  # Stop after sending the email and updating the table

    except Exception:
        session.rollback()  # Rollback in case of an error
        raise
    finally:
        session.close()

def insert_user_info(data):
    session = Session()
    
    try:
    # Check if user already exists based on email
        existing_user = session.query(User).filter_by(email=data['email']).first()

        if existing_user:
            # Update or create new message
            new_message = Message(
                user_id=existing_user.id,
                message=data['message'],
                name=data.get('name', None), 
                phone=data.get('phone', None),
                company=data.get('company', None),
                form_type=data.get('form_type', None),
                industry=data.get('industry', None),
                companysize=data.get('companySize', None)
            )
            session.add(new_message)
        else:
            # Create a new user with minimal fields
            new_user = User(
                email=data['email']
            )
            session.add(new_user)
            session.commit()  # Commit here to get the new_user.id

            # Create initial message for new user
            new_message = Message(
                user_id=new_user.id,
                message=data['message'],
                name=data.get('name', None), 
                phone=data.get('phone', None),
                company=data.get('company', None),
                form_type=data.get('form_type', None),
                industry=data.get('industry', None),
                companysize=data.get('companySize', None)
            )
            session.add(new_message)

        session.commit()
        return True
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()

def parse_date(date_str):
    date_formats = ['%Y-%m-%d', '%m/%d/%Y', '%d/%m/%Y', '%Y/%m/%d', '%Y-%m-%d %H:%M:%S', '%m-%d-%Y %H:%M:%S']
    for fmt in date_formats:
        try:
            return datetime.strptime(date_str, fmt)
        except ValueError:
            continue
    return None

def insert_user_input(data):
    
    session = Session()    
    order_date = parse_date(data['order_date']) if data['order_date'] else None
    tz = pytz.timezone('America/Chicago')
    new_user = UserInput(
    date=datetime.now(tz),  # Current time with timezone
    customer_name=data['customer_name'],
    email=data['email'],
    zip_code=data['zip_code'],
    order_date=order_date,  # Ensure this is either a valid date or None
    salesperson_name=data['salesperson_name'],
    cust_street=data['cust_street'],
    cust_state=data['cust_state'],
    cust_city=data['cust_city'],
    dealer_name=data['dealer_name'],
    wireless_package=data['wireless_package'],
    Tntype=data['Tntype'],
    Autopay=data['Autopay'],
    devicename=data['devicename'],
    devicetype=data['devicetype'],
    store_number=data['store_number']
)
    try:
        session.add(new_user)
        session.commit()
        user_id = new_user.id
        session.close()
        return {
            "user_id": user_id
        }
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()


def insert_email_info(email, form_type, messageForm):
    session = Session()
    try:
        # Check if user already exists based on email
        existing_user = session.query(User).filter_by(email=email).first()
        if existing_user:
            # Add a new record in the message table with the updated info
            new_message = Message(
                user_id=existing_user.id,
                message=messageForm,
                form_type=form_type
            )
            session.add(new_message)
        else:
            # Insert new user details into users table
            new_user = User(email=email)  # User now only has an email
            session.add(new_user)
            session.commit()  # Commit to get the new user ID

            # Insert message into messages table with the user ID and other details
            new_message = Message(
                user_id=new_user.id,
                message=messageForm,
                form_type=form_type
            )
            session.add(new_message)

        session.commit()
        return True
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()

def get_all_users():
    session = Session()
    try:
        users = session.query(AppUsers).all()
        return users
    finally:
        session.close()

def get_user_by_id(sub):
    session = Session()
    try:
        user = session.query(AppUsers).filter_by(sub=sub).first()
        if user:
            return user.to_dict()
        return None
    finally:
        session.close()

def get_userDashboard_report_by_email(email):
    session = Session()
    try:
        reports = session.query(UserDashboardReport).filter_by(email=email).order_by(UserDashboardReport.orderindex.asc()).all()
        return reports
    finally:
        session.close()
        
def get_userDashboard_reportList():
    session = Session()
    try:
        reports = session.query(UserDashboardReportList).all()
        return reports
    finally:
        session.close()
def add_userDashboard_report_by_email(new_report):
    session = Session()
    try:
        reports_to_add = UserDashboardReport(email=new_report.email,includechart=new_report.includechart,templateid=new_report.templateid,timeframe=new_report.timeframe)
        session.add(reports_to_add)
        session.commit()
        return new_report
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()

def delete_user_dashboard_report(email: str, templateid: str):
    session = Session()
    try:
        reports_to_delete = session.query(UserDashboardReport).filter_by(email=email, templateid=templateid).all()
        if not reports_to_delete:
            return {'message': 'Report not found'}
        for report in reports_to_delete:
            session.delete(report)
        session.commit()
        return {'message': 'Report deleted successfully'}
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
        
def update_user_dashboard_index(email: str, payload):
    session = Session()
    try:
        for item in payload:
            # Query the report by templateid
            report = session.query(UserDashboardReport).filter_by(templateid=item['templateid'],email=email).first()
            if report:
                # Update the orderindex
                report.orderindex = item['newIndex']
        session.commit()
        return {'message': 'Order index updated successfully'}, 200
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
              
from sqlalchemy.inspection import inspect

def object_as_dict(obj):
    return {c.key: getattr(obj, c.key)
            for c in inspect(obj).mapper.column_attrs}

def create_user(sub, first_name, last_name, email,nickname,zoneinfo, picture):
    session = Session()
    try:
        new_user = AppUsers(sub=sub,
                            first_name=first_name,
                            last_name=last_name,
                            email=email, 
                            nickname=nickname,
                            zoneinfo=zoneinfo,
                            picture=picture,
                            country=None,
                            company = None,
                            gender=None,
                            language=None)
        session.add(new_user)
        session.commit()
        return object_as_dict(new_user)
    except Exception:  
        raise
    finally:
        session.close()



def update_user(sub, lastname, nickname, company, country, language, timezone):
    session = Session()
    try:
        user = session.query(AppUsers).filter_by(sub=sub).first()
        if user:
            user.last_name = lastname
            user.nickname = nickname
            user.company = company
            user.country = country
            user.language = language
            user.zoneinfo = timezone
            session.commit()
            user_dict = user.to_dict()
            return user_dict
        return None
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()

def delete_user(user_id):
    session = Session()
    try:
        user = session.query(AppUsers).get(user_id)
        if user:
            session.delete(user)
            session.commit()
        return user
    except Exception:
        raise
    finally:
        session.close()

def user_exists(email):
    session = Session()
    try:
        # Use case-insensitive search and trim whitespace
        from sqlalchemy import func
        user = session.query(AppUsers).filter(
            func.lower(func.trim(AppUsers.email)) == func.lower(email.strip())
        ).first()
        return user is not None
    finally:
        session.close()

# for the build routes

def layer_detail_controller():
    session = Session()
    try:
        sql = text(f'''SELECT jsonb_object_agg(layer_name, details) AS result
                      FROM {SCHEMA_NAME}.fortza_layers''')
        layers = session.execute(sql).first() 
        json_result = layers[0] if layers and layers[0] else {}
        result_array = [{"layer": key, "detail": value} for key, value in json_result.items()]
        return result_array
    finally:
        session.close()  


def create_build_and_layers(data):
    session = Session()
    layer_details = {
        "Historical Customer Data (Deterministic)": "Historical Customer Data layer",
        "Geolocation Hotspot (Deterministic)": "Geolocation Hotspot layer",
        "Address validation (Deterministic)": "Address validation layer",
        "Email Recognition": "Email Recognition layer",
        "Name Recognition": "Name Recognition layer",
        "Zip Code Proximity": "Zip Code Proximity layer",
        "Previous Suspicious Activity": "Previous Suspicious Activity layer",
        "Encoder-Decoder Language": "Encoder-Decoder layer",
        "Identity Signal": "Identity Signal layer",
        "FBI": "FBI layer",
        "Domain Validation": "Domain Validation layer",
        "Anomaly": "Anomaly layer",
        "IP Address": "IP Address layer"
    }

    try:
        # Check if app_user exists
        app_user_id = get_app_user_id_by_email(session, data['app_user_email'])
        app_user_exists = session.query(AppUsers.id).filter(AppUsers.id == app_user_id).scalar() is not None
        if not app_user_exists:
            raise ValueError(f"No user found with id {app_user_id}")
        # Case-insensitive check for build_name
        existing_build = session.query(Builds).filter(
                                                        and_(
                                                            func.lower(Builds.build_name) == func.lower(data['build_name']),
                                                            Builds.app_user_id == app_user_id
                                                        )   
                                                    ).first()
        if existing_build:
            return "Build name already exists (case-insensitive check)", 400
        new_build = Builds(
            build_name=data['build_name'],
            app_user_id=app_user_id,
            attached_json_string=data['attached_json']
        )
        session.add(new_build)
        session.flush()  
        for layer in data['layers']:
            layer_name = layer_details.get(layer['layer_name'])
            layer_id = get_layer_id_by_name(session, layer_name)
            is_fatal_active_bit = '1' if layer['is_fatal_active'] else '0'
            if layer_id is None:
                raise ValueError(f"Layer {layer['layer_name']} not found.")
            new_layer = BuildLayers(
                build_id=new_build.id,
                layer_id=layer_id,
                weight=layer['weight'],
                is_fatal_active=is_fatal_active_bit
            )
            session.add(new_layer)
        session.commit()
        return {'message': 'Build and layers added successfully'}, 200
    except IntegrityError as e:
        session.rollback()
        if isinstance(e.orig, errors.UniqueViolation):
            return "Build name already exists", 400
        else:
            raise
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()

def create_salesforce_build_and_layers(data, org_id):
    session = Session()
    layer_details = {
        "Historical Customer Data (Deterministic)": "Historical Customer Data layer",
        "Geolocation Hotspot (Deterministic)": "Geolocation Hotspot layer",
        "Address validation (Deterministic)": "Address validation layer",
        "Email Recognition": "Email Recognition layer",
        "Name Recognition": "Name Recognition layer",
        "Zip Code Proximity": "Zip Code Proximity layer",
        "Previous Suspicious Activity": "Previous Suspicious Activity layer",
        "Encoder-Decoder Language": "Encoder-Decoder layer",
        "Encoder-Decoder": "Encoder-Decoder layer",
        "Identity Signal": "Identity Signal layer",
        "FBI": "FBI layer",
        "Domain Validation": "Domain Validation layer",
        "Anomaly": "Anomaly Layer",
        "IP Address": "IP Address layer"
    }
    try:
        # Check if the build name already exists within the same org_id
        existing_build = session.query(Builds)\
            .join(SalesforceBuild, Builds.id == SalesforceBuild.build_id)\
            .filter(func.lower(Builds.build_name) == func.lower(data['build_name']), SalesforceBuild.org_id == org_id)\
            .first()
        if existing_build:
            return {"message": "Build name already exists for this org_id (case-insensitive check)"}, 400

        new_build = Builds(
            build_name=data['build_name'],
            attached_json_string=data.get('attached_json') if data.get('attached_json') is not None else None
        )
        session.add(new_build)
        session.flush()
        build_id = new_build.id
        # Add the layers associated with the new build

        for layer in data['layers']:
            layer_key = layer['layer_name'].strip()
            layer_name = layer_details.get(layer_key)
            layer_id = get_layer_id_by_name(session, layer_name)
            is_fatal_active_bit = '1' if layer['is_fatal_active'] else '0'
            if layer_id is None:
                raise ValueError(f"Layer {layer['layer_name']} not found.")
            new_layer = BuildLayers(
                build_id=build_id,
                layer_id=layer_id,
                weight=layer['weight'],
                is_fatal_active=is_fatal_active_bit
            )
            session.add(new_layer)
        # Add the build_id and org_id link to the salesforce_builds table
        salesforce_build = SalesforceBuild(
            org_id=org_id,
            build_id=build_id
        )
        token = generate_token(build_id, data['build_name'], org_id, org_id)
        sql = text(f'update {SCHEMA_NAME}.builds SET token = :token WHERE id = :id')
        session.execute(sql, {'token': token, 'id': build_id})
        session.add(salesforce_build)
        session.commit()
        save_thread = threading.Thread(target=addAppUserIdToBuild, args=(build_id, org_id))
        save_thread.start()
        return {"build_id": build_id, "build_name": data['build_name'], "token": token}, 200
    except IntegrityError as e:
        session.rollback()
        if isinstance(e.orig, errors.UniqueViolation):
            return {"message": "Build name already exists"}, 400
        else:
            raise
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()

def update_build_and_layers(data):
    session = Session()
    try:
        app_user_exists = session.query(AppUsers.id).filter(AppUsers.id == data["userId"]).scalar() is not None
        if not app_user_exists:
            raise ValueError(f"""No user found with id {data["userId"]}""")
        attached_json_string = json.dumps(data["attachedJsonString"])
        sql = text(f'update {SCHEMA_NAME}.builds SET build_name = :build_name, attached_json_string = :attached_json WHERE id = :id')
        session.execute(sql, {
            'build_name': data["buildName"],
            'attached_json': attached_json_string,
            'id': data["buildId"]
        })
        session.flush()
        sql_delete = text(f'DELETE FROM {SCHEMA_NAME}.build_layers WHERE build_id = :build_id')
        session.execute(sql_delete,{'build_id':data["buildId"]})
        sql_insert = f'INSERT INTO {SCHEMA_NAME}.build_layers (build_id, layer_id, weight, is_fatal_active) VALUES '
        values = []

        for layer in data["layerInfo"]:
            layer_weight = 'NULL' if layer["layerWeight"] == 'NA' else layer["layerWeight"]
            is_fatal_bit = '1' if layer["isFatal"] else '0'
            values.append(f"({data['buildId']}, {layer['layerId']}, {layer_weight}, {is_fatal_bit}::bit)")
            
        sql_insert += ', '.join(values) 
        session.execute(text(sql_insert))
        session.commit()
        return {'message': 'Build and layers updated successfully'}
        
    except Exception as e:
        session.rollback()
        from env import SENTRY_DSN
        if SENTRY_DSN:
            sentry_sdk.capture_exception(e)
        return {"error": "something went wrong"}, 500
    finally:
        session.close()

def get_builds_by_email(email):
    session = Session()
    try:
        query = text(f'''
                     WITH base_query AS (
                        SELECT 
                            b.build_name AS buildName,
                            b.id AS build_id,
                            a.id AS app_user_id,
                            b.attached_json_string AS attached_json,
                            a.first_name AS user_name,
                            b.created_at AS created_at,
                            bl.layer_id,
                            bl.weight,
                            f.layer_name,
                            bl.is_fatal_active,
                            b.updated_at AS updated_at
                        FROM 
                            {SCHEMA_NAME}.builds b
                        INNER JOIN 
                            {SCHEMA_NAME}.app_users a ON b.app_user_id = a.id AND (a.email = :email OR a.email IS NULL)
                        INNER JOIN 
                            {SCHEMA_NAME}.build_layers bl ON b.id = bl.build_id
                        INNER JOIN 
                            {SCHEMA_NAME}.fortza_layers f ON bl.layer_id = f.id
                    )
                    SELECT 
                        buildName, 
                        build_id, 
                        app_user_id, 
                        attached_json, 
                        user_name,
                        created_at,
                        updated_at,
                        json_agg(
                            CASE
                                WHEN layer_id IS NOT NULL THEN
                                    json_build_object(
                                        'build_id', build_id,
                                        'layer_id', layer_id,
                                        'weight', weight,
                                        'layer_name', layer_name,
                                        'is_fatal_active', is_fatal_active
                                    )
                                ELSE NULL
                            END
                        ) AS layers
                    FROM 
                        base_query
                    GROUP BY 
                        buildName, build_id, app_user_id, attached_json, user_name, created_at,updated_at
                    ORDER BY 
                        buildName, build_id;
                     ''')
        column_names_unique = ['buildname', 'build_id', 'app_user_id', 'attached_json', 'user_name','created_at', 'updated_at', 'layers']
        result_unique = session.execute(query, {'email': email}).all()
        data_unique = [dict(zip(column_names_unique,row)) for row in result_unique]
        for d in data_unique:
            d['created_at'] = d['created_at'].strftime('%Y-%m-%d %H:%M:%S.%f')
            if d['updated_at']:
                d['updated_at'] = d['updated_at'].strftime('%Y-%m-%d %H:%M:%S.%f')
        # formatted_date = dt.strftime('%Y-%m-%d %H:%M:%S.%f')
        json_data = json.dumps(data_unique, indent=4)
        return json_data
    finally:
        session.close()    
        
def get_builds_by_build_id_for_salesforce(build_id):
    session = Session()
    try:
        query = text(f'''
                    WITH base_query AS (
    SELECT 
        b.build_name AS buildName,
        b.id AS build_id,
        b.attached_json_string AS attached_json,
        b.created_at AS created_at,
        bl.layer_id,
        bl.weight,
        f.layer_name,
        bl.is_fatal_active
    FROM 
        {SCHEMA_NAME}.builds b
    INNER JOIN 
        {SCHEMA_NAME}.build_layers bl ON b.id = bl.build_id
    INNER JOIN 
        {SCHEMA_NAME}.fortza_layers f ON bl.layer_id = f.id
    WHERE 
        b.id = :build_id -- Filter to only include the specific build
)
SELECT 
    buildName, 
    build_id, 
    created_at,
    json_agg(
        json_build_object(
            'build_id', build_id,
            'layer_id', layer_id,
            'weight', weight,
            'layer_name', layer_name,
            'is_fatal_active', is_fatal_active
        )
    ) AS layers
FROM 
    base_query
GROUP BY 
    buildName, build_id, attached_json, created_at
ORDER BY 
    buildName, build_id;
                     ''')
        column_names_unique = ['buildname', 'build_id', 'created_at', 'layers']
        result_unique = session.execute(query, {'build_id': build_id}).all()
        data_unique = [dict(zip(column_names_unique,row)) for row in result_unique]
        for d in data_unique:
            d['created_at'] = d['created_at'].strftime('%Y-%m-%d %H:%M:%S.%f')
        # formatted_date = dt.strftime('%Y-%m-%d %H:%M:%S.%f')
        json_data = json.dumps(data_unique, indent=4)
        return json_data
    finally:
        session.close() 
    
def delete_build(build_id):
    session = Session()
    try:
        sql_get_build_token = text(f'SELECT token FROM {SCHEMA_NAME}.builds WHERE id = :id')
        build_token = session.execute(sql_get_build_token,{'id':build_id}).first()
        if (build_token[0] is None):
            sql_delete_layers = text(f'DELETE FROM {SCHEMA_NAME}.build_layers WHERE build_id = :build_id')
            session.execute(sql_delete_layers,{'build_id':build_id})
            sql_delete_build = text(f'DELETE FROM {SCHEMA_NAME}.builds WHERE id = :id')
            session.execute(sql_delete_build,{'id':build_id})
            session.commit()
            return {
                "message": "Build and layers deleted successfully",
                "status_code": 200
            }, 200
        else:
            return {
                "error": "Deletion Forbidden",
                "message": "Cannot allow delete, an API token has been generated for this build and this build may be in use.",
                "status_code": 403
            }, 403
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
        
def get_salesforce_fortza_layers(tier:int = 1):
    session = Session()
    try:
        sql = text(f"""SELECT * FROM {SCHEMA_NAME}.fortza_layers  ORDER BY sort_order""")
        result = session.execute(sql).all()
        column_names = ['id', 'layer_name','details','is_fatal','layer_anme_fe', 'layer_key', 'layer_value']
        data = [dict(zip(column_names, row)) for row in result]
        
        return data, 200
    except Exception:
        raise
    finally:
        session.close()
        
def get_fortza_layers_Key_Value():
    session = Session()
    
    try:
        sql = text(f"SELECT layer_key, layer_value FROM {SCHEMA_NAME}.fortza_layers")
        result = session.execute(sql).all()
        data = {item[1]: item[0] for item in result}
        json_data = json.dumps(data, indent=4)

        return json_data
    except Exception:
        raise
    finally:
        session.close()
        
# Helper Functions
def get_layer_id_by_name(session, name):
    try:
        if not name:
            return None
        name = name.strip()
        sql = text(f"SELECT id FROM {SCHEMA_NAME}.fortza_layers WHERE lower(layer_name) = lower(:name)")
        result = session.execute(sql, {'name': name}).first()
        return result[0] if result else None
    except Exception:
        raise
    finally:
        # Session isn't created here, it's passed in.
        pass

def get_app_user_id_by_email(session, email):
    try:
        sql = text(f"SELECT id FROM {SCHEMA_NAME}.app_users Where email = :email")
        result = session.execute(sql, {'email': email}).first()
        return result[0] if result else None
    except Exception:
        raise

def generate_token(build_id, build_name, app_user_id, app_user_name):
    current_time = str(time.time()).encode()
    data = f"{build_id}:{build_name}:{app_user_id}:{app_user_name}".encode() + current_time
    token = hashlib.sha256(data).hexdigest()
    return token

def generate_and_store_token(build_id, build_name):
    session = Session()
    try:
        sql_get_app_user_id = text(f'SELECT a.id AS app_user_id, a.first_name AS app_user_name, b.token FROM {SCHEMA_NAME}.builds b join {SCHEMA_NAME}.app_users a on b.app_user_id = a.id WHERE b.id = :id')
        get_app_user_id = session.execute(sql_get_app_user_id, {'id': build_id}).first()
        if(get_app_user_id[2] is not None):
            return "token is already generated", 208
        token = generate_token(build_id, build_name, get_app_user_id[0], get_app_user_id[1])
        sql = text(f'update {SCHEMA_NAME}.builds SET token = :token WHERE id = :id')
        session.execute(sql, {'token': token, 'id': build_id})
        session.commit()
        return {"build_id": build_id, "build_name": build_name, "token": token}, 201
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
        
def update_and_store_token(build_id, build_name):
    session = Session()
    try:
        sql_get_app_user_id = text(f'SELECT a.id AS app_user_id, a.first_name AS app_user_name, b.token FROM {SCHEMA_NAME}.builds b join {SCHEMA_NAME}.app_users a on b.app_user_id = a.id WHERE b.id = :id')
        get_app_user_id = session.execute(sql_get_app_user_id, {'id': build_id}).first()
        token = generate_token(build_id, build_name, get_app_user_id[0], get_app_user_id[1])
        sql = text(f'update {SCHEMA_NAME}.builds SET token = :token WHERE id = :id')
        session.execute(sql, {'token': token, 'id': build_id})
        session.commit()
        return {"build_id": build_id, "build_name": build_name, "token": token}, 201
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()

def get_token(build_id):
    session = Session()
    try:
        sql_get_token = text(f'SELECT token FROM {SCHEMA_NAME}.builds WHERE id = :id')
        get_token = session.execute(sql_get_token, {'id': build_id}).first()
        return {"token": get_token[0], "build_id": build_id}, 201
    except Exception:
        raise
    finally:
        session.close()
    
def save_to_db(build_id, app_user_id, attached_json, result_generated,total_score,device_type):
    session = Session()  # Create a new session for the thread
    sql_insert_into_api_tracking = text(f'''
        INSERT INTO {SCHEMA_NAME}.api_tracking (build_id, app_user_id, attached_json_encrypted, result_generated_encrypted,total_score, device_type, request_origin) 
        VALUES (:build_id, :app_user_id, (pgp_sym_encrypt(:attached_json,:key)), pgp_sym_encrypt(:result_generated,:key), :total_score, :device_type, 'BE')
    ''')
    try:
        session.execute(sql_insert_into_api_tracking, {
            'build_id': build_id,
            'app_user_id': app_user_id,
            'attached_json': attached_json,
            'result_generated': result_generated,
            'total_score': total_score,
            'device_type': device_type,
            'key': DATA_ENCRYPTION_KEY
        })
        session.commit()
    except Exception:
        session.rollback() 
        raise
    finally:
        session.close()

def validate_input(data):
    required_fields = {
        "customer_name": str,
        "email": str,
        "zip_code": str,
        "order_date": str,
        "salesperson_name": str,
        "cust_street": str,
        "cust_state": str,
        "cust_city": str,
        "dealer_name": str,
        "wireless_package": str,
        "Tntype": str,
        "Autopay": str,
        "devicename": str,
        "devicetype": str,
        "store_number": int,
        "gender": str
    }
    
    errors = []
    
    for field, field_type in required_fields.items():
        if field not in data:
            errors.append(f"Missing required field: {field}")
            continue 

        if not isinstance(data[field], field_type):
            errors.append(f"Incorrect type for field: {field}, expected {field_type.__name__}")
            continue 

        if field_type == str:
            value = data[field] 
            if value is None or not value.strip():
                errors.append(f"Field '{field}' cannot be empty or null.")
                if field == "Tntype": 
                    continue 
        
        if field == "Tntype": 
            if data[field].lower() not in ["new", "port", "upgrade"]:
                errors.append(f"Invalid value for TnType: '{data[field]}'. Allowed values are 'new', 'port', or 'upgrade'.")
        
    return errors

def checkAccess(data):
    layer_ids = {layer['layer_id'] for layer in data['layers']}
    metadata_ids = {meta['layer_id'] for meta in data['layer_metadata']}
    return layer_ids.issubset(metadata_ids) 
        
def get_all_builds(user_id):
    session = Session()
    try:
        user = session.query(AppUsers).get(user_id)
        if user:
            sql_to_get_all_builds = text(f'''select count(build_name) from {SCHEMA_NAME}.builds where app_user_id=:id''')
            result = session.execute(sql_to_get_all_builds, {'id': user_id}).first()
            r = dict(zip(['result'], result))
            return r,200
        else:
            return {"error": "User not found"}, 404
    except Exception:
        raise
    finally:
        session.close()
        
def get_fraud_ratio(type, year, month, user_email, week):
    session = Session()
    try:
        sql_to_get_user_id = text(f'''select id, sub from {SCHEMA_NAME}.app_users where email = :email''')
        result = session.execute(sql_to_get_user_id, {'email': user_email}).first()
        # TBF
        avlbl_hit = 100
        if result is None:
            return {"error": "User not found"}, 404
        else:
            user_id = result[0]
            
        user = session.query(AppUsers).get(user_id)
        if not user:
            return {"error": "User not found"}, 404
        
        if type == 'allTime':
            sql_to_get_all_transactions_allTime = text(f'''SELECT 
                    EXTRACT(YEAR FROM generated_at) AS year, 
                    COUNT(*) AS count,
                    array_agg(total_score) AS total_results,
                    COUNT(DISTINCT EXTRACT(MONTH FROM generated_at)) AS number_of_months
                FROM {SCHEMA_NAME}.api_tracking
                WHERE app_user_id = :user_id
                GROUP BY year
                ORDER BY year;
            ''')
            result = session.execute(sql_to_get_all_transactions_allTime, {'user_id': user_id})
            column_name = ['year', 'count', 'total_results','number_of_months']
        elif type == 'yearly' and year:
            sql_to_get_transactions_yearly = text(f'''SELECT 
                    EXTRACT(MONTH FROM generated_at) AS month, 
                    COUNT(*) AS count,
                    array_agg(total_score) AS total_results
                FROM {SCHEMA_NAME}.api_tracking
                WHERE EXTRACT(YEAR FROM generated_at) = :year AND app_user_id = :user_id
                GROUP BY month
                ORDER BY month
            ''')
            result = session.execute(sql_to_get_transactions_yearly, {'year': year, 'user_id': user_id})
            column_name = ['month', 'count', 'total_results']
        elif type == 'monthly' and year and month:
            sql_to_get_all_transactions_monthly = text(f'''SELECT
                    EXTRACT(WEEK FROM generated_at) AS week, 
                    COUNT(*) AS count,
                    array_agg(total_score) AS total_results
                FROM {SCHEMA_NAME}.api_tracking
                WHERE EXTRACT(YEAR FROM generated_at) = :year AND EXTRACT(MONTH FROM generated_at) = :month AND app_user_id = :user_id
                GROUP BY week
                ORDER BY week
            ''')
            result = session.execute(sql_to_get_all_transactions_monthly, {'year': year, 'month': month, 'user_id': user_id})
            column_name = ['week', 'count', 'total_results']
        elif type == 'weekly' and year and week:
            sql_to_get_all_tracnsactions_weekly = text(f'''SELECT
                    EXTRACT(WEEK FROM generated_at) AS week,
                    to_char(generated_at,'MM/DD') AS day,  -- Full date for daily data
                    COUNT(*) AS count,
                    array_agg(total_score) AS total_results
                FROM {SCHEMA_NAME}.api_tracking
                WHERE EXTRACT(YEAR FROM generated_at) = :selected_year
                AND EXTRACT(WEEK FROM generated_at) = :selected_week
                AND app_user_id = :user_id
                GROUP BY week, day
                ORDER BY week, day''')
            result = session.execute(sql_to_get_all_tracnsactions_weekly,{'selected_year': year,'user_id':user_id, 'selected_week': week})
            column_name = ['week', 'date' ,'count', 'total_results']
        else:
            return {"error": "Invalid request parameters"}, 400
        data = [dict(zip(column_name, row)) for row in result]
        response = []
        for d in data:
            fraud_count = sum(1 for r in d['total_results'] if r > 0.75)
            total_count = len(d['total_results'])
            if type == 'allTime':
                response.append({'year': d['year'], 'fraud_count': fraud_count, 'total_count': total_count, 'total_available_hit': avlbl_hit*12})
            elif type == 'yearly':
                response.append({'month': d['month'], 'fraud_count': fraud_count, 'total_count': total_count, 'total_available_hit': avlbl_hit})
            elif type == 'monthly':
                response.append({'week': d['week'], 'fraud_count': fraud_count, 'total_count': total_count, 'total_available_hit': avlbl_hit/4})
            elif type == 'weekly':
                response.append({'week': d['week'], 'date': d['date'],'fraud_count': fraud_count, 'total_count': total_count, 'total_available_hit': round(avlbl_hit/30)})
        return response, 200
    except Exception:
        raise
    finally:
        session.close()
        
def get_dollars_saved(type, year, month, week, user_email):
    session = Session()
    phone_models = {
        'Samsung Galaxy A13 5G': 250,
        'Apple iPhone 14 Pro Max': 1100,
        'Apple iPhone 14': 800,
        'Samsung Galaxy S22': 750,
        'Samsung Galaxy S22 Ultra': 1200,
        'Apple iPhone 13': 700,
        'iPhone 11 A2111': 500,
        'Google Pixel 6a': 450,
        'Motorola Moto G Stylus 5G': 400,
        'iPhone 13 Pro Max': 1000,
        'iPhone 15': 1200, 
        'iPhone 14': 850
    }
    average = sum(phone_models.values()) / len(phone_models)

    try:
        sql_to_get_user_id = text(f'''select id from {SCHEMA_NAME}.app_users where email = :email''')
        result = session.execute(sql_to_get_user_id, {'email': user_email}).first()
        if result is not None:
            user_id = result[0]
        else:
            # Handle the case where no user is found
            return {"error": "User not found"}, 404
        user = session.query(AppUsers).get(user_id)
        if not user:
            return {"error": "User not found"}, 404

        # Define SQL based on type
        if type == 'allTime':
            sql_query = text(f'''SELECT EXTRACT(YEAR FROM generated_at) AS time_unit, 
                json_agg(json_build_object('device_type', device_type, 'total_score', total_score)) AS devices
                FROM {SCHEMA_NAME}.api_tracking WHERE app_user_id = :user_id
                GROUP BY time_unit ORDER BY time_unit;
            ''')
            params = {'user_id': user_id}
        elif type == 'yearly':
            sql_query = text(f'''
                SELECT EXTRACT(MONTH FROM generated_at) AS time_unit, 
                json_agg(json_build_object('device_type', device_type, 'total_score', total_score)) AS devices
                FROM {SCHEMA_NAME}.api_tracking
                WHERE EXTRACT(YEAR FROM generated_at) = :year AND app_user_id = :user_id
                GROUP BY time_unit ORDER BY time_unit;
            ''')
            params = {'year': year, 'user_id': user_id}
        elif type == 'monthly':
            sql_query = text(f'''
                SELECT EXTRACT(WEEK FROM generated_at) AS time_unit, 
                json_agg(json_build_object('device_type', device_type, 'total_score', total_score)) AS devices
                FROM {SCHEMA_NAME}.api_tracking
                WHERE EXTRACT(YEAR FROM generated_at) = :year AND EXTRACT(MONTH FROM generated_at) = :month AND app_user_id = :user_id
                GROUP BY time_unit ORDER BY time_unit;
            ''')
            params = {'year': year, 'month': month, 'user_id': user_id}
        elif type == 'weekly':
            sql_query = text(f'''SELECT 
                                TO_CHAR(generated_at, 'MM/DD') AS time_unit,
                                json_agg(json_build_object('device_type', device_type, 'total_score', total_score)) AS devices
                            FROM 
                                {SCHEMA_NAME}.api_tracking
                            WHERE 
                                EXTRACT(YEAR FROM generated_at) = :year
                                AND EXTRACT(WEEK FROM generated_at) = :week
                                AND app_user_id = :user_id
                            GROUP BY 
                                time_unit
                            ORDER BY 
                                time_unit;
                             ''')
            params = {'year': year, 'week': week, 'user_id': user_id}
        else:
            return {"error": "Invalid type specified"}, 400

        # Execute query
        result = session.execute(sql_query, params)
        data = [dict(zip(['time_unit', 'devices'], row)) for row in result]
        response = []
        
        # Calculate dollars saved
        for record in data:
            dollars_saved = 0
            devices = record['devices']
            for device in devices:
                device_type = device['device_type']
                total_score = device['total_score']
                if total_score > 0.75:
                    dollars_saved += phone_models.get(device_type, average)
            response.append({'time_unit': record['time_unit'], 'dollars_saved': dollars_saved})
        
        return response, 200

    except Exception:
        raise
    finally:
        session.close()
        
def save_to_db_UI( user_email, attached_json,total_score,device_type):
    session = Session()  # Create a new session for the thread
    sql_to_get_user_id = text(f'''select id from {SCHEMA_NAME}.app_users where email = :email''')
    result = session.execute(sql_to_get_user_id, {'email': user_email}).first()
    if result is not None:
        app_user_id = result[0]
    else:
        # Handle the case where no user is found
        app_user_id = None
    sql_insert_into_api_tracking = text(f'''
        INSERT INTO {SCHEMA_NAME}.api_tracking (app_user_id, attached_json_encrypted,total_score, device_type, request_origin) 
        VALUES (:app_user_id, (pgp_sym_encrypt(:attached_json,:key)), :total_score, :device_type, 'UI')
    ''')
    try:
        session.execute(sql_insert_into_api_tracking, {
            'app_user_id': app_user_id,
            'attached_json': attached_json,
            'total_score': total_score,
            'device_type': device_type,
            'key': DATA_ENCRYPTION_KEY
        })
        session.commit()
        return {"message": "Data saved successfully"}, 200
    except Exception:
        session.rollback() 
        raise
    finally:
        session.close()
        
        
def get_api_hits(type, year, month, user_email):
    session = Session()  # Create a new session for the thread
    sql_to_get_user_id = text(f'''select id from {SCHEMA_NAME}.app_users where email = :email''')
    result = session.execute(sql_to_get_user_id, {'email': user_email}).first()
    if result is not None:
        app_user_id = result[0]
    else:
        # Handle the case where no user is found
        app_user_id = None
    try:
        if type=='allTime':
            sql_query = text(f'''select count(*) from {SCHEMA_NAME}.api_tracking where app_user_id = :app_user_id''')
            result = session.execute(sql_query, {'app_user_id': app_user_id}).first()
            return [{'count': result[0]}], 200
        elif type == 'yearly' and year:
            sql_query = text(f'''select EXTRACT(year FROM generated_at) AS Year, count(*) from {SCHEMA_NAME}.api_tracking 
                            WHERE EXTRACT(YEAR FROM generated_at) = :year AND app_user_id = :user_id GROUP BY Year ORDER BY Year''')
            result = session.execute(sql_query, {'year': year, 'user_id': app_user_id})
            column_name = ['Year', 'count']
        elif type == 'monthly' and year and month:
            sql_query = text(f'''select EXTRACT(MONTH FROM generated_at) AS month, count(*) from {SCHEMA_NAME}.api_tracking 
                            WHERE EXTRACT(YEAR FROM generated_at) = :year AND EXTRACT(MONTH FROM generated_at)=:month AND app_user_id = :user_id GROUP BY month ORDER BY month''')
            result = session.execute(sql_query, {'year': year, 'month': month, 'user_id': app_user_id})
            column_name = ['month', 'count']
        data = [dict(zip(column_name, row)) for row in result]
        if not data:
            data = [{col: 0 for col in column_name}]
        if data is not None:
            return data, 200
        else:
            return {"message": "No data found"}, 404    
    except Exception as e:
        from env import SENTRY_DSN
        if SENTRY_DSN:
            sentry_sdk.capture_exception(e)
        return {"error": "something went wrong"}, 500
    finally:
        session.close() 
        
        
def get_dashboard_reports(user_email):
    session = Session()  # Create a new session for the thread
    sql_to_get_user_id = text(f'''select id from {SCHEMA_NAME}.app_users where email = :email''')
    result = session.execute(sql_to_get_user_id, {'email': user_email}).first()
    if result is not None:
        app_user_id = result[0]
    else:
        # Handle the case where no user is found
        return {"message": "No user found with the provided email."}, 404
    sql_query = text(f'''SELECT udr.includechart,udr.timeframe,rt.chart_name from {SCHEMA_NAME}.user_dashboard_report udr join {SCHEMA_NAME}.report_templates rt ON udr.template_id = rt.id where email = :user_email''')
    try:
        result = session.execute(sql_query, {'user_email': user_email}).all() 
        if result is not None:
            column_names =  ['includechart','timeframe','chart_name']
            res = [dict(zip(column_names, row)) for row in result]
            return res, 200
        else:
            return {"message": "No data found"}, 404    

    finally:
        session.close()

def getDataFromPromptLayer(input):

    address_parts = []
    if input.get("cust_street"):
        address_parts.append(input["cust_street"])
    if input.get("cust_city"):
        address_parts.append(input["cust_city"])
    if input.get("cust_state"):
        address_parts.append(input["cust_state"])
    if input.get("zip_code"):
        address_parts.append(input["zip_code"])
    
    full_address = ", ".join(address_parts)
    
    return classify_customer_interaction(input["customer_name"],input["email"], full_address,input["gender"],input["zip_code"],input["cust_city"])

def processLayersInParallel(currentlayers, data):
    final = {}
    updatedItems = []

    with ThreadPoolExecutor(max_workers=10) as executor:
        future_to_item = {executor.submit(processItem, item, data): item for item in currentlayers}

        for future in as_completed(future_to_item):
            updated_item, layer_data = future.result()
            updatedItems.append(updated_item)
            
            key = list(layer_data.keys())[0]
            final[key] = layer_data[key]

    return updatedItems, final

def processItem(item, data):
    if item["layer_value"] == 'ai_prompt_layer_controller':
        promptLayerData = getDataFromPromptLayer(data['input_string'])
        item['score'] = promptLayerData['score']
        item['reason'] = promptLayerData['reason']
        layer_data = {'Identity Signal': promptLayerData}
    else:
        layer_data = getattr(fortressController, item["layer_value"])(data['input_string'])
        if isinstance(layer_data, str):
            layer_data = json.loads(layer_data)
        layerResult = list(layer_data.values())[0]
        item['score'] = layerResult['score']
        item['reason'] = layerResult['reason']
        item['summary'] = layerResult['Summary']
    return item, layer_data

def get_usage_data(type, year, month, week, user_email):
    session = Session()
    try:
        user_id_result = session.execute(
            text(f'''SELECT created_at, sub FROM {SCHEMA_NAME}.app_users WHERE email = :email'''), 
            {'email': user_email}
        ).first()

        if not user_id_result:
            print("User not found")
            return {"error": "User not found"}, 404
        
        sql_to_get_user_id = text(f'''select id from {SCHEMA_NAME}.app_users where email = :email''')
        result = session.execute(sql_to_get_user_id, {'email': user_email}).first()
        if result is not None:
            app_user_id = result[0]

        created_at, app_user_sub = user_id_result
        # Get hits data
        if type == 'allTime':
            sql_query = text(f'''SELECT COUNT(*) FROM {SCHEMA_NAME}.api_tracking WHERE app_user_id = :user_id''')
            params = {'user_id': app_user_id}
        elif type == 'yearly':
            sql_query = text(f'''SELECT COUNT(*) FROM {SCHEMA_NAME}.api_tracking WHERE EXTRACT(YEAR FROM generated_at) = :year AND app_user_id = :user_id''')
            params = {'year': year, 'user_id': app_user_id}
        elif type == 'monthly':
            sql_query = text(f'''SELECT COUNT(*) FROM {SCHEMA_NAME}.api_tracking WHERE EXTRACT(YEAR FROM generated_at) = :year AND EXTRACT(MONTH FROM generated_at) = :month AND app_user_id = :user_id''')
            params = {'year': year, 'month': month, 'user_id': app_user_id}
        elif type == 'weekly':
            sql_query = text(f'''SELECT COUNT(*) FROM {SCHEMA_NAME}.api_tracking WHERE EXTRACT(YEAR FROM generated_at) = :year AND EXTRACT(WEEK FROM generated_at) = :week AND app_user_id = :user_id''')
            params = {'year': year, 'week': week, 'user_id': app_user_id}
        else:
            return {"error": "Invalid type specified"}, 400
        total_hit = session.execute(sql_query,params).scalar()
        
        # TBF
        transaction_rate = 1000

        if type == 'allTime': #
            monthsDiff = calculateMonthsDiff(created_at)
            months = 1 if monthsDiff == 0 else monthsDiff
            transactions = transaction_rate * months
            return {'total_hit': total_hit, 'total_avlbl_transaction': transactions}, 200
        elif type == 'yearly':
            transactions = transaction_rate * 12
            return {'total_hit': total_hit, 'total_avlbl_transaction': transactions}, 200
        elif type == 'monthly':
            return {'total_hit': total_hit, 'total_avlbl_transaction': transaction_rate}, 200
        elif type == 'weekly':
            return {'total_hit': total_hit, 'total_avlbl_transaction': transaction_rate}, 200



    finally:
        session.close()

def calculateMonthsDiff(created_at):
    if isinstance(created_at, str):
        created_at = datetime.strptime(created_at, '%Y-%m-%d %H:%M:%S.%f')
    now = datetime.now()
    months_difference = (now.year - created_at.year) * 12 + now.month - created_at.month
    return months_difference

def get_user_created_time(user_email):
    session = Session()
    try:
        sql_query = text(f'''SELECT created_at FROM {SCHEMA_NAME}.app_users WHERE email = :user_email''')
        result = session.execute(sql_query, {'user_email': user_email}).first()
        return {'created_at': result[0]}, 200

    finally:
        session.close()
        
async def upload_file(file_content: bytes, filename: str, UPLOAD_FOLDER: str, user_email: str):
    """
    Upload file function compatible with FastAPI's UploadFile.
    
    Args:
        file_content: The file content as bytes
        filename: The original filename
        UPLOAD_FOLDER: The folder to save the file
        user_email: The user's email
    
    Returns:
        uploadCSVInfoId: The ID of the uploaded file record
    """
    session = Session()
    try:
        if file_content:
            app_user_id = None
            sql_to_get_user_id = text(f'''select id from {SCHEMA_NAME}.app_users where email = :email''')
            result = session.execute(sql_to_get_user_id, {'email': user_email}).first()
            if result is not None:
                app_user_id = result[0]
            
            original_filename = secure_filename(filename)
            unique_filename = str(uuid.uuid4()) + "_" + original_filename
            
            # Ensure upload folder exists
            os.makedirs(UPLOAD_FOLDER, exist_ok=True)
            
            # Write file content to disk
            file_path = os.path.join(UPLOAD_FOLDER, unique_filename)
            with open(file_path, 'wb') as f:
                f.write(file_content)
            
            query = text(f"""
                INSERT INTO {SCHEMA_NAME}.uploadCSVInfo (filename, uniqueFilename, status, app_user_id) 
                VALUES (:filename, :uniqueFilename, :status, :user_id) RETURNING id
            """)
            result = session.execute(query, {
                "filename": original_filename,
                "uniqueFilename": unique_filename,
                "status": 'uploaded',
                "user_id": app_user_id
            })
            
            uploadCSVInfoId = result.scalar()
            session.commit()
            return uploadCSVInfoId



    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
        
def analyze_columns(uploadCSVInfoId,unique_columns=None, usefulness_weight=0.7, dqm_weight=0.3, threshold=0.5):
    session = Session()  

    try:
        query = text(f"SELECT uniqueFilename FROM {SCHEMA_NAME}.uploadCSVInfo WHERE id = :uploadCSVInfoId")
        result = session.execute(query, {"uploadCSVInfoId": uploadCSVInfoId}).fetchone()

        if not result:
            return {"message": "File not found for the given ID"}, 404

        unique_filename = result[0]
        file_path = os.path.join('uploads/', unique_filename)

        if not os.path.exists(file_path):
            return {"message": "File not found on server"}, 404

        with open(file_path, mode='r') as csv_file:
            csv_reader = csv.reader(csv_file)
            headers = next(csv_reader)

        df = pd.read_csv(file_path)

        transformed_list = []
        total_rows = len(df)

        usefulness_weights = {
            "stability": 0.4,
            "missing_percentage": -0.6,
            "unique_count": 0.5,
            "mode_frequency": 0.3,
            "average_word_count": 0.5
        }
        dqm_weights = {
            "variance": 0.8,
            "entropy": 0.7,
            "unique_count": 0.5
        }

        usefulness_total_weights = sum(usefulness_weights.values())
        dqm_total_weights = sum(dqm_weights.values())

        for col in df.columns:
            non_null_count = df[col].notnull().sum()
            stability = non_null_count / total_rows
            missing_rows = df[col].isnull().sum()
            missing_percentage = (missing_rows / total_rows) * 100
            unique_count = df[col].nunique()
            column_type = df[col].dtype
            mode_frequency = 0
            variance = 0
            entropy_value = 0
            average_word_count = 0
            if np.issubdtype(column_type, np.number):
                variance = df[col].var() if len(df[col].dropna()) > 1 else 0
            elif np.issubdtype(column_type, np.object_) or column_type.name == 'category':
                mode_frequency = df[col].value_counts(normalize=True, dropna=False).iloc[0] if unique_count > 0 else 0
                entropy_value = entropy(df[col].value_counts(normalize=True), base=2) if unique_count > 1 else 0
            if column_type == 'object' and df[col].apply(lambda x: isinstance(x, str)).any():
                average_word_count = df[col].dropna().apply(lambda x: len(str(x).split())).mean()

            usefulness_score = (
                stability * usefulness_weights["stability"] +
                (1 - missing_percentage / 100) * usefulness_weights["missing_percentage"] +
                (unique_count / total_rows) * usefulness_weights["unique_count"] +
                mode_frequency * usefulness_weights["mode_frequency"] +
                average_word_count * usefulness_weights["average_word_count"]
            ) / usefulness_total_weights
            data_quality_metric = (
                variance * dqm_weights["variance"] +
                entropy_value * dqm_weights["entropy"] +
                (unique_count / total_rows) * dqm_weights["unique_count"]
            ) / dqm_total_weights
            combined_score = (usefulness_score * usefulness_weight) + (data_quality_metric * dqm_weight)
            min_score = 0
            max_score = 1

            normalized_combined_score = (combined_score - min_score) / (max_score - min_score)
            normalized_combined_score = np.clip(normalized_combined_score, 0, 1)
            usable = "true" if normalized_combined_score >= threshold else "false"
            transformed_entry = {
                "column_name": col,           
                "usable": usable
            }
            transformed_list.append(transformed_entry)
            if unique_columns:
                df = df.drop(columns=[col.strip() for col in unique_columns if col.strip() in df.columns])

            missing_threshold = 0.2 * total_rows
            columns_to_drop = df.columns[df.isnull().sum() > missing_threshold]
            df = df.drop(columns=columns_to_drop)
            
        session.close()
        
        return {
            "columns": transformed_list,
            "message": "Column analysis completed."
        }, 200



    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
        
def store_selected_columns(uploadCSVInfoId, selected_columns):
    session = Session()
    try:
        query = text(f"SELECT id, filename, created_at FROM {SCHEMA_NAME}.uploadCSVInfo WHERE id = :uploadCSVInfoId")
        query2 = text(f"""
                        SELECT email, first_name  
                        FROM {SCHEMA_NAME}.app_users au
                        JOIN {SCHEMA_NAME}.uploadcsvinfo u ON u.app_user_id = au.id
                        WHERE u.id = :id
                    """)
        result = session.execute(query, {"uploadCSVInfoId": uploadCSVInfoId}).fetchone()
        user_info = session.execute(query2, {"id":result[0]}).fetchone()
        email =user_info [0]
        user_name = user_info[1].capitalize()
        filename = result[1]
        created_at = result[2].strftime("%d %B, %Y")
        if not result:
            return {"message": "uploadCSVInfoId not found"}, 404

        insert_query = text(f"""
            INSERT INTO {SCHEMA_NAME}.selectedColumns (uploadCSVInfo_id, selectedColumns) 
            VALUES (:uploadCSVInfoId, :selectedColumns)
        """)
        session.execute(insert_query, {
            "uploadCSVInfoId": uploadCSVInfoId,
            "selectedColumns": json.dumps(selected_columns)  # Store as a JSONB object
        })

        # Commit the transaction
        session.commit()
        image_path = "https://logoforfortza.netlify.app/tdlogohorizontal.png"

# Create the HTML image tag
        html_image_tag = f'<img src="{image_path}" alt="Fortza Logo">'

        html_content = f"""
        <!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Fortza Notification</title>
</head>
<body style="font-family: Arial, sans-serif; margin: 0; padding: 0; background-color: #e5e5e5;">

    <div style="width: 100%; max-width: 650px; margin: 0 auto; background-color: #ffffff; padding: 20px; border-radius: 10px; box-shadow: 0 0 10px rgba(0, 0, 0, 0.1);">
        
        <!-- Header -->
        <div style="background-color: #062141; color: #ffffff; padding: 10px; text-align: center; border-radius: 10px 10px;">
            <h1 style="font-family: Playfair Display; font-size: 96px; font-weight: 600; text-align: center; margin: 0px;">FORTZA</h1>
            <p style="font-family: Helvetica Neue; font-size: 23px; font-style: italic; font-weight: 400; text-align: center; margin: 0px;">Customized Transaction Security and</p>
            <p style="font-family: Helvetica Neue; font-size: 23px; font-style: italic; font-weight: 400; text-align: center; margin: 0px;">Advanced Fraud Detection Solutions</p>
        </div>

        <!-- Main Content -->
        <div style="margin-top: 20px; font-size: 16px; line-height: 1.6; color: #333333; padding: 30px;">
            <p>Dear {user_name}, </p>
            <p>Thank you for using the Anomaly Detection workshop by Fortza. We have successfully received your request to train your model using the provided CSV file with the following details:</p>
            <ul>
                <li><strong>File Name and ID:</strong> {filename} ({uploadCSVInfoId})</li>
                <li><strong>Submission Date:</strong> {created_at}</li>
            </ul>
            <p>The training process will begin shortly, and you will be notified once it is complete. If you have any questions or require further assistance, please do not hesitate to contact our support team.</p>

            <!-- How do we train your model? -->
            <div>
                <h2 style="font-size: 20px; color: #062141; margin-bottom: 10px; background: linear-gradient(180deg, #DEEBFB 0%, #848C95 100%); padding: 2px; border-radius: 8px; text-align: center;">How do we train your model?</h2>
                <p>
                    We use advanced machine learning algorithms to teach your model how to identify anomalies. This involves supplying the model large volumes of real-world transaction data, including both 
                    legitimate and flagged examples, to help it learn the subtle differences and develop an understanding of normal transaction behavior. The model is designed to recognize complex 
                    patterns, such as unusual spending habits, discrepancies in geolocation, or mismatches in user details, making it highly capable of predicting and flagging anomalies. 
                    Through validation, we extensively test the model to ensure it performs well and adapts to your specific needs, guaranteeing reliability before deployment.
                </p>
            </div>

            <!-- What to expect -->
            <div>
                <h2 style="font-size: 20px; color: #062141; margin-bottom: 10px; background: linear-gradient(180deg, #DEEBFB 0%, #848C95 100%); padding: 2px; border-radius: 8px; text-align: center;">What to expect...</h2>
                <p>
                    Once your model is trained, you can expect a highly tailored and effective fraud detection system that adapts to your business’ needs. Designed to identify patterns unique to your operations, it provides 
                    actionable insights that empower better decision-making. As your business grows, the system will scale seamlessly, ensuring its fraud detection capabilities keep pace with your expanding needs. Through 
                    continuous improvement, your model will learn from new data over time, becoming smarter and more effective and providing you an adaptable solution to stay ahead of fraud.
                </p>
            </div>
        </div>

        <!-- Footer -->
        <div style="margin-top: 40px; text-align: center; font-size: 14px; color: #7c7c7c;">
            <p>Best regards,<br>The Fortza Team</p>
            {html_image_tag}
        </div>
    </div>

</body>
</html>

        """
                
        body2 = f"""
                <html>
                <body>
                    <p>Dear User,</p>
                    <p>We have received a request to train the model based on the CSV file with the following details:</p>
                    <ul>
                    <li><strong>CSV File ID:</strong> {uploadCSVInfoId}/li>
                    </ul>
                    <br>
                    <p>Best regards,<br> The Model Training Team</p>
                </body>
                </html>
                """
        to_emails = ALLEMAILS.split(",")

        # Create the list of To objects
        to_email_objects = [To(email.strip()) for email in to_emails]
        send_email_with_attachment(email,"Model training request",html_content)
        send_email_with_attachment(to_email_objects,"Model training request",body2)

        # Return a success message
        return {"message": "Selected columns stored successfully."}, 201



    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
        
    
def get_user_uploads(user_email):
    
    session = Session()
    try:
        # Step 1: Fetch the user ID based on the email from the app_users table
        user_query = text(f"SELECT id FROM {SCHEMA_NAME}.app_users WHERE email = :email")
        user_result = session.execute(user_query, {"email": user_email}).fetchone()

        if not user_result:
            return {"message": "User not found"}, 404

        # Get the app_user_id from the query result
        app_user_id = user_result[0]

        # Step 2: Fetch all uploaded files by this user from the uploadCSVInfo table
        uploads_query = text(f"""
            SELECT filename, uniqueFilename, status, created_at 
            FROM {SCHEMA_NAME}.uploadCSVInfo 
            WHERE app_user_id = :app_user_id
        """)
        uploads_result = session.execute(uploads_query, {"app_user_id": app_user_id}).fetchall()

        # Step 3: Prepare the response
        uploads_list = [
            {
                "filename": row[0],
                "uniqueFilename": row[1],
                "status": row[2],
                "uploaded_at": row[3]
            }
            for row in uploads_result
        ]

        # If no uploads are found
        if not uploads_list:
            return {"message": "No uploads found for the user"}, 404
        
        

        # Return the list of uploads
        return {
            "uploads": uploads_list,
            "message": "Uploads retrieved successfully"
        }, 200



    finally:
        session.close() 
        
        
def send_email_with_attachment( to_email, subject, body):
    # Construct the Mail object
    message = Mail(
        from_email='fortzadnr@t.digital',
        to_emails=to_email,
        subject=subject,
        html_content=body)
    sg = SendGridAPIClient(os.environ.get('SENDGRID_API_KEY'))
    sg.send(message)
        
def create_quota_warning_email(user_email, quota_usage_percentage, user_name, current_plan, subscription_start_date, subscription_end_date):
    """Create an email body with a visual representation of quota usage."""

    # Construct the HTML body for the email with a visual representation
    image_path = "https://logoforfortza.netlify.app/tdlogohorizontal.png"

# Create the HTML image tag
    html_image_tag = f'<img src="{image_path}" alt="Fortza Logo">'
    html_content = f"""
<!DOCTYPE html>
<html lang="en">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Fortza Notification</title>
</head>
<body style="font-family: Arial, sans-serif; margin: 0; padding: 0; background-color: #e5e5e5;">

    <div style="width: 100%; max-width: 650px; margin: 0 auto; background-color: #ffffff; padding: 20px; border-radius: 10px; box-shadow: 0 0 10px rgba(0, 0, 0, 0.1);">
        
        <!-- Header -->
        <div style="background-color: #062141; color: #ffffff; padding: 10px; text-align: center; border-radius: 10px 10px;">
            <h1 style="font-family: Playfair Display; font-size: 96px; font-weight: 600; text-align: center; margin: 0px;">FORTZA</h1>
            <p style="font-family: Helvetica Neue; font-size: 23px; font-style: italic; font-weight: 400; text-align: center; margin: 0px;">Customized Transaction Security and</p>
            <p style="font-family: Helvetica Neue; font-size: 23px; font-style: italic; font-weight: 400; text-align: center; margin: 0px;">Advanced Fraud Detection Solutions</p>
        </div>

        <!-- Main Content -->
        <div style="margin-top: 20px; font-size: 16px; line-height: 1.6; color: #333333; padding: 30px;">
            <p>Dear {user_name}, </p>
            <p>
              You’ve reached 80% of your current plan’s transaction capacity—it's great to see you maximizing Fortza for your fraud detection needs. We hope it’s delivering real value to your operations.
              As a heads-up, once you reach 100% of your plan’s usage, you’ll need to upgrade to the next transaction tier to continue submitting transactions. If an upgrade isn’t selected, additional submissions will pause until your subscription cycle resets.
            </p>
            <p>
              To avoid any disruptions, consider exploring our flexible upgrade options to match your growing needs. We're here to help—reach out to us if you have any questions or need assistance!
            </p>
            <p>
                <strong>Current Plan:</strong> {current_plan}
                <br>
                <strong>Plan Start Date:</strong> {subscription_start_date}
                <br>
                <strong>Plan End Date:</strong> {subscription_end_date}
                <br>
            </p>

            <!-- Learn about other plans -->
            <div>
                <h2 style="font-size: 20px; color: #062141; margin-bottom: 10px; background: linear-gradient(180deg, #DEEBFB 0%, #848C95 100%); padding: 2px; border-radius: 8px; text-align: center;">Learn about our other plans</h2>
                <p><strong>Foundation</strong><br>
                The Foundation Plan offers robust fraud protection for small to medium-sized businesses, safeguarding up to 5,000 transactions monthly. Powered by our advanced Name Recognition and Email Recognition layers, this plan provides essential security without the complexity of advanced features. It is equipped with 6 sophisticated layers, providing your business with foundational fraud detection solutions. This reliable solution ensures peace of mind for businesses seeking simple, yet powerful fraud detection.</p>

                <p><strong>Professional</strong><br>
                Our Professional Plan scales up your fraud detection, covering up to 50,000 transactions monthly. With enhanced Zip Code Proximity and Identity Signal layers, plus all the features of the Base Plan, it’s a comprehensive solution for growing businesses needing more advanced fraud prevention tools.</p>

                <p><strong>Enterprise</strong><br>
                The Enterprise Plan delivers unparalleled fraud protection, supporting high-volume transactions with advanced AI layers, including our most sought-after features: Encoder-Decoder Language and Intenso. With coverage for 50,000+ transactions monthly and all the features of the Mid Plan, it’s the most comprehensive and cutting-edge fraud detection solution tailored for large enterprises. Contact us today for custom pricing to meet your organization’s specific needs.</p>
            </div>
        </div>

        <!-- Footer -->
        <div style="margin-top: 40px; text-align: center; font-size: 14px; color: #7c7c7c;">
            <p>Best regards,<br>The Fortza Team</p>
            {html_image_tag}
        </div>
    </div>

</body>
</html>

"""

    # Define the subject of the email
    subject = f"Quota Alert: {quota_usage_percentage}% Usage"

    # Send the email using the previously defined function
    send_email_with_attachment(user_email, subject, html_content)
    
def get_user_transaction_limit():
    resp = {
        "tier": "summit",
        "usage": 3,
        "transaction_limit": 7000
    }
    # TBF
    return resp, 200
        
def getUserTransactionLimitByUserId(user_id):
    session = Session()
    try:
        user_query = text(f'''SELECT 
                                COUNT(ap.id) AS transaction_count
                            FROM 
                                {SCHEMA_NAME}.app_users a
                            JOIN 
                                {SCHEMA_NAME}.api_tracking ap
                            ON 
                                ap.app_user_id = a.id
                            WHERE 
                                EXTRACT(YEAR FROM ap.generated_at) = date_part('year', current_timestamp)
                                AND EXTRACT(MONTH FROM ap.generated_at) = date_part('month', current_timestamp)
                                AND a.id = :id;
                            ''')
        user_result = session.execute(user_query, {"id": user_id}).fetchone()
        return user_result[0] if user_result else 0

    finally:
        session.close()

def get_user_identity(access_token, id_url):
    headers = {"Authorization": f"Bearer {access_token}"}
    response = requests.get(id_url, headers=headers)
    return response.json()  # Contains organization_id and user details

def validate_org_id(org_id):
    session = Session()
    try:
        user = session.query(SalesforceUser).filter_by(org_id=org_id['organization_id']).first()
        if user:
            return user.token
        else:
            token = add_org_id(org_id['organization_id'])
            return token

    finally:
        session.close()
        
def generate_salesforce_token(org_id):
    timestamp = str(int(time.time()))
    salt = os.urandom(16).hex()  
    data_to_hash = f"{org_id}{timestamp}{salt}"

    sha256_hash = hashlib.sha256(data_to_hash.encode()).hexdigest()

    return sha256_hash
    
def add_org_id(org_id):
    session = Session()
    try:
        token = generate_salesforce_token(org_id)
        new_user = SalesforceUser(org_id=org_id,token = token)
        session.add(new_user)
        session.commit()
        return token

    finally:
        session.close()
        
def get_salesforce_token(org_id):
    session = Session()
    try:
        user = session.query(SalesforceUser).filter_by(org_id=org_id).first()
        if user:
            return {'token':user.token}
        else:
            return {'error': 'User not found'}

    finally:
        session.close()
        
def update_salesforce_build_and_layers(data):
    session = Session()
    try:
        attached_json_string = json.dumps(data["attached_json"]) if "attached_json" in data and data["attached_json"] is not None else None
        sql = text(f'UPDATE {SCHEMA_NAME}.builds SET build_name = :build_name, attached_json_string = :attached_json WHERE id = :id')
        session.execute(sql, {
            'build_name': data["build_name"],
            'attached_json': attached_json_string,  
            'id': data["buildId"]
        })
        session.flush()
        sql_delete = text(f'DELETE FROM {SCHEMA_NAME}.build_layers WHERE build_id = :build_id')
        session.execute(sql_delete,{'build_id':data["buildId"]})
        sql_insert = f'INSERT INTO {SCHEMA_NAME}.build_layers (build_id, layer_id, weight, is_fatal_active) VALUES '
        values = []
        for layer in data["layers"]:
            layer_weight = 'NULL' if layer.get("weight", 'NA') == 'NA' else layer.get("weight", 'NULL')
            is_fatal_bit = '1' if layer["is_fatal_active"] else '0'
            values.append(f"({data['buildId']}, {layer['layer_id']}, {layer_weight}, {is_fatal_bit}::bit)")
        sql_insert += ', '.join(values) 
        session.execute(text(sql_insert))
        session.commit()
        return {'message': 'Build and layers updated successfully'}, 201
        

        
    except Exception:
        session.rollback()
        raise
    finally:
        session.close()
        
def salesforce_get_layers_data_by_api_token(api_token,data):
    session = Session()
    try:
        sql_to_verify_token = text(f'SELECT token FROM {SCHEMA_NAME}.builds')
        access_token = session.execute(sql_to_verify_token).all()
        access_token_strings = [t[0] for t in access_token if t[0] is not None]
        if 'input_string' not in data:
            return {"error": "Missing required key: input_string"}, 400
        validate_input_data = validate_input(data["input_string"])
        if api_token not in access_token_strings:
            return {"error": "Invalid token"}, 401
        elif (validate_input_data != []):
            return {"error": validate_input_data}, 400
        sql_to_get_build_data = text(f'''
        WITH base_query AS(
            SELECT 
            b.id as build_id, b.build_name as build_name, b.attached_json_string as attached_json, b.token as token, bl.layer_id as layer_id, bl.weight as weight, bl.is_fatal_active as is_fatal_active, CONCAT(fl.layer_value, '_controller') as layer_value
            FROM {SCHEMA_NAME}.builds b
            INNER JOIN {SCHEMA_NAME}.build_layers bl ON b.id = bl.build_id
            INNER JOIN {SCHEMA_NAME}.fortza_layers fl ON fl.id = bl.layer_id 
            where b.token = :token
        )
        SELECT 
            build_id,
            build_name,
            attached_json,
            token,
            json_agg(
                json_build_object(
                    'layer_id',layer_id,
                    'weight',weight,
                    'is_fatal_active',is_fatal_active,
                    'layer_value',layer_value
                )
            ) AS layers
        FROM base_query
        GROUP BY
            build_id,
            build_name,
            attached_json,
            token
        ORDER BY 
            build_id
    ''')

        result_build_data = session.execute(sql_to_get_build_data, {'token': api_token}).first()
        column_names = ["build_id", "build_name", "attached_json", "token", "layers"]
        result_build_data_dict = dict(zip(column_names, result_build_data))
        
        total_score = 0.00
        reasons= ''
        summarys = ''
        updatedLayers , final = processLayersInParallel(result_build_data_dict["layers"],data)
        if 'Zip Code Proximity' in final:
            final['Zip Code Proximity']['layer'] = 'Zip Code Proximity'

        if 'Name Recognition' in final:
            final['Name Recognition']['layer'] = 'Name Recognition'

        if 'Email Recognition' in final:
            final['Email Recognition']['layer'] = 'Email Recognition'

        for layer in updatedLayers:
            score = float(layer['score'])
            reason = layer['reason']
            summary = layer['summary'] if 'summary' in layer else ""
            weight = float(layer.get('weight')) if layer.get('weight') not in (None, '') else None
            if layer['is_fatal_active'] == '1':
                if score > 0.74:
                    total_score = score
                    reasons = reason
                    summarys = summary
                    break 
                else:
                    reasons += reason
                    summarys += summary
            else:
                reasons += reason
                summarys += summary
                if weight:
                    total_score += weight * score/100
        res = fortressController.ai_layer_analysis_controller({'reason':reasons, 'summary':summarys})
        final['total_score'] = round(total_score, 2)
        final['result'] = json.loads(res)['GenAI_Vision']
        return final, 200

    finally:
        session.close() 
        
        
        
def save_salesforce_user_in_db(client_secret, client_id, org_id, org_url):
    session = Session()
    try:
        # Check if the org_id already exists in the database
        existing_user = session.query(SalesforceUser).filter_by(org_id=org_id).first()
        token = generate_salesforce_token(org_id)
        if existing_user:
            # If org_id exists, update the existing record
            existing_user.client_secret = client_secret
            existing_user.client_id = client_id
            
        else:
            # If org_id doesn't exist, create a new record
            new_user = SalesforceUser(
                client_id=client_id,
                client_secret=client_secret,
                org_id=org_id,
                token = token,
                org_url = org_url
            )
            session.add(new_user)
        
        session.commit()

    except Exception:
        session.rollback()
        raise
    finally:
        session.close()

        
def get_salesforce_user_by_org_id(org_id):
    session = Session()
    try:
        user = session.query(SalesforceUser).filter_by(org_id=org_id).first()
        if user:
            return {
                "client_id": user.client_id,
                "client_secret": user.client_secret,
                "token": user.token,
                "org_url": user.org_url
            }
        else:
            return None

    finally:
        session.close()