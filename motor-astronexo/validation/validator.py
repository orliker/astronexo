import re
import smtplib
import socket
import logging
try:
    import dns.resolver
except ImportError:
    pass

import phonenumbers

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

def is_valid_email_syntax(email: str) -> bool:
    regex = r"^[a-zA-Z0-9_.+-]+@[a-zA-Z0-9-]+\.[a-zA-Z0-9-.]+$"
    return re.match(regex, email) is not None

def verify_email(email: str, from_address: str = "contacto@ejemplo.com") -> bool:
    """
    Verifies an email by checking its syntax, MX records, and SMTP connection (RCPT TO).
    """
    if not is_valid_email_syntax(email):
        logger.warning(f"Invalid email syntax: {email}")
        return False
        
    domain = email.split('@')[1]
    
    # Check MX records
    try:
        records = dns.resolver.resolve(domain, 'MX')
        mx_record = str(records[0].exchange)
    except Exception as e:
        logger.warning(f"Failed to find MX records for domain {domain}: {e}")
        return False

    # Connect to SMTP server
    try:
        server = smtplib.SMTP(mx_record, 25)
        server.set_debuglevel(0)
        
        # Identify ourselves
        server.helo(from_address.split('@')[1] if '@' in from_address else 'example.com')
        
        # Set the sender address
        server.mail(from_address)
        
        # Check the recipient address
        code, message = server.rcpt(email)
        server.quit()
        
        # Code 250 means success (email exists or server accepts everything)
        if code == 250:
            return True
        else:
            logger.warning(f"SMTP rejected email {email} with code {code}: {message}")
            return False
            
    except smtplib.SMTPServerDisconnected:
        logger.warning(f"SMTP server disconnected for {email}")
        # Some servers drop connection immediately for invalid emails or anti-spam
        return False
    except socket.error as e:
        logger.warning(f"Socket error when connecting to {mx_record}: {e}")
        # Sometimes port 25 is blocked by ISP. We might need a fallback or just consider it failed.
        # But this is a simple local validation approach.
        return False
    except Exception as e:
        logger.warning(f"Error during SMTP verification for {email}: {e}")
        return False

def verify_phone_whatsapp(phone: str, default_region: str = None) -> bool:
    """
    Verifies if a phone number is valid and in a correct format for WhatsApp.
    Uses phonenumbers library.
    """
    try:
        # Parse the number
        # If the number has a +, default_region is less important, but good as fallback
        parsed = phonenumbers.parse(phone, default_region)
        
        # Check if it's possible and valid globally
        if not phonenumbers.is_possible_number(parsed):
            logger.warning(f"Phone {phone} is not a possible number.")
            return False
            
        if not phonenumbers.is_valid_number(parsed):
            logger.warning(f"Phone {phone} is not a valid number.")
            return False
            
        return True
    except phonenumbers.NumberParseException as e:
        logger.warning(f"Failed to parse phone number {phone}: {e}")
        return False

def format_whatsapp_number(phone: str, default_region: str = None) -> str:
    """
    Returns the E.164 formatted number (e.g. +1234567890) for WhatsApp API usage.
    """
    try:
        parsed = phonenumbers.parse(phone, default_region)
        if phonenumbers.is_valid_number(parsed):
            return phonenumbers.format_number(parsed, phonenumbers.PhoneNumberFormat.E164)
    except:
        pass
    return ""
