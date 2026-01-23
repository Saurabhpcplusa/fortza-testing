from env import IP_LAYER_API_KEY, INSUFFICIENT_INPUT_RESPONSE_SCORE
import requests
import sentry_sdk
import ipaddress, re

US_TZS = {"America/New_York","America/Chicago","America/Denver","America/Los_Angeles","America/Phoenix","America/Anchorage","Pacific/Honolulu"}
CA_TZS = {"America/St_Johns","America/Halifax","America/Moncton","America/Glace_Bay","America/Goose_Bay","America/Blanc-Sablon","America/Toronto","America/Montreal","America/Ottawa","America/Thunder_Bay","America/Nipigon","America/Iqaluit","America/Winnipeg","America/Rainy_River","America/Regina","America/Swift_Current","America/Edmonton","America/Yellowknife","America/Cambridge_Bay","America/Dawson_Creek","America/Vancouver","America/Whitehorse","America/Dawson"}

HOSTING = r"aws|amazon technologies|ec2|google|gcp|azure|microsoft|oracle cloud|oci|ibm cloud|alibaba cloud|hetzner|ovhcloud|ovh|digitalocean|linode|vultr|contabo|leaseweb|equinix|packet|metal|choopa|colocation|colo|datacenter|data center|server|hosting|cloud|vpn|proxy|m247|psychz|stackpath|cloudflare"
BACKBONE = r"cogent|hurricane electric|zayo|lumen|centurylink communications llc|gtt|telia carrier|level ?3|level3|levels"
US_CONSUMER = r"comcast|xfinity|charter|spectrum|att|at&t|verizon|t-mobile|cox|centurylink|lumen technologies|frontier|optimum|altice|rcn|astound|wow!?|mediacom|breezeline|sparklight|google fiber|wideopenwest"
CA_CONSUMER = r"rogers|bell|telus|shaw|videotron|sasktel|eastlink|cogeco|xplornet"

def getInfoBasedOnIP(data):

    is_valid, ip_or_message = shouldCallIpApi(data)
    if not is_valid:
        return {"IP Address": {
            "layer": "IP Address",
            "status": "error",
            "reason": f"These fields are missing or empty: ipAddress/ip" if "Missing IP" in ip_or_message else ip_or_message,
            "Summary": "Data not available due to insufficient input",
            "score": INSUFFICIENT_INPUT_RESPONSE_SCORE
        }}

    response = requests.get(f"https://vpnapi.io/api/{ip_or_message}?key={IP_LAYER_API_KEY}")
    result = response.json()
    fraudScore = getIpFraudScore(result)
    layerResult = getLayerResultBasedOnScore(fraudScore)
    return {"IP Address": layerResult}

def getIpFraudScore(ipInfo):
    sec = ipInfo.get("security", {}) or {}
    net = ipInfo.get("network", {}) or {}
    loc = ipInfo.get("location", {}) or {}
    anon = 1.0 if any(sec.get(k, False) for k in ("vpn","proxy","tor","relay")) else 0.0
    org = (net.get("autonomous_system_organization") or "").lower()
    if re.search(HOSTING, org): asn_risk = 1.0
    elif re.search(BACKBONE, org): asn_risk = 0.8
    elif re.search(US_CONSUMER, org) or re.search(CA_CONSUMER, org): asn_risk = 0.0
    else: asn_risk = 0.5
    try:
        m = ipaddress.ip_network(net.get("network",""), strict=False).prefixlen
    except Exception:
        m = 22
    prefix_risk = 1.0 if m>=24 else (0.3 if 20<=m<=23 else 0.1)
    cc = (loc.get("country_code") or "").upper()
    tz = loc.get("time_zone") or ""
    if cc == "US": tz_country_mismatch = 0.0 if tz in US_TZS else 1.0
    elif cc == "CA": tz_country_mismatch = 0.0 if tz in CA_TZS else 1.0
    else: tz_country_mismatch = 0.0
    geo_precision_risk = 0.0 if loc.get("city") and (loc.get("region") or loc.get("region_code")) else (0.3 if loc.get("country") or loc.get("country_code") else 0.6)
    s = 0.45*anon + 0.25*asn_risk + 0.10*prefix_risk + 0.08*tz_country_mismatch + 0.05*geo_precision_risk + 0.07
    return max(0.0, min(1.0, round(s, 4)))

def getLayerResultBasedOnScore(score):
    if score <= 0.20:
        status = "low"
        message = "The IP appears to be safe. No signs of VPN, proxy, or hosting provider were detected."
        suggestion_details = "Our IP Address layer classified this IP as low risk. It comes from a consumer ISP with no suspicious indicators."
    elif score <= 0.50:
        status = "review"
        message = "The IP shows moderate risk indicators. Some aspects such as ASN type, subnet, or geo info suggest closer inspection."
        suggestion_details = "Our IP Address layer recommends reviewing this activity. While not clearly malicious, certain network traits may warrant verification."
    else:
        status = "high"
        message = "The IP is likely high risk. Strong signals of VPN, proxy, or data center usage were found."
        suggestion_details = "Our IP Address layer classified this as high risk. The IP belongs to a hosting provider, VPN, or shows other anomalies strongly associated with fraudulent behavior. Additional verification is advised."

    return {
        "layer": "IP Address",
        "status": status,
        "reason": message,
        "Summary": suggestion_details,
        "score": score,
    }

def shouldCallIpApi(data):
    if not data:
        return False, "Missing request data"
        
    ip_str = data.get("ip") or data.get("ipAddress")
    
    if not ip_str:
        return False, "Missing IP Address in request data"
    
    try:
        ip_obj = ipaddress.ip_address(ip_str)
    except ValueError:
        return False, "Invalid IP address format"
    
    if ip_obj.is_private or ip_obj.is_loopback or ip_obj.is_reserved or ip_obj.is_multicast:
        return False, "Non-public IP address not allowed"
    
    return True, ip_str