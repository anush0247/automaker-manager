from django.conf import settings
from django.contrib import messages
from django.contrib.auth import login
from django.contrib.auth.mixins import LoginRequiredMixin
from django.contrib.auth.models import User
from django.http import Http404
from django.shortcuts import redirect, render
from django.urls import reverse_lazy
from django.views import View
from django.views.generic import CreateView, ListView

from core.mixins import SecuredMixin

from .forms import ProfileForm, SignUpForm, UserDetailsForm
from .models import Profile


class SignUpView(CreateView):
    """Self-registration. New users start as Operators with no plant assigned."""

    form_class = SignUpForm
    template_name = "registration/signup.html"
    success_url = reverse_lazy("dashboard")

    def dispatch(self, request, *args, **kwargs):
        if not settings.ALLOW_SIGNUP:
            raise Http404
        if request.user.is_authenticated:
            return redirect("dashboard")
        return super().dispatch(request, *args, **kwargs)

    def form_valid(self, form):
        response = super().form_valid(form)
        login(self.request, self.object)
        messages.success(self.request, "Welcome! Ask a plant manager to assign your role and plant.")
        return response


class ProfileView(LoginRequiredMixin, View):
    template_name = "accounts/profile.html"

    def get_forms(self, data=None):
        profile, _ = Profile.objects.get_or_create(user=self.request.user)
        return (
            UserDetailsForm(data, instance=self.request.user, prefix="user"),
            ProfileForm(data, instance=profile, prefix="profile"),
        )

    def get(self, request):
        user_form, profile_form = self.get_forms()
        return render(request, self.template_name, {"user_form": user_form, "profile_form": profile_form})

    def post(self, request):
        user_form, profile_form = self.get_forms(request.POST)
        if user_form.is_valid() and profile_form.is_valid():
            user_form.save()
            profile_form.save()
            messages.success(request, "Profile updated.")
            return redirect("accounts:profile")
        return render(request, self.template_name, {"user_form": user_form, "profile_form": profile_form})


class UserDirectoryView(SecuredMixin, ListView):
    permission_required = "auth.view_user"
    template_name = "accounts/user_list.html"
    context_object_name = "users"
    paginate_by = 50

    def get_queryset(self):
        qs = User.objects.filter(is_active=True).select_related("profile", "profile__plant").order_by("username")
        role = self.request.GET.get("role")
        if role:
            qs = qs.filter(profile__role=role)
        return qs

    def get_context_data(self, **kwargs):
        ctx = super().get_context_data(**kwargs)
        ctx["roles"] = Profile.Role.choices
        ctx["current_role"] = self.request.GET.get("role", "")
        return ctx
