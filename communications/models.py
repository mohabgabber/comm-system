from django.conf import settings
from django.db import models


class TeamQuerySet(models.QuerySet):
    def visible_to(self, user):
        return self.filter(active=True, memberships__user=user)


class Team(models.Model):
    name = models.CharField(max_length=90)
    slug = models.SlugField(max_length=90, unique=True)
    active = models.BooleanField(default=True)
    objects = TeamQuerySet.as_manager()

    class Meta:
        ordering = ("name", "id")

    def __str__(self):
        return self.name


class Membership(models.Model):
    class Role(models.TextChoices):
        MEMBER = "member", "Member"
        COORDINATOR = "coordinator", "Coordinator"

    team = models.ForeignKey(Team, on_delete=models.CASCADE, related_name="memberships")
    user = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="team_memberships")
    role = models.CharField(max_length=12, choices=Role, default=Role.MEMBER)

    class Meta:
        constraints = [
            models.UniqueConstraint(fields=("team", "user"), name="unique_team_membership"),
        ]

    def __str__(self):
        return f"{self.user} · {self.team}"


class TeamRequestQuerySet(models.QuerySet):
    def visible_to(self, user):
        return self.filter(team__in=Team.objects.visible_to(user))


class TeamRequest(models.Model):
    class Kind(models.TextChoices):
        REQUEST = "request", "Request"
        ADDITION = "addition", "Addition"

    class Status(models.TextChoices):
        OPEN = "open", "Open"
        ACTIVE = "in_progress", "In progress"
        RESOLVED = "resolved", "Resolved"

    class Priority(models.TextChoices):
        LOW = "low", "Low"
        NORMAL = "normal", "Normal"
        HIGH = "high", "High"

    team = models.ForeignKey(Team, on_delete=models.PROTECT, related_name="requests")
    submitted_by = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True, related_name="submitted_requests",
    )
    assignee = models.ForeignKey(
        settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, blank=True, null=True, related_name="assigned_requests",
    )
    title = models.CharField(max_length=140)
    description = models.TextField(max_length=4000)
    kind = models.CharField(max_length=10, choices=Kind, default=Kind.REQUEST)
    priority = models.CharField(max_length=10, choices=Priority, default=Priority.NORMAL)
    status = models.CharField(max_length=14, choices=Status, default=Status.OPEN)
    revision = models.PositiveIntegerField(default=1)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)
    resolved_at = models.DateTimeField(blank=True, null=True)
    objects = TeamRequestQuerySet.as_manager()

    class Meta:
        ordering = ("-updated_at", "-pk")
        indexes = [
            models.Index(fields=("team", "status", "-updated_at"), name="comm_team_inbox"),
        ]
        constraints = [
            models.CheckConstraint(
                condition=(models.Q(status="resolved", resolved_at__isnull=False) |
                           (~models.Q(status="resolved") & models.Q(resolved_at__isnull=True))),
                name="comm_resolution_has_date",
            ),
        ]

    @property
    def reference(self):
        return f"CR-{self.pk:06d}"

    def __str__(self):
        return self.title


class Activity(models.Model):
    class Kind(models.TextChoices):
        CREATED = "created", "Submitted"
        CHANGED = "changed", "Request updated"
        COMMENT = "comment", "Update posted"

    request = models.ForeignKey(TeamRequest, on_delete=models.CASCADE, related_name="activity")
    actor = models.ForeignKey(settings.AUTH_USER_MODEL, on_delete=models.SET_NULL, null=True)
    kind = models.CharField(max_length=10, choices=Kind)
    body = models.TextField(max_length=4000)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ("created_at", "pk")

    def __str__(self):
        return f"{self.get_kind_display()} · {self.request.reference}"
