"""Shared object authorization; staff status never grants content access."""
from django.core.exceptions import PermissionDenied
from django.db import models


def require_actor(user):
    from django.contrib.auth import get_user_model
    if not user or not user.is_authenticated or not user.pk:
        raise PermissionDenied('Cần đăng nhập.')
    if not get_user_model().objects.filter(pk=user.pk, is_active=True).exists():
        raise PermissionDenied('Tài khoản không còn hoạt động.')
    return user


class OwnedQuerySet(models.QuerySet):
    def for_user(self, user):
        if not user or not user.is_authenticated or not user.pk or not user.is_active:
            return self.none()
        return self.filter(owner_id=user.pk, owner__is_active=True)

