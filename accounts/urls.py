from django.urls import path
from .views import SignInView, sign_up, SignOutView, DemoPasswordResetView, demo_inbox, manage_staff, deactivate_staff
from django.contrib.auth import views as auth_views

urlpatterns = [
    path("demo-inbox/", demo_inbox, name="demo_inbox"),
    path("password-reset/", DemoPasswordResetView.as_view(), name="password_reset"),
    path("password-reset/sent/", auth_views.PasswordResetDoneView.as_view(template_name="accounts/recovery.html", extra_context={"heading": "Reset link requested", "description": "If an active account matches that email, the demo administrator can retrieve its reset link."}), name="password_reset_done"),
    path("password-reset/<uidb64>/<token>/", auth_views.PasswordResetConfirmView.as_view(template_name="accounts/recovery.html", extra_context={"heading": "Choose a new password", "description": "Use the form below. If this link has expired or was already used, request another reset.", "button_label": "Save new password"}), name="password_reset_confirm"),
    path("password-reset/complete/", auth_views.PasswordResetCompleteView.as_view(template_name="accounts/recovery.html", extra_context={"heading": "Password updated", "description": "You can now sign in with your new password."}), name="password_reset_complete"),
    path("staff/", manage_staff, name="manage_staff"),
    path("staff/<int:pk>/deactivate/", deactivate_staff, name="deactivate_staff"),
    path("signup/", sign_up, name="signup"),
    path("login/", SignInView.as_view(), name="login"),
    path("logout/", SignOutView.as_view(), name="logout"),
]
