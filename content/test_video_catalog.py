"""PU-08. Presentación del catálogo y compatibilidad de la tarjeta compartida."""

from datetime import timedelta

from django.test import TestCase
from django.urls import reverse
from django.utils import timezone

from content.models import Article, PublicationStatus, Video


class VideoCatalogTests(TestCase):
    def video(self, n, **changes):
        fields = dict(title=f'Video {n}', description='Descripción', source=f'AbCdEf1{n:04d}',
                      status=PublicationStatus.PUBLISHED, published_at=timezone.now() - timedelta(days=n))
        return Video.objects.create(**{**fields, **changes})

    def catalog(self, **params):
        return self.client.get(reverse('video_catalog'), params)

    def test_empty_excludes_unpublished(self):
        self.video(1, status=PublicationStatus.DRAFT)
        self.video(2, status=PublicationStatus.RETIRED)
        self.video(3, published_at=timezone.now() + timedelta(days=1))
        page = self.catalog()
        self.assertContains(page, 'Todavía no hay videos publicados.')
        self.assertContains(page, f'href="{reverse("blog")}">Ver artículos en Contenidos')
        for absent in ('video-card', 'class="count"', 'class="pagination"', 'video_embed.js'):
            self.assertNotContains(page, absent)

    def test_single_full_length_and_external_links(self):
        video = self.video(1, title='A' * 180, description='B' * 1000)
        page = self.catalog()
        self.assertContains(page, '1 video')
        self.assertContains(page, f'<h2>{video.title}</h2>')
        self.assertContains(page, f'<p>{video.description}</p>')
        self.assertContains(page, f'href="{video.external_url}" rel="noopener noreferrer" target="_blank"', count=2)
        self.assertContains(page, 'video_embed.js', count=1)
        for absent in ('<iframe', 'noindex', 'preconnect', 'class="pagination"'):
            self.assertNotContains(page, absent)

    def test_full_page_and_unique_notices(self):
        videos = [self.video(n) for n in range(12)]
        page = self.catalog()
        self.assertContains(page, '12 videos')
        self.assertNotContains(page, 'class="pagination"')
        for video in videos:
            self.assertContains(page, f'aria-describedby="video-consent-{video.pk}"', count=1)
            self.assertContains(page, f'id="video-consent-{video.pk}"', count=1)

    def test_page_ranges_order_and_get_page_fallback(self):
        videos = [self.video(n) for n in reversed(range(15))]
        videos.reverse()
        for param, number in [('1', 1), ('texto', 1), ('2', 2), ('0', 2), ('-1', 2), ('99', 2)]:
            with self.subTest(pagina=param):
                page = self.catalog(pagina=param)
                expected = videos[:12] if number == 1 else videos[12:]
                self.assertEqual(list(page.context['videos']), expected)
                visible = '1–12' if number == 1 else '13–15'
                self.assertContains(page, f'Mostrando {visible} de 15 videos')
                self.assertContains(page, f'Página {number} de 2')
                self.assertContains(page, f'href="?pagina={3 - number}"')
                self.assertContains(page, '<span class="pg pg-', count=1)
                self.assertContains(page, '<a class="pg pg-', count=1)

    def test_other_consumers_keep_heading_and_activation(self):
        video = self.video(1)
        article = Article.objects.create(title='Lectura', slug='lectura', summary='Resumen',
                                         category='data', body='<p>Texto</p>', cta_target='tools',
                                         featured_video=video, status=PublicationStatus.PUBLISHED)
        for path in (reverse('blog'), reverse('article_detail', args=[article.slug])):
            with self.subTest(path=path):
                page = self.client.get(path)
                self.assertContains(page, f'<h3>{video.title}</h3>')
                self.assertContains(page, f'data-video-id="{video.video_id}"')
                self.assertContains(page, 'video_embed.js')
                self.assertNotContains(page, 'video-consent')
                self.assertNotContains(page, 'video_catalog.css')
