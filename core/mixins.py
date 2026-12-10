from django.contrib import messages
from django.contrib.auth.mixins import LoginRequiredMixin, PermissionRequiredMixin
from django.contrib.messages.views import SuccessMessageMixin


class SecuredMixin(LoginRequiredMixin, PermissionRequiredMixin):
    """Login required + Django model permission check.

    Anonymous users are redirected to login; logged-in users without the
    permission get a 403.
    """

    raise_exception = False

    def handle_no_permission(self):
        if self.request.user.is_authenticated:
            self.raise_exception = True
        return super().handle_no_permission()


class FormPageMixin(SecuredMixin, SuccessMessageMixin):
    """Shared create/update behaviour using the generic form template."""

    template_name = "generic/form.html"
    page_title = None

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        verbose = self.model._meta.verbose_name
        ctx["page_title"] = self.page_title or (
            f"Edit {verbose}" if getattr(self, "object", None) else f"New {verbose}"
        )
        ctx["cancel_url"] = self.request.GET.get("next") or self.request.META.get("HTTP_REFERER", "")
        return ctx

    def get_success_message(self, cleaned_data):
        return f"{self.model._meta.verbose_name.capitalize()} “{self.object}” saved."


class DeletePageMixin(SecuredMixin):
    template_name = "generic/confirm_delete.html"

    def delete(self, request, *args, **kwargs):
        obj = self.get_object()
        messages.success(request, f"{self.model._meta.verbose_name.capitalize()} “{obj}” deleted.")
        return super().delete(request, *args, **kwargs)
