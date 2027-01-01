import os
import tempfile

from pybudgie.config.base import *

DEBUG = True
SECRET_KEY = "develop"
ALLOWED_HOSTS = [
    "*",
]
X_FRAME_OPTIONS = "sameorigin"

# Tests store uploads on local disk, never on the SFTP CDN
STORAGES = {
    "default": {
        "BACKEND": "django.core.files.storage.FileSystemStorage",
    },
    "staticfiles": {
        "BACKEND": "django.contrib.staticfiles.storage.StaticFilesStorage",
    },
}
MEDIA_ROOT = os.path.join(tempfile.gettempdir(), "pybudgie-test-media")
