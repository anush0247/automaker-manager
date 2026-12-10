from django.apps import AppConfig
from django.db.models.signals import post_migrate


class AccountsConfig(AppConfig):
    default_auto_field = "django.db.models.BigAutoField"
    name = "accounts"

    def ready(self):
        from . import models  # noqa: F401  (registers signals)
        from .roles import sync_role_groups

        # No sender filter: post_migrate fires once per app, and permissions for
        # apps listed after `accounts` only exist on later calls. The sync is
        # idempotent, so running it each time is safe.
        post_migrate.connect(sync_role_groups, dispatch_uid="accounts.sync_role_groups")
