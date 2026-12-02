from django import forms
from django.contrib.auth import get_user_model

from .models import Team, TeamRequest


class InboxFilter(forms.Form):
    q = forms.CharField(required=False, max_length=100, label="Search requests",
                        widget=forms.TextInput(attrs={"placeholder": "Search requests", "type": "search"}))
    team = forms.ModelChoiceField(queryset=Team.objects.none(), required=False,
                                  empty_label="All teams", label="Team")
    kind = forms.ChoiceField(required=False, label="Type", choices=[("", "All types"), *TeamRequest.Kind.choices])
    status = forms.ChoiceField(required=False, choices=[("", "All statuses"), *TeamRequest.Status.choices])

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["team"].queryset = Team.objects.visible_to(user)


class NewRequestForm(forms.ModelForm):
    class Meta:
        model = TeamRequest
        fields = ("team", "kind", "title", "description", "priority")
        labels = {"kind": "Type"}
        widgets = {
            "title": forms.TextInput(attrs={"placeholder": "A short, specific title"}),
            "description": forms.Textarea(attrs={"rows": 6}),
        }

    def __init__(self, *args, user, **kwargs):
        super().__init__(*args, **kwargs)
        teams = Team.objects.visible_to(user)
        self.fields["team"].queryset = teams
        self.fields["team"].empty_label = "Choose a team"
        self.fields["description"].help_text = "Include the context and the outcome you need."
        if len(teams[:2]) == 1:
            self.initial.setdefault("team", teams[0].pk)


class EditRequestForm(forms.ModelForm):
    revision = forms.IntegerField(min_value=1, widget=forms.HiddenInput)

    class Meta:
        model = TeamRequest
        fields = ("title", "description", "kind", "priority", "assignee", "status", "revision")
        labels = {"kind": "Type"}
        widgets = {"description": forms.Textarea(attrs={"rows": 6})}

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        members = get_user_model().objects.filter(
            is_active=True, team_memberships__team=self.instance.team,
        ).order_by("first_name", "last_name", "username")
        self.fields["assignee"].queryset = members
        self.fields["assignee"].empty_label = "Unassigned"
        self.fields["assignee"].label_from_instance = lambda user: user.get_full_name() or user.get_username()

    def clean_revision(self):
        revision = self.cleaned_data["revision"]
        if revision != self.instance.revision:
            raise forms.ValidationError("This request changed while you were editing. Reload it before saving.")
        return revision


class UpdateForm(forms.Form):
    body = forms.CharField(
        label="Add an update", max_length=4000,
        widget=forms.Textarea(attrs={"rows": 4, "placeholder": "Share an update, ask a question, or add context."}),
    )
