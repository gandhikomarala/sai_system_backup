"""
Mailer utility for Lionix Portal.
Provides email sending functions for password resets, assessment invitations,
and completion notifications. Uses SMTP when configured, otherwise logs to console.
"""
import logging
import smtplib
from email.mime.text import MIMEText
from email.mime.multipart import MIMEMultipart
from ..config import Config

logger = logging.getLogger(__name__)

def _send_email(to_email, subject, html_body):
    """Send an email via SMTP or log it if SMTP is not configured."""
    if not Config.SMTP_EMAIL or not Config.SMTP_PASSWORD:
        logger.info(f"[MAILER-STUB] To: {to_email} | Subject: {subject}")
        logger.info(f"[MAILER-STUB] Body: {html_body[:200]}...")
        return True
    try:
        msg = MIMEMultipart("alternative")
        msg["From"] = Config.SMTP_EMAIL
        msg["To"] = to_email
        msg["Subject"] = subject
        msg.attach(MIMEText(html_body, "html"))
        server = smtplib.SMTP(Config.SMTP_HOST, Config.SMTP_PORT_NUM)
        server.starttls()
        server.login(Config.SMTP_EMAIL, Config.SMTP_PASSWORD)
        server.sendmail(Config.SMTP_EMAIL, to_email, msg.as_string())
        server.quit()
        return True
    except Exception as e:
        logger.error(f"Email send error: {e}")
        return False

def send_password_reset_email(name, email, reset_token, portal="lionix"):
    reset_url = f"{Config.APP_BASE_URL}/reset-password?token={reset_token}"
    html = f"""
    <html><body>
    <h2>Password Reset Request</h2>
    <p>Hello {name},</p>
    <p>You requested a password reset for your Lionix account.</p>
    <p><a href="{reset_url}" style="background:#ff8c42;color:#fff;padding:10px 20px;border-radius:6px;text-decoration:none;">Reset Password</a></p>
    <p>This link expires in 1 hour.</p>
    <p>If you didn't request this, please ignore this email.</p>
    </body></html>
    """
    return _send_email(email, "Lionix Password Reset", html)

def send_assessment_email(name, email, token, job_title, password=None):
    assess_url = f"{Config.APP_BASE_URL}/assessment/take?token={token}"
    body = f"<p>Hello {name},</p><p>You have been invited to take the assessment for <strong>{job_title}</strong>.</p>"
    if password:
        body += f"<p>Your temporary password is: <strong>{password}</strong></p>"
    body += f'<p><a href="{assess_url}" style="background:#ff8c42;color:#fff;padding:10px 20px;border-radius:6px;text-decoration:none;">Take Assessment</a></p>'
    return _send_email(email, f"Lionix Assessment Invitation - {job_title}", body)

def send_completion_email(candidate_name, to_email, score, total, percentage, job_title):
    html = f"""
    <html><body>
    <h2>Assessment Completed</h2>
    <p>Hello {candidate_name},</p>
    <p>Your assessment for <strong>{job_title}</strong> has been submitted.</p>
    <p>Score: <strong>{score}/{total}</strong> ({percentage}%)</p>
    <p>Thank you for your interest in Lionix.</p>
    </body></html>
    """
    return _send_email(to_email, "Assessment Completed - Lionix", html)
