"""Isolated functional tests; never connects to the existing PostgreSQL database."""
from .settings import *

DEBUG = True
DATABASES = {'default': {'ENGINE': 'django.db.backends.sqlite3', 'NAME': ':memory:'}}
PASSWORD_HASHERS = ['django.contrib.auth.hashers.MD5PasswordHasher']
REQUIRE_PRIVILEGED_MFA = False  # Dedicated MFA tests enable enforcement explicitly.
