from django.apps import AppConfig
from django.db.models.signals import post_migrate


def create_groups_and_permissions(sender, **kwargs):
    """Create the Vendors and Buyers groups and give them their permissions.

    Runs after `python manage.py migrate`, once Django has created the default
    add/change/delete/view permissions for every model.
    """
    from django.contrib.auth.models import Group, Permission

    perms = {
        'Vendors': [f'{action}_{model}' for model in ('store', 'product')
                    for action in ('add', 'change', 'delete', 'view')]
                   + ['view_review'],
        'Buyers': ['view_store', 'view_product', 'view_review', 'add_review',
                   'change_review', 'add_order', 'view_order'],
    }
    for group_name, codenames in perms.items():
        group, _ = Group.objects.get_or_create(name=group_name)
        permissions = Permission.objects.filter(
            content_type__app_label='eCommerce', codename__in=codenames)
        group.permissions.set(permissions)


class ECommerceConfig(AppConfig):
    default_auto_field = 'django.db.models.BigAutoField'
    name = 'eCommerce'

    def ready(self):
        post_migrate.connect(create_groups_and_permissions, sender=self)
