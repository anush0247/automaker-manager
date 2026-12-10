from django.conf import settings


def site(request):
    return {"ALLOW_SIGNUP": getattr(settings, "ALLOW_SIGNUP", False)}
