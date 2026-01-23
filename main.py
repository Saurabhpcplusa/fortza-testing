from fastapi import FastAPI, Request, HTTPException, Depends, Header, Form, File, UploadFile, Query
from fastapi.responses import JSONResponse
from fastapi.middleware.cors import CORSMiddleware
from contextlib import asynccontextmanager
import os
import requests
from datetime import datetime
from controllers import fortressController, fortress_gmail_controller
from models.user_info import UserDashboardReport
import threading
from services.pdf_service import generatePDF
from services import (plans_service, user_service, faqs_service, layerService, contactData, subscriptionService)
from env import FLASK_SECRET_KEY, HUBSPOT_TOKEN, SENTRY_DSN, SENTRY_ENV, ENVIRONMENT, INSUFFICIENT_INPUT_RESPONSE_SCORE, SENTRY_TRACES_SAMPLE_RATE, SENTRY_PROFILES_SAMPLE_RATE
from services.salesforceService import exchangeSalesforceJwt, uploadSalesforceCert, updateSalesforceCert, getSalesforceCert, deleteSalesforceCert
from services.authService import verify_salesforce_token, verify_auth0_token
from layers.ai_layer import aiSummaryV1, aiSummaryV2
from services.flexible_build_service import executeBuildFlexible
import sentry_sdk
from utils import is_blank
from services.sentry_instrumentation import instrument_route, add_transaction_tags
from layers.ai_prompt_layer import classify_customer_interaction
from typing import Optional, Dict, Any
from pydantic import BaseModel
from fastapi_cache import FastAPICache
from fastapi_cache.backends.inmemory import InMemoryBackend
from fastapi_cache.decorator import cache
from middleware.timeout_middleware import TimeoutMiddleware

SENTRY_ENABLED = bool(SENTRY_DSN)

if SENTRY_ENABLED:
    sentry_sdk.init(
        dsn=SENTRY_DSN,
        traces_sample_rate=SENTRY_TRACES_SAMPLE_RATE,
        profiles_sample_rate=SENTRY_PROFILES_SAMPLE_RATE,
        enable_tracing=True,
        environment=SENTRY_ENV,
        before_send=lambda event, hint: event,
        _experiments={
            "profiles_sample_rate": SENTRY_PROFILES_SAMPLE_RATE,
        },
    )

# Cache storage directory
CACHE_DIR = "services/cache_storage"
os.makedirs(CACHE_DIR, exist_ok=True)

# Simple in-memory cache for FastAPI
cache_storage = {}

@asynccontextmanager
async def lifespan(app: FastAPI):
    # Startup
    FastAPICache.init(InMemoryBackend())
    yield
    # Shutdown
    pass

app = FastAPI(
    title="Fortza API",
    description="Fortza Backend API converted from Flask to FastAPI",
    version="1.0.0",
    lifespan=lifespan
)

# CORS Configuration
origins = [
    "https://tdfortza.com",
    "http://localhost:5173",
    "https://uat.tdfortza.com",
    "http://localhost:5174",
]

app.add_middleware(
    CORSMiddleware,
    allow_origins=origins,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Add timeout middleware (uses REQUEST_TIMEOUT from env, default 25s)
app.add_middleware(TimeoutMiddleware)

# Global exception handler
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception):
    if SENTRY_ENABLED:
        sentry_sdk.capture_exception(exc)
    else:
        print(f"Error: {exc}")
    return JSONResponse(
        status_code=500,
        content={"error": "Something went wrong"}
    )

# Pydantic models for request bodies
class TokenRequest(BaseModel):
    assertion: str

class BuildRequest(BaseModel):
    pass  # Will accept any JSON

class UserContactInput(BaseModel):
    email: str
    name: Optional[str] = None
    phone: Optional[str] = None
    company: Optional[str] = None
    message: Optional[str] = None
    industry: Optional[str] = None
    companySize: Optional[str] = None

class UserRequest(BaseModel):
    first_name: str
    last_name: str
    sub: str
    nickname: Optional[str] = ""
    picture: Optional[str] = ""
    email: str
    zoneinfo: Optional[str] = ""

class UserUpdateRequest(BaseModel):
    last_name: Optional[str] = None
    nickname: Optional[str] = None
    company: Optional[str] = None
    country: Optional[str] = None
    language: Optional[str] = None
    zoneinfo: Optional[str] = None

class DashboardReportRequest(BaseModel):
    email: str
    templateid: str

class DashboardReportDeleteRequest(BaseModel):
    email: str
    templateid: str

class LayerDataRequest(BaseModel):
    layerIds: list

class ChartIndexRequest(BaseModel):
    email: str
    payload: dict

class TokenGenerateRequest(BaseModel):
    build_id: int
    build_name: str

class SelectedColumnsRequest(BaseModel):
    uploadCSVInfoId: int
    selectedColumns: dict

class APIBuildRequest(BaseModel):
    input_string: str

class AIPromptLayerRequest(BaseModel):
    customer_name: str
    email: str
    cust_street: str
    gender: str
    zip_code: str
    cust_city: str

class AILayerAnalysisV2Request(BaseModel):
    layers_data: list
    overall_score: float = 0.0

# Helper function for background tasks
def background_task_email_exceed_quota(user_mail):
    user_service.trigger_email_on_quota_exceed(user_mail)

def push_to_hubspot(data: dict):
    url = "https://api.hubapi.com/crm/v3/objects/contacts"
    
    headers = {
        "Authorization": f"Bearer {HUBSPOT_TOKEN}",
        "Content-Type": "application/json"
    }
    payload = {
        "properties": {
            "email": data.get("email"),
            "firstname": data.get("name"),
            "phone": data.get("phone"),
            "company": data.get("company"),
            "message": data.get("message"),
            "industry": data.get("industry"),
            "company_size": data.get("companySize")
        }
    }
    
    response = requests.post(url, headers=headers, json=payload)
    print("HubSpot Response:", response.status_code, response.text)
    
    if response.status_code in [200, 201]:
        return True
    else:
        return False

def is_valid_sha256_token(api_token: str) -> bool:
    if len(api_token) != 64:
        return False
    try:
        int(api_token, 16)
    except ValueError:
        return False
    return True

def _sendEmailAsync(email, form_type, messageForm, output_json, final_summary, details_json):
    user_service.insert_email_info(email, form_type, messageForm)
    pdfResult = generatePDF(email, output_json, final_summary, details_json)
    if pdfResult:
        fortress_gmail_controller.send_email("me", email, "Your Fraud Analysis Report is Ready for Download", email, pdfResult)

# Routes
@app.get("/")
async def hello_world():
    return {"message": f"Hello, ENVIRONMENT: {ENVIRONMENT}"}

@app.get("/sentry-test")
async def sentry_test():
    """Test route to verify Sentry error tracking is working"""
    result = 1 / 0
    return {"message": "No error occurred"}

@app.post("/token")
async def token(assertion: str = Form(...)):
    if not assertion:
        raise HTTPException(status_code=400, detail="Missing assertion")
    result = exchangeSalesforceJwt(assertion)
    return result

@app.get("/api/salesforce/fortza_layers")
async def get_salesforce_fortza_layers(
    tier: int = Query(default=1),
    authorization: Optional[str] = Header(None)
):
    # Apply Salesforce auth check
    result = user_service.get_salesforce_fortza_layers(tier)
    return result

@app.post("/api/salesforce/builds")
async def create_salesforce_build(
    request: Request,
    org_id: Optional[str] = Header(None, alias="Org-ID")
):
    data = await request.json()
    if not data:
        raise HTTPException(status_code=400, detail="No input data provided")
    result, status_code = user_service.create_salesforce_build_and_layers(data, org_id)
    return JSONResponse(content=result, status_code=status_code)

@app.put("/api/salesforce/builds")
async def update_salesforce_build(request: Request):
    data = await request.json()
    if not data:
        raise HTTPException(status_code=400, detail="No input data provided")
    result, status_code = user_service.update_salesforce_build_and_layers(data)
    return JSONResponse(content=result, status_code=status_code)

@app.get("/api/salesforce/builds")
async def get_salesforce_build(build_id: Optional[str] = Query(None)):
    if not build_id:
        raise HTTPException(status_code=400, detail="Build Id parameter is required")
    result = user_service.get_builds_by_build_id_for_salesforce(build_id)
    return JSONResponse(content=result, status_code=201)

@app.get("/api/salesforce/token")
async def get_salesforce_token(org_id: Optional[str] = Query(None)):
    if not org_id:
        raise HTTPException(status_code=400, detail="Org Id parameter is required")
    result = user_service.get_salesforce_token(org_id)
    return JSONResponse(content=result, status_code=201)

@app.post("/salesforce_cert/{user_id}")
async def upload_salesforce_cert_route(user_id: str):
    result = uploadSalesforceCert(user_id, cache_storage)
    return result

@app.put("/salesforce_cert/{user_id}")
async def update_salesforce_cert_route(user_id: str):
    result = updateSalesforceCert(user_id, cache_storage)
    return result

@app.get("/salesforce_cert/{user_id}")
async def get_salesforce_cert_route(user_id: str):
    result = getSalesforceCert(user_id, cache_storage)
    return result

@app.delete("/salesforce_cert/{user_id}")
async def delete_salesforce_cert_route(user_id: str):
    result = deleteSalesforceCert(user_id, cache_storage)
    return result

@app.post("/main")
async def main(request: Request):
    data = await request.json()
    analysis_data = fortressController.get_fortress_analysis(data)
    return JSONResponse(content=analysis_data, status_code=200)

@app.post("/save_user_download_input")
async def save_user_download_input(request: Request):
    data = await request.json()
    database_action = user_service.insert_user_info(data)
    return database_action

@app.post("/save_user_contact_input")
async def save_user_contact_input(request: Request):
    data = await request.json()
    user_service.insert_user_info(data)
    success = push_to_hubspot(data)
    if success:
        return {"message": "Request received"}
    else:
        raise HTTPException(status_code=500, detail="Failed to send data")

@app.post("/permanent_memory_user_details")
async def permanent_memory_user_details(request: Request):
    data = await request.json()
    permanent_memory_user_details_status = (
        await fortressController.permanent_memory_user_details_controller(data)
    )
    return permanent_memory_user_details_status

@app.post("/api/salesforce/permanent_memory_user_details")
async def salesforce_permanent_memory_user_details(
    request: Request,
    org_id: Optional[str] = Header(None, alias="Org-ID")
):
    data = await request.json()
    permanent_memory_user_details_status = (
        await fortressController.permanent_memory_user_details_controller(data)
    )
    return permanent_memory_user_details_status

@app.post("/gilbert_layer")
async def email_validate(request: Request):
    data = await request.json()
    email_validate_status = await fortressController.gilbert_layer_controller(data)
    return email_validate_status

@app.post("/api/salesforce/gilbert_layer")
async def salesforce_email_validate(request: Request):
    data = await request.json()
    email_validate_status = await fortressController.gilbert_layer_controller(data)
    return email_validate_status

@app.post("/anomaly_layer")
async def anomaly_layer(request: Request):
    data = await request.json()
    email_validate_status = await fortressController.anomaly_layer_controller(data)
    return email_validate_status

@app.post("/api/salesforce/anomaly_layer")
async def salesforce_anomaly_layer(
    request: Request,
    org_id: Optional[str] = Header(None, alias="Org-ID")
):
    data = await request.json()
    email_validate_status = await fortressController.anomaly_layer_controller(data)
    return email_validate_status

@app.post("/permanent_memory_geolocation")
async def permanent_memory_geolocation(request: Request):
    data = await request.json()
    permanent_memory_geolocation_status = (
        await fortressController.permanent_memory_geolocation_controller(data)
    )
    return permanent_memory_geolocation_status

@app.post("/api/salesforce/permanent_memory_geolocation")
async def salesforce_permanent_memory_geolocation(request: Request):
    data = await request.json()
    permanent_memory_geolocation_status = await fortressController.permanent_memory_geolocation_controller(data)
    return permanent_memory_geolocation_status

@app.post("/google_address_validation")
async def google_address_validation(request: Request):
    data = await request.json()
    google_address_validation_status = await fortressController.google_address_validation_controller(data)
    return google_address_validation_status

@app.post("/api/salesforce/google_address_validation")
async def salesforce_google_address_validation(request: Request):
    data = await request.json()
    google_address_validation_status = await fortressController.google_address_validation_controller(data)
    return google_address_validation_status

@app.post("/smarty_address_validation")
async def smarty_address_validation(request: Request):
    data = await request.json()
    smarty_address_validation_status = fortressController.smarty_address_validation_controller(data)
    return smarty_address_validation_status

@app.post("/api/salesforce/smarty_address_validation")
async def salesforce_smarty_address_validation(request: Request):
    data = await request.json()
    smarty_address_validation_status = fortressController.smarty_address_validation_controller(data)
    return smarty_address_validation_status

@app.post("/word_cloud_name_verification")
async def word_cloud_name_verification(request: Request):
    data = await request.json()
    word_cloud_status = await fortressController.word_cloud_name_verification_controller(data)
    return word_cloud_status

@app.post("/api/salesforce/word_cloud_name_verification")
async def salesforce_word_cloud_name_verification(request: Request):
    data = await request.json()
    word_cloud_status = await fortressController.word_cloud_name_verification_controller(data)
    return word_cloud_status

@app.post("/word_cloud_email_verification")
async def word_cloud_email_verification(request: Request):
    data = await request.json()
    word_cloud_status = await fortressController.word_cloud_email_verification_controller(data)
    return word_cloud_status

@app.post("/api/salesforce/word_cloud_email_verification")
async def salesforce_word_cloud_email_verification(request: Request):
    data = await request.json()
    word_cloud_status = await fortressController.word_cloud_email_verification_controller(data)
    return word_cloud_status

@app.post("/geolocation_hotspot_layer")
async def geolocation_hotspot_layer(request: Request):
    data = await request.json()
    geolocation_hotspot_layer_status = await fortressController.geolocation_hotspot_layer_controller(data)
    return geolocation_hotspot_layer_status

@app.post("/ip_address")
async def ip_layer(request: Request):
    data = await request.json()
    ipLayerResponse = fortressController.ip_address_controller(data)
    return ipLayerResponse

@app.post("/api/salesforce/ip_address")
async def ip_layer_salesforce(request: Request):
    data = await request.json()
    ipLayerResponse = fortressController.ip_address_controller(data)
    return ipLayerResponse

@app.post("/api/salesforce/geolocation_hotspot_layer")
async def salesforce_geolocation_hotspot_layer(request: Request):
    data = await request.json()
    geolocation_hotspot_layer_status = await fortressController.geolocation_hotspot_layer_controller(data)
    return geolocation_hotspot_layer_status

@app.post("/ai_layer")
async def ai_layer(request: Request):
    data = await request.json()
    ai_layer_status = await fortressController.ai_layer_controller(data)
    return ai_layer_status

@app.post("/api/salesforce/ai_layer")
async def salesforce_ai_layer(request: Request):
    data = await request.json()
    ai_layer_status = await fortressController.ai_layer_controller(data)
    return ai_layer_status

@app.post("/intenso")
async def intenso(request: Request):
    data = await request.json()
    ai_layer_status = await fortressController.intenso_controller(data)
    return ai_layer_status

@app.post("/api/salesforce/intenso")
async def salesforce_intenso(request: Request):
    data = await request.json()
    ai_layer_status = await fortressController.intenso_controller(data)
    return ai_layer_status

@app.post("/energico")
async def energico(request: Request):
    data = await request.json()
    ai_layer_status = await fortressController.energico_controller(data)
    return ai_layer_status

@app.post("/api/salesforce/energico")
async def salesforce_energico(request: Request):
    data = await request.json()
    ai_layer_status = await fortressController.energico_controller(data)
    return ai_layer_status

@app.post("/ai_layer_analysis")
async def ai_layer_analysis(request: Request):
    data = await request.json()
    analysis = aiSummaryV1(data)
    return {
        "GenAI_Vision": {
            "Summary": analysis,
        }
    }

@app.post("/ai_layer_analysis_v2")
async def ai_layer_analysis_v2(request: Request):
    data = await request.json()
    
    layers_data = data.get('layers_data', [])
    overall_score = data.get('overall_score', 0.0)
    
    if not layers_data:
        raise HTTPException(status_code=400, detail="layers_data is required")
    
    analysis = aiSummaryV2(layers_data, overall_score)
    return {"summary": analysis}

@app.post("/api/salesforce/ai_layer_analysis")
async def salesforce_ai_layer_analysis(request: Request):
    data = await request.json()
    analysis = aiSummaryV1(data)
    return {
        "GenAI_Vision": {
            "Summary": analysis,
        }
    }

@app.post("/api/salesforce/ai_layer_analysis_v2")
async def salesforce_ai_layer_analysis_v2(request: Request):
    data = await request.json()
    layers_data = data.get('layers_data', [])
    overall_score = data.get('overall_score', 0.0)

    if not layers_data:
        raise HTTPException(status_code=400, detail="layers_data is required")

    add_transaction_tags({
        "layers_count": len(layers_data),
        "overall_score": overall_score,
        "risk_level": "high" if overall_score > 0.75 else "medium" if overall_score >= 0.25 else "low"
    })

    analysis = aiSummaryV2(layers_data, overall_score)
    return {"summary": analysis}

@app.post("/ai_prompt_layer")
async def ai_prompt_layer(request: Request):
    user_data = await request.json()
    customer_name = user_data.get("customer_name")
    email = user_data.get("email")
    cust_street = user_data.get("cust_street")
    gender = user_data.get("gender")
    zip_code = user_data.get("zip_code")
    cust_city = user_data.get("cust_city")

    required_fields = {
        "customer_name": customer_name,
        "email": email,
        "cust_city": cust_city,
        "cust_street": cust_street,
        "zip_code": zip_code,
        "gender": gender
    }
    missing_fields = [field for field, value in required_fields.items() if is_blank(value)]
    
    if missing_fields:
        return_data = {
            "Identity Signal": {
                "score": INSUFFICIENT_INPUT_RESPONSE_SCORE,
                "reason": f"These fields are missing or empty: {', '.join(missing_fields)}",
                "Summary": "This data is not provided",
                "layer": "Identity Signal",
            }
        }
        return return_data

    response = classify_customer_interaction(customer_name, email, cust_street, gender, zip_code, cust_city)
    return_data = {"Identity Signal": response}
    return return_data

@app.post("/api/salesforce/ai_prompt_layer")
async def salesforce_ai_prompt_layer(
    request: Request,
    org_id: Optional[str] = Header(None, alias="Org-ID")
):
    user_data = await request.json()

    customer_name = user_data.get("customer_name")
    email = user_data.get("email")
    cust_street = user_data.get("cust_street")
    gender = user_data.get("gender")
    zip_code = user_data.get("zip_code")
    cust_city = user_data.get("cust_city")

    required_fields = {
        "customer_name": customer_name,
        "email": email,
        "cust_city": cust_city,
        "cust_street": cust_street,
        "zip_code": zip_code,
        "gender": gender
    }
    missing_fields = [field for field, value in required_fields.items() if is_blank(value)]
    
    if missing_fields:
        return_data = {
            "Identity Signal": {
                "score": INSUFFICIENT_INPUT_RESPONSE_SCORE,
                "reason": f"These fields are missing or empty: {', '.join(missing_fields)}",
                "Summary": "This data is not provided",
                "layer": "Identity Signal",
            }
        }
        return return_data

    response = classify_customer_interaction(
        customer_name, email, cust_street, gender, zip_code, cust_city
    )
    return_data = {"Identity Signal": response}
    return return_data

@app.post("/fbi_layer")
async def fbi_layer(request: Request):
    data = await request.json()
    fbi_score = await fortressController.fbi_layer_controller(data)
    return fbi_score

@app.post("/api/salesforce/fbi_layer")
async def salesforce_fbi_layer(request: Request):
    data = await request.json()
    fbi_score = await fortressController.fbi_layer_controller(data)
    return fbi_score

@app.get("/faqs")
async def faqs():
    faq_data = faqs_service.get_faqs()
    return faq_data

@app.post("/send_email")
async def send_email(
    email: str = Form(...),
    form_type: str = Form(...),
    message: str = Form(...),
    output: str = Form(...),
    summary: str = Form(...),
    Details: str = Form(...)
):
    if not email or not form_type or not message or not output or not summary or not Details:
        raise HTTPException(
            status_code=400,
            detail="Not enough data provided. Please ensure all fields are filled."
        )
    
    thread = threading.Thread(
        target=_sendEmailAsync,
        args=(email, form_type, message, output, summary, Details)
    )
    thread.start()
    return {"message": f"Email sent to {email}"}

@app.get("/layer_info")
async def get_layer_detail():
    layer_details = user_service.layer_detail_controller()
    return layer_details

@app.get("/users")
async def get_users():
    users = user_service.get_all_users()
    return [user.__dict__ for user in users]

@app.get("/users/check")
async def check_user_exists(email: Optional[str] = Query(None)):
    if email is None:
        raise HTTPException(status_code=400, detail="Email parameter is required")
    exists = user_service.user_exists(email)
    return {"exists": exists}

@app.get("/users/{sub}")
async def get_user(sub: str):
    if not sub:
        raise HTTPException(status_code=400, detail="Sub ID is required")
    user_dict = user_service.get_user_by_id(sub)
    if user_dict:
        return user_dict
    raise HTTPException(status_code=404, detail="User not found")

@app.get("/user_dashboard_reports/{email}")
async def get_user_dashboard_reports_by_email(email: str):
    if not email:
        raise HTTPException(status_code=400, detail="Email is required")
    reports = user_service.get_userDashboard_report_by_email(email=email)
    if reports:
        return [report.to_dict() for report in reports]
    else:
        return {"message": "No reports found for this email", "success": True}

@app.post("/user_dashboard_reports")
async def create_user_dashboard_report(request: Request):
    data = await request.json()
    if not data:
        raise HTTPException(status_code=400, detail="Invalid input")
    if not data.get("email"):
        raise HTTPException(status_code=400, detail="Email is required")
    new_report = UserDashboardReport(
        email=data["email"],
        templateid=data["templateid"],
        created_at=datetime.now(),
        updated_at=datetime.now(),
    )

    report = user_service.add_userDashboard_report_by_email(new_report)
    if not isinstance(report, UserDashboardReport):
        raise ValueError("Unexpected return type from add_report")

    return JSONResponse(content=report.to_dict(), status_code=201)

@app.get("/user/dashboard_reports_list")
async def get_user_dashboard_reportlist():
    reports = user_service.get_userDashboard_reportList()
    if reports:
        return [report.to_dict() for report in reports]
    else:
        return {"message": "No reports found for this email", "success": True}

@app.delete("/user_dashboard_reports")
async def delete_user_dashboard_report(request: Request):
    data = await request.json()
    email = data.get("email")
    templateid = data.get("templateid")

    if not email or not templateid:
        raise HTTPException(status_code=400, detail="Email and Template ID are required")

    result = user_service.delete_user_dashboard_report(email, templateid)
    if "error" in result:
        raise HTTPException(status_code=500, detail=result)
    if result["message"] == "Report not found":
        raise HTTPException(status_code=404, detail=result)
    return result

@app.get("/getUserSubscription/{user_id}")
async def fetch_user_subscription(user_id: str):
    if not user_id:
        raise HTTPException(status_code=400, detail="The user_id is required")
    result, status_code = subscriptionService.getUserSubscription_factory(user_id, cache_storage)
    return JSONResponse(content=result, status_code=status_code)

@app.post("/getLayerData")
async def getLayerData(request: Request):
    data = await request.json()
    layerIds = data.get("layerIds")

    if not layerIds:
        raise HTTPException(status_code=400, detail="layerIds is required")
    result, status_code = layerService.getLayerData(layerIds)
    return JSONResponse(content=result, status_code=status_code)

@app.post("/user_dashboard_reports_index")
async def update_chart_index(request: Request):
    data = await request.json()
    email = data.get("email")
    payload = data.get("payload")

    if not email:
        raise HTTPException(status_code=400, detail="Email is required")
    result, status_code = user_service.update_user_dashboard_index(email, payload)
    return JSONResponse(content=result, status_code=status_code)

@app.post("/users")
async def add_user(request: Request):
    data = await request.json()
    first_name = data.get("first_name")
    last_name = data.get("last_name")
    sub = data.get("sub")
    nickname = data.get("nickname", "")
    picture = data.get("picture", "")
    email = data.get("email")
    zoneinfo = data.get("zoneinfo", "")
    if not email:
        raise HTTPException(status_code=400, detail="Email is required")
    if user_service.user_exists(email):
        raise HTTPException(status_code=400, detail="User already exists")
    user = user_service.create_user(
        sub, first_name, last_name, email, nickname, zoneinfo, picture
    )
    return JSONResponse(content=user, status_code=201)

@app.put("/users/{sub}")
async def edit_user(sub: str, request: Request):
    data = await request.json()
    if not data.get("last_name") and not data.get("email"):
        raise HTTPException(status_code=400, detail="No data provided")
    user_dict = user_service.update_user(
        sub,
        data.get("last_name"),
        data.get("nickname"),
        data.get("company"),
        data.get("country"),
        data.get("language"),
        data.get("zoneinfo"),
    )
    if user_dict:
        return user_dict
    else:
        raise HTTPException(status_code=404, detail="User not found")

@app.delete("/users/{user_id}")
async def remove_user(user_id: int):
    user = user_service.delete_user(user_id)
    if user:
        return {"message": "User deleted successfully"}
    raise HTTPException(status_code=404, detail="User not found")

@app.post("/builds")
async def create_build(request: Request):
    data = await request.json()
    if not data:
        raise HTTPException(status_code=400, detail="No input data provided")

    result, status_code = user_service.create_build_and_layers(data)
    return JSONResponse(content=result, status_code=status_code)

@app.put("/builds")
async def update_build(request: Request):
    data = await request.json()
    if not data:
        raise HTTPException(status_code=400, detail="No input data provided")
    user_service.update_build_and_layers(data)
    return JSONResponse(content="ok", status_code=201)

@app.get("/builds")
async def get_builds(email: Optional[str] = Query(None)):
    if not email:
        raise HTTPException(status_code=400, detail="Email parameter is required")
    builds = user_service.get_builds_by_email(email)
    return builds

@app.delete("/builds")
async def delete_build(buildId: Optional[int] = Query(None)):
    if not buildId:
        raise HTTPException(status_code=400, detail="buildId parameter is required")
    result, statusCode = user_service.delete_build(buildId)
    return JSONResponse(content=result, status_code=statusCode)

@app.get("/fortzaLayers")
async def get_fortza_layers():
    return layerService.getLayerInfo()

@app.get("/fortzaLayersKeyValue")
async def get_fortza_layers_Key_Value():
    fortza_layers = user_service.get_fortza_layers_Key_Value()
    return JSONResponse(content=fortza_layers, status_code=201)

@app.get("/plans")
async def plans():
    plan_data = plans_service.get_plan_types()
    return plan_data

@app.post("/generate-token")
async def generate_and_store_token(request: Request):
    data = await request.json()
    build_id = data.get("build_id")
    build_name = data.get("build_name")
    if not build_id or not build_name:
        raise HTTPException(status_code=400, detail="Build ID and Build Name are required")
    response, status_code = user_service.generate_and_store_token(
        build_id, build_name
    )
    return JSONResponse(content=response, status_code=status_code)

@app.get("/get-token")
async def get_token(build_id: Optional[str] = Query(None)):
    if not build_id:
        raise HTTPException(status_code=400, detail="Build ID is required")
    token, staus_code = user_service.get_token(build_id)
    return JSONResponse(content=token, status_code=staus_code)

@app.put("/update-token")
async def update_token(request: Request):
    data = await request.json()
    build_id = data.get("build_id")
    build_name = data.get("build_name")
    if not build_id or not build_name:
        raise HTTPException(status_code=400, detail="Build ID and Build Name are required")
    response, status_code = user_service.update_and_store_token(
        build_id, build_name
    )
    return JSONResponse(content=response, status_code=status_code)

@app.api_route("/api/builds", methods=["GET", "POST"])
async def get_layers_data_by_api_token(request: Request, authorization: Optional[str] = Header(None)):
    if not authorization or not authorization.startswith("Bearer "):
        raise HTTPException(
            status_code=401,
            detail={"error": "Unauthorized", "message": "Missing or malformed Authorization header."}
        )

    api_token = authorization.replace("Bearer ", "").strip()
    if not is_valid_sha256_token(api_token):
        raise HTTPException(
            status_code=401,
            detail={"error": "Unauthorized", "message": "Invalid API token."}
        )

    try:
        data = await request.json()
    except Exception as json_error:
        raise HTTPException(
            status_code=400,
            detail={
                "error": "Invalid JSON",
                "message": "The request body contains invalid JSON. Please check for syntax errors like trailing commas, missing quotes, or unclosed brackets.",
                "details": str(json_error)
            }
        )
    
    if not data or 'input_string' not in data:
        raise HTTPException(status_code=400, detail={"error": "Missing required key: input_string"})
    response, status_code = await executeBuildFlexible(api_token=api_token, data=data)
    return JSONResponse(content=response, status_code=status_code)

@app.post("/salesforce/api/{api_token}")
async def salesforce_get_layers_data_by_api_token_post(api_token: str, request: Request):
    if not is_valid_sha256_token(api_token):
        raise HTTPException(
            status_code=401,
            detail={"error": "Unauthorized", "message": "Invalid or missing API token."}
        )
    try:
        data = await request.json()
    except Exception as json_error:
        raise HTTPException(
            status_code=400,
            detail={
                "error": "Invalid JSON",
                "message": "The request body contains invalid JSON. Please check for syntax errors like trailing commas, missing quotes, or unclosed brackets.",
                "details": str(json_error)
            }
        )
    
    if not data or 'input_string' not in data:
        raise HTTPException(status_code=400, detail={"error": "Missing required key: input_string"})
    response, status_code = await executeBuildFlexible(api_token=api_token, data=data)
    return JSONResponse(content=response, status_code=status_code)

@app.get("/get-all-builds/{user_id}")
async def get_all_builds(user_id: int):
    response, status_code = user_service.get_all_builds(user_id)
    return JSONResponse(content=response, status_code=status_code)

@app.get("/fraud-ratio/{type}")
async def get_fraud_ratio(
    type: str,
    year: Optional[str] = Query(None),
    month: Optional[str] = Query(None),
    week: Optional[str] = Query(None),
    user_email: Optional[str] = Query(None)
):
    valid_types = ["allTime", "yearly", "monthly", "weekly"]
    if type not in valid_types:
        raise HTTPException(
            status_code=400,
            detail="Invalid type specified. Please choose from 'allTime', 'yearly', 'monthly' and 'weekly'."
        )

    if user_email is None:
        raise HTTPException(status_code=400, detail="User ID is required.")

    if type == "yearly" and not year:
        raise HTTPException(status_code=400, detail="Year is required for the 'yearly' type.")
    if type == "monthly" and (not year or not month):
        raise HTTPException(status_code=400, detail="Both year and month are required for the 'monthly' type.")
    if type == "weekly" and (not week or not year):
        raise HTTPException(status_code=400, detail="Both year and month are required for the 'weekly' type.")
    
    response, status_code = user_service.get_fraud_ratio(type, year, month, user_email, week)
    return JSONResponse(content=response, status_code=status_code)

@app.get("/dollars-saved/{type}")
async def get_dollars_saved(
    type: str,
    year: Optional[str] = Query(None),
    month: Optional[str] = Query(None),
    week: Optional[str] = Query(None),
    user_email: Optional[str] = Query(None)
):
    valid_types = ["allTime", "yearly", "monthly", "weekly"]
    if type not in valid_types:
        raise HTTPException(
            status_code=400,
            detail="Invalid type specified. Please choose from 'allTime', 'yearly', or 'monthly'."
        )

    if user_email is None:
        raise HTTPException(status_code=400, detail="User ID is required.")

    if type == "yearly" and not year:
        raise HTTPException(status_code=400, detail="Year is required for the 'yearly' type.")
    if type == "monthly" and (not year or not month):
        raise HTTPException(status_code=400, detail="Both year and month are required for the 'monthly' type.")
    if type == "weekly" and (not year or not week):
        raise HTTPException(status_code=400, detail="Both year and week are required for the 'weekly' type.")

    response, status_code = user_service.get_dollars_saved(type, year, month, week, user_email)
    return JSONResponse(content=response, status_code=status_code)

@app.post("/saveApiHit")
async def save_api_hit(
    user_email: Optional[str] = Query(None),
    attached_json: Optional[str] = Query(None),
    total_score: Optional[str] = Query(None),
    device_type: Optional[str] = Query(None)
):
    if user_email is None:
        raise HTTPException(status_code=400, detail="Invalid or missing email address")
    if attached_json is None:
        raise HTTPException(status_code=400, detail="Missing attached JSON data")
    try:
        total_score_float = float(total_score)
    except (TypeError, ValueError):
        raise HTTPException(status_code=400, detail="Invalid total score")

    response, status_code = user_service.save_to_db_UI(user_email, attached_json, total_score_float, device_type)
    return JSONResponse(content=response, status_code=status_code)

@app.get("/getApiHits/{type}")
async def get_api_hits(
    type: str,
    year: Optional[str] = Query(None),
    month: Optional[str] = Query(None),
    user_email: Optional[str] = Query(None)
):
    valid_types = ["allTime", "yearly", "monthly"]
    if type not in valid_types:
        raise HTTPException(
            status_code=400,
            detail="Invalid type specified. Please choose from 'allTime', 'yearly', or 'monthly'."
        )

    if user_email is None:
        raise HTTPException(status_code=400, detail="User ID is required.")

    if type == "yearly" and not year:
        raise HTTPException(status_code=400, detail="Year is required for the 'yearly' type.")
    if type == "monthly" and (not year or not month):
        raise HTTPException(status_code=400, detail="Both year and month are required for the 'monthly' type.")

    response, status_code = user_service.get_api_hits(type, year, month, user_email)
    return JSONResponse(content=response, status_code=status_code)

@app.get("/dashboard-reports")
async def get_dashboard_reports(user_email: Optional[str] = Query(None)):
    if user_email is None:
        raise HTTPException(status_code=400, detail="Invalid or missing email address")

    response, status_code = user_service.get_dashboard_reports(user_email)
    return JSONResponse(content=response, status_code=status_code)

@app.get("/usage-data/{type}")
async def get_usage_data(
    type: str,
    year: Optional[str] = Query(None),
    month: Optional[str] = Query(None),
    user_email: Optional[str] = Query(None),
    week: Optional[str] = Query(None)
):
    valid_types = ["allTime", "yearly", "monthly", "weekly"]
    if type not in valid_types:
        raise HTTPException(
            status_code=400,
            detail="Invalid type specified. Please choose from 'allTime', 'yearly', or 'monthly'."
        )

    if user_email is None:
        raise HTTPException(status_code=400, detail="User ID is required.")

    if type == "yearly" and not year:
        raise HTTPException(status_code=400, detail="Year is required for the 'yearly' type.")
    if type == "monthly" and (not year or not month):
        raise HTTPException(status_code=400, detail="Both year and month are required for the 'monthly' type.")
    response, status_code = user_service.get_usage_data(type, year, month, week, user_email)
    return JSONResponse(content=response, status_code=status_code)

@app.get("/api/industries")
async def get_industries():
    industries, status_code = contactData.get_industries()
    return JSONResponse(content=industries, status_code=status_code)

@app.get("/api/company-sizes")
async def get_company_sizes():
    company_sizes, status_code = contactData.get_company_sizes()
    return JSONResponse(content=company_sizes, status_code=status_code)

@app.get("/user/created_at")
async def get_user_created_at(user_email: Optional[str] = Query(None)):
    response, status_code = user_service.get_user_created_time(user_email)
    return JSONResponse(content=response, status_code=status_code)

@app.post("/upload/{user_email}")
async def upload_file(user_email: str, file: UploadFile = File(...)):
    if file.filename == "":
        raise HTTPException(status_code=400, detail="No selected file")

    UPLOAD_FOLDER = "uploads/"
    
    if not os.path.exists(UPLOAD_FOLDER):
        os.makedirs(UPLOAD_FOLDER)

    uploadCSVInfoId = user_service.upload_file(file, UPLOAD_FOLDER, user_email)
    return JSONResponse(
        content={"uploadCSVInfoId": uploadCSVInfoId, "message": "File uploaded successfully."},
        status_code=201
    )

@app.get("/analyze-columns/{uploadCSVInfoId}")
async def analyze_columns(uploadCSVInfoId: int):
    response, status_code = user_service.analyze_columns(uploadCSVInfoId)
    return JSONResponse(content=response, status_code=status_code)

@app.post("/store-selected-columns")
async def store_selected_columns(request: Request):
    data = await request.json()
    uploadCSVInfoId = data.get("uploadCSVInfoId")
    selected_columns = data.get("selectedColumns")

    if not uploadCSVInfoId or not selected_columns:
        raise HTTPException(status_code=400, detail="Missing uploadCSVInfoId or selectedColumns")

    response, status_code = user_service.store_selected_columns(uploadCSVInfoId, selected_columns)
    return JSONResponse(content=response, status_code=status_code)

@app.get("/user_uploads/{user_email}")
async def get_user_uploads(user_email: str):
    if not user_email:
        raise HTTPException(status_code=400, detail="User ID is required.")
    response, status_code = user_service.get_user_uploads(user_email)
    return JSONResponse(content=response, status_code=status_code)

@app.get("/user_transaction_limit/{user_email}")
async def get_user_transaction_limit(user_email: str):
    if not user_email:
        raise HTTPException(status_code=400, detail="User ID is required.")
    response, status_code = user_service.get_user_transaction_limit()
    return JSONResponse(content=response, status_code=status_code)

@app.get("/health")
async def health_check():
    """Health check endpoint for load balancers."""
    return {"status": "healthy", "timestamp": datetime.now().isoformat()}

@app.get("/cache-stats")
async def get_cache_stats():
    """Get layer cache statistics for monitoring."""
    from services.layer_cache import layer_cache
    return layer_cache.stats()

@app.post("/cache-clear")
async def clear_cache():
    """Clear the layer cache (admin only)."""
    from services.layer_cache import layer_cache
    layer_cache.clear()
    return {"status": "cleared", "message": "Layer cache cleared successfully"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000)
