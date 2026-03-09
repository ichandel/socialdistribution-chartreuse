import bleach
import markdown
from django import template
from django.utils.safestring import mark_safe

register = template.Library()

ALLOWED_TAGS = [
    "p",
    "br",
    "strong",
    "em",
    "ul",
    "ol",
    "li",
    "blockquote",
    "code",
    "pre",
    "a",
    "h1",
    "h2",
    "h3",
    "img",  # US-15: CommonMark image links ![alt](url). Node-hosted images (e.g. under /media/) are suitable (US-52).
]

ALLOWED_ATTRIBUTES = {
    "a": ["href", "title", "target", "rel"],
    "img": ["src", "alt", "title"],
}


@register.filter
def render_entry_content(entry):
    content = (entry.content or "").strip()
    if not content:
        return ""

    if entry.content_type == "text/markdown":
        html = markdown.markdown(content, extensions=["extra", "sane_lists"])
        safe_html = bleach.clean(
            html,
            tags=ALLOWED_TAGS,
            attributes=ALLOWED_ATTRIBUTES,
            strip=True,
        )
        return mark_safe(safe_html)

    escaped_text = bleach.clean(content, tags=[], strip=True)
    return mark_safe(escaped_text.replace("\n", "<br>"))
