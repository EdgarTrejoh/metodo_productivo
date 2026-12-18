"""Prepara los datos administrativos para Privacidad y Términos locales."""

from django.conf import settings

from .site_config import load_site_config, notice_config_complete


def privacy_administration(request):
    route = getattr(request.resolver_match, 'url_name', None)
    if route != 'privacy' and not (route == 'terms' and settings.DJANGO_ENV == 'local'):
        return {}
    data = load_site_config()
    return {
        'site_admin_config': data,
        'site_admin_config_ready': notice_config_complete(data),
    }
