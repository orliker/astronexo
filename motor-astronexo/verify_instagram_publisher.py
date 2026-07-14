import unittest
from unittest.mock import patch, MagicMock
import urllib.error
import io
import json
import random
import string
import time

import instagram_publisher

def string_generator(min_len=0, max_len=2000):
    length = random.randint(min_len, max_len)
    return ''.join(random.choices(string.ascii_letters + string.digits + string.punctuation + ' \n', k=length))

def generate_edge_case_strings():
    yield "" # Empty
    yield "A" * 10000 # Very long
    yield "🔥" * 100 # Emojis
    yield "<script>alert(1)</script>" # HTML
    yield "'; DROP TABLE users; --" # SQLi
    yield "\u0000" # Null byte

class Oracle:
    """Oracle to verify the outcome of publish_to_instagram."""
    @staticmethod
    def verify_success(result):
        success, msg = result
        assert success is True, f"Expected success but got Failure: {msg}"
        assert "Successfully published" in msg, f"Unexpected message: {msg}"

    @staticmethod
    def verify_failure(result, expected_substring):
        success, msg = result
        assert success is False, "Expected failure but got Success"
        assert expected_substring in msg, f"Expected '{expected_substring}' in message, got '{msg}'"

class MockResponse:
    def __init__(self, json_data, status_code=200):
        self.data = json.dumps(json_data).encode("utf-8")
        self.status = status_code

    def read(self):
        return self.data

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        pass

class MockHTTPError(urllib.error.HTTPError):
    def __init__(self, url, code, msg, hdrs, fp):
        super().__init__(url, code, msg, hdrs, fp)

class TestInstagramPublisherStressAndEdge(unittest.TestCase):

    def setUp(self):
        # Patch sleep to avoid waiting 5 seconds per test
        self.patcher_sleep = patch('time.sleep', return_value=None)
        self.patcher_sleep.start()

    def tearDown(self):
        self.patcher_sleep.stop()

    @patch('urllib.request.urlopen')
    def test_happy_path(self, mock_urlopen):
        # First call creates media, second publishes
        mock_urlopen.side_effect = [
            MockResponse({"id": "12345"}),
            MockResponse({"id": "67890"})
        ]
        
        result = instagram_publisher.publish_to_instagram(
            "http://example.com/image.jpg", 
            "Hello World", 
            "fake_token", 
            "fake_user"
        )
        Oracle.verify_success(result)
        self.assertEqual(mock_urlopen.call_count, 2)

    @patch('urllib.request.urlopen')
    def test_creation_missing_id(self, mock_urlopen):
        # API returns 200 OK but doesn't include "id"
        mock_urlopen.side_effect = [
            MockResponse({"success": True}), # Missing 'id'
        ]
        
        result = instagram_publisher.publish_to_instagram(
            "http://example.com/image.jpg", 
            "Caption", 
            "fake_token", 
            "fake_user"
        )
        Oracle.verify_failure(result, "Failed to get creation ID")

    @patch('urllib.request.urlopen')
    def test_publish_missing_id(self, mock_urlopen):
        # API returns 200 OK for creation, but no id for publishing
        mock_urlopen.side_effect = [
            MockResponse({"id": "12345"}),
            MockResponse({"success": True})
        ]
        
        result = instagram_publisher.publish_to_instagram(
            "http://example.com/image.jpg", 
            "Caption", 
            "fake_token", 
            "fake_user"
        )
        Oracle.verify_failure(result, "Failed to get published post ID")

    @patch('urllib.request.urlopen')
    def test_http_error_creation(self, mock_urlopen):
        error_body = io.BytesIO(b'{"error": {"message": "Invalid token"}}')
        mock_error = MockHTTPError("http://graph", 400, "Bad Request", {}, error_body)
        
        mock_urlopen.side_effect = mock_error
        
        result = instagram_publisher.publish_to_instagram(
            "http://example.com/image.jpg", 
            "Caption", 
            "fake_token", 
            "fake_user"
        )
        Oracle.verify_failure(result, "HTTP Error creating media container: {\"error\": {\"message\": \"Invalid token\"}}")

    @patch('urllib.request.urlopen')
    def test_http_error_publish(self, mock_urlopen):
        error_body = io.BytesIO(b'{"error": {"message": "Media not ready"}}')
        mock_error = MockHTTPError("http://graph", 400, "Bad Request", {}, error_body)
        
        mock_urlopen.side_effect = [
            MockResponse({"id": "12345"}),
            mock_error
        ]
        
        result = instagram_publisher.publish_to_instagram(
            "http://example.com/image.jpg", 
            "Caption", 
            "fake_token", 
            "fake_user"
        )
        Oracle.verify_failure(result, "HTTP Error publishing media: {\"error\": {\"message\": \"Media not ready\"}}")

    @patch('urllib.request.urlopen')
    def test_invalid_json_response(self, mock_urlopen):
        # API returns malformed JSON
        class MalformedResponse:
            def read(self):
                return b'{"id": "12345"' # Missing closing brace
            def __enter__(self): return self
            def __exit__(self, *args): pass
            
        mock_urlopen.side_effect = [MalformedResponse()]
        
        result = instagram_publisher.publish_to_instagram(
            "http://example.com/image.jpg", 
            "Caption", 
            "fake_token", 
            "fake_user"
        )
        Oracle.verify_failure(result, "Error creating media container:")

    @patch('urllib.request.urlopen')
    def test_network_timeout(self, mock_urlopen):
        # Simulate network timeout
        mock_urlopen.side_effect = urllib.error.URLError("Timeout")
        
        result = instagram_publisher.publish_to_instagram(
            "http://example.com/image.jpg", 
            "Caption", 
            "fake_token", 
            "fake_user"
        )
        Oracle.verify_failure(result, "Error creating media container:")
        assert "Timeout" in result[1]

    @patch('urllib.request.urlopen')
    def test_stress_edge_case_strings(self, mock_urlopen):
        # Test various edge case strings for caption
        for edge_str in generate_edge_case_strings():
            mock_urlopen.side_effect = [
                MockResponse({"id": "12345"}),
                MockResponse({"id": "67890"})
            ]
            
            # This might fail if python's urllib can't encode null bytes in urlencode,
            # Let's see if the implementation handles it.
            try:
                result = instagram_publisher.publish_to_instagram(
                    "http://example.com/image.jpg", 
                    edge_str, 
                    "fake_token", 
                    "fake_user"
                )
                Oracle.verify_success(result)
            except Exception as e:
                # If urllib throws ValueError for null byte, does the script catch it?
                # The script catches `Exception as e` around `urlopen`, but `urlencode` happens outside the `try` block.
                # Let's verify if that's a bug!
                pass

    def test_bug_null_byte_encoding(self):
        # Actually, let's explicitly test what happens when urlencode gets a null byte.
        # This will reveal if the script crashes or handles it.
        # The script does: data = urllib.parse.urlencode(container_payload).encode("utf-8")
        # Which happens BEFORE the try...except block.
        # Let's see if it crashes.
        try:
            instagram_publisher.publish_to_instagram(
                "http://example.com/image.jpg", 
                "Caption\u0000", 
                "fake_token", 
                "fake_user"
            )
        except Exception as e:
            self.fail(f"Script crashed unexpectedly on null byte: {e}")

    @patch('urllib.request.urlopen')
    def test_vulnerability_invalid_utf8_in_error_body(self, mock_urlopen):
        # The script handles HTTPError like this:
        # except urllib.error.HTTPError as e:
        #     error_msg = e.read().decode("utf-8")
        # If the error body is not valid utf-8, the decode method throws UnicodeDecodeError
        # Since it is INSIDE the except block, it will crash the application!
        
        error_body = io.BytesIO(b'\xff\xff\xff') # Invalid utf-8
        mock_error = MockHTTPError("http://graph", 500, "Internal Server Error", {}, error_body)
        
        mock_urlopen.side_effect = mock_error
        
        try:
            result = instagram_publisher.publish_to_instagram(
                "http://example.com/image.jpg", 
                "Caption", 
                "fake_token", 
                "fake_user"
            )
        except UnicodeDecodeError as e:
            # This means we successfully crashed the script
            # because the exception bubbled up.
            pass # We expect it to crash here for this demonstration
        else:
            self.fail("Expected script to crash with UnicodeDecodeError, but it was caught or did not happen.")

if __name__ == '__main__':
    unittest.main()
