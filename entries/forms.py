from django import forms

from .models import Entry


class EntryForm(forms.ModelForm):
    class Meta:
        model = Entry
        fields = ["title", "content", "image", "content_type", "visibility"]

    def clean(self):
        cleaned_data = super().clean()
        content_type = cleaned_data.get("content_type")
        image = cleaned_data.get("image")

        if content_type in {"image/png", "image/jpeg"} and not image:
            self.add_error("image", "Image file is required for image content types.")

        return cleaned_data
