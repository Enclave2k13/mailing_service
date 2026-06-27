"""
WSGI конфигурация для проекта config.

Предоставляет WSGI callable как переменную уровня модуля с именем ``application``.

Для получения дополнительной информации см.
https://docs.djangoproject.com/en/6.0/howto/deployment/wsgi/
"""

import os

from django.core.wsgi import get_wsgi_application

os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'config.settings')

application = get_wsgi_application()
