from django.test import Client, TestCase
from django.urls import reverse

from analytics.models import ProductEvent
from .forms import QUESTIONS


class QuestionPresentationTests(TestCase):
    def setUp(self):
        self.client = Client(enforce_csrf_checks=True)
        self.client.get(reverse('entry'))
        self.csrf = self.client.cookies['csrftoken'].value
        self.client.post(reverse('start'), {'csrfmiddlewaretoken': self.csrf})
        self.execution = self.client.session['check']['execution']

    def submit(self, number, **fields):
        return self.client.post(reverse('question', args=[number]), {
            'csrfmiddlewaretoken': self.csrf, 'execution': self.execution, **fields,
        })

    def test_eight_steps_and_completion(self):
        self.assertEqual(len(QUESTIONS), 8)
        for n, question in enumerate(QUESTIONS, 1):
            url = reverse('question', args=[n])
            page = self.client.get(url)
            self.assertContains(page, f'action="{url}"')
            self.assertContains(page, 'name="csrfmiddlewaretoken"', count=2)
            self.assertContains(page, f'name="execution" value="{self.execution}"', count=2)
            self.assertContains(page, 'type="radio"', count=5 if n == 8 else 3)
            self.assertNotContains(page, 'checked')
            self.assertContains(page, f'value="{n}" max="8"')
            self.assertContains(page, 'Terminar cuestionario' if n == 8 else 'Continuar →')
            if n == 1:
                self.assertNotContains(page, '← Anterior')
            else:
                previous = reverse('question', args=[n - 1])
                self.assertContains(page, f'href="{previous}">← Anterior</a>')
            self.assertFalse(ProductEvent.objects.filter(kind='CHECK_COMPLETED').exists())
            answer = question['choices'][0][0]
            response = self.submit(n, answer=answer)
            target = reverse('capture') if n == 8 else reverse('question', args=[n + 1])
            self.assertRedirects(response, target)
            self.assertEqual(self.client.session['check']['answers'][str(n)], answer)
            self.assertContains(self.client.get(url), 'checked', count=1)
        self.submit(8, answer='e')
        self.assertEqual(ProductEvent.objects.filter(kind='CHECK_COMPLETED', execution=self.execution).count(), 1)

    def test_validation_keeps_saved_answer(self):
        self.submit(1, answer='0')
        for fields in ({}, {'answer': 'incorrecta'}):
            page = self.submit(1, **fields)
            self.assertContains(page, 'role="alert"')
            self.assertContains(page, 'aria-describedby="hint error"', count=3)
            self.assertContains(page, 'aria-invalid="true"', count=3)
            self.assertEqual(self.client.session['check']['answers'], {'1': '0'})
        self.assertFalse(ProductEvent.objects.filter(kind='CHECK_COMPLETED').exists())

    def test_privacy_and_exit(self):
        question = reverse('question', args=[1])
        page = self.client.get(question)
        self.assertContains(page, 'href="/privacidad/?desde=check" target="_blank" rel="noopener noreferrer"')
        self.assertEqual(page['Referrer-Policy'], 'same-origin')
        self.assertEqual(set(page['Cache-Control'].split(', ')), {'no-store', 'private'})
        original = self.client.session['check']
        self.client.get('/privacidad/?desde=check')
        self.assertEqual(self.client.session['check'], original)
        for url in (question, reverse('exit')):
            self.assertEqual(self.client.post(url, {'execution': self.execution}).status_code, 403)
            self.assertEqual(self.client.post(url, {'csrfmiddlewaretoken': self.csrf, 'execution': 'anterior'}).status_code, 409)
            self.assertEqual(self.client.session['check'], original)
        response = self.client.post(reverse('exit'), {'execution': self.execution, 'csrfmiddlewaretoken': self.csrf})
        self.assertRedirects(response, reverse('entry'))
        self.assertNotIn('check', self.client.session)
        self.assertRedirects(self.client.get(question), reverse('entry'))
