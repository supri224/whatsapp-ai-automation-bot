import logging
import os
import re


DEFAULT_COUNTRY = os.getenv("DEFAULT_COUNTRY_CODE", "91")


def setup_logger():
    """Setup and return a configured logger for the WhatsApp bot."""
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    return logging.getLogger("whatsapp-bot")


logger = setup_logger()


def normalize_msisdn(raw: str, default_country_code: str = DEFAULT_COUNTRY) -> str:
    """
    Normalize phone number to E.164 format.
    
    Args:
        raw: Raw phone number (may include +, spaces, dashes, etc.)
        default_country_code: Default country code (default: 91 for India)
    
    Returns:
        str: E.164 formatted phone number (e.g., +919380589263)
    
    Examples:
        normalize_msisdn("9380589263") → "+919380589263"
        normalize_msisdn("919380589263") → "+919380589263"
        normalize_msisdn("+919380589263") → "+919380589263"
    """
    s = (raw or "").strip()
    if not s:
        return s
    
    # Remove all non-digit characters except +
    s = re.sub(r"[^\d+]", "", s)
    
    # If already has +, return as-is
    if s.startswith("+"):
        return s
    
    # Prepare country code digits
    country_digits = default_country_code.replace("+", "")
    
    # If starts with country code digits without +, add +
    if s.startswith(country_digits):
        return "+" + s
    
    # Otherwise, prepend default country code
    return f"+{country_digits}{s}"


def validate_phone_number(phone: str) -> bool:
    """
    Validate if a phone number is in valid E.164 format.
    
    Args:
        phone: Phone number to validate
    
    Returns:
        bool: True if valid E.164 format, False otherwise
    """
    if not phone:
        return False
    
    # E.164 format: +[1-9]{1,15}
    pattern = r"^\+[1-9]\d{1,14}$"
    return bool(re.match(pattern, phone))
