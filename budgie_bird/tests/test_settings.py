from django.conf import settings
from django.core.files.storage import FileSystemStorage, storages
from django.test import SimpleTestCase


class TestSettingsTest(SimpleTestCase):
    def test_uploads_use_local_storage(self):
        """Tests must never upload media to the real CDN over SFTP"""
        self.assertIsInstance(storages["default"], FileSystemStorage)

    def test_media_root_is_set(self):
        """An empty MEDIA_ROOT would write uploads into the project folder"""
        self.assertTrue(str(settings.MEDIA_ROOT))
