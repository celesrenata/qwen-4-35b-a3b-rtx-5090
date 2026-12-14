"""Slug generation."""
import re

DEFAULT_MAX_LENGTH = 50


def slugify(text, max_length=DEFAULT_MAX_LENGTH):
    """Lowercase text, replace runs of non-alphanumerics with one '-', trim, cap length."""
    slug = re.sub(r"[^a-z0-9]+", "-", text.lower()).strip("-")
    if len(slug) > max_length:
        slug = slug[:max_length].rstrip("-")
    return slug
