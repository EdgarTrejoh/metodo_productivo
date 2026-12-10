from django.urls import path
from django.http import JsonResponse
from django.conf import settings
from django_otp.admin import OTPAdminSite
from django_otp.plugins.otp_totp.models import TOTPDevice
from django_otp.plugins.otp_totp.admin import TOTPDeviceAdmin
from django.contrib.auth.models import User,Group
from django.contrib.auth.admin import UserAdmin,GroupAdmin
from diagnostics import views
from core import views as portal_views
from diagnostics.models import Diagnostic,Orientation
from leads.models import Lead,Consent,ContactSubmission
from leads.admin import ContactSubmissionAdmin
from leads import views as lead_views
from analytics.models import ProductEvent
from analytics.views import home_cta
from content.admin import ArticleAdmin, MediaAssetAdmin, VideoAdmin
from content.models import Article, MediaAsset, Video
from content import views as content_views
from store.admin import (CheckoutClosureEvidenceAdmin, CheckoutRequestAdmin, DeliveryAccessAdmin,
    DeliveryDownloadAttemptAdmin, DeliveryEntitlementAdmin, DeliveryRecoveryRequestAdmin,
    DigitalProductAdmin, FinancialInvestigationAdmin,
    FinancialInvestigationObservationAdmin, FinancialVerificationAdmin, OrderAdmin, PaymentAttemptAdmin,
    PaymentProviderEventAdmin)
from store.models import (CheckoutClosureEvidence, CheckoutRequest, DeliveryAccess, DeliveryDownloadAttempt,
    DeliveryEntitlement, DeliveryRecoveryRequest, DigitalProduct, FinancialInvestigation,
    FinancialInvestigationObservation, FinancialVerification,
    Order, PaymentAttempt, PaymentProviderEvent)
from store import views as store_views
from store.admin_presentation import MODEL_LABELS
from django.contrib import admin
from django.views.generic import RedirectView


class GroupedOTPAdminSite(OTPAdminSite):
    """Agrupa sólo modelos de tienda visibles para el usuario actual."""

    store_groups = (
        ('Catálogo digital', {'DigitalProduct'}),
        ('Operaciones comerciales', {'Order', 'PaymentAttempt', 'CheckoutRequest'}),
        ('Seguimiento financiero', {'CheckoutClosureEvidence', 'PaymentProviderEvent',
                                    'FinancialVerification', 'FinancialInvestigation',
                                    'FinancialInvestigationObservation'}),
        ('Entrega y recuperación', {'DeliveryEntitlement', 'DeliveryAccess',
                                    'DeliveryDownloadAttempt', 'DeliveryRecoveryRequest'}),
    )

    def get_app_list(self, request, app_label=None):
        apps = super().get_app_list(request, app_label)
        for app in apps:
            if app['app_label'] == 'store':
                app['models'] = [{**model, 'name': MODEL_LABELS[model['model']][1]}
                                 if model['model'] in MODEL_LABELS else model
                                 for model in app['models']]
        if app_label is not None:
            return apps
        result = []
        for app in apps:
            if app['app_label'] != 'store':
                result.append(app)
                continue
            for title, names in self.store_groups:
                models = [model for model in app['models'] if model['object_name'] in names]
                if models:
                    result.append({**app, 'name': title, 'models': models})
        return result


site=GroupedOTPAdminSite(name='otpadmin')
site.site_header = ('Método Productivo · aplicación '
    + settings.DJANGO_ENV.upper() + ' · Stripe '
    + ('TEST' if settings.STRIPE_TEST_ADAPTER_ENABLED else 'no habilitado'))
site.register(User,UserAdmin);site.register(Group,GroupAdmin);site.register(TOTPDevice,TOTPDeviceAdmin)
# Solo lectura en registros del resultado; no editar silenciosamente informes.
class ReadOnlyAdmin(admin.ModelAdmin):
    def has_add_permission(self,request):return False
    def has_change_permission(self,request,obj=None):return False
    def has_delete_permission(self,request,obj=None):return False
for model in (Diagnostic,Lead,Consent,ProductEvent):site.register(model,ReadOnlyAdmin)
class OrientationAdmin(admin.ModelAdmin):
    readonly_fields=('diagnostic','created_at')
    def has_add_permission(self,request):return False
    def has_delete_permission(self,request,obj=None):return False
site.register(Orientation,OrientationAdmin)
site.register(Article, ArticleAdmin)
site.register(MediaAsset, MediaAssetAdmin)
site.register(Video, VideoAdmin)
site.register(DigitalProduct, DigitalProductAdmin)
site.register(FinancialInvestigation, FinancialInvestigationAdmin)
site.register(FinancialInvestigationObservation, FinancialInvestigationObservationAdmin)
for model, configuration in ((Order, OrderAdmin), (PaymentAttempt, PaymentAttemptAdmin),
        (CheckoutRequest, CheckoutRequestAdmin),
        (CheckoutClosureEvidence, CheckoutClosureEvidenceAdmin),
        (PaymentProviderEvent, PaymentProviderEventAdmin),
        (FinancialVerification, FinancialVerificationAdmin),
        (DeliveryEntitlement, DeliveryEntitlementAdmin), (DeliveryAccess, DeliveryAccessAdmin),
        (DeliveryDownloadAttempt, DeliveryDownloadAttemptAdmin),
        (DeliveryRecoveryRequest, DeliveryRecoveryRequestAdmin)):
    site.register(model, configuration)
site.register(ContactSubmission, ContactSubmissionAdmin)
urlpatterns = [
    path('', portal_views.home, name='home'),
    path('analitica/cta/', home_cta, name='home_cta'),
    path('herramientas/', portal_views.section, {'page': 'tools'}, name='tools'),
    path('herramientas/punto-de-equilibrio/', portal_views.break_even, name='break_even'),
    path('recursos/', portal_views.section, {'page': 'resources'}, name='resources'),
    path('recursos/mapa-de-caja-pyme/', lead_views.resource, name='lead_magnet_resource'),
    path('recursos/mapa-de-caja-pyme/gracias/', lead_views.thanks, name='lead_magnet_thanks'),
    path('recursos/mapa-de-caja-pyme/acceso/<str:token>/', lead_views.access, name='lead_magnet_access'),
    path('recursos/flujo-efectivo-13-semanas/', RedirectView.as_view(pattern_name='lead_magnet_resource', permanent=False), name='cash_flow_resource'),
    path('blog/', content_views.index, name='blog'),
    path('blog/videos/', content_views.video_catalog, name='video_catalog'),
    path('blog/<slug:slug>/', content_views.detail, name='article_detail'),
    path('tienda/', store_views.index, name='store'),
    path('tienda/comprar/<slug:slug>/', store_views.checkout, name='store_checkout'),
    path('tienda/nueva-compra/<slug:slug>/', store_views.restart_checkout, name='store_restart_checkout'),
    path('tienda/resultado/', store_views.result, name='store_result'),
    path('tienda/resultado/estado/', store_views.result_status, name='store_result_status'),
    path('tienda/stripe/webhook/', store_views.webhook, name='store_webhook'),
    path('tienda/acceso/<uuid:access_id>/<str:token>/', store_views.access, name='store_access'),
    path('tienda/acceso/<uuid:access_id>/<str:token>/descargar/', store_views.download, name='store_download'),
    path('tienda/recuperar/', store_views.recover, name='store_recover'),
    path('tienda/<slug:slug>/', store_views.detail, name='store_detail'),
    path('editorial/media/<uuid:image_id>/', content_views.editorial_image, name='editorial_image'),
    path('contacto/', portal_views.contact, name='contact'),
    path('acerca/', portal_views.section, {'page': 'about'}, name='about'),
    path('privacidad/', portal_views.section, {'page': 'privacy'}, name='privacy'),
    path('terminos/', portal_views.section, {'page': 'terms'}, name='terms'),
    path('health/', lambda r: JsonResponse({'status': 'ok', 'mode': settings.DJANGO_ENV})),
    path('backoffice/', site.urls),
    path('check-pyme/', views.entry, name='entry'),
    path('check-pyme/iniciar/', views.start, name='start'),
    path('check-pyme/pregunta/<int:number>/', views.question, name='question'),
    path('check-pyme/datos/', views.capture, name='capture'),
    path('check-pyme/resultado/', views.result, name='result'),
    path('check-pyme/informe.pdf', views.pdf, name='pdf'),
    path('check-pyme/orientacion/', views.orient, name='orient'),
    path('check-pyme/salir/', views.exit_check, name='exit'),
]
