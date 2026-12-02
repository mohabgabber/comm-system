import re

from django.contrib.auth.decorators import login_required
from django.core.paginator import Paginator
from django.db import transaction
from django.db.models import Count, Q
from django.http import HttpResponseForbidden
from django.shortcuts import get_object_or_404, redirect, render
from django.urls import reverse
from django.utils import timezone
from django.views.decorators.cache import never_cache
from django.views.decorators.http import require_http_methods, require_safe

from .forms import EditRequestForm, InboxFilter, NewRequestForm, UpdateForm
from .models import Activity, Membership, Team, TeamRequest

SECTIONS = {
    "inbox": "Requests and additions",
    "assigned": "Assigned to me",
    "submitted": "Submitted by me",
}


def can_edit(user, item):
    return user.pk in {item.submitted_by_id, item.assignee_id} or Membership.objects.filter(
        team_id=item.team_id, user=user, role=Membership.Role.COORDINATOR,
    ).exists()


def scoped_requests(user):
    return TeamRequest.objects.visible_to(user).select_related("team", "submitted_by", "assignee")


@login_required
@never_cache
@require_safe
def inbox(request, section="inbox"):
    items = scoped_requests(request.user)
    if section == "assigned":
        items = items.filter(assignee=request.user)
    elif section == "submitted":
        items = items.filter(submitted_by=request.user)
    form = InboxFilter(request.GET or None, user=request.user)
    values = form.cleaned_data if form.is_valid() else {}
    term = values.get("q")
    if term:
        match = re.fullmatch(r"(?:CR-)?(\d{1,12})", term, flags=re.IGNORECASE)
        query = Q(title__icontains=term) | Q(description__icontains=term)
        if match:
            query |= Q(pk=int(match[1]))
        items = items.filter(query)
    if values.get("team"):
        items = items.filter(team=values["team"])
    if values.get("kind"):
        items = items.filter(kind=values["kind"])

    # Keep lifecycle summaries in the same team, type, and search scope as the table.
    counts = {entry["status"]: entry["total"] for entry in items.order_by().values("status").annotate(total=Count("pk"))}
    if values.get("status"):
        items = items.filter(status=values["status"])
    page = Paginator(items, 15).get_page(request.GET.get("page"))
    query = request.GET.copy()
    query.pop("page", None)
    return render(request, "communications/inbox.html", {
        "section": section, "heading": SECTIONS[section], "form": form, "page": page,
        "counts": [(name, counts.get(value, 0)) for value, name in TeamRequest.Status.choices],
        "page_query": query.urlencode(),
    })


@login_required
@never_cache
@require_safe
def teams(request):
    teams = Team.objects.visible_to(request.user).prefetch_related("memberships__user")
    return render(request, "communications/teams.html", {"section": "teams", "teams": teams})


@login_required
@never_cache
@require_http_methods(["GET", "POST"])
def new_request(request):
    form = NewRequestForm(request.POST if request.method == "POST" else None, user=request.user)
    has_team = Team.objects.visible_to(request.user).exists()
    if request.method == "POST" and form.is_valid():
        with transaction.atomic():
            item = form.save(commit=False)
            item.submitted_by = request.user
            item.save()
            Activity.objects.create(
                request=item, actor=request.user, kind=Activity.Kind.CREATED, body="Submitted the request.",
            )
        return redirect("request-detail", pk=item.pk)
    return render(request, "communications/request_form.html", {
        "section": "inbox", "heading": "New request", "form": form, "has_team": has_team, "return_url": reverse("inbox"),
    })


@login_required
@never_cache
@require_safe
def request_detail(request, pk):
    item = get_object_or_404(scoped_requests(request.user), pk=pk)
    return render_detail(request, item, UpdateForm())


def render_detail(request, item, form):
    page = Paginator(item.activity.select_related("actor").order_by("-created_at", "-pk"), 25).get_page(
        request.GET.get("page", 1)
    )
    return render(request, "communications/detail.html", {
        "section": "inbox", "item": item, "form": form, "activity": reversed(list(page)),
        "page": page, "allow_edit": can_edit(request.user, item),
    })


@login_required
@never_cache
@require_http_methods(["POST"])
def post_update(request, pk):
    form = UpdateForm(request.POST)
    with transaction.atomic():
        item = get_object_or_404(TeamRequest.objects.visible_to(request.user).select_for_update(), pk=pk)
        if form.is_valid():
            Activity.objects.create(request=item, actor=request.user, kind=Activity.Kind.COMMENT,
                                    body=form.cleaned_data["body"])
            item.save(update_fields=("updated_at",))
            return redirect(reverse("request-detail", args=[pk]) + "#activity")
    return render_detail(request, item, form)


@login_required
@never_cache
@require_http_methods(["GET", "POST"])
def edit_request(request, pk):
    if request.method == "POST":
        with transaction.atomic():
            item = get_object_or_404(TeamRequest.objects.visible_to(request.user).select_for_update(), pk=pk)
            if not can_edit(request.user, item):
                return HttpResponseForbidden("You do not have permission to edit this request.")
            old_status = item.status
            form = EditRequestForm(request.POST, instance=item)
            if form.is_valid():
                save_edit(item, form, old_status, request.user)
                return redirect("request-detail", pk=pk)
    else:
        item = get_object_or_404(scoped_requests(request.user), pk=pk)
        if not can_edit(request.user, item):
            return HttpResponseForbidden("You do not have permission to edit this request.")
        form = EditRequestForm(instance=item)
    return render(request, "communications/request_form.html", {
        "section": "inbox", "heading": "Edit request", "form": form, "item": item, "has_team": True,
        "return_url": reverse("request-detail", args=[pk]),
    })


def save_edit(item, form, previous_status, actor):
    changed = set(form.changed_data) - {"revision"}
    if not changed:
        return
    if item.status != previous_status:
        item.resolved_at = timezone.now() if item.status == TeamRequest.Status.RESOLVED else None
    item.revision += 1
    item.save()
    notes = []
    if "status" in changed:
        notes.append(f"Status changed to {item.get_status_display()}.")
    if "assignee" in changed:
        assignee = item.assignee
        name = (assignee.get_full_name() or assignee.get_username()) if assignee else "Unassigned"
        notes.append(f"Assignee changed to {name}.")
    for field in ("title", "description", "kind", "priority"):
        if field in changed:
            notes.append(f"{form.fields[field].label} updated.")
    Activity.objects.create(request=item, actor=actor, kind=Activity.Kind.CHANGED, body="\n".join(notes))
