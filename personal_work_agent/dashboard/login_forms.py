from django import forms
from django.contrib.auth.forms import AuthenticationForm
from django.contrib.admin.forms import AdminAuthenticationForm


def otp_field():
    return forms.CharField(
        label='Mã xác thực 6 số (tài khoản quản trị)', required=False, max_length=6,
        widget=forms.TextInput(attrs={'autocomplete': 'one-time-code', 'inputmode': 'numeric'}),
    )


class AgentLoginForm(AuthenticationForm):
    otp_token = otp_field()


class AgentAdminLoginForm(AdminAuthenticationForm):
    otp_token = otp_field()

