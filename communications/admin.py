from django.contrib import admin

from .models import Activity, Membership, Team, TeamRequest


class MembershipInline(admin.TabularInline):
    model = Membership
    autocomplete_fields = ("user",)
    extra = 0


@admin.register(Team)
class TeamAdmin(admin.ModelAdmin):
    list_display = ("name", "slug", "active")
    search_fields = ("name", "slug")
    prepopulated_fields = {"slug": ("name",)}
    inlines = (MembershipInline,)


@admin.register(TeamRequest)
class RequestAdmin(admin.ModelAdmin):
    list_display = ("reference", "title", "team", "assignee", "status", "updated_at")
    list_filter = ("team", "kind", "status")
    search_fields = ("title", "description")

    # Use the request desk so edits take the same authorization and audit path.
    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False


@admin.register(Activity)
class ActivityAdmin(admin.ModelAdmin):
    list_display = ("request", "actor", "kind", "created_at")
    list_filter = ("kind",)

    def has_add_permission(self, request):
        return False

    def has_change_permission(self, request, obj=None):
        return False

    def has_delete_permission(self, request, obj=None):
        return False
