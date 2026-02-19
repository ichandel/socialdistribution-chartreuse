from django import forms

from .models import Author


class AuthorProfileForm(forms.ModelForm):
    class Meta:
        model = Author
        fields = ["display_name", "description", "github", "profile_image"]
        widgets = {
            "description": forms.Textarea(attrs={"rows": 4}),
            "profile_image": forms.FileInput(),
        }
