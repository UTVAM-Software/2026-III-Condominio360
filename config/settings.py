"""Configuración de Condominio360."""

import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent.parent


def _cargar_env_local(ruta):
    """Lee .env en local sin pisar variables que ya existan (Vercel, la terminal)."""
    if not ruta.is_file():
        return
    for linea in ruta.read_text(encoding='utf-8').splitlines():
        linea = linea.strip()
        if not linea or linea.startswith('#') or '=' not in linea:
            continue
        clave, valor = linea.split('=', 1)
        clave = clave.strip()
        valor = valor.strip().strip('"').strip("'")
        if clave:
            os.environ.setdefault(clave, valor)


# En Vercel las variables llegan del panel. En tu PC se pueden leer de .env.
if os.environ.get('VERCEL') != '1':
    _cargar_env_local(BASE_DIR / '.env')

# ---------------------------------------------------------------------------
# Entorno: Vercel define VERCEL=1 automáticamente. En tu PC no existe.
# Ninguna credencial vive en el código: todo se lee de variables de entorno.
# ---------------------------------------------------------------------------
EN_VERCEL = os.environ.get('VERCEL') == '1'

# DEBUG: activo en tu PC, apagado en Vercel (se puede forzar con DEBUG=True/False).
DEBUG = os.environ.get('DEBUG', 'False' if EN_VERCEL else 'True') == 'True'

SECRET_KEY = os.environ.get('SECRET_KEY', '')
if not SECRET_KEY:
    if EN_VERCEL or not DEBUG:
        raise RuntimeError('Falta la variable de entorno SECRET_KEY.')
    # Solo para desarrollo local. NUNCA se usa en producción.
    SECRET_KEY = 'clave-solo-para-desarrollo-local-no-usar-en-produccion'

ALLOWED_HOSTS = ['localhost', '127.0.0.1', '.vercel.app']
ALLOWED_HOSTS += [h.strip() for h in os.environ.get('ALLOWED_HOSTS', '').split(',') if h.strip()]

# Necesario para que los formularios (login, pagos) funcionen en https://*.vercel.app
CSRF_TRUSTED_ORIGINS = ['https://*.vercel.app']
CSRF_TRUSTED_ORIGINS += [o.strip() for o in os.environ.get('CSRF_TRUSTED_ORIGINS', '').split(',') if o.strip()]

# Vercel entrega el tráfico por un proxy HTTPS: así Django sabe que la petición original es segura
# (y genera bien las direcciones absolutas, p. ej. el retorno de PayPal).
SECURE_PROXY_SSL_HEADER = ('HTTP_X_FORWARDED_PROTO', 'https')
USE_X_FORWARDED_HOST = True

# Cookies seguras en producción
SESSION_COOKIE_SECURE = not DEBUG
CSRF_COOKIE_SECURE = not DEBUG
SECURE_CONTENT_TYPE_NOSNIFF = True
if EN_VERCEL:
    SECURE_SSL_REDIRECT = True
    SECURE_HSTS_SECONDS = 60 * 60 * 24 * 30
    SECURE_HSTS_INCLUDE_SUBDOMAINS = True
    SECURE_HSTS_PRELOAD = True

INSTALLED_APPS = [
    'django.contrib.admin',
    'django.contrib.auth',
    'django.contrib.contenttypes',
    'django.contrib.sessions',
    'django.contrib.messages',
    'django.contrib.staticfiles',
    # Apps del condominio
    'usuario',
    'aportacion',
    'recibo',
    'visitante',
    'gasto',
    'Finanzas',
]

MIDDLEWARE = [
    'django.middleware.security.SecurityMiddleware',
    'django.contrib.sessions.middleware.SessionMiddleware',
    'django.middleware.common.CommonMiddleware',
    'django.middleware.csrf.CsrfViewMiddleware',
    'django.contrib.auth.middleware.AuthenticationMiddleware',
    'usuario.middleware.SoloLecturaMiddleware',
    'django.contrib.messages.middleware.MessageMiddleware',
    'django.middleware.clickjacking.XFrameOptionsMiddleware',
]

ROOT_URLCONF = 'config.urls'

TEMPLATES = [
    {
        'BACKEND': 'django.template.backends.django.DjangoTemplates',
        'DIRS': [BASE_DIR / 'templates'],
        'APP_DIRS': True,
        'OPTIONS': {
            'context_processors': [
                'django.template.context_processors.request',
                'django.contrib.auth.context_processors.auth',
                'django.contrib.messages.context_processors.messages',
                'usuario.context.roles',
            ],
        },
    },
]

WSGI_APPLICATION = 'config.wsgi.application'

# Base de datos
#  - Vercel / Supabase: PostgreSQL. Usa el Transaction pooler (puerto 6543) en DATABASE_URL.
#    Las migraciones se aplican desde tu PC con el Session pooler (puerto 5432): el modo
#    transacción de PgBouncer no sostiene los bloqueos que usa migrate.
#  - Local sin DATABASE_URL: SQLite (db.sqlite3). En Vercel SQLite no puede escribirse.
DATABASE_URL = os.environ.get('DATABASE_URL', '').strip().strip('"').strip("'")
if EN_VERCEL and not DATABASE_URL:
    raise RuntimeError(
        'Falta DATABASE_URL. En Vercel debe ser la cadena PostgreSQL de Supabase '
        '(Connect > Transaction pooler, puerto 6543).'
    )
if DATABASE_URL:
    from urllib.parse import unquote, urlparse

    _url = DATABASE_URL
    if _url.startswith('postgres://'):
        _url = 'postgresql://' + _url[len('postgres://'):]
    _u = urlparse(_url)
    if not _u.hostname:
        raise RuntimeError(
            'DATABASE_URL no es una cadena PostgreSQL válida. '
            'Si la contraseña tiene @, # o espacios, codifícala (por ejemplo @ como %40).'
        )
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.postgresql',
            'NAME': (_u.path or '/postgres').lstrip('/') or 'postgres',
            'USER': unquote(_u.username or ''),
            'PASSWORD': unquote(_u.password or ''),
            'HOST': _u.hostname,
            'PORT': _u.port or 5432,
            # Cada invocación abre y cierra su conexión: el pooler en modo transacción
            # no admite conexiones persistentes ni cursores del lado del servidor.
            'CONN_MAX_AGE': 0,
            'CONN_HEALTH_CHECKS': False,
            'DISABLE_SERVER_SIDE_CURSORS': True,
            'OPTIONS': {
                'sslmode': 'require',
                'connect_timeout': 10,
                # None desactiva prepared statements. El pooler (puerto 6543) los rechaza.
                'prepare_threshold': None,
            },
        }
    }
else:
    DATABASES = {
        'default': {
            'ENGINE': 'django.db.backends.sqlite3',
            'NAME': BASE_DIR / 'db.sqlite3',
        }
    }

AUTH_PASSWORD_VALIDATORS = [
    {'NAME': 'django.contrib.auth.password_validation.UserAttributeSimilarityValidator'},
    {'NAME': 'django.contrib.auth.password_validation.MinimumLengthValidator'},
    {'NAME': 'django.contrib.auth.password_validation.CommonPasswordValidator'},
    {'NAME': 'django.contrib.auth.password_validation.NumericPasswordValidator'},
]

LANGUAGE_CODE = 'es-mx'
TIME_ZONE = 'America/Mexico_City'
USE_I18N = True
USE_TZ = True

# Ruta absoluta: con 'static/' el admin pediría los CSS relativos a /admin/ y no cargarían.
STATIC_URL = '/static/'
STATIC_ROOT = BASE_DIR / 'staticfiles'  # Vercel ejecuta collectstatic y los sirve desde su CDN
DEFAULT_AUTO_FIELD = 'django.db.models.BigAutoField'

# Inicio y cierre de sesión
LOGIN_URL = 'login'
LOGIN_REDIRECT_URL = 'inicio'
LOGOUT_REDIRECT_URL = 'login'

# Endurecimiento básico de sesión/cookies
SESSION_COOKIE_HTTPONLY = True
SESSION_COOKIE_AGE = 60 * 60 * 8  # 8 horas

# Datos que verá el residente en "Pagos" para realizar su depósito o transferencia.
# CAMBIA estos valores por los reales de tu condominio.
DATOS_PAGO = {
    'banco': 'Banco de ejemplo',
    'titular': 'Condominio360 A.C.',
    'clabe': '000000000000000000',
    'instrucciones': 'Realiza tu transferencia o depósito y entrega el comprobante a la administración. '
                     'Tu recibo se generará cuando el administrador registre el pago.',
}

# --- PayPal (las credenciales se leen del entorno; NUNCA las escribas en el código) ---
# En PowerShell, antes de runserver:
#   $env:PAYPAL_CLIENT_ID="tu_client_id_sandbox"
#   $env:PAYPAL_CLIENT_SECRET="tu_secret_sandbox"
PAYPAL_CLIENT_ID = os.environ.get('PAYPAL_CLIENT_ID', '')
PAYPAL_CLIENT_SECRET = os.environ.get('PAYPAL_CLIENT_SECRET', '')
PAYPAL_MODE = os.environ.get('PAYPAL_MODE', 'sandbox')      # 'sandbox' (pruebas) o 'live'
PAYPAL_CURRENCY = os.environ.get('PAYPAL_CURRENCY', 'MXN')  # si PayPal la rechaza, prueba 'USD'

# Información pública que ve el visitante en la página de inicio (cámbiala por la real).
INFO_CONDOMINIO = {
    'nombre': 'Condominio360',
    'descripcion': 'Residencial con áreas verdes, alberca, salón de usos múltiples y vigilancia las 24 horas.',
    'direccion': 'Calle Ejemplo 123, Col. Centro',
    'horario': 'Administración: lunes a viernes de 9:00 a 17:00 h',
    'telefono': '55 0000 0000',
    'correo': 'administracion@condominio360.mx',
    'areas': [
        'Alberca: todos los días de 8:00 a 20:00 h',
        'Salón de usos múltiples: previa reservación con la administración',
        'Gimnasio: de 6:00 a 22:00 h',
        'Áreas verdes y juegos infantiles: de 7:00 a 21:00 h',
    ],
    'reglamento': [
        'Las visitas deben registrarse con la administración o en la caseta.',
        'Horario de silencio: 22:00 a 7:00 h.',
        'Los proveedores y personal de servicio deben presentar identificación.',
        'El estacionamiento de visitas es limitado y por tiempo máximo de 4 horas.',
    ],
}
