import os
import secrets

from django.conf import settings
from django.contrib.auth import get_user_model
from django.core.management.base import BaseCommand, CommandError
from django.db import transaction
from django.utils import timezone

from communications.models import Activity, Membership, Team, TeamRequest


class Command(BaseCommand):
    help = "Create a synthetic workspace for a local preview."

    @transaction.atomic
    def handle(self, *args, **options):
        if not settings.DEBUG:
            raise CommandError("Set COMM_DEBUG=1 to seed a local preview.")
        users = get_user_model().objects
        people = (
            ("demo-jordan", "Jordan", "Shaw"),
            ("demo-riley", "Riley", "Carter"),
            ("demo-avery", "Avery", "Kim"),
        )
        if users.filter(username__in=[username for username, _, _ in people]).exists():
            raise CommandError("A demo username already exists. Use an empty preview database.")
        slugs = ("demo-operations", "demo-engineering")
        if Team.objects.filter(slug__in=slugs).exists():
            raise CommandError("A demo team already exists. Use an empty preview database.")
        supplied = os.environ.get("COMM_DEMO_PASSWORD")
        password = supplied or secrets.token_urlsafe(20)
        jordan, riley, avery = [
            users.create_user(username, password=password, first_name=first, last_name=last)
            for username, first, last in people
        ]
        ops = Team.objects.create(name="Operations", slug=slugs[0])
        engineering = Team.objects.create(name="Engineering", slug=slugs[1])
        Membership.objects.bulk_create([
            Membership(team=ops, user=jordan, role=Membership.Role.COORDINATOR),
            Membership(team=engineering, user=jordan),
            Membership(team=ops, user=riley),
            Membership(team=engineering, user=avery, role=Membership.Role.COORDINATOR),
        ])
        entries = [
            (ops, "Update the onboarding checklist", "request", "open", riley,
             "Review the first-week handover and add the steps for requesting equipment."),
            (engineering, "Add a shared test workspace", "addition", "in_progress", avery,
             "Create a shared space for reviewing changes against synthetic data."),
            (ops, "Review access to the design library", "request", "in_progress", jordan,
             "Confirm who approves access to the shared brand templates."),
            (ops, "Provision tools for new team members", "request", "open", riley,
             "List the internal accounts required for a new operations member."),
            (engineering, "Add a release checklist", "addition", "open", None,
             "Create a short checklist for verifying a release before sharing it."),
            (ops, "Set up a shared calendar", "addition", "resolved", riley,
             "Collect the planning dates in a shared calendar for the team."),
            (engineering, "Document the rollback review", "request", "resolved", avery,
             "Summarize what the team learned in the last rollback drill."),
        ]
        for team, title, kind, status, assignee, description in entries:
            item = TeamRequest.objects.create(
                team=team, submitted_by=jordan, assignee=assignee, title=title,
                description=description, kind=kind, status=status,
                resolved_at=timezone.now() if status == TeamRequest.Status.RESOLVED else None,
            )
            Activity.objects.create(request=item, actor=jordan, kind=Activity.Kind.CREATED,
                                    body="Submitted the request.")
            if title == "Update the onboarding checklist":
                Activity.objects.create(request=item, actor=riley, kind=Activity.Kind.COMMENT,
                                        body="I can review the equipment section with our next cohort.")
        self.stdout.write("Demo workspace created. Sign in as demo-jordan, demo-riley, or demo-avery.")
        if not supplied:
            self.stdout.write(f"One-time display of the generated demo password: {password}")
