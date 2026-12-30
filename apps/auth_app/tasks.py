"""Asynchronous delivery of account emails through Django's mail backend."""
from email.mime.image import MIMEImage
from pathlib import Path

from django.conf import settings
from django.contrib.auth import get_user_model
from django.contrib.auth.tokens import default_token_generator
from django.core.mail import EmailMultiAlternatives
from django.template.loader import render_to_string

from .tokens import activation_token
from .utils import account_link

User = get_user_model()


def attach_logo(message):
    """Attach the Academy logo as an inline, offline-friendly PNG."""
    path = Path(__file__).parent / "assets" / "logo.png"
    logo = MIMEImage(path.read_bytes(), _subtype="png")
    logo.add_header("Content-ID", "<videoflix-logo>")
    logo.add_header("Content-Disposition", "inline", filename="logo.png")
    message.mixed_subtype = "related"
    message.attach(logo)


def send_account_email(user, token, template, subject, page):
    """Render plain text and responsive HTML, then send through Django."""
    context = {"link": account_link(user, token, page)}
    prefix = f"emails/{template}"
    message = EmailMultiAlternatives(
        subject, render_to_string(f"{prefix}.txt", context),
        settings.DEFAULT_FROM_EMAIL, [user.email],
    )
    message.attach_alternative(
        render_to_string(f"{prefix}.html", context), "text/html",
    )
    attach_logo(message)
    message.send(fail_silently=False)


def send_activation_email(user_id, token):
    """Send only while the activation token remains valid."""
    user = User.objects.filter(pk=user_id, is_active=False).first()
    if user and activation_token.check_token(user, token):
        send_account_email(
            user, token, "activation", "Confirm your email",
            "activate.html",
        )


def send_reset_email(email):
    """Resolve the account in the worker without exposing its existence."""
    user = User.objects.filter(email__iexact=email, is_active=True).first()
    if user and user.has_usable_password():
        token = default_token_generator.make_token(user)
        send_account_email(
            user, token, "password_reset", "Reset your password",
            "confirm_password.html",
        )
