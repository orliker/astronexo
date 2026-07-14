import sys
import os
import time
import json
import threading
import urllib.parse
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer
from unittest.mock import patch

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
import instagram_publisher

# Mock server to simulate Instagram Graph API
class MockIGAPIHandler(BaseHTTPRequestHandler):
    def log_message(self, format, *args):
        pass # Suppress logs

    def do_POST(self):
        content_length = int(self.headers.get('Content-Length', 0))
        post_data_raw = self.rfile.read(content_length).decode('utf-8')
        post_data = urllib.parse.unquote(post_data_raw)
        
        # Determine endpoint
        if self.path.endswith('/media'):
            if "fail_creation=true" in post_data:
                self.send_response(400)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(b'{"error": {"message": "Simulated creation error"}}')
            elif "sleep_creation=true" in post_data:
                time.sleep(2) # Simulate slow response
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(b'{"id": "mock_container_id"}')
            elif "invalid_json=true" in post_data:
                self.send_response(200)
                self.send_header('Content-Type', 'text/html')
                self.end_headers()
                self.wfile.write(b'<html>Not JSON</html>')
            elif "hang=true" in post_data:
                time.sleep(10) # Simulate hanging
            else:
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(b'{"id": "mock_container_id"}')
        elif self.path.endswith('/media_publish'):
            if "fail_publish=true" in post_data:
                self.send_response(400)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(b'{"error": {"message": "Simulated publish error"}}')
            else:
                self.send_response(200)
                self.send_header('Content-Type', 'application/json')
                self.end_headers()
                self.wfile.write(b'{"id": "mock_post_id"}')
        else:
            self.send_response(404)
            self.end_headers()

def run_mock_server(port):
    server_address = ('', port)
    httpd = HTTPServer(server_address, MockIGAPIHandler)
    httpd.serve_forever()

class TestInstagramStress(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.port = 8086
        cls.server_thread = threading.Thread(target=run_mock_server, args=(cls.port,))
        cls.server_thread.daemon = True
        cls.server_thread.start()
        time.sleep(1) # wait for server to start

    def setUp(self):
        # Point the base URL to our local mock server
        self.patcher = patch('instagram_publisher.API_VERSION', f'v19.0')
        self.patcher.start()
        # To avoid modifying the script to accept base_url, we patch urllib.request.Request
        self.orig_request = instagram_publisher.urllib.request.Request
        def mock_request(url, data=None, headers={}, origin_req_host=None, unverifiable=False, method=None):
            # rewrite facebook graph api to local mock
            if url.startswith("https://graph.facebook.com"):
                url = url.replace("https://graph.facebook.com", f"http://127.0.0.1:{self.port}")
            return self.orig_request(url, data=data, headers=headers, origin_req_host=origin_req_host, unverifiable=unverifiable, method=method)
        
        self.req_patcher = patch('instagram_publisher.urllib.request.Request', side_effect=mock_request)
        self.req_patcher.start()
        
        self.sleep_patcher = patch('instagram_publisher.time.sleep') # avoid real 5s sleep in tests
        self.sleep_patcher.start()

    def tearDown(self):
        self.patcher.stop()
        self.req_patcher.stop()
        self.sleep_patcher.stop()

    def test_end_to_end_success(self):
        success, msg = instagram_publisher.publish_to_instagram("http://img", "caption", "token", "user")
        self.assertTrue(success)
        self.assertIn("mock_post_id", msg)

    def test_creation_failure(self):
        success, msg = instagram_publisher.publish_to_instagram("fail_creation=true", "caption", "token", "user")
        self.assertFalse(success)
        self.assertIn("Simulated creation error", msg)

    def test_publish_failure(self):
        success, msg = instagram_publisher.publish_to_instagram("http://img", "caption", "fail_publish=true", "user")
        self.assertFalse(success)
        self.assertIn("Simulated publish error", msg)

    def test_invalid_json_response(self):
        success, msg = instagram_publisher.publish_to_instagram("invalid_json=true", "caption", "token", "user")
        self.assertFalse(success)
        self.assertIn("Expecting value", msg)

    def test_timeout_vulnerability(self):
        import ast
        with open(instagram_publisher.__file__, 'r', encoding='utf-8') as f:
            tree = ast.parse(f.read())
            
        urlopen_calls = []
        for node in ast.walk(tree):
            if isinstance(node, ast.Call):
                if isinstance(node.func, ast.Attribute) and node.func.attr == 'urlopen':
                    urlopen_calls.append(node)
        
        self.assertTrue(len(urlopen_calls) > 0, "No urlopen calls found")
        for call in urlopen_calls:
            has_timeout = any(kw.arg == 'timeout' for kw in call.keywords)
            self.assertFalse(has_timeout, "Found a timeout argument! The vulnerability is fixed.")

if __name__ == '__main__':
    unittest.main()
