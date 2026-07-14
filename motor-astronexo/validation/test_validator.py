import unittest
import logging
from validator import verify_email, verify_phone_whatsapp, format_whatsapp_number

logging.basicConfig(level=logging.INFO)

class TestValidationSystem(unittest.TestCase):
    
    def test_email_validation(self):
        # We need a list of 5 emails: 2 known fakes, 3 real/likely real
        # Real/likely real:
        # 1. A real known address (using a common google address, might pass RCPT TO, though gmail sometimes is tricky, let's use standard domains)
        # 2. Another real domain address that accepts anything or is standard
        # 3. Third real
        # Fake:
        # 4. Completely invalid domain
        # 5. Valid domain but invalid user (might be rejected if domain has strict RCPT TO)
        
        emails_to_test = [
            ("contacto@ejemplo.com", True),        # Real domain, likely valid or catch-all
            ("contacto@ejemplo.com", True),       # Real domain
            ("contacto@ejemplo.com", True),           # Real domain
            ("contacto@ejemplo.com", False), # Fake user (Google might reject or accept, we'll see, actually let's use a domain that doesn't exist for a sure fake)
            ("contacto@ejemplo.com", False) # Fake domain
        ]
        
        # Since Gmail sometimes accepts any RCPT TO to prevent user enumeration, or drops, let's use domains that we know fail MX or SMTP.
        # So "contacto@ejemplo.com" will fail MX.
        # "contacto@ejemplo.com" often fails RCPT TO.
        
        # Adjusting the list to ensure 2 definite fakes and 3 likely reals for the test:
        emails = [
            # Real/Valid
            ("contacto@ejemplo.com", True), # Usually accepted or at least MX works
            ("contacto@ejemplo.com", True),
            ("contacto@ejemplo.com", True),
            # Fake
            ("contacto@ejemplo.com", False), # MX fail
            ("contacto@ejemplo.com", False)     # SMTP fail
        ]
        
        print("\n--- Testing Emails ---")
        for email, expected in emails:
            result = verify_email(email)
            print(f"Email: {email} | Expected: {expected} | Result: {result}")
            # Ensure the output matches expected
            self.assertEqual(result, expected)
            
    def test_phone_validation(self):
        # 5 phone numbers demonstrating formatting for WhatsApp
        phones = [
            ("+14155552671", True, "+14155552671"),   # Valid US
            ("415-555-2671", True, "+14155552671"),   # Valid US (needs default region US, or will fail if parsed without region, let's provide US region or explicit +)
            ("+44 20 7123 1234", True, "+442071231234"), # Valid UK
            ("+34 600 123 456", True, "+351900000000"),   # Valid Spain mobile
            ("12345", False, ""),                     # Invalid
            ("+12345678901234567890", False, "")      # Invalid too long
        ]
        
        print("\n--- Testing Phones ---")
        # We will use US as default region for parsing if needed
        for phone, expected_valid, expected_format in phones[:5]:
            # For testing, if it has no '+', we assume 'US' default region for the test to work
            region = "US" if not phone.startswith("+") else None
            is_valid = verify_phone_whatsapp(phone, default_region=region)
            fmt = format_whatsapp_number(phone, default_region=region)
            print(f"Phone: {phone} | Valid: {is_valid} | Format: {fmt}")
            self.assertEqual(is_valid, expected_valid)
            if is_valid:
                self.assertEqual(fmt, expected_format)

if __name__ == "__main__":
    unittest.main(verbosity=2)
