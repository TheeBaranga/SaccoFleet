from django import forms
from django.contrib.auth import get_user_model
from django.contrib.auth.forms import AuthenticationForm, BaseUserCreationForm


class EmailAuthenticationForm(AuthenticationForm):
    """Keep Django's password verification, with an email-specific input."""

    username = forms.EmailField(
        label="Email address",
        max_length=254,
        widget=forms.EmailInput(attrs={
            "autocomplete": "username", "autofocus": True,
            "placeholder": "Enter your email address", "spellcheck": "false",
        }),
    )
    password = forms.CharField(
        label="Password", strip=False,
        widget=forms.PasswordInput(attrs={
            "autocomplete": "current-password", "placeholder": "Enter your password",
        }),
    )
    remember_me = forms.BooleanField(required=False, label="Keep me signed in on this device")
    error_messages = {
        "invalid_login": "The email or password is incorrect. Please try again.",
        "inactive": "The email or password is incorrect. Please try again.",
    }

    def clean_username(self):
        return self.cleaned_data["username"].strip().lower()

class AccountCreationForm(BaseUserCreationForm):
    email = forms.EmailField(
        label="Email address",
        max_length=254,
        widget=forms.EmailInput(attrs={"autocomplete": "email", "placeholder": "Email address"}),
    )
    first_name = forms.CharField(max_length=150, widget=forms.TextInput(
        attrs={"autocomplete": "given-name", "placeholder": "First name"},
    ))
    last_name = forms.CharField(max_length=150, widget=forms.TextInput(
        attrs={"autocomplete": "family-name", "placeholder": "Last name"},
    ))

    class Meta:
        model = get_user_model()
        fields = ("first_name", "last_name", "email")

    def clean_email(self):
        email = self.cleaned_data["email"].lower()
        if self._meta.model.objects.filter(email__iexact=email).exists():
            raise forms.ValidationError("An account already uses this email address.")
        return email


class StaffAccountForm(AccountCreationForm):
    """Shared identity validation for manager-created staff accounts."""


class SaccoSignupForm(AccountCreationForm):
    sacco_name = forms.CharField(
        label="SACCO name", max_length=100,
        widget=forms.TextInput(attrs={"autocomplete": "organization", "placeholder": "Your SACCO name", "autofocus": True}),
    )

    class Meta(AccountCreationForm.Meta):
        fields = ("sacco_name", "first_name", "last_name", "email")

    def __init__(self, *args, **kwargs):
        super().__init__(*args, **kwargs)
        self.fields["email"].widget.attrs.update(autocomplete="username", spellcheck="false")
        for name in ("password1", "password2"):
            self.fields[name].widget.attrs["autocomplete"] = "new-password"
        self.fields["password1"].widget.attrs["placeholder"] = "Create a password"
        self.fields["password2"].widget.attrs["placeholder"] = "Confirm your password"

    def save(self):
        # The manager creates the SACCO and account in one atomic transaction.
        return self._meta.model.objects.create_user(
            email=self.cleaned_data["email"], password=self.cleaned_data["password1"],
            first_name=self.cleaned_data["first_name"], last_name=self.cleaned_data["last_name"],
            sacco_name=self.cleaned_data["sacco_name"], role=self._meta.model.Role.MANAGER,
        )
