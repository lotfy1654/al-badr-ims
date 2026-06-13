import os

from django.core.management import call_command
from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'al_badr.settings')

app = get_wsgi_application()

if os.getenv('VERCEL') and os.getenv('RUN_MIGRATIONS_ON_STARTUP', '1') == '1':
    call_command('migrate', interactive=False, verbosity=0)
