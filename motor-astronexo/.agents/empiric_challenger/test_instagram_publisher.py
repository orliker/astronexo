import sys
import os
import unittest
from unittest.mock import patch, MagicMock
from io import BytesIO
import urllib.error
import json
import time

# Add the parent directory to sys.path to import instagram_publisher
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))

import instagram_publisher

class TestInstagramPublisher(unittest.TestCase):

    @patch('instagram_publisher.urllib.request.urlopen')
    @patch('instagram_publisher.time.sleep')
    def test_happy_path(self, mock_sleep, mock_urlopen):
        # Setup mocks for 2 calls (media creation, media publish)
        mock_res1 = MagicMock()
        mock_res1.read.return_value = b'{"id": "container_123"}'
        mock_res1.__enter__.return_value = mock_res1
        
        mock_res2 = MagicMock()
        mock_res2.read.return_value = b'{"id": "post_456"}'
        mock_res2.__enter__.return_value = mock_res2
        
        mock_urlopen.side_effect = [mock_res1, mock_res2]
        
        success, msg = instagram_publisher.publish_to_instagram("http://img", "caption", "token", "user")
        
        self.assertTrue(success)
        self.assertIn("post_456", msg)
        mock_sleep.assert_called_once_with(5)

    @patch('instagram_publisher.urllib.request.urlopen')
    @patch('instagram_publisher.time.sleep')
    def test_missing_id_in_creation(self, mock_sleep, mock_urlopen):
        mock_res1 = MagicMock()
        mock_res1.read.return_value = b'{"status": "ok"}' # Missing 'id'
        mock_res1.__enter__.return_value = mock_res1
        
        mock_urlopen.side_effect = [mock_res1]
        
        success, msg = instagram_publisher.publish_to_instagram("http://img", "caption", "token", "user")
        
        self.assertFalse(success)
        self.assertIn("Failed to get creation ID", msg)
        mock_sleep.assert_not_called()

    @patch('instagram_publisher.urllib.request.urlopen')
    @patch('instagram_publisher.time.sleep')
    def test_http_error_on_creation(self, mock_sleep, mock_urlopen):
        # Setup HTTPError
        fp = BytesIO(b'{"error": {"message": "Invalid token"}}')
        err = urllib.error.HTTPError("url", 400, "Bad Request", {}, fp)
        mock_urlopen.side_effect = err
        
        success, msg = instagram_publisher.publish_to_instagram("http://img", "caption", "token", "user")
        
        self.assertFalse(success)
        self.assertIn("HTTP Error creating media container", msg)
        self.assertIn("Invalid token", msg)

    @patch('instagram_publisher.urllib.request.urlopen')
    @patch('instagram_publisher.time.sleep')
    def test_non_json_response(self, mock_sleep, mock_urlopen):
        mock_res1 = MagicMock()
        mock_res1.read.return_value = b'<html>Internal Server Error</html>'
        mock_res1.__enter__.return_value = mock_res1
        
        mock_urlopen.side_effect = [mock_res1]
        
        success, msg = instagram_publisher.publish_to_instagram("http://img", "caption", "token", "user")
        
        self.assertFalse(success)
        self.assertIn("Error creating media container", msg)
        self.assertIn("Expecting value", msg)

    @patch('instagram_publisher.urllib.request.urlopen')
    @patch('instagram_publisher.time.sleep')
    def test_http_error_on_publish(self, mock_sleep, mock_urlopen):
        # Step 1: success
        mock_res1 = MagicMock()
        mock_res1.read.return_value = b'{"id": "container_123"}'
        mock_res1.__enter__.return_value = mock_res1
        
        # Step 2: HTTP Error
        fp = BytesIO(b'{"error": {"message": "Media not ready"}}')
        err = urllib.error.HTTPError("url", 400, "Bad Request", {}, fp)
        
        mock_urlopen.side_effect = [mock_res1, err]
        
        success, msg = instagram_publisher.publish_to_instagram("http://img", "caption", "token", "user")
        
        self.assertFalse(success)
        self.assertIn("HTTP Error publishing media", msg)
        self.assertIn("Media not ready", msg)

if __name__ == '__main__':
    unittest.main()
