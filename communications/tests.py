from django.contrib.auth import get_user_model
from django.test import Client, TestCase
from django.urls import reverse

from .models import Activity, Membership, Team, TeamRequest


class RequestDeskTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        users = get_user_model().objects
        cls.owner = users.create_user("owner")
        cls.assignee = users.create_user("teammate")
        cls.member = users.create_user("observer")
        cls.coordinator = users.create_user("coordinator")
        cls.outsider = users.create_user("outside")
        cls.team = Team.objects.create(name="Operations", slug="operations")
        cls.other = Team.objects.create(name="Engineering", slug="engineering")
        for user in (cls.owner, cls.assignee, cls.member):
            Membership.objects.create(team=cls.team, user=user)
        Membership.objects.create(team=cls.team, user=cls.coordinator, role=Membership.Role.COORDINATOR)
        Membership.objects.create(team=cls.other, user=cls.outsider)
        cls.item = TeamRequest.objects.create(
            title="Review a shared checklist", description="Unify the internal steps.", team=cls.team,
            submitted_by=cls.owner, assignee=cls.assignee,
        )
        cls.foreign_item = TeamRequest.objects.create(
            title="Foreign team note", description="Private to Engineering",
            team=cls.other, submitted_by=cls.outsider,
        )

    def edit_values(self, **changes):
        data = {"title": self.item.title, "description": self.item.description,
                "kind": "request", "priority": "normal", "assignee": self.assignee.pk,
                "status": "open", "revision": 1}
        return dict(data, **changes)

    def test_login_required_and_get_cannot_post_an_update(self):
        self.assertRedirects(self.client.get("/"), "/login/?next=/")
        self.client.force_login(self.owner)
        self.assertEqual(self.client.get(reverse("request-update", args=[self.item.pk])).status_code, 405)

    def test_create_addition_and_capture_activity(self):
        self.client.force_login(self.owner)
        response = self.client.post(reverse("request-new"), {
            "team": self.team.pk, "kind": "addition", "priority": "normal",
            "title": "Add a sample file", "description": "Use it in the handover.",
        })
        item = TeamRequest.objects.get(title="Add a sample file")
        self.assertEqual(response.status_code, 302)
        self.assertEqual(item.submitted_by, self.owner)
        self.assertEqual(item.status, TeamRequest.Status.OPEN)
        self.assertEqual(item.activity.get().kind, Activity.Kind.CREATED)

    def test_unrelated_team_access_and_assignment_are_rejected(self):
        self.client.force_login(self.owner)
        self.assertNotContains(self.client.get("/"), self.foreign_item.title)
        self.assertEqual(self.client.get(reverse("request-detail", args=[self.foreign_item.pk])).status_code, 404)
        self.assertEqual(self.client.post(reverse("request-update", args=[self.foreign_item.pk]),
                                          {"body": "Unauthorized"}).status_code, 404)
        response = self.client.post(reverse("request-edit", args=[self.item.pk]),
                                    self.edit_values(assignee=self.outsider.pk))
        self.assertContains(response, "Select a valid choice")
        self.item.refresh_from_db()
        self.assertEqual(self.item.assignee, self.assignee)

    def test_members_can_discuss_and_coordinators_can_edit(self):
        self.client.force_login(self.member)
        edit = reverse("request-edit", args=[self.item.pk])
        self.assertEqual(self.client.get(edit).status_code, 403)
        self.assertEqual(self.client.post(edit, self.edit_values(status="in_progress")).status_code, 403)
        result = self.client.post(reverse("request-update", args=[self.item.pk]), {"body": "<b>Updates are escaped</b>"})
        self.assertEqual(result.status_code, 302)
        self.assertContains(self.client.get(reverse("request-detail", args=[self.item.pk])),
                            "&lt;b&gt;Updates are escaped&lt;/b&gt;")
        self.client.force_login(self.coordinator)
        self.assertEqual(self.client.post(edit, self.edit_values(status="in_progress")).status_code, 302)
        self.assertTrue(self.item.activity.filter(body="Status changed to In progress.").exists())

    def test_concurrent_form_revision_and_resolution_lifecycle(self):
        self.client.force_login(self.assignee)
        edit = reverse("request-edit", args=[self.item.pk])
        response = self.client.post(edit, self.edit_values(status="resolved"))
        self.assertEqual(response.status_code, 302)
        self.item.refresh_from_db()
        self.assertIsNotNone(self.item.resolved_at)
        self.assertContains(self.client.post(edit, self.edit_values()), "changed while you were editing")
        self.assertEqual(self.client.post(edit, self.edit_values(revision=2)).status_code, 302)
        self.item.refresh_from_db()
        self.assertIsNone(self.item.resolved_at)
        self.assertEqual(self.item.revision, 3)

    def test_filters_and_disabled_team(self):
        self.client.force_login(self.assignee)
        self.assertContains(self.client.get(reverse("assigned"), {"q": self.item.reference}), self.item.title)
        self.assertNotContains(self.client.get(reverse("submitted")), self.item.title)
        self.team.active = False
        self.team.save()
        self.assertEqual(self.client.get(reverse("request-detail", args=[self.item.pk])).status_code, 404)

    def test_post_endpoints_require_csrf(self):
        client = Client(enforce_csrf_checks=True)
        client.force_login(self.owner)
        route = reverse("request-update", args=[self.item.pk])
        self.assertEqual(client.post(route, {"body": "Needs a token"}).status_code, 403)
