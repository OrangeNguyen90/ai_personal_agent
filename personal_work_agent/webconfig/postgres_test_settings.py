"""Only for the disposable cluster started by scripts/verify_postgres_isolation.py."""
import os
from django.core.exceptions import ImproperlyConfigured
from .test_settings import *

if os.environ.get('AGENT_DISPOSABLE_POSTGRES') != '1':
    raise ImproperlyConfigured('Dùng script kiểm thử cluster PostgreSQL tạm.')
DATABASES = {'default': {
    'ENGINE': 'django.db.backends.postgresql',
    'NAME': 'phase1_synthetic',
    'USER': 'phase1_owner',
    'PASSWORD': '',
    'HOST': '127.0.0.1',
    'PORT': os.environ['AGENT_TEST_PGPORT'],
    'TEST': {'NAME': 'test_phase1_synthetic'},
    'OPTIONS': {'connect_timeout': 3},
}}

