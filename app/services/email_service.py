"""
Email service with simulation mode.
In production, replace with SendGrid / SES / SMTP.
"""
from app.core.config import settings
from app.core.logging import get_logger

logger = get_logger(__name__)


class EmailService:
    """
    Sends transactional emails.
    When EMAIL_SIMULATION_MODE=True (default for dev), emails are logged
    rather than sent — perfect for portfolio demos and CI environments.
    """

    async def send_email_verification(self, email: str, token: str, username: str) -> None:
        verify_url = f"https://app.example.com/verify-email?token={token}"
        subject = "Verify your email address"
        body = f"""
Hi {username},

Welcome! Please verify your email address by clicking the link below:

{verify_url}

This link expires in {settings.EMAIL_VERIFICATION_TOKEN_EXPIRE_HOURS} hours.

If you did not create an account, you can safely ignore this email.
"""
        await self._send(to=email, subject=subject, body=body)

    async def send_password_reset(self, email: str, token: str, username: str) -> None:
        reset_url = f"https://app.example.com/reset-password?token={token}"
        subject = "Reset your password"
        body = f"""
Hi {username},

We received a request to reset the password for your account.

Click the link below to set a new password:

{reset_url}

This link expires in {settings.PASSWORD_RESET_TOKEN_EXPIRE_HOURS} hours.

If you did not request a password reset, no action is needed.
"""
        await self._send(to=email, subject=subject, body=body)

    async def send_password_changed_notification(self, email: str, username: str) -> None:
        subject = "Your password has been changed"
        body = f"""
Hi {username},

Your password was successfully changed.

If you did not make this change, please contact support immediately.
"""
        await self._send(to=email, subject=subject, body=body)

    async def send_welcome(self, email: str, username: str) -> None:
        subject = "Welcome to AuthBackend!"
        body = f"Hi {username}, your account is ready. Start exploring the API!\n"
        await self._send(to=email, subject=subject, body=body)

    async def _send(self, to: str, subject: str, body: str) -> None:
        if settings.EMAIL_SIMULATION_MODE:
            logger.info(
                "email_simulated",
                to=to,
                subject=subject,
                preview=body[:120].replace("\n", " ").strip(),
            )
            return

        # Production: swap this block with aiosmtplib / httpx+SendGrid / boto3+SES
        try:
            import aiosmtplib
            from email.mime.text import MIMEText

            msg = MIMEText(body)
            msg["From"] = f"{settings.EMAILS_FROM_NAME} <{settings.EMAILS_FROM_EMAIL}>"
            msg["To"] = to
            msg["Subject"] = subject

            await aiosmtplib.send(
                msg,
                hostname=settings.SMTP_HOST,
                port=settings.SMTP_PORT,
                username=settings.SMTP_USER,
                password=settings.SMTP_PASSWORD,
                start_tls=True,
            )
            logger.info("email_sent", to=to, subject=subject)
        except Exception as exc:
            logger.error("email_send_failed", to=to, subject=subject, error=str(exc))
            raise
