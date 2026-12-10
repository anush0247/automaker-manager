from django import template

register = template.Library()

BADGES = {
    # line status
    "running": "success", "idle": "secondary", "maintenance": "info", "down": "danger",
    # order status
    "planned": "secondary", "released": "primary", "in_progress": "warning",
    "completed": "success", "on_hold": "dark", "cancelled": "light",
}


@register.filter
def badge_class(value):
    return BADGES.get(str(value), "secondary")


@register.filter
def pct_class(value, thresholds="85,70"):
    """Colour a percentage: green above the first threshold, amber above the second, else red."""
    if value is None:
        return "text-muted"
    good, ok = (float(x) for x in thresholds.split(","))
    return "text-success" if value >= good else "text-warning" if value >= ok else "text-danger"


@register.simple_tag(takes_context=True)
def query_replace(context, **kwargs):
    """Rebuild the current query string with some keys replaced (for pagination with filters)."""
    query = context["request"].GET.copy()
    for key, value in kwargs.items():
        query[key] = value
    return query.urlencode()
