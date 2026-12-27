"""
HealthSync Real Email OTP Delivery Service
Sends real 6-digit verification & PIN-reset codes via:
  1. Brevo Transactional Email API (HTTPS 443, 300 free emails/day, no card required), OR
  2. Standard SMTP (e.g., Gmail SMTP with App Password on port 587 STARTTLS / 465 SSL).
In non-production development/test mode without email credentials, logs the OTP locally
so automated tests work without external network calls. In production, raises
EmailServiceNotConfiguredError if no provider is configured (never leaks OTPs in API responses).
"""

import json
import logging
import smtplib
import ssl
import urllib.request
import urllib.error
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from typing import Tuple

from app.config import settings

logger = logging.getLogger("healthsync.email")


class EmailServiceNotConfiguredError(RuntimeError):
    """Raised in production when neither Brevo API nor SMTP credentials are configured."""


class EmailDeliveryError(RuntimeError):
    """Raised when the upstream email provider fails to accept the message."""


def mask_email(email: str) -> str:
    """Masks an email address for UI display, e.g. sufyan06@gmail.com -> su***06@gmail.com."""
    email = (email or "").strip()
    if "@" not in email:
        return "***"
    local, domain = email.split("@", 1)
    if len(local) <= 2:
        masked_local = f"{local[0]}*" if local else "*"
    elif len(local) <= 4:
        masked_local = f"{local[0]}***{local[-1]}"
    else:
        masked_local = f"{local[:2]}***{local[-2:]}"
    return f"{masked_local}@{domain}"


def _build_otp_email_content(otp_code: str, purpose: str, full_name: str = "") -> Tuple[str, str, str]:
    """Returns (subject, plain_text, html_body) for HealthSync OTP emails."""
    greeting = f"Hello {full_name}," if full_name else "Hello,"
    if purpose == "reset_pin":
        subject = f"{otp_code} is your HealthSync PIN Reset Code"
        action_title = "Reset Your 4-Digit Security PIN"
        action_desc = (
            "We received a request to reset the 4-digit login PIN for your HealthSync account. "
            "Enter the verification code below in the HealthSync app:"
        )
    else:
        subject = f"{otp_code} is your HealthSync Verification Code"
        action_title = "Verify Your HealthSync Account"
        action_desc = (
            "Welcome to HealthSync! Enter the 6-digit verification code below to complete your "
            "patient registration and set up your personal health record:"
        )

    plain_text = (
        f"{greeting}\n\n"
        f"{action_desc}\n\n"
        f"Verification Code: {otp_code}\n\n"
        f"This code expires in 5 minutes. Never share this code with anyone.\n"
        f"If you did not request this, you can safely ignore this email.\n\n"
        f"— HealthSync Clinical PHR"
    )

    html_body = f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8" /></head>
<body style="margin:0;padding:0;background:#f4f7f8;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;">
  <table width="100%" cellpadding="0" cellspacing="0" style="padding:28px 12px;">
    <tr>
      <td align="center">
        <table width="100%" style="max-width:480px;background:#ffffff;border-radius:16px;border:1px solid #e0e6e8;overflow:hidden;">
          <tr>
            <td style="background:#0d3b44;padding:24px 28px;text-align:center;">
              <div style="font-size:20px;font-weight:700;color:#ffffff;letter-spacing:-0.3px;">HealthSync</div>
              <div style="font-size:12px;color:#b8d7df;margin-top:4px;">Personal Health Record &amp; Clinical Diagnostics</div>
            </td>
          </tr>
          <tr>
            <td style="padding:28px;">
              <h2 style="margin:0 0 10px 0;font-size:18px;color:#1a2e35;">{action_title}</h2>
              <p style="margin:0 0 18px 0;font-size:14px;line-height:1.6;color:#4a5d64;">{greeting}<br/>{action_desc}</p>
              <div style="background:#f0f9fb;border:1.5px dashed #3a8fa0;border-radius:12px;padding:18px;text-align:center;margin:20px 0;">
                <div style="font-size:11px;font-weight:700;color:#1f6b7a;text-transform:uppercase;letter-spacing:1.2px;margin-bottom:6px;">6-Digit Verification Code</div>
                <div style="font-size:32px;font-weight:800;letter-spacing:8px;color:#0d3b44;font-family:monospace;">{otp_code}</div>
              </div>
              <p style="margin:16px 0 0 0;font-size:12.5px;line-height:1.5;color:#6b7d83;">
                This code is valid for <strong>5 minutes</strong> and can only be used once.
                For your security, HealthSync will never ask you to share this code over phone or chat.
              </p>
            </td>
          </tr>
          <tr>
            <td style="background:#f8fafa;padding:14px 28px;text-align:center;border-top:1px solid #edf1f2;">
              <span style="font-size:11px;color:#8a9a9e;">If you didn't request this email, please ignore it safely.</span>
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>"""

    return subject, plain_text, html_body


def _send_via_brevo(to_email: str, subject: str, plain_text: str, html_body: str) -> None:
    """Dispatches transactional email via Brevo v3 HTTPS API (port 443)."""
    sender_email = (settings.SMTP_FROM_EMAIL or settings.SMTP_USER or "").strip()
    if not sender_email:
        raise EmailServiceNotConfiguredError(
            "BREVO_API_KEY is set, but SMTP_FROM_EMAIL is missing."
        )

    payload = {
        "sender": {"name": settings.SMTP_FROM_NAME, "email": sender_email},
        "to": [{"email": to_email}],
        "subject": subject,
        "htmlContent": html_body,
        "textContent": plain_text,
    }
    req = urllib.request.Request(
        "https://api.brevo.com/v3/smtp/email",
        data=json.dumps(payload).encode("utf-8"),
        headers={
            "accept": "application/json",
            "api-key": settings.BREVO_API_KEY.strip(),
            "content-type": "application/json",
        },
        method="POST",
    )
    try:
        with urllib.request.urlopen(req, timeout=15) as resp:
            if resp.status not in (200, 201, 202):
                raise EmailDeliveryError(f"Brevo API returned HTTP {resp.status}")
    except urllib.error.HTTPError as exc:
        body = exc.read().decode("utf-8", errors="ignore")
        raise EmailDeliveryError(f"Brevo email delivery failed ({exc.code}): {body[:200]}") from exc
    except Exception as exc:
        raise EmailDeliveryError(f"Brevo email connection failed: {exc}") from exc


def _send_via_smtp(to_email: str, subject: str, plain_text: str, html_body: str) -> None:
    """Dispatches email via SMTP (Gmail App Password STARTTLS 587 or SSL 465)."""
    from_addr = (settings.SMTP_FROM_EMAIL or settings.SMTP_USER).strip()
    msg = MIMEMultipart("alternative")
    msg["Subject"] = subject
    msg["From"] = f"{settings.SMTP_FROM_NAME} <{from_addr}>"
    msg["To"] = to_email
    msg.attach(MIMEText(plain_text, "plain", "utf-8"))
    msg.attach(MIMEText(html_body, "html", "utf-8"))

    host = settings.SMTP_HOST.strip()
    port = int(settings.SMTP_PORT)
    username = settings.SMTP_USER.strip()
    password = settings.SMTP_PASSWORD.strip()

    try:
        if port == 465:
            context = ssl.create_default_context()
            with smtplib.SMTP_SSL(host, port, timeout=15, context=context) as server:
                server.login(username, password)
                server.sendmail(from_addr, [to_email], msg.as_string())
        else:
            with smtplib.SMTP(host, port, timeout=15) as server:
                server.ehlo()
                server.starttls(context=ssl.create_default_context())
                server.ehlo()
                server.login(username, password)
                server.sendmail(from_addr, [to_email], msg.as_string())
    except Exception as exc:
        raise EmailDeliveryError(f"SMTP email delivery failed: {exc}") from exc


def send_otp_email(to_email: str, otp_code: str, purpose: str = "signup", full_name: str = "") -> str:
    """
    Sends a real 6-digit OTP email to `to_email`.
    Returns the delivery channel used: 'brevo', 'smtp', or 'dev_log'.
    """
    subject, plain_text, html_body = _build_otp_email_content(otp_code, purpose, full_name)

    if settings.BREVO_API_KEY and settings.BREVO_API_KEY.strip():
        _send_via_brevo(to_email, subject, plain_text, html_body)
        logger.info("Sent %s OTP email via Brevo to %s", purpose, mask_email(to_email))
        return "brevo"

    if settings.SMTP_USER and settings.SMTP_PASSWORD:
        _send_via_smtp(to_email, subject, plain_text, html_body)
        logger.info("Sent %s OTP email via SMTP to %s", purpose, mask_email(to_email))
        return "smtp"

    if settings.ENVIRONMENT.lower() != "production" or settings.ALLOW_DEV_OTP_FALLBACK:
        logger.warning(
            "[DEV OTP FALLBACK] Email service not configured. %s OTP for %s is %s",
            purpose,
            to_email,
            otp_code,
        )
        return "dev_log"

    raise EmailServiceNotConfiguredError(
        "Email OTP service is not configured on the server. "
        "Please configure BREVO_API_KEY + SMTP_FROM_EMAIL (or SMTP_USER + SMTP_PASSWORD) in Render environment variables."
    )
