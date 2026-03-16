from django import forms

from .models import Author


class AuthorProfileForm(forms.ModelForm):
    profile_image = forms.FileField(required=False, widget=forms.FileInput())

    class Meta:
        model = Author
        fields = ["display_name", "description", "github"]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 4}),
        }
