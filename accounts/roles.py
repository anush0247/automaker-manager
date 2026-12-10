"""Role -> permission mapping, applied to Django's built-in auth Groups.

Groups are (re)synced after every `migrate` so permissions stay current.
"""

VIEW_ALL = [
    "plants.view_plant", "plants.view_shop", "plants.view_shift",
    "production.view_vehiclemodel", "production.view_productionline", "production.view_station",
    "production.view_productionorder", "production.view_productionlog", "production.view_downtimeevent",
]

OPERATOR = VIEW_ALL + [
    "production.add_productionlog", "production.change_productionlog",
    "production.add_downtimeevent", "production.change_downtimeevent",
]

SUPERVISOR = OPERATOR + [
    "production.change_line_status",
    "production.delete_productionlog", "production.delete_downtimeevent",
    "production.change_productionorder", "production.release_productionorder",
]

ENGINEER = SUPERVISOR + [
    "production.add_productionline", "production.change_productionline",
    "production.add_station", "production.change_station", "production.delete_station",
    "production.add_vehiclemodel", "production.change_vehiclemodel",
    "production.add_productionorder",
]

ROLE_PERMISSIONS = {
    "Operator": OPERATOR,
    "Supervisor": SUPERVISOR,
    "Engineer": ENGINEER,
    # Plant managers get every permission in the plants & production apps,
    # plus read access to the user directory.
    "Plant Manager": ["plants.*", "production.*", "auth.view_user"],
}


def sync_role_groups(**kwargs):
    from django.contrib.auth.models import Group, Permission

    for group_name, perm_specs in ROLE_PERMISSIONS.items():
        group, _ = Group.objects.get_or_create(name=group_name)
        perms = []
        for spec in perm_specs:
            app_label, codename = spec.split(".")
            qs = Permission.objects.filter(content_type__app_label=app_label)
            if codename != "*":
                qs = qs.filter(codename=codename)
            perms.extend(qs)
        group.permissions.set(perms)
