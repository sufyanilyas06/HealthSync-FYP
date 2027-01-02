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


def _dispatch_email(to_email: str, subject: str, plain_text: str, html_body: str, log_tag: str = "email") -> str:
    """Internal helper dispatching any transactional HealthSync email via Brevo HTTPS, SMTP, or dev log."""
    if settings.BREVO_API_KEY and settings.BREVO_API_KEY.strip():
        _send_via_brevo(to_email, subject, plain_text, html_body)
        logger.info("Sent %s email via Brevo to %s", log_tag, mask_email(to_email))
        return "brevo"

    if settings.SMTP_USER and settings.SMTP_PASSWORD:
        _send_via_smtp(to_email, subject, plain_text, html_body)
        logger.info("Sent %s email via SMTP to %s", log_tag, mask_email(to_email))
        return "smtp"

    if settings.ENVIRONMENT.lower() != "production" or settings.ALLOW_DEV_OTP_FALLBACK:
        logger.warning("[DEV EMAIL FALLBACK] %s to %s | Subject: %s", log_tag, to_email, subject)
        return "dev_log"

    raise EmailServiceNotConfiguredError(
        "Email OTP service is not configured on the server. "
        "Please configure BREVO_API_KEY + SMTP_FROM_EMAIL (or SMTP_USER + SMTP_PASSWORD) in Render environment variables."
    )


def send_otp_email(to_email: str, otp_code: str, purpose: str = "signup", full_name: str = "") -> str:
    """
    Sends a real 6-digit OTP email to `to_email`.
    Returns the delivery channel used: 'brevo', 'smtp', or 'dev_log'.
    """
    subject, plain_text, html_body = _build_otp_email_content(otp_code, purpose, full_name)
    return _dispatch_email(to_email, subject, plain_text, html_body, log_tag=f"{purpose}_otp")


def send_super_admin_otp_email(to_email: str, otp_code: str) -> str:
    """Sends a high-security 6-digit OTP email exclusively to the authorized Super Admin."""
    subject = f"{otp_code} — HealthSync Super Admin Security Code"
    plain_text = (
        f"HealthSync Super Admin Console Login\n\n"
        f"Your one-time 6-digit verification code is: {otp_code}\n\n"
        f"This code expires in 5 minutes and can only be used once.\n"
        f"If you did not request Super Admin access, please ignore this email.\n\n"
        f"— HealthSync Security System"
    )
    html_body = f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8" /></head>
<body style="margin:0;padding:0;background:#f4f7f8;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;">
  <table width="100%" cellpadding="0" cellspacing="0" style="padding:28px 12px;">
    <tr>
      <td align="center">
        <table width="100%" style="max-width:480px;background:#ffffff;border-radius:16px;border:1px solid #d7e3e6;overflow:hidden;">
          <tr>
            <td style="background:#0f2630;padding:24px 28px;text-align:center;">
              <div style="font-size:20px;font-weight:700;color:#ffffff;letter-spacing:-0.3px;">HealthSync</div>
              <div style="font-size:12px;color:#7fd4cc;margin-top:4px;font-weight:600;">Super Admin · Physician Verification Console</div>
            </td>
          </tr>
          <tr>
            <td style="padding:28px;">
              <h2 style="margin:0 0 10px 0;font-size:18px;color:#102a33;">Super Admin One-Time Security Code</h2>
              <p style="margin:0 0 18px 0;font-size:14px;line-height:1.6;color:#4a5d64;">
                A sign-in request was initiated for the HealthSync Super Admin Console. Enter the 6-digit code below to review pending physician verifications:
              </p>
              <div style="background:#effaf8;border:1.5px dashed #1fb5a9;border-radius:12px;padding:18px;text-align:center;margin:20px 0;">
                <div style="font-size:11px;font-weight:700;color:#0f6b64;text-transform:uppercase;letter-spacing:1.2px;margin-bottom:6px;">Super Admin OTP</div>
                <div style="font-size:34px;font-weight:800;letter-spacing:8px;color:#0f2630;font-family:monospace;">{otp_code}</div>
              </div>
              <p style="margin:16px 0 0 0;font-size:12.5px;line-height:1.5;color:#6b7d83;">
                Valid for <strong>5 minutes</strong> · Single use only. Do not share this code.
              </p>
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>"""
    return _dispatch_email(to_email, subject, plain_text, html_body, log_tag="super_admin_otp")


def send_doctor_verification_decision_email(
    to_email: str,
    full_name: str,
    pmdc_number: str,
    approved: bool,
    rejection_reason: str = "",
) -> str:
    """Sends a branded approval or rejection notification email to a physician after Super Admin review."""
    portal_url = settings.DOCTOR_PORTAL_URL
    display_name = full_name if full_name.lower().startswith("dr") else f"Dr. {full_name}"

    if approved:
        subject = f"Welcome to HealthSync — Your Physician Account is Approved ({pmdc_number})"
        plain_text = (
            f"Dear {display_name},\n\n"
            f"Great news! Your PMDC credentials ({pmdc_number}) and physician profile have been verified "
            f"and approved by the HealthSync Verification Team.\n\n"
            f"You can now sign in to the HealthSync Doctor Portal using your registered email or PMDC ID:\n"
            f"{portal_url}\n\n"
            f"From the portal you can generate your secure Clinic QR code, review patient clinical summaries "
            f"with 24-hour patient consent, and send real-time recommendations.\n\n"
            f"Welcome aboard,\nHealthSync Clinical Verification Team"
        )
        html_body = f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8" /></head>
<body style="margin:0;padding:0;background:#f4f7f8;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;">
  <table width="100%" cellpadding="0" cellspacing="0" style="padding:28px 12px;">
    <tr>
      <td align="center">
        <table width="100%" style="max-width:520px;background:#ffffff;border-radius:16px;border:1px solid #d9e6e8;overflow:hidden;">
          <tr>
            <td style="background:#0d3b44;padding:24px 28px;text-align:center;">
              <div style="font-size:21px;font-weight:700;color:#ffffff;">HealthSync</div>
              <div style="font-size:12px;color:#a8dce0;margin-top:4px;">Physician Credential Verification</div>
            </td>
          </tr>
          <tr>
            <td style="padding:28px;">
              <div style="display:inline-block;background:#e6f7f0;color:#0f7a53;font-size:12px;font-weight:700;padding:5px 12px;border-radius:999px;margin-bottom:14px;">
                ✓ PMDC ACCOUNT APPROVED
              </div>
              <h2 style="margin:0 0 12px 0;font-size:20px;color:#122932;">Welcome aboard, {display_name}!</h2>
              <p style="margin:0 0 16px 0;font-size:14px;line-height:1.65;color:#42565e;">
                Your physician registration and PMDC license (<strong>{pmdc_number}</strong>) have been verified and approved by the HealthSync Verification Team.
              </p>
              <p style="margin:0 0 22px 0;font-size:14px;line-height:1.65;color:#42565e;">
                Your Doctor Portal account is now active. Sign in with your registered email or PMDC number and password to start linking with consenting patients.
              </p>
              <div style="text-align:center;margin:24px 0;">
                <a href="{portal_url}" style="display:inline-block;background:#1f7a8c;color:#ffffff;text-decoration:none;font-weight:700;font-size:14px;padding:12px 26px;border-radius:10px;">
                  Sign In to Doctor Portal →
                </a>
              </div>
              <p style="margin:18px 0 0 0;font-size:12px;color:#7a8c92;text-align:center;">
                Portal link: {portal_url}
              </p>
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>"""
        return _dispatch_email(to_email, subject, plain_text, html_body, log_tag="doctor_approved")

    reason_text = (rejection_reason or "").strip() or (
        "We could not verify your PMDC license details or clinic credentials from the submitted information."
    )
    subject = "Update on Your HealthSync Physician Registration"
    plain_text = (
        f"Dear {display_name},\n\n"
        f"Thank you for applying to join the HealthSync Doctor Portal.\n\n"
        f"After reviewing your registration (PMDC: {pmdc_number}), our verification team was unable to approve "
        f"your account at this time.\n\n"
        f"Reason: {reason_text}\n\n"
        f"If you believe this was an error or would like to submit updated credentials, please reply to this email "
        f"or contact the HealthSync Verification Team.\n\n"
        f"Regards,\nHealthSync Clinical Verification Team"
    )
    html_body = f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8" /></head>
<body style="margin:0;padding:0;background:#f4f7f8;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;">
  <table width="100%" cellpadding="0" cellspacing="0" style="padding:28px 12px;">
    <tr>
      <td align="center">
        <table width="100%" style="max-width:520px;background:#ffffff;border-radius:16px;border:1px solid #e6dada;overflow:hidden;">
          <tr>
            <td style="background:#0d3b44;padding:24px 28px;text-align:center;">
              <div style="font-size:21px;font-weight:700;color:#ffffff;">HealthSync</div>
              <div style="font-size:12px;color:#a8dce0;margin-top:4px;">Physician Credential Verification</div>
            </td>
          </tr>
          <tr>
            <td style="padding:28px;">
              <div style="display:inline-block;background:#fdecec;color:#b42318;font-size:12px;font-weight:700;padding:5px 12px;border-radius:999px;margin-bottom:14px;">
                REGISTRATION NOT APPROVED
              </div>
              <h2 style="margin:0 0 12px 0;font-size:19px;color:#122932;">Hello {display_name},</h2>
              <p style="margin:0 0 16px 0;font-size:14px;line-height:1.65;color:#42565e;">
                Thank you for applying to the HealthSync Doctor Portal. After reviewing your submitted credentials (PMDC: <strong>{pmdc_number}</strong>), our verification team could not approve your request at this time.
              </p>
              <div style="background:#fff6f6;border-left:4px solid #d94848;border-radius:8px;padding:14px 16px;margin:18px 0;">
                <div style="font-size:11.5px;font-weight:700;color:#a62626;text-transform:uppercase;margin-bottom:4px;">Reviewer Note</div>
                <div style="font-size:13.5px;color:#4a2525;line-height:1.55;">{reason_text}</div>
              </div>
              <p style="margin:14px 0 0 0;font-size:13px;line-height:1.6;color:#5d7076;">
                If you believe this decision was made in error or have updated PMDC verification documentation, please contact our verification team.
              </p>
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>"""
    return _dispatch_email(to_email, subject, plain_text, html_body, log_tag="doctor_rejected")


def send_new_doctor_alert_to_admin(
    admin_email: str,
    doctor_name: str,
    doctor_email: str,
    pmdc_number: str,
    specialization: str,
    clinic_name: str = "",
) -> str:
    """Notifies the Super Admin by email whenever a new physician submits a registration request."""
    subject = f"[Action Required] New Doctor Verification Request — {doctor_name} ({pmdc_number})"
    clinic = clinic_name or "Not specified"
    plain_text = (
        f"New HealthSync Doctor Verification Request\n\n"
        f"Name: {doctor_name}\n"
        f"Email: {doctor_email}\n"
        f"PMDC Number: {pmdc_number}\n"
        f"Specialization: {specialization}\n"
        f"Clinic / Hospital: {clinic}\n\n"
        f"Open the hidden Super Admin Console on the HealthSync Doctor Portal to review and approve/reject this physician."
    )
    html_body = f"""<!DOCTYPE html>
<html>
<head><meta charset="utf-8" /></head>
<body style="margin:0;padding:0;background:#f4f7f8;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;">
  <table width="100%" cellpadding="0" cellspacing="0" style="padding:24px 12px;">
    <tr>
      <td align="center">
        <table width="100%" style="max-width:500px;background:#ffffff;border-radius:14px;border:1px solid #d9e6e8;overflow:hidden;">
          <tr>
            <td style="background:#0f2630;padding:20px 24px;">
              <div style="font-size:17px;font-weight:700;color:#ffffff;">HealthSync · Super Admin Alert</div>
              <div style="font-size:12px;color:#7fd4cc;margin-top:2px;">New Physician Pending PMDC Verification</div>
            </td>
          </tr>
          <tr>
            <td style="padding:24px;font-size:14px;color:#273b42;line-height:1.6;">
              <p style="margin:0 0 14px 0;">A new physician has registered on HealthSync and is awaiting your approval:</p>
              <table width="100%" cellpadding="6" cellspacing="0" style="background:#f6fafb;border-radius:10px;border:1px solid #e1ecee;font-size:13px;">
                <tr><td style="color:#63777e;width:130px;"><strong>Physician</strong></td><td>{doctor_name}</td></tr>
                <tr><td style="color:#63777e;"><strong>Email</strong></td><td>{doctor_email}</td></tr>
                <tr><td style="color:#63777e;"><strong>PMDC License</strong></td><td style="font-family:monospace;font-weight:700;">{pmdc_number}</td></tr>
                <tr><td style="color:#63777e;"><strong>Specialty</strong></td><td>{specialization}</td></tr>
                <tr><td style="color:#63777e;"><strong>Clinic / Hospital</strong></td><td>{clinic}</td></tr>
              </table>
              <p style="margin:16px 0 0 0;font-size:12.5px;color:#5a6e75;">
                Log in to the hidden Super Admin Console on the Doctor Portal to Approve or Reject this request.
              </p>
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</body>
</html>"""
    return _dispatch_email(admin_email, subject, plain_text, html_body, log_tag="admin_new_doctor_alert")
