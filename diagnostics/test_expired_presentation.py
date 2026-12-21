from copy import deepcopy
from unittest.mock import patch

from django.test import Client, TestCase
from django.urls import reverse

from analytics.models import ProductEvent
from diagnostics.models import Diagnostic, Orientation


class CheckUnavailableTests(TestCase):
    def setUp(self):
        self.client = Client(enforce_csrf_checks=True)
        self.entry = reverse("entry")
        self.first = reverse("question", args=[1])
        self.client.get(self.entry)

    def post(self, path, **data):
        return self.client.post(path, {
            "csrfmiddlewaretoken": self.client.cookies["csrftoken"].value,
            **data,
        })

    def start(self):
        response = self.post(reverse("start"))
        self.assertRedirects(response, self.first, fetch_redirect_response=False)
        return self.client.session["check"]["execution"]

    def assert_state(self, response, status):
        self.assertEqual(response.status_code, status)
        self.assertTemplateUsed(response, "expired.html")
        self.assertEqual(response["Cache-Control"], "no-store, private")
        self.assertEqual(response["Referrer-Policy"], "same-origin")
        self.assertContains(response, "<h1 ", count=1, status_code=status)
        self.assertContains(response, 'content="noindex,nofollow"', status_code=status)
        self.assertContains(response, f'href="{self.entry}">Ir al Check PyME', status_code=status)
        self.assertNotContains(response, "<form", status_code=status)
        self.assertNotContains(response, "<script", status_code=status)
        if status == 409:
            self.assertIs(response.context["stale"], True)
            self.assertContains(response, "continúa ahí", status_code=status)
            self.assertContains(response, 'aria-describedby="home-warning"', status_code=status)
            self.assertContains(response, "cierra tu Check activo en todas las pestañas", status_code=status)
            self.assertNotContains(response, "30 minutos", status_code=status)
        else:
            self.assertFalse(response.context.get("stale"))
            self.assertContains(response, "30 minutos de inactividad", status_code=status)
            self.assertContains(response, "Los informes anteriores no se recuperan", status_code=status)
            self.assertNotContains(response, 'id="home-warning"', status_code=status)

    def test_unavailable_without_context_and_redirects(self):
        for name in ("result", "pdf"):
            self.assert_state(self.client.get(reverse(name)), 410)
        for name in ("orient", "exit"):
            self.assert_state(self.post(reverse(name)), 410)
        for path in (self.first, reverse("capture")):
            self.assertRedirects(self.client.get(path), self.entry)
            self.assertRedirects(self.post(path), self.entry)
        self.assertNotIn("check", self.client.session)

    def test_invalid_diagnostic_does_not_end_active_questions(self):
        self.start()
        before = deepcopy(self.client.session["check"])
        for name in ("result", "pdf"):
            self.assert_state(self.client.get(reverse(name)), 410)
        self.assert_state(self.post(reverse("orient"), execution=before["execution"]), 410)
        self.assertEqual(self.client.session["check"], before)

    def test_previous_forms_leave_new_answers_and_activity_intact(self):
        old = self.start()
        new = self.start()
        self.assertNotEqual(old, new)
        self.assertEqual(self.post(self.first, execution=new, answer="2").status_code, 302)
        current = deepcopy(self.client.session["check"])
        self.assertEqual(current["answers"], {"1": "2"})
        with patch("diagnostics.views.time.time", return_value=current["last_activity"] + 60):
            for path in (self.first, reverse("capture"), reverse("orient"), reverse("exit")):
                with self.subTest(path=path):
                    response = self.post(path, execution=old, answer="0")
                    self.assert_state(response, 409)
                    self.assertNotContains(response, new, status_code=409)
                    self.assertNotContains(response, old, status_code=409)
                    self.assertEqual(self.client.session["check"], current)
        self.assertFalse(Diagnostic.objects.exists())
        self.assertFalse(Orientation.objects.exists())
        self.assertEqual(ProductEvent.objects.filter(kind="CHECK_STARTED").count(), 2)

    def test_entry_and_privacy_do_not_extend_inactivity(self):
        self.assertEqual(self.client.get(reverse("start")).status_code, 405)
        self.assertEqual(self.client.post(reverse("start")).status_code, 403)
        self.assertNotIn("check", self.client.session)
        self.start()
        current = deepcopy(self.client.session["check"])
        with patch("diagnostics.views.time.time", return_value=current["last_activity"] + 1799):
            for path in (self.entry, reverse("privacy") + "?desde=check"):
                self.assertEqual(self.client.get(path).status_code, 200)
                self.assertEqual(self.client.session["check"], current)
        with patch("diagnostics.views.time.time", return_value=current["last_activity"] + 1800):
            self.assert_state(self.client.get(reverse("result")), 410)
            self.assertNotIn("check", self.client.session)
            self.assert_state(self.client.get(reverse("pdf")), 410)

    def test_exit_and_external_navigation_revoke_context(self):
        for action in ("exit", "home", "tools"):
            with self.subTest(action=action):
                execution = self.start()
                if action == "exit":
                    self.assertRedirects(self.post(reverse(action), execution=execution), self.entry)
                else:
                    self.assertEqual(self.client.get(reverse(action)).status_code, 200)
                self.assertNotIn("check", self.client.session)
                self.assert_state(self.client.get(reverse("result")), 410)
                self.assert_state(self.client.get(reverse("pdf")), 410)
