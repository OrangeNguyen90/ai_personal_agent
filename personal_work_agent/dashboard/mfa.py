from django.conf import settings


def required_for(user):
    return settings.REQUIRE_PRIVILEGED_MFA and (
        user.is_staff or user.is_superuser
        or user.has_perm('dashboard.review_legacyrecord')
        or user.has_perm('dashboard.view_security_audit')
    )

