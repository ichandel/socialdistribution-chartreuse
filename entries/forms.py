from django import forms

from .models import Entry


class EntryForm(forms.ModelForm):
    class Meta:
        model = Entry
        fields = ["title", "content", "image", "content_type", "visibility"]
        widgets = {
            "image": forms.FileInput(),
        }

    def clean(self):
        cleaned_data = super().clean()
        content_type = cleaned_data.get("content_type")
        image = cleaned_data.get("image")
        content = (cleaned_data.get("content") or "").strip()
        is_image_type = content_type in {"image/png", "image/jpeg"}
        remove_image = self.data.get("remove_image") == "1"
        has_existing_image = bool(
            self.instance
            and self.instance.pk
            and getattr(self.instance, "image", None)
        )
        uploaded_image = self.files.get("image")

        if remove_image:
            cleaned_data["image"] = None
            image = None

        if is_image_type and not image and not (has_existing_image and not remove_image):
            self.add_error("image", "Image file is required for image content types.")
        if is_image_type and content:
            # Ignore hidden/stale body text when switching to image content.
            cleaned_data["content"] = ""
        if not is_image_type and uploaded_image:
            self.add_error("image", "Image uploads are only allowed for image content types.")
        if not is_image_type and not content:
            self.add_error("content", "Content is required for text and markdown entries.")

        return cleaned_data
