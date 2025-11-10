import os
from dotenv import load_dotenv

load_dotenv()

from flask import Flask, request, jsonify
from utils import logger, normalize_msisdn, validate_phone_number
from pingbix import (
    send_whatsapp_text,
    send_whatsapp_image,
    send_whatsapp_video,
    send_whatsapp_document,
    send_whatsapp_interactive_buttons,
    send_whatsapp_interactive_list,
    send_whatsapp_template,
    create_wa_template,
    list_wa_templates,
    get_wa_template,
    generate_header_handle,
)
from llm import compose_whatsapp_reply


# ============= CONFIGURATION =============
# SENDER is the bot's WhatsApp number (the one sending messages)
SENDER_NUMBER = "+919910112899"

# RECIPIENTS/CONTACTS are the people you want to send messages TO
CONTACTS = {
    "rishi": "+917993378703",
    "supri": "+919380589263",
    "poorvika": "+918618624998"        
}

REQUIRED_ENV = [
    "PINGBIX_API_URL",
    "PINGBIX_API_KEY",
    "PINGBIX_SENDER",
    "LLM_PROVIDER",
]

missing = [k for k in REQUIRED_ENV if not os.getenv(k)]
if missing:
    raise RuntimeError(f"Missing required environment variables: {', '.join(missing)}")

app = Flask(__name__)


# ============= HEALTH ENDPOINTS =============
@app.get("/health")
def health():
    """Health check endpoint."""
    return jsonify({"status": "ok", "service": "whatsapp-bot"}), 200


@app.get("/version")
def version():
    """API version and capabilities."""
    return jsonify({
        "app": "whatsapp-bot",
        "version": "1.0.0",
        "sender": SENDER_NUMBER,
        "capabilities": [
            "text",
            "image",
            "video",
            "document",
            "interactive_buttons",
            "interactive_list",
            "templates",
            "ai_compose"
        ]
    }), 200


@app.get("/contacts")
def list_contacts():
    """List available contacts."""
    return jsonify({"contacts": CONTACTS, "sender": SENDER_NUMBER}), 200


# ============= WEBHOOK ENDPOINT (Incoming Messages) =============
@app.post("/webhook")
def webhook():
    """
    Handle incoming WhatsApp messages and status events.
    
    Webhook receives messages from Sender number (+919910112899).
    When sender says "send [intent] to [contact_name]", bot sends to that contact.
    """
    data = request.get_json(force=True, silent=True) or {}
    
    # ✅ Handle message status events properly (sent, delivered, read, failed)
    if data.get("event") == "message_status":
        status_info = data.get("statuses", {})
        status = status_info.get("status")
        error = status_info.get("error", {})
        
        if error:
            error_code = error.get("code")
            error_msg = error.get("title", "Unknown error")
            
            if error_code == 131047:
                logger.warning(f"⚠️ Re-engagement error: {error_msg}. Recipient must message bot first or use templates.")
            else:
                logger.warning(f"Message delivery error {error_code}: {error_msg}")
        else:
            logger.info(f"✅ Message status: {status}")
        
        return jsonify({"status": "received", "message_status": status}), 200
    
    # Handle regular incoming messages
    messages = data.get("messages")

    if isinstance(messages, list):
        msg = messages[0] if messages else {}
    elif isinstance(messages, dict):
        msg = messages
    else:
        logger.warning(f"/webhook invalid payload: {data}")
        return jsonify({"error": "invalid payload"}), 400

    sender_wa_id = msg.get("from") or (data.get("contacts", {}) or {}).get("recipient", "")
    mtype = msg.get("type", "")
    text = ((msg.get("text", {}) or {}).get("body") or "").strip().lower()

    if not sender_wa_id:
        return jsonify({"error": "missing sender"}), 400

    logger.info(f"Incoming: type={mtype}, from={sender_wa_id}, text={text[:50]}")

    # --------- COMMAND: Send message to specific contact ---------
    # Pattern: "send [intent] to [contact_name]"
    # Examples:
    #   - "send compose message to rishi"
    #   - "send jokes to poorvika"
    #   - "send greetings to supri"
    if mtype == "text" and " to " in text and text.startswith("send "):
        
        # Split by " to " to get intent and contact name
        parts = text.split(" to ", 1)  # Split only on first " to "
        if len(parts) == 2:
            intent_part = parts[0].strip()  # e.g., "send jokes", "send compose message"
            contact_name = parts[1].strip()  # e.g., "poorvika"
            
            logger.info(f"Command detected: intent='{intent_part}', contact='{contact_name}'")
            
            # ✅ Get contact number from dictionary
            contact_number = CONTACTS.get(contact_name)

            if not contact_number:
                # Contact not found
                warning_msg = f"❌ Contact '{contact_name}' not found.\n✅ Available contacts: {', '.join(CONTACTS.keys())}"
                try:
                    send_whatsapp_text(sender_wa_id, warning_msg)
                except Exception as e:
                    logger.exception("Failed to send warning")
                logger.warning(f"Contact '{contact_name}' not found. Available: {list(CONTACTS.keys())}")
                return jsonify({"warning": warning_msg}), 200

            # ✅ Ensure contact number has + prefix
            if not contact_number.startswith("+"):
                contact_number = "+" + contact_number

            # Compose message based on intent
            try:
                logger.info(f"Using OpenAI model: gpt-4o-mini")
                composed_msg = compose_whatsapp_reply(
                    intent_part,
                    tone="friendly and professional"
                )
                logger.info(f"✅ LLM composed: {composed_msg[:60]}")
            except Exception as e:
                logger.exception("LLM compose failed")
                error_reply = "❌ Sorry, message composition failed. Please try again."
                try:
                    send_whatsapp_text(sender_wa_id, error_reply)
                except Exception as e2:
                    logger.exception("Failed to send error message")
                return jsonify({"error": "compose_failed"}), 500

            # ✅ Send message to the CORRECT CONTACT (not to sender)
            try:
                logger.info(f"📤 Sending to {contact_name} ({contact_number})...")
                result = send_whatsapp_text(contact_number, composed_msg)
                
                if result.get("ok"):
                    logger.info(f"✅ Message successfully sent to {contact_name} at {contact_number}")
                    
                    # Send confirmation back to SENDER ONLY (not a duplicate to recipient)
                    confirm = f"✅ Message sent to {contact_name}"
                    try:
                        send_whatsapp_text(sender_wa_id, confirm)
                    except Exception as e:
                        logger.exception("Failed to send confirmation")
                    
                    return jsonify({
                        "ok": True,
                        "sent_to_contact": contact_name,
                        "contact_number": contact_number,
                        "message": composed_msg,
                        "confirmation_sent_to": sender_wa_id
                    }), 200
                else:
                    # Send failed
                    error_detail = result.get("error", result.get("response", {}).get("error", "Unknown error"))
                    logger.error(f"Send failed to {contact_number}: {result}")
                    
                    error_reply = f"❌ Failed to send to {contact_name}: {error_detail}"
                    try:
                        send_whatsapp_text(sender_wa_id, error_reply)
                    except Exception as e:
                        logger.exception("Failed to send error message")
                    
                    return jsonify({"error": "send_failed", "detail": result}), 502
                    
            except Exception as e:
                logger.exception("WhatsApp send failed")
                error_reply = f"❌ Error sending message: {str(e)[:100]}"
                try:
                    send_whatsapp_text(sender_wa_id, error_reply)
                except Exception as e2:
                    logger.exception("Failed to send error message")
                
                return jsonify({"error": "send_failed", "detail": str(e)}), 502

    # --------- DEFAULT: Reply with AI to any other message ---------
    elif mtype == "text":
        try:
            reply = compose_whatsapp_reply(text, tone="friendly and professional")
        except Exception as e:
            logger.exception("LLM compose failed")
            return jsonify({"error": "compose_failed"}), 500

        try:
            send_result = send_whatsapp_text(sender_wa_id, reply)
            return jsonify({"ok": True, "reply": reply, "send_result": send_result}), 200
        except Exception as e:
            logger.exception("WhatsApp send failed")
            return jsonify({"error": "send_failed", "detail": str(e)[:200]}), 502

    else:
        logger.info(f"Ignored message type: {mtype}")
        return jsonify({"ok": True, "ignored": mtype}), 200


# ============= PROACTIVE SEND ENDPOINT =============
@app.post("/send")
def proactive_send():
    """
    Send proactive WhatsApp messages.
    
    Accepts:
    - Direct text: {"to": "+91...", "text": "Hello"}
    - AI composed: {"to": "+91...", "intent": "Ask for feedback"}
    
    Returns:
        dict: Result of send operation
    """
    body = request.get_json(force=True, silent=True) or {}
    to = body.get("to", "").strip()
    intent = body.get("intent", "").strip()
    text = body.get("text", "").strip()
    tone = body.get("tone", "concise, polite").strip()

    if not to:
        return jsonify({"error": "Missing 'to' parameter"}), 400

    to_e164 = normalize_msisdn(to)
    if not validate_phone_number(to_e164):
        return jsonify({"error": f"Invalid phone number: {to}"}), 400

    if text:
        try:
            result = send_whatsapp_text(to_e164, text)
            return jsonify({
                "ok": result.get("ok"),
                "mode": "direct",
                "result": result
            }), 200 if result.get("ok") else 502

        except Exception as e:
            logger.exception("Send failed (direct)")
            return jsonify({"error": "send_failed", "detail": str(e)[:200]}), 502

    elif intent:
        try:
            reply = compose_whatsapp_reply(intent, tone)
        except Exception as e:
            logger.exception("LLM compose failed")
            return jsonify({"error": "compose_failed", "detail": str(e)[:200]}), 500

        try:
            result = send_whatsapp_text(to_e164, reply)
            return jsonify({
                "ok": result.get("ok"),
                "mode": "ai",
                "composed": reply,
                "result": result
            }), 200 if result.get("ok") else 502

        except Exception as e:
            logger.exception("Send failed (ai)")
            return jsonify({"error": "send_failed", "detail": str(e)[:200]}), 502

    else:
        return jsonify({"error": "Missing 'text' or 'intent' parameter"}), 400


# ============= SEND IMAGE ENDPOINT =============
@app.post("/send/image")
def send_image():
    """Send an image message."""
    body = request.get_json(force=True, silent=True) or {}
    to = body.get("to", "").strip()
    image_url = body.get("image_url", "").strip()
    caption = body.get("caption", "").strip()

    if not to or not image_url:
        return jsonify({"error": "Missing 'to' or 'image_url'"}), 400

    to_e164 = normalize_msisdn(to)
    if not validate_phone_number(to_e164):
        return jsonify({"error": f"Invalid phone number: {to}"}), 400

    try:
        result = send_whatsapp_image(to_e164, image_url, caption)
        return jsonify({"ok": result.get("ok"), "result": result}), (200 if result.get("ok") else 502)
    except Exception as e:
        logger.exception("Image send failed")
        return jsonify({"error": str(e)}), 500


# ============= SEND VIDEO ENDPOINT =============
@app.post("/send/video")
def send_video():
    """Send a video message."""
    body = request.get_json(force=True, silent=True) or {}
    to = body.get("to", "").strip()
    video_url = body.get("video_url", "").strip()
    caption = body.get("caption", "").strip()

    if not to or not video_url:
        return jsonify({"error": "Missing 'to' or 'video_url'"}), 400

    to_e164 = normalize_msisdn(to)
    if not validate_phone_number(to_e164):
        return jsonify({"error": f"Invalid phone number: {to}"}), 400

    try:
        result = send_whatsapp_video(to_e164, video_url, caption)
        return jsonify({"ok": result.get("ok"), "result": result}), (200 if result.get("ok") else 502)
    except Exception as e:
        logger.exception("Video send failed")
        return jsonify({"error": str(e)}), 500


# ============= SEND DOCUMENT ENDPOINT =============
@app.post("/send/document")
def send_doc():
    """Send a document message."""
    body = request.get_json(force=True, silent=True) or {}
    to = body.get("to", "").strip()
    doc_url = body.get("doc_url", "").strip()
    filename = body.get("filename", "").strip()
    caption = body.get("caption", "").strip()

    if not to or not doc_url:
        return jsonify({"error": "Missing 'to' or 'doc_url'"}), 400

    to_e164 = normalize_msisdn(to)
    if not validate_phone_number(to_e164):
        return jsonify({"error": f"Invalid phone number: {to}"}), 400

    try:
        result = send_whatsapp_document(to_e164, doc_url, filename, caption)
        return jsonify({"ok": result.get("ok"), "result": result}), (200 if result.get("ok") else 502)
    except Exception as e:
        logger.exception("Document send failed")
        return jsonify({"error": str(e)}), 500


# ============= INTERACTIVE BUTTONS ENDPOINT =============
@app.post("/send/buttons")
def send_buttons():
    """Send interactive message with buttons."""
    body = request.get_json(force=True, silent=True) or {}
    to = body.get("to", "").strip()
    text = body.get("text", "").strip()
    buttons = body.get("buttons", [])
    header = body.get("header", "").strip()
    footer = body.get("footer", "").strip()

    if not to or not text or not buttons:
        return jsonify({"error": "Missing 'to', 'text', or 'buttons'"}), 400

    to_e164 = normalize_msisdn(to)
    if not validate_phone_number(to_e164):
        return jsonify({"error": f"Invalid phone number: {to}"}), 400

    try:
        result = send_whatsapp_interactive_buttons(to_e164, text, buttons, header, footer)
        return jsonify({"ok": result.get("ok"), "result": result}), (200 if result.get("ok") else 502)
    except Exception as e:
        logger.exception("Buttons send failed")
        return jsonify({"error": str(e)}), 500


# ============= INTERACTIVE LIST ENDPOINT =============
@app.post("/send/list")
def send_list():
    """Send interactive message with list/menu."""
    body = request.get_json(force=True, silent=True) or {}
    to = body.get("to", "").strip()
    text = body.get("text", "").strip()
    sections = body.get("sections", [])
    button_text = body.get("button", "See Options").strip()
    header = body.get("header", "").strip()
    footer = body.get("footer", "").strip()

    if not to or not text or not sections:
        return jsonify({"error": "Missing 'to', 'text', or 'sections'"}), 400

    to_e164 = normalize_msisdn(to)
    if not validate_phone_number(to_e164):
        return jsonify({"error": f"Invalid phone number: {to}"}), 400

    try:
        result = send_whatsapp_interactive_list(to_e164, text, sections, button_text, header, footer)
        return jsonify({"ok": result.get("ok"), "result": result}), (200 if result.get("ok") else 502)
    except Exception as e:
        logger.exception("List send failed")
        return jsonify({"error": str(e)}), 500


# ============= TEMPLATE ENDPOINTS =============
@app.post("/templates/create")
def create_template():
    """Create a WhatsApp template."""
    body = request.get_json(force=True, silent=True) or {}
    name = body.get("name", "").strip()
    category = body.get("category", "MARKETING").strip().upper()
    components = body.get("components", [])
    language = body.get("language", "en_US").strip()

    if not name or not components:
        return jsonify({"error": "Missing 'name' or 'components'"}), 400

    try:
        result = create_wa_template(name, category, components, language)
        return jsonify(result), (200 if result.get("ok") else 400)
    except Exception as e:
        logger.exception("Template creation failed")
        return jsonify({"error": str(e)}), 500


@app.get("/templates")
def list_templates():
    """List all WhatsApp templates."""
    try:
        result = list_wa_templates()
        return jsonify(result), (200 if result.get("ok") else 400)
    except Exception as e:
        logger.exception("Template list failed")
        return jsonify({"error": str(e)}), 500


@app.get("/templates/<template_id>")
def get_template(template_id):
    """Get a specific template by ID."""
    try:
        result = get_wa_template(template_id)
        return jsonify(result), (200 if result.get("ok") else 404)
    except Exception as e:
        logger.exception(f"Template fetch failed: {template_id}")
        return jsonify({"error": str(e)}), 500


@app.post("/send/template")
def send_template_msg():
    """Send a WhatsApp template message."""
    body = request.get_json(force=True, silent=True) or {}
    to = body.get("to", "").strip()
    template_name = body.get("template_name", "").strip()
    params = body.get("params", [])

    if not to or not template_name:
        return jsonify({"error": "Missing 'to' or 'template_name'"}), 400

    to_e164 = normalize_msisdn(to)
    if not validate_phone_number(to_e164):
        return jsonify({"error": f"Invalid phone number: {to}"}), 400

    try:
        result = send_whatsapp_template(to_e164, template_name, params)
        return jsonify({"ok": result.get("ok"), "result": result}), (200 if result.get("ok") else 502)
    except Exception as e:
        logger.exception("Template send failed")
        return jsonify({"error": str(e)}), 500


# ============= MEDIA UPLOAD ENDPOINT =============
@app.post("/media/upload")
def upload_media():
    """Upload media file to Pingbix for template headers."""
    if "file" not in request.files:
        return jsonify({"error": "No file provided"}), 400

    file = request.files["file"]
    if file.filename == "":
        return jsonify({"error": "Empty filename"}), 400

    temp_path = f"/tmp/{file.filename}"
    try:
        file.save(temp_path)
        result = generate_header_handle(temp_path)
        return jsonify(result), (200 if result.get("ok") else 400)
    except Exception as e:
        logger.exception("Media upload failed")
        return jsonify({"error": str(e)}), 500
    finally:
        if os.path.exists(temp_path):
            os.remove(temp_path)


# ============= ERROR HANDLERS =============
@app.errorhandler(404)
def not_found(e):
    return jsonify({"error": "Endpoint not found"}), 404


@app.errorhandler(500)
def internal_error(e):
    logger.exception("Internal server error")
    return jsonify({"error": "Internal server error"}), 500


# ============= STARTUP =============
if __name__ == "__main__":
    host = os.getenv("HOST", "0.0.0.0")
    port = int(os.getenv("PORT", "5001"))
    
    logger.info(f"🚀 Starting WhatsApp Bot on {host}:{port}")
    app.run(host=host, port=port, debug=False)
