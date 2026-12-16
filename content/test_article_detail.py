"""Contratos de presentación de PU-07 con registros de prueba."""

from datetime import timedelta

from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse
from django.utils import timezone
from django_otp import DEVICE_ID_SESSION_KEY
from django_otp.plugins.otp_totp.models import TOTPDevice

from content.models import Article, PublicationStatus, Video


class ArticleDetailTests(TestCase):
    def article(self, **changes):
        fields = dict(title='Lectura editorial', slug='lectura', summary='Resumen editorial',
                      category=Article.Category.FINANCE, body='<p>Contenido</p>',
                      status=PublicationStatus.PUBLISHED)
        return Article.objects.create(**{**fields, **changes})

    def test_categories_destinations_and_optional_content(self):
        for category, target, label, phrase in (
            ('finance', 'break_even', 'Calculadora de punto de equilibrio', 'bajo tus propios supuestos.'),
            ('business', 'tools', 'Explorar herramientas', 'ordenar los números de tu negocio.'),
            ('data', 'resources', 'Explorar recursos', 'aplicar esta lectura en tu negocio.'),
            ('technology', 'entry', 'Check PyME', 'prácticas de tu empresa con el Check PyME.'),
        ):
            with self.subTest(category=category):
                article = self.article(category=category, slug=category, cta_target=target,
                                       title='A' * 180, summary='B' * 360)
                path = reverse('article_detail', args=[article.slug])
                page = self.client.get(path)
                self.assertContains(page, article.get_category_display() + ' · Contenidos')
                self.assertContains(page, article.title)
                self.assertContains(page, article.summary)
                self.assertContains(page, phrase)
                self.assertContains(page, f'<a class="tool-action tool-action-primary" href="{reverse(target)}">'
                                    f'{label} <span aria-hidden="true">→</span></a>', html=True)
                self.assertContains(page, f'href="{reverse("blog")}">← Volver a Contenidos')
                self.assertContains(page, f'rel="canonical" href="http://testserver{path}"')
                self.assertContains(page, 'property="og:', count=4)
                self.assertContains(page, '<time ')
                for absent in ('<figure', 'article-related-video', 'video_embed.js', 'noindex,nofollow'):
                    self.assertNotContains(page, absent)

    def test_sanitized_table_and_video_sequence(self):
        video = Video.objects.create(title='Ejemplo', description='Video de prueba',
                                     source='AbCdEf12345', status=PublicationStatus.PUBLISHED)
        article = self.article(featured_video=video, body=(
            '<table><thead><tr><th scope="col"><p class="ql-align-center">Mes</p></th></tr></thead>'
            '<tbody><tr><td class="num"><p class="ql-align-right">123</p></td></tr></tbody></table>'
            '<script>prohibido()</script>'))
        page = self.client.get(reverse('article_detail', args=[article.slug]))
        self.assertContains(page, 'role="region" aria-label="Tabla de datos" tabindex="0"')
        for value in ('scope="col"', 'ql-align-center', 'ql-align-right', video.external_url, 'video_embed.js'):
            self.assertContains(page, value)
        for value in ('class="num"', 'prohibido()', '<iframe'):
            self.assertNotContains(page, value)
        html = page.content.decode()
        sections = ['article-body', 'article-cta', 'article-related-video', 'article-return']
        offsets = [html.index(f'class="{name}"') for name in sections]
        self.assertEqual(offsets, sorted(offsets))
        Video.objects.filter(pk=video.pk).update(published_at=timezone.now() + timedelta(days=1))
        self.assertNotContains(self.client.get(reverse('article_detail', args=[article.slug])), 'video_embed.js')

    def test_private_undated_preview_and_video_selection(self):
        video = Video.objects.create(title='Pendiente', description='Video', source='AbCdEf12345')
        article = self.article(status=PublicationStatus.DRAFT, featured_video=video)
        preview = reverse('otpadmin:content_article_preview', args=[article.pk])
        self.assertEqual(self.client.get(reverse('article_detail', args=[article.slug])).status_code, 404)
        self.assertEqual(Client().get(preview).status_code, 302)
        for allowed in (False, True):
            user = get_user_model().objects.create_user(f'editor-{allowed}', is_staff=True, is_superuser=allowed)
            self.client.force_login(user)
            device = TOTPDevice.objects.create(user=user, name='test', confirmed=True)
            session = self.client.session
            session[DEVICE_ID_SESSION_KEY] = device.persistent_id
            session.save()
            page = self.client.get(preview)
            if not allowed:
                self.assertEqual(page.status_code, 404)
                continue
            self.assertContains(page, 'Vista previa editorial')
            self.assertContains(page, 'noindex,nofollow')
            for absent in ('canonical', 'property="og:', '<time ', 'video_embed.js'):
                self.assertNotContains(page, absent)
            Video.objects.filter(pk=video.pk).update(status=PublicationStatus.PUBLISHED,
                                                     published_at=timezone.now() + timedelta(days=1))
            self.assertContains(self.client.get(preview), 'video_embed.js')
