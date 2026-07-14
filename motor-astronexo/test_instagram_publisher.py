import unittest
from unittest.mock import patch, MagicMock
import instagram_publisher

class TestInstagramPublisher(unittest.TestCase):
    
    @patch('secreto.cargar')
    def test_draft_and_publish_missing_credentials(self, mock_cargar):
        # Setup: Ensure credentials are empty
        mock_cargar.return_value = {}
        
        # We can't easily capture print without mocking sys.stdout, 
        # but we can verify it returns None early and doesn't call IA.
        with patch('ia.generar') as mock_generar:
            instagram_publisher.draft_and_publish()
            mock_generar.assert_not_called()

    @patch('instagram_publisher.publish_to_instagram')
    @patch('ia.generar')
    @patch('secreto.cargar')
    def test_draft_and_publish_success(self, mock_cargar, mock_generar, mock_publish):
        # Setup: Mock environment variables
        mock_cargar.return_value = {
            'IG_ACCESS_TOKEN': 'fake_token',
            'IG_USER_ID': 'fake_user'
        }
        # Setup: Mock IA generation
        mock_generar.return_value = "This is a fake caption."
        # Setup: Mock successful publish
        mock_publish.return_value = (True, "Successfully published to Instagram. Post ID: 123456789")
        
        # Run
        instagram_publisher.draft_and_publish()
        
        # Verify
        mock_publish.assert_called_once_with(
            "https://www.astronexo.com/logo-post.png",
            "This is a fake caption.",
            "fake_token",
            "fake_user"
        )

if __name__ == '__main__':
    unittest.main()
