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
        content = (cleaned_data.get("content") or "").strip()
        is_image_type = content_type in {"image/png", "image/jpeg"}

        if is_image_type and not image:
            self.add_error("image", "Image file is required for image content types.")
        if is_image_type and content:
            self.add_error("content", "Text content must be empty for image entries.")
        if not is_image_type and image:
            self.add_error("image", "Image uploads are only allowed for image content types.")
        if not is_image_type and not content:
            self.add_error("content", "Content is required for text and markdown entries.")

        return cleaned_data
