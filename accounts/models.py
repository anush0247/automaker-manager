from django.conf import settings
from django.db import models
from django.db.models.signals import post_save
from django.dispatch import receiver


class Profile(models.Model):
    """Plant-floor details attached to Django's built-in User.

    Permissions are handled by the built-in Group/Permission system.
    Each role maps to a Group of the same name (see the 0002 data migration).
    """

    class Role(models.TextChoices):
        OPERATOR = "Operator", "Operator"
        SUPERVISOR = "Supervisor", "Shift Supervisor"
        ENGINEER = "Engineer", "Production Engineer"
        PLANT_MANAGER = "Plant Manager", "Plant Manager"

    user = models.OneToOneField(settings.AUTH_USER_MODEL, on_delete=models.CASCADE, related_name="profile")
    employee_id = models.CharField(max_length=20, blank=True)
    role = models.CharField(max_length=20, choices=Role.choices, default=Role.OPERATOR)
    plant = models.ForeignKey(
        "plants.Plant", null=True, blank=True, on_delete=models.SET_NULL, related_name="staff"
    )
    phone = models.CharField(max_length=30, blank=True)

    def __str__(self):
        return f"{self.user.get_username()} ({self.role})"

    def sync_group(self):
        """Keep the user's role Group in step with the role field."""
        from django.contrib.auth.models import Group

        role_names = [value for value, _ in self.Role.choices]
        self.user.groups.remove(*Group.objects.filter(name__in=role_names))
        group = Group.objects.filter(name=self.role).first()
        if group:
            self.user.groups.add(group)


@receiver(post_save, sender=settings.AUTH_USER_MODEL)
def ensure_profile(sender, instance, created, **kwargs):
    if created:
        Profile.objects.get_or_create(user=instance)


@receiver(post_save, sender=Profile)
def sync_role_group(sender, instance, **kwargs):
    instance.sync_group()
