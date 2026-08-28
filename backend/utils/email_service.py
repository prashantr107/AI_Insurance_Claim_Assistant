import smtplib
from email.mime.multipart import MIMEMultipart
from email.mime.text import MIMEText
from config import settings


def send_otp_email(to_email: str, otp_code: str):
    """Send an OTP verification email using Gmail SMTP."""
    html_body = f"""
    <!DOCTYPE html>
    <html>
    <head>
      <meta charset="UTF-8">
      <style>
        body {{ font-family: 'Segoe UI', Arial, sans-serif; background: #f4f6fb; margin: 0; padding: 0; }}
        .wrapper {{ max-width: 520px; margin: 40px auto; background: #ffffff; border-radius: 12px;
                    box-shadow: 0 4px 24px rgba(0,0,0,0.08); overflow: hidden; }}
        .header {{ background: linear-gradient(135deg, #2563eb 0%, #1d4ed8 100%);
                   padding: 36px 40px; text-align: center; }}
        .header h1 {{ color: #ffffff; margin: 0; font-size: 24px; font-weight: 700; letter-spacing: -0.5px; }}
        .header p {{ color: rgba(255,255,255,0.85); margin: 6px 0 0; font-size: 14px; }}
        .body {{ padding: 40px; }}
        .body p {{ color: #374151; font-size: 15px; line-height: 1.6; margin: 0 0 16px; }}
        .otp-box {{ background: #f0f4ff; border: 2px dashed #2563eb; border-radius: 12px;
                    text-align: center; padding: 28px; margin: 24px 0; }}
        .otp-code {{ font-size: 42px; font-weight: 800; letter-spacing: 12px;
                     color: #1d4ed8; font-family: 'Courier New', monospace; }}
        .otp-label {{ color: #6b7280; font-size: 12px; margin-top: 8px; text-transform: uppercase;
                      letter-spacing: 1px; }}
        .note {{ background: #fef9ec; border-left: 4px solid #f59e0b; border-radius: 4px;
                 padding: 14px 16px; font-size: 13px; color: #92400e; margin-top: 20px; }}
        .footer {{ text-align: center; padding: 20px 40px; background: #f9fafb;
                   border-top: 1px solid #e5e7eb; }}
        .footer p {{ color: #9ca3af; font-size: 12px; margin: 0; }}
      </style>
    </head>
    <body>
      <div class="wrapper">
        <div class="header">
          <h1>AI Insurance Claims</h1>
          <p>Email Verification</p>
        </div>
        <div class="body">
          <p>Hello,</p>
          <p>Welcome to <strong>AI Insurance Claims Assistant</strong>! To verify your email address and complete your registration, please use the OTP below:</p>
          <div class="otp-box">
            <div class="otp-code">{otp_code}</div>
            <div class="otp-label">One-Time Password</div>
          </div>
          <p>Enter this code on the verification page to activate your account.</p>
          <div class="note">
            This OTP is valid for 10 minutes. Do not share it with anyone.
          </div>
        </div>
        <div class="footer">
          <p>If you did not request this, please ignore this email.</p>
          <p style="margin-top:6px;">2025 AI Insurance Claims Assistant</p>
        </div>
      </div>
    </body>
    </html>
    """

    msg = MIMEMultipart("alternative")
    msg["Subject"] = f"Your OTP Code: {otp_code} - AI Insurance Claims"
    msg["From"] = settings.SMTP_FROM
    msg["To"] = to_email

    msg.attach(MIMEText(html_body, "html"))

    with smtplib.SMTP(settings.SMTP_HOST, settings.SMTP_PORT) as server:
        server.ehlo()
        server.starttls()
        server.login(settings.SMTP_USER, settings.SMTP_PASSWORD)
        server.sendmail(settings.SMTP_FROM, to_email, msg.as_string())
