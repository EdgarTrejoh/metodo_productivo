from django.test import Client, TestCase
from django.urls import reverse
from django.utils.html import escape

from analytics.models import ProductEvent
from leads.models import Consent
from .domain import catalog
from .forms import QUESTIONS
from .models import Diagnostic, Orientation


class ResultPresentationTests(TestCase):
    def complete(self, scores, company="Empresa de prueba"):
        self.client = Client(enforce_csrf_checks=True)
        self.client.get(reverse("entry"))
        self.csrf = self.client.cookies["csrftoken"].value
        self.client.post(reverse("start"), {"csrfmiddlewaretoken": self.csrf})
        self.execution = self.client.session["check"]["execution"]
        for number, score in enumerate(scores, 1):
            response = self.client.post(reverse("question", args=[number]), {
                "execution": self.execution, "csrfmiddlewaretoken": self.csrf,
                "answer": score if number < 8 else ("d", "c", "e")[score],
            })
            self.assertEqual(response.status_code, 302)
        response = self.client.post(reverse("capture"), {
            "execution": self.execution, "csrfmiddlewaretoken": self.csrf,
            "company": company, "email": "prueba@example.com", "name": "Prueba", "service": "on",
        })
        self.assertRedirects(response, reverse("result"), fetch_redirect_response=False)
        self.diagnostic = Diagnostic.objects.get(execution=self.execution)
        return self.client.get(reverse("result"))

    def test_boundaries_and_persisted_actions(self):
        cases = [
            (0, 0, "Baja visibilidad"), (6, 38, "Baja visibilidad"),
            (7, 44, "Gestión en desarrollo"), (11, 69, "Gestión en desarrollo"),
            (12, 75, "Gestión controlada"), (16, 100, "Gestión controlada"),
        ]
        actions = {action["id"]: action for action in catalog()["actions"]}
        for raw, score, level in cases:
            with self.subTest(raw=raw):
                scores = [min(2, max(0, raw - 2*i)) for i in range(8)]
                response = self.complete(scores)
                self.assertContains(response, f'aria-label="Puntuación: {score} / 100"')
                self.assertContains(response, f"{raw} de 16 puntos")
                self.assertContains(response, f'<p class="level">{level}</p>')
                self.assertContains(response, 'aria-current="true"', count=1)
                self.assertContains(response, 'class="filled"', count=raw)
                self.assertContains(response, 'class="ring-value"', count=int(score > 0))
                if score:
                    self.assertContains(response, f'stroke-dasharray="{score} 100"')
                self.assertContains(response, '<th scope="row">', count=8)
                self.assertContains(response, '<article class="action">', count=3)
                html = response.content.decode()
                cursor = html.index("<tbody>")
                for question, points in zip(QUESTIONS, scores):
                    cursor = html.index(str(escape(question["dimension"])), cursor)
                    cursor = html.index(f"{points} / 2", cursor)
                for saved in self.diagnostic.result["actions"]:
                    self.assertEqual(saved, actions[saved["id"]])
                    for field in ("action", "completion_evidence"):
                        cursor = html.index(str(escape(saved[field])), cursor)
                if raw == 0:
                    self.assertContains(response, "No se identifican fortalezas consolidadas.")
                if raw == 16:
                    self.assertContains(response, "No se identifican brechas en las prácticas evaluadas")

    def test_single_findings_ties_and_company_escape(self):
        company = "<b>&" + "ñ" * 176
        for scores, strengths, gaps in [
            ([2] + [1]*7, [1], [2, 3]),
            ([2]*7 + [1], [1, 2], [8]),
            ([1, 0, 2, 0, 2, 0, 2, 2], [3, 5], [2, 4]),
        ]:
            with self.subTest(scores=scores):
                response = self.complete(scores, company)
                self.assertContains(response, escape(company))
                self.assertNotContains(response, company)
                for key, indexes in (("strengths", strengths), ("gaps", gaps)):
                    names = [QUESTIONS[n-1]["dimension"] for n in indexes]
                    self.assertEqual(response.context[key], names)
                    self.assertContains(response, "<ul>" + "".join(f"<li>{name}</li>" for name in names) + "</ul>", html=True)

    def test_pdf_retries_and_orientation_before_exit(self):
        response = self.complete([2, 0, 1, 0, 1, 2, 2, 2])
        self.assertContains(response, f'href="{reverse("pdf")}" download')
        self.assertContains(response, 'name="csrfmiddlewaretoken"', count=2)
        self.assertContains(response, f'name="execution" value="{self.execution}"', count=2)
        self.assertNotContains(response, "quedó registrada")
        for _ in range(2):
            pdf = self.client.get(reverse("pdf"))
            self.assertEqual(pdf.status_code, 200)
            self.assertEqual(pdf["Content-Type"], "application/pdf")
            self.assertTrue(pdf.content.startswith(b"%PDF"))
        self.assertFalse(ProductEvent.objects.filter(kind="PDF_DOWNLOADED").exists())
        fields = {"execution": self.execution}
        for endpoint in ("orient", "exit"):
            self.assertEqual(self.client.post(reverse(endpoint), fields).status_code, 403)
        self.assertFalse(Orientation.objects.exists())
        fields["csrfmiddlewaretoken"] = self.csrf
        for _ in range(2):
            self.assertRedirects(self.client.post(reverse("orient"), fields), reverse("result"))
        self.assertEqual(Orientation.objects.filter(diagnostic=self.diagnostic).count(), 1)
        self.assertEqual(ProductEvent.objects.filter(kind="ORIENTATION_REQUESTED", execution=self.execution).count(), 1)
        self.assertFalse(Consent.objects.get(execution=self.execution, purpose="commercial").granted)
        response = self.client.get(reverse("result"))
        self.assertContains(response, "Tu solicitud de orientación quedó registrada.")
        self.assertNotContains(response, f'action="{reverse("orient")}"')
        self.assertRedirects(self.client.post(reverse("exit"), fields), reverse("entry"))
        self.assertNotIn("check", self.client.session)
        for endpoint in ("result", "pdf"):
            expired = self.client.get(reverse(endpoint))
            self.assertEqual(expired.status_code, 410)
            self.assertTemplateUsed(expired, "expired.html")
        self.assertEqual(Diagnostic.objects.count(), 1)
