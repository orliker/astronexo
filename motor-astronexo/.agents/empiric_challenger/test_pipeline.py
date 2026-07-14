import sys
import os
import unittest
from unittest.mock import patch, MagicMock

sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..')))
import instagram_publisher

class TestDraftAndPublish(unittest.TestCase):
    @patch('instagram_publisher.secreto.cargar')
    @patch('instagram_publisher.ia.generar')
    @patch('instagram_publisher.publish_to_instagram')
    def test_ia_returns_none(self, mock_publish, mock_generar, mock_secreto):
        mock_secreto.return_value = {"IG_ACCESS_TOKEN": "token", "IG_USER_ID": "user"}
        mock_generar.return_value = None
        
        # Should not crash, should print error
        instagram_publisher.draft_and_publish()
        
        mock_publish.assert_not_called()

    @patch('instagram_publisher.secreto.cargar')
    @patch('instagram_publisher.ia.generar')
    @patch('instagram_publisher.publish_to_instagram')
    def test_missing_credentials(self, mock_publish, mock_generar, mock_secreto):
        mock_secreto.return_value = {}
        
        # Should not crash, should print error
        instagram_publisher.draft_and_publish()
        
        mock_generar.assert_not_called()
        mock_publish.assert_not_called()

    @patch('instagram_publisher.secreto.cargar')
    @patch('instagram_publisher.ia.generar')
    @patch('instagram_publisher.publish_to_instagram')
    def test_success_pipeline(self, mock_publish, mock_generar, mock_secreto):
        mock_secreto.return_value = {"IG_ACCESS_TOKEN": "token", "IG_USER_ID": "user"}
        mock_generar.return_value = "Un caption muy persuasivo 🌟\nCon varias líneas."
        mock_publish.return_value = (True, "Successfully published")
        
        instagram_publisher.draft_and_publish()
        
        mock_publish.assert_called_once()
        args, kwargs = mock_publish.call_args
        self.assertEqual(args[1], "Un caption muy persuasivo 🌟\nCon varias líneas.")

if __name__ == '__main__':
    unittest.main()
