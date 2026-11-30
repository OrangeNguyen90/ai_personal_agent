import os
from dotenv import load_dotenv
import secrets
from django.core.exceptions import ImproperlyConfigured
from pathlib import Path
BASE_DIR = Path(__file__).resolve().parent.parent
load_dotenv(BASE_DIR / ".env")
DEBUG = os.environ.get('DJANGO_DEBUG', '1') == '1'
SECRET_KEY = os.environ.get('DJANGO_SECRET_KEY', '')
if not SECRET_KEY:
    if not DEBUG:
        raise ImproperlyConfigured('Cần cấu hình DJANGO_SECRET_KEY riêng khi tắt DEBUG.')
    SECRET_KEY = secrets.token_urlsafe(48)
if not DEBUG and (len(SECRET_KEY) < 50 or 'replace-with' in SECRET_KEY.casefold()):
    raise ImproperlyConfigured('DJANGO_SECRET_KEY phải là giá trị ngẫu nhiên riêng, dài tối thiểu 50 ký tự.')
ALLOWED_HOSTS = [host.strip() for host in os.getenv(
    'DJANGO_ALLOWED_HOSTS', '127.0.0.1,localhost' if DEBUG else ''
).split(',') if host.strip()]
if not DEBUG and not ALLOWED_HOSTS:
    raise ImproperlyConfigured('Cần khai báo DJANGO_ALLOWED_HOSTS khi tắt DEBUG.')
CSRF_TRUSTED_ORIGINS = [origin.strip() for origin in os.getenv('DJANGO_CSRF_TRUSTED_ORIGINS', '').split(',') if origin.strip()]
if not DEBUG and not CSRF_TRUSTED_ORIGINS:
    raise ImproperlyConfigured('Cần khai báo DJANGO_CSRF_TRUSTED_ORIGINS (https://...) khi tắt DEBUG.')
SESSION_COOKIE_SECURE = os.getenv('DJANGO_SECURE_COOKIES', '0' if DEBUG else '1') == '1'
CSRF_COOKIE_SECURE = SESSION_COOKIE_SECURE
SECURE_CONTENT_TYPE_NOSNIFF = True
X_FRAME_OPTIONS = 'DENY'
SECURE_SSL_REDIRECT = os.getenv('DJANGO_SSL_REDIRECT', '0') == '1'
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https') if os.getenv('DJANGO_TRUST_PROXY_SSL', '0') == '1' else None
SECURE_HSTS_SECONDS = int(os.getenv('DJANGO_HSTS_SECONDS', '0'))
SECURE_HSTS_INCLUDE_SUBDOMAINS = SECURE_HSTS_SECONDS > 0
INSTALLED_APPS = ['django.contrib.admin','django.contrib.auth','django.contrib.contenttypes','django.contrib.sessions','django.contrib.messages','django.contrib.staticfiles','dashboard']
MIDDLEWARE = ['django.middleware.security.SecurityMiddleware','django.contrib.sessions.middleware.SessionMiddleware','django.middleware.common.CommonMiddleware','django.middleware.csrf.CsrfViewMiddleware','django.contrib.auth.middleware.AuthenticationMiddleware','django.contrib.messages.middleware.MessageMiddleware','django.middleware.clickjacking.XFrameOptionsMiddleware']
ROOT_URLCONF = 'webconfig.urls'
TEMPLATES = [{'BACKEND':'django.template.backends.django.DjangoTemplates','DIRS':[],'APP_DIRS':True,'OPTIONS':{'context_processors':['django.template.context_processors.debug','django.template.context_processors.request','django.contrib.auth.context_processors.auth','django.contrib.messages.context_processors.messages']}}]
WSGI_APPLICATION = 'webconfig.wsgi.application'
DATABASES = {'default': {'ENGINE': 'django.db.backends.postgresql', 'NAME': os.getenv('PGDATABASE', 'personal_agent_db'), 'USER': os.getenv('PGUSER', 'agent_user'), 'PASSWORD': os.getenv('PGPASSWORD', ''), 'HOST': os.getenv('PGHOST', '127.0.0.1'), 'PORT': os.getenv('PGPORT', '5432'), 'CONN_MAX_AGE': 60, 'OPTIONS': {'connect_timeout': 5}}}
AUTH_PASSWORD_VALIDATORS = [{'NAME':'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},{'NAME':'django.contrib.auth.password_validation.MinimumLengthValidator'},{'NAME':'django.contrib.auth.password_validation.CommonPasswordValidator'},{'NAME':'django.contrib.auth.password_validation.NumericPasswordValidator'}]
LANGUAGE_CODE='vi'
TIME_ZONE='Asia/Ho_Chi_Minh'
USE_I18N=True
USE_TZ=True
STATIC_URL='static/'
DEFAULT_AUTO_FIELD='django.db.models.BigAutoField'
LOGIN_URL='login'
LOGIN_REDIRECT_URL='dashboard'
LOGOUT_REDIRECT_URL='login'
SESSION_COOKIE_HTTPONLY=True
CSRF_COOKIE_HTTPONLY=True
INSTALLED_APPS += ['documents']
INSTALLED_APPS += ['django_otp', 'django_otp.plugins.otp_totp']
MIDDLEWARE.insert(MIDDLEWARE.index('django.middleware.csrf.CsrfViewMiddleware'),
                  'documents.middleware.UploadLimitMiddleware')
MEDIA_ROOT = BASE_DIR / 'private_documents'
DOCUMENT_MAX_BYTES = 10_000_000
DATA_UPLOAD_MAX_NUMBER_FILES = 10
DATA_UPLOAD_MAX_MEMORY_SIZE = 3_000_000
FILE_UPLOAD_MAX_MEMORY_SIZE = 1_000_000
TESSERACT_CMD = os.getenv('TESSERACT_CMD', '')
DOCUMENT_IMPORT_ROOTS = [p for p in os.getenv('DOCUMENT_IMPORT_ROOTS', '').split(';') if p]
AUTHENTICATION_BACKENDS = ['dashboard.auth_backend.ThrottledBackend']
MIDDLEWARE.insert(MIDDLEWARE.index('django.contrib.auth.middleware.AuthenticationMiddleware') + 1,
                  'dashboard.middleware.PrivateRequestMiddleware')
SESSION_COOKIE_AGE = 1800
SESSION_EXPIRE_AT_BROWSER_CLOSE = True
SESSION_SAVE_EVERY_REQUEST = True
LOGIN_MAX_FAILURES = 5
LOGIN_LOCK_SECONDS = 900
ALLOW_LEGACY_CLI = os.getenv('ALLOW_LEGACY_CLI', '0') == '1'
AI_REQUEST_TIMEOUT = 120
AI_CONTEXT_TOKENS = 4096
AI_OUTPUT_TOKENS = 1024
MIDDLEWARE.insert(MIDDLEWARE.index('dashboard.middleware.PrivateRequestMiddleware'),
                  'django_otp.middleware.OTPMiddleware')
REQUIRE_PRIVILEGED_MFA = True
OTP_TOTP_ISSUER = 'Personal Work Agent'
