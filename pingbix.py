import os
import time
import requests
import json
from typing import Dict, List, Optional
from utils import logger, normalize_msisdn, validate_phone_number


def _cfg():
    """
    Read config from environment at call-time (lazy loading).
    Ensures .env is loaded before access.
    """
    return {
        "url": os.getenv("PINGBIX_API_URL", "https://api.pingbix.ai/v1/whatsapp"),
        "key": os.getenv("PINGBIX_API_KEY"),
        "sender": os.getenv("PINGBIX_SENDER"),
        "waba_id": os.getenv("PINGBIX_WABA_ID"),
    }


# ============= TEXT MESSAGE API =============
def send_whatsapp_text(to_number: str, message: str) -> dict:
    """
    Send a plain text message via Pingbix WhatsApp API.
    
    Args:
        to_number: Recipient phone number (normalized internally)
        message: Text content (max 1024 chars)
    
    Returns:
        dict: {
            "ok": bool,
            "status": int,
            "response": dict,
            "error": str (only on exception)
        }
    """
    cfg = _cfg()
    if not cfg["key"]:
        raise RuntimeError("PINGBIX_API_KEY not set in .env")
    if not cfg["sender"]:
        raise RuntimeError("PINGBIX_SENDER not set in .env")
    
    # ✅ FIXED: Normalize phone number properly
    to_number = to_number.strip()
    if to_number.startswith("+"):
        to_number = to_number[1:]  # Remove + for normalization
    
    to_e164 = normalize_msisdn(to_number)
    if not validate_phone_number(to_e164):
        logger.error(f"Invalid phone number: {to_e164}")
        return {"ok": False, "error": f"Invalid phone number: {to_e164}"}
    
    payload = {
        "recipient_type": "individual",
        "from": cfg["sender"],
        "to": to_e164,
        "type": "text",
        "text": {"body": message[:1024]},
    }
    
    headers = {
        "apikey": cfg["key"],
        "Content-Type": "application/json",
        "Accept": "application/json",
    }
    
    for attempt in range(3):
        try:
            r = requests.post(cfg["url"], json=payload, headers=headers, timeout=12)
            ok = 200 <= r.status_code < 300
            try:
                body = r.json()
            except Exception:
                body = {"text": r.text}
            
            if ok:
                logger.info(f"✅ Text sent to {to_e164}")
                return {"ok": True, "status": r.status_code, "response": body}
            else:
                logger.warning(f"❌ Send failed ({r.status_code}): {body}")
                if 500 <= r.status_code < 600 and attempt < 2:
                    time.sleep(0.8 * (attempt + 1))
                    continue
                return {"ok": False, "status": r.status_code, "response": body}
        except requests.RequestException as e:
            logger.exception(f"Network error on attempt {attempt + 1}")
            if attempt < 2:
                time.sleep(0.8 * (attempt + 1))
                continue
            return {"ok": False, "error": str(e)}
    
    return {"ok": False, "error": "Max retries exceeded"}


# ============= IMAGE MESSAGE API =============
def send_whatsapp_image(to_number: str, image_url: str, caption: str = "") -> dict:
    """Send an image message via Pingbix WhatsApp API."""
    cfg = _cfg()
    if not cfg["key"] or not cfg["sender"]:
        raise RuntimeError("Missing Pingbix config")
    
    to_number = to_number.strip()
    if to_number.startswith("+"):
        to_number = to_number[1:]
    
    to_e164 = normalize_msisdn(to_number)
    if not validate_phone_number(to_e164):
        return {"ok": False, "error": f"Invalid phone number: {to_e164}"}
    
    payload = {
        "recipient_type": "individual",
        "from": cfg["sender"],
        "to": to_e164,
        "type": "image",
        "image": {
            "link": image_url,
            "caption": caption[:1024] if caption else ""
        }
    }
    
    headers = {
        "apikey": cfg["key"],
        "Content-Type": "application/json",
    }
    
    try:
        r = requests.post(cfg["url"], json=payload, headers=headers, timeout=12)
        ok = 200 <= r.status_code < 300
        body = r.json() if ok else {"error": r.text}
        logger.info(f"Image sent: {ok}")
        return {"ok": ok, "status": r.status_code, "response": body}
    except requests.RequestException as e:
        logger.exception("Image send failed")
        return {"ok": False, "error": str(e)}


# ============= VIDEO MESSAGE API =============
def send_whatsapp_video(to_number: str, video_url: str, caption: str = "") -> dict:
    """Send a video message via Pingbix WhatsApp API."""
    cfg = _cfg()
    if not cfg["key"] or not cfg["sender"]:
        raise RuntimeError("Missing Pingbix config")
    
    to_number = to_number.strip()
    if to_number.startswith("+"):
        to_number = to_number[1:]
    
    to_e164 = normalize_msisdn(to_number)
    if not validate_phone_number(to_e164):
        return {"ok": False, "error": f"Invalid phone number: {to_e164}"}
    
    payload = {
        "recipient_type": "individual",
        "from": cfg["sender"],
        "to": to_e164,
        "type": "video",
        "video": {
            "link": video_url,
            "caption": caption[:1024] if caption else ""
        }
    }
    
    headers = {
        "apikey": cfg["key"],
        "Content-Type": "application/json",
    }
    
    try:
        r = requests.post(cfg["url"], json=payload, headers=headers, timeout=12)
        ok = 200 <= r.status_code < 300
        body = r.json() if ok else {"error": r.text}
        logger.info(f"Video sent: {ok}")
        return {"ok": ok, "status": r.status_code, "response": body}
    except requests.RequestException as e:
        logger.exception("Video send failed")
        return {"ok": False, "error": str(e)}


# ============= DOCUMENT MESSAGE API =============
def send_whatsapp_document(to_number: str, doc_url: str, filename: str = "", caption: str = "") -> dict:
    """Send a document/file message via Pingbix WhatsApp API."""
    cfg = _cfg()
    if not cfg["key"] or not cfg["sender"]:
        raise RuntimeError("Missing Pingbix config")
    
    to_number = to_number.strip()
    if to_number.startswith("+"):
        to_number = to_number[1:]
    
    to_e164 = normalize_msisdn(to_number)
    if not validate_phone_number(to_e164):
        return {"ok": False, "error": f"Invalid phone number: {to_e164}"}
    
    payload = {
        "recipient_type": "individual",
        "from": cfg["sender"],
        "to": to_e164,
        "type": "document",
        "document": {
            "link": doc_url,
            "caption": caption[:1024] if caption else "",
        }
    }
    
    if filename:
        payload["document"]["filename"] = filename
    
    headers = {
        "apikey": cfg["key"],
        "Content-Type": "application/json",
    }
    
    try:
        r = requests.post(cfg["url"], json=payload, headers=headers, timeout=12)
        ok = 200 <= r.status_code < 300
        body = r.json() if ok else {"error": r.text}
        logger.info(f"Document sent: {ok}")
        return {"ok": ok, "status": r.status_code, "response": body}
    except requests.RequestException as e:
        logger.exception("Document send failed")
        return {"ok": False, "error": str(e)}


# ============= INTERACTIVE MESSAGE API (BUTTONS) =============
def send_whatsapp_interactive_buttons(
    to_number: str,
    body_text: str,
    buttons: List[Dict],
    header_text: str = "",
    footer_text: str = ""
) -> dict:
    """Send interactive message with buttons via Pingbix."""
    cfg = _cfg()
    if not cfg["key"] or not cfg["sender"]:
        raise RuntimeError("Missing Pingbix config")
    
    to_number = to_number.strip()
    if to_number.startswith("+"):
        to_number = to_number[1:]
    
    to_e164 = normalize_msisdn(to_number)
    if not validate_phone_number(to_e164):
        return {"ok": False, "error": f"Invalid phone number: {to_e164}"}
    
    buttons = buttons[:3]
    
    interactive_obj = {
        "type": "button",
        "body": {"text": body_text[:1024]},
        "action": {
            "buttons": [
                {
                    "type": "reply",
                    "reply": {
                        "id": btn.get("id", ""),
                        "title": btn.get("title", "")[:20]
                    }
                }
                for btn in buttons
            ]
        }
    }
    
    if header_text:
        interactive_obj["header"] = {
            "type": "text",
            "text": header_text[:60]
        }
    
    if footer_text:
        interactive_obj["footer"] = {
            "text": footer_text[:60]
        }
    
    payload = {
        "recipient_type": "individual",
        "from": cfg["sender"],
        "to": to_e164,
        "type": "interactive",
        "interactive": interactive_obj
    }
    
    headers = {
        "apikey": cfg["key"],
        "Content-Type": "application/json",
    }
    
    try:
        r = requests.post(cfg["url"], json=payload, headers=headers, timeout=12)
        ok = 200 <= r.status_code < 300
        body = r.json() if ok else {"error": r.text}
        logger.info(f"Interactive buttons sent: {ok}")
        return {"ok": ok, "status": r.status_code, "response": body}
    except requests.RequestException as e:
        logger.exception("Interactive buttons send failed")
        return {"ok": False, "error": str(e)}


# ============= INTERACTIVE MESSAGE API (LIST) =============
def send_whatsapp_interactive_list(
    to_number: str,
    body_text: str,
    sections: List[Dict],
    button_text: str = "See Options",
    header_text: str = "",
    footer_text: str = ""
) -> dict:
    """Send interactive message with list/menu via Pingbix."""
    cfg = _cfg()
    if not cfg["key"] or not cfg["sender"]:
        raise RuntimeError("Missing Pingbix config")
    
    to_number = to_number.strip()
    if to_number.startswith("+"):
        to_number = to_number[1:]
    
    to_e164 = normalize_msisdn(to_number)
    if not validate_phone_number(to_e164):
        return {"ok": False, "error": f"Invalid phone number: {to_e164}"}
    
    interactive_obj = {
        "type": "list",
        "body": {"text": body_text[:1024]},
        "action": {
            "button": button_text[:20],
            "sections": sections[:10]
        }
    }
    
    if header_text:
        interactive_obj["header"] = {
            "type": "text",
            "text": header_text[:60]
        }
    
    if footer_text:
        interactive_obj["footer"] = {
            "text": footer_text[:60]
        }
    
    payload = {
        "recipient_type": "individual",
        "from": cfg["sender"],
        "to": to_e164,
        "type": "interactive",
        "interactive": interactive_obj
    }
    
    headers = {
        "apikey": cfg["key"],
        "Content-Type": "application/json",
    }
    
    try:
        r = requests.post(cfg["url"], json=payload, headers=headers, timeout=12)
        ok = 200 <= r.status_code < 300
        body = r.json() if ok else {"error": r.text}
        logger.info(f"Interactive list sent: {ok}")
        return {"ok": ok, "status": r.status_code, "response": body}
    except requests.RequestException as e:
        logger.exception("Interactive list send failed")
        return {"ok": False, "error": str(e)}


# ============= TEMPLATE UPLOAD/GENERATION API =============
def generate_header_handle(file_path: str) -> dict:
    """Upload media file to Pingbix and get media_id for template headers."""
    cfg = _cfg()
    if not cfg["key"]:
        raise RuntimeError("PINGBIX_API_KEY not set")
    
    if not os.path.exists(file_path):
        return {"ok": False, "error": f"File not found: {file_path}"}
    
    file_size_mb = os.path.getsize(file_path) / (1024 * 1024)
    file_ext = os.path.splitext(file_path)[1].lower()
    
    if file_ext in ['.jpg', '.jpeg', '.png'] and file_size_mb > 5:
        return {"ok": False, "error": "Image must be <= 5MB"}
    if file_ext == '.mp4' and file_size_mb > 16:
        return {"ok": False, "error": "Video must be <= 16MB"}
    if file_ext == '.pdf' and file_size_mb > 100:
        return {"ok": False, "error": "PDF must be <= 100MB"}
    
    url = (cfg["url"].replace("/v1/whatsapp", "") + 
           "/v1/whatsapp/generateHeaderHandle")
    
    headers = {"apikey": cfg["key"]}
    
    try:
        with open(file_path, 'rb') as f:
            files = {"file": f}
            r = requests.post(url, files=files, headers=headers, timeout=30)
        
        ok = 200 <= r.status_code < 300
        body = r.json() if ok else {"error": r.text}
        
        if ok:
            logger.info(f"✅ Media uploaded, media_id: {body.get('media_id')}")
            return {"ok": True, "status": r.status_code, **body}
        else:
            logger.warning(f"Upload failed: {body}")
            return {"ok": False, "status": r.status_code, "response": body}
    except requests.RequestException as e:
        logger.exception("Media upload failed")
        return {"ok": False, "error": str(e)}


# ============= TEMPLATE MANAGEMENT API =============
def create_wa_template(
    name: str,
    category: str,
    components: List[Dict],
    language: str = "en_US",
    waba_id: Optional[str] = None,
    allow_category_change: bool = False
) -> dict:
    """Create a WhatsApp template on Pingbix."""
    cfg = _cfg()
    if not cfg["key"]:
        raise RuntimeError("PINGBIX_API_KEY not set")
    
    if not waba_id:
        waba_id = cfg.get("waba_id")
        if not waba_id:
            logger.warning("No WABA_ID provided, template creation may fail")
    
    url = (cfg["url"].replace("/v1/whatsapp", "") + 
           "/v1/whatsapp/createWaTemplate")
    
    payload = {
        "name": name.lower().replace(" ", "_"),
        "category": category.upper(),
        "language": language,
        "wabaId": waba_id,
        "allow_category_change": allow_category_change,
        "components": components
    }
    
    headers = {
        "apikey": cfg["key"],
        "Content-Type": "application/json",
    }
    
    try:
        r = requests.post(url, json=payload, headers=headers, timeout=15)
        ok = 200 <= r.status_code < 300
        body = r.json() if ok else {"error": r.text}
        
        if ok:
            logger.info(f"✅ Template created: {name}")
            return {"ok": True, "status": r.status_code, **body}
        else:
            logger.warning(f"Template creation failed: {body}")
            return {"ok": False, "status": r.status_code, "response": body}
    except requests.RequestException as e:
        logger.exception("Template creation request failed")
        return {"ok": False, "error": str(e)}


def list_wa_templates(waba_id: Optional[str] = None) -> dict:
    """List all WhatsApp templates for a WABA."""
    cfg = _cfg()
    if not cfg["key"]:
        raise RuntimeError("PINGBIX_API_KEY not set")
    
    url = (cfg["url"].replace("/v1/whatsapp", "") + 
           "/v1/whatsapp/waTemplateList")
    
    headers = {
        "apikey": cfg["key"],
        "Content-Type": "application/json",
    }
    
    payload = {}
    if waba_id:
        payload["wabaId"] = waba_id
    
    try:
        r = requests.post(url, json=payload, headers=headers, timeout=15)
        ok = 200 <= r.status_code < 300
        body = r.json() if ok else {"error": r.text}
        
        if ok:
            logger.info("✅ Templates list retrieved")
            return {"ok": True, "status": r.status_code, **body}
        else:
            return {"ok": False, "status": r.status_code, "response": body}
    except requests.RequestException as e:
        logger.exception("Template list retrieval failed")
        return {"ok": False, "error": str(e)}


def get_wa_template(template_id: str) -> dict:
    """Get a specific WhatsApp template by ID."""
    cfg = _cfg()
    if not cfg["key"]:
        raise RuntimeError("PINGBIX_API_KEY not set")
    
    url = (cfg["url"].replace("/v1/whatsapp", "") + 
           "/v1/whatsapp/getWaTemplate")
    
    headers = {
        "apikey": cfg["key"],
        "Content-Type": "application/json",
    }
    
    payload = {"id": template_id}
    
    try:
        r = requests.post(url, json=payload, headers=headers, timeout=15)
        ok = 200 <= r.status_code < 300
        body = r.json() if ok else {"error": r.text}
        
        if ok:
            logger.info(f"✅ Template {template_id} retrieved")
            return {"ok": True, "status": r.status_code, **body}
        else:
            return {"ok": False, "status": r.status_code, "response": body}
    except requests.RequestException as e:
        logger.exception(f"Template retrieval failed for {template_id}")
        return {"ok": False, "error": str(e)}


# ============= TEMPLATE MESSAGE SENDING API =============
def send_whatsapp_template(
    to_number: str,
    template_name: str,
    body_params: Optional[List[str]] = None,
    campaign_name: str = "api-campaign",
    language_code: str = "en"
) -> dict:
    """Send a pre-created WhatsApp template message."""
    cfg = _cfg()
    if not cfg["key"] or not cfg["sender"]:
        raise RuntimeError("Missing Pingbix config")
    
    to_number = to_number.strip()
    if to_number.startswith("+"):
        to_number = to_number[1:]
    
    to_e164 = normalize_msisdn(to_number)
    if not validate_phone_number(to_e164):
        return {"ok": False, "error": f"Invalid phone number: {to_e164}"}
    
    components_obj = {}
    
    if body_params:
        components_obj["body"] = {"params": body_params}
    
    payload = {
        "recipient_type": "individual",
        "from": cfg["sender"],
        "to": to_e164,
        "type": "template",
        "templateName": template_name,
        "campaignName": campaign_name,
        "language": {"code": language_code},
        "components": components_obj
    }
    
    headers = {
        "apikey": cfg["key"],
        "Content-Type": "application/json",
    }
    
    try:
        r = requests.post(cfg["url"], json=payload, headers=headers, timeout=12)
        ok = 200 <= r.status_code < 300
        body = r.json() if ok else {"error": r.text}
        
        if ok:
            logger.info(f"✅ Template sent: {template_name} to {to_e164}")
            return {"ok": True, "status": r.status_code, "response": body}
        else:
            logger.warning(f"Template send failed: {body}")
            return {"ok": False, "status": r.status_code, "response": body}
    except requests.RequestException as e:
        logger.exception("Template send failed")
        return {"ok": False, "error": str(e)}
