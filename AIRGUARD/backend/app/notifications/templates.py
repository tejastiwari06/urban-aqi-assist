"""
Email templates for AIRGUARD notifications.
Clean, high-contrast light theme (#ffffff / #f8fafc) with dark charcoal text (#1e293b),
crisp brand accents (#10b981), and responsive table-based layout.
"""
from __future__ import annotations

from typing import Any, List, Optional
from app.core.config import settings


def _base_html(title: str, content: str) -> str:
    return f"""<!DOCTYPE html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{title}</title>
<style>
  body, table, td, p, a, li, blockquote {{
    -webkit-text-size-adjust: 100%;
    -ms-text-size-adjust: 100%;
  }}
  body {{
    margin: 0;
    padding: 0;
    background-color: #f1f5f9;
    font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, Helvetica, Arial, sans-serif;
    color: #1e293b;
    line-height: 1.6;
  }}
  table {{
    border-spacing: 0;
    border-collapse: collapse;
    mso-table-lspace: 0pt;
    mso-table-rspace: 0pt;
  }}
  td {{
    padding: 0;
  }}
  img {{
    border: 0;
    line-height: 100%;
    outline: none;
    text-decoration: none;
  }}
  .wrapper {{
    width: 100%;
    table-layout: fixed;
    background-color: #f1f5f9;
    padding-bottom: 40px;
    padding-top: 20px;
  }}
  .main-container {{
    max-width: 600px;
    margin: 0 auto;
    background-color: #ffffff;
    border-radius: 12px;
    overflow: hidden;
    border: 1px solid #e2e8f0;
    box-shadow: 0 4px 6px -1px rgba(0, 0, 0, 0.05), 0 2px 4px -1px rgba(0, 0, 0, 0.03);
  }}
  .header {{
    background-color: #064e3b;
    background: linear-gradient(135deg, #064e3b 0%, #065f46 100%);
    padding: 24px 32px;
    text-align: left;
  }}
  .header-title {{
    color: #ffffff;
    font-size: 20px;
    font-weight: 700;
    letter-spacing: -0.3px;
    margin: 0;
  }}
  .header-subtitle {{
    color: #a7f3d0;
    font-size: 13px;
    margin-top: 4px;
    margin-bottom: 0;
  }}
  .content {{
    padding: 32px;
    background-color: #ffffff;
  }}
  .footer {{
    background-color: #f8fafc;
    border-top: 1px solid #e2e8f0;
    padding: 24px 32px;
    text-align: center;
    color: #64748b;
    font-size: 12px;
  }}
  .btn {{
    display: inline-block;
    background-color: #10b981;
    color: #ffffff !important;
    text-decoration: none;
    font-weight: 600;
    font-size: 14px;
    padding: 12px 28px;
    border-radius: 8px;
    text-align: center;
  }}
  .badge {{
    display: inline-block;
    padding: 4px 12px;
    border-radius: 9999px;
    font-size: 12px;
    font-weight: 700;
    text-transform: uppercase;
  }}
</style>
</head>
<body>
<div class="wrapper">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0">
    <tr>
      <td align="center">
        <table class="main-container" role="presentation" width="100%" cellpadding="0" cellspacing="0">
          <!-- Header -->
          <tr>
            <td class="header">
              <table role="presentation" width="100%" cellpadding="0" cellspacing="0">
                <tr>
                  <td>
                    <h1 class="header-title">🌿 AIRGUARD</h1>
                    <p class="header-subtitle">Urban Air Quality Intelligence Platform</p>
                  </td>
                </tr>
              </table>
            </td>
          </tr>
          <!-- Body -->
          <tr>
            <td class="content">
              {content}
            </td>
          </tr>
          <!-- Footer -->
          <tr>
            <td class="footer">
              <p style="margin: 0 0 8px 0; font-weight: 600; color: #475569;">AIRGUARD — Urban Air Quality Intelligence</p>
              <p style="margin: 0 0 12px 0;">You are receiving this real-time notification because you are a registered user of AIRGUARD.</p>
              <p style="margin: 0;">
                <a href="{settings.FRONTEND_URL}/settings" style="color: #059669; text-decoration: underline; margin-right: 12px;">Alert Settings</a>
                <a href="{settings.FRONTEND_URL}/dashboard" style="color: #059669; text-decoration: underline;">Live Dashboard</a>
              </p>
            </td>
          </tr>
        </table>
      </td>
    </tr>
  </table>
</div>
</body>
</html>"""


def otp_email_html(otp: str, full_name: str, purpose: str = "email verification") -> str:
    content = f"""
<h2 style="color: #0f172a; margin-top: 0; margin-bottom: 12px; font-size: 22px; font-weight: 700;">Verify Your Account</h2>
<p style="color: #475569; font-size: 15px; margin-bottom: 24px;">Hi {full_name},</p>
<p style="color: #475569; font-size: 15px; margin-bottom: 24px;">
  Thank you for joining AIRGUARD. Please use the verification code below to complete your {purpose}:
</p>

<div style="text-align: center; margin: 32px 0;">
  <div style="background-color: #f8fafc; border: 2px dashed #10b981; border-radius: 12px; padding: 24px 32px; display: inline-block;">
    <span style="font-size: 42px; font-weight: 800; letter-spacing: 10px; color: #047857; font-family: monospace;">{otp}</span>
  </div>
</div>

<p style="color: #64748b; font-size: 13px; text-align: center; margin-bottom: 24px;">
  ⏱️ This security code is valid for <strong>{settings.OTP_EXPIRY_SECONDS // 60} minutes</strong>.
</p>
<p style="color: #64748b; font-size: 13px; margin-bottom: 8px;">
  If you did not request this verification, please safely ignore this email.
</p>
<p style="color: #dc2626; font-size: 13px; margin: 0; font-weight: 600;">
  🔒 Never share your verification code with anyone. AIRGUARD support will never ask for it.
</p>
"""
    return _base_html("AIRGUARD Verification Code", content)


def otp_email_text(otp: str, full_name: str) -> str:
    return f"""AIRGUARD Verification Code

Hi {full_name},

Your AIRGUARD verification code is: {otp}

This code will expire in {settings.OTP_EXPIRY_SECONDS // 60} minutes.

Never share this code with anyone. If you did not create an AIRGUARD account, please ignore this email.

— The AIRGUARD Team
{settings.FRONTEND_URL}
"""


def password_reset_email_html(reset_url: str, full_name: str) -> str:
    content = f"""
<h2 style="color: #0f172a; margin-top: 0; margin-bottom: 12px; font-size: 22px; font-weight: 700;">Reset Your Password</h2>
<p style="color: #475569; font-size: 15px; margin-bottom: 20px;">Hi {full_name},</p>
<p style="color: #475569; font-size: 15px; margin-bottom: 24px;">
  We received a request to reset the password for your AIRGUARD account. Click the button below to set a new password:
</p>

<div style="text-align: center; margin: 32px 0;">
  <a class="btn" href="{reset_url}" style="font-size: 15px; padding: 14px 32px;">Reset Password Now →</a>
</div>

<p style="color: #64748b; font-size: 13px; line-height: 1.5; margin-bottom: 12px;">
  Or copy and paste this link into your browser:<br>
  <a href="{reset_url}" style="color: #059669; word-break: break-all;">{reset_url}</a>
</p>

<p style="color: #64748b; font-size: 13px; margin-top: 24px; padding-top: 16px; border-top: 1px solid #e2e8f0;">
  ⚠️ This link will expire in <strong>1 hour</strong>. If you did not request a password reset, you can safely ignore this email — your password remains secure.
</p>
"""
    return _base_html("AIRGUARD Password Reset", content)


def alert_email_html(
    full_name: str,
    location: str,
    aqi: int,
    category: str,
    aqi_system: str,
    provider: str,
    measurement_time: str,
    pollutants: Any,
    precautions: List[str],
    color: str = "#dc2626",
) -> str:
    # Build pollutants table rows
    pollutant_rows = ""
    if pollutants:
        for p in pollutants:
            name = getattr(p, "display_name", None) or (p.get("display_name") if isinstance(p, dict) else str(p))
            val = getattr(p, "value", None) or (p.get("value") if isinstance(p, dict) else "")
            unit = getattr(p, "unit", None) or (p.get("unit") if isinstance(p, dict) else "")
            pollutant_rows += f"""
            <tr>
              <td style="padding: 8px 12px; border-bottom: 1px solid #e2e8f0; font-weight: 600; color: #334155;">{name}</td>
              <td style="padding: 8px 12px; border-bottom: 1px solid #e2e8f0; text-align: right; font-weight: 700; color: #0f172a;">{val} <span style="font-weight: 400; color: #64748b; font-size: 12px;">{unit}</span></td>
            </tr>
            """

    precautions_items = "".join(f"<li style='margin-bottom: 6px;'>{p}</li>" for p in precautions)

    content = f"""
<div style="background-color: #fef2f2; border: 1px solid #fecaca; border-left: 5px solid {color}; border-radius: 8px; padding: 16px 20px; margin-bottom: 24px;">
  <table role="presentation" width="100%" cellpadding="0" cellspacing="0">
    <tr>
      <td>
        <span style="background-color: {color}; color: #ffffff; padding: 3px 10px; border-radius: 9999px; font-size: 11px; font-weight: 800; text-transform: uppercase; letter-spacing: 0.5px;">Urgent AQI Alert</span>
        <h2 style="color: #991b1b; font-size: 20px; font-weight: 800; margin: 8px 0 4px 0;">{category} Air Quality Detected</h2>
        <p style="color: #7f1d1d; font-size: 14px; margin: 0;">Location: <strong>{location}</strong></p>
      </td>
    </tr>
  </table>
</div>

<p style="color: #475569; font-size: 15px; margin-bottom: 20px;">Hi {full_name},</p>
<p style="color: #475569; font-size: 15px; margin-bottom: 24px;">
  The current air quality reading for your monitored location <strong>{location}</strong> has reached an alert severity level. Please take the recommended precautions below.
</p>

<!-- AQI Metric Display Card -->
<div style="background-color: #f8fafc; border: 1px solid #e2e8f0; border-radius: 12px; padding: 24px; text-align: center; margin-bottom: 24px;">
  <span style="color: #64748b; font-size: 12px; font-weight: 600; text-transform: uppercase; letter-spacing: 1px;">{aqi_system} Air Quality Index</span>
  <div style="font-size: 56px; font-weight: 900; color: {color}; line-height: 1.1; margin: 8px 0;">
    {aqi}
  </div>
  <div style="display: inline-block; background-color: {color}; color: #ffffff; font-weight: 700; font-size: 14px; padding: 4px 16px; border-radius: 9999px;">
    {category}
  </div>
</div>

<!-- Key Measurements & Details -->
<table role="presentation" width="100%" style="margin-bottom: 24px; font-size: 13px;" cellpadding="0" cellspacing="0">
  <tr>
    <td style="padding: 6px 0; color: #64748b; width: 40%;">Monitored Location:</td>
    <td style="padding: 6px 0; color: #0f172a; font-weight: 600;">{location}</td>
  </tr>
  <tr>
    <td style="padding: 6px 0; color: #64748b;">Reported Time:</td>
    <td style="padding: 6px 0; color: #0f172a; font-weight: 600;">{measurement_time}</td>
  </tr>
  <tr>
    <td style="padding: 6px 0; color: #64748b;">Data Provider:</td>
    <td style="padding: 6px 0; color: #0f172a; font-weight: 600;">{provider}</td>
  </tr>
</table>

<!-- Pollutants Breakdown -->
{f'''
<h3 style="color: #0f172a; font-size: 15px; font-weight: 700; margin-bottom: 8px;">Pollutant Breakdown</h3>
<table role="presentation" width="100%" style="border: 1px solid #e2e8f0; border-radius: 8px; margin-bottom: 24px; font-size: 13px;" cellpadding="0" cellspacing="0">
  <thead>
    <tr style="background-color: #f8fafc;">
      <th style="padding: 8px 12px; text-align: left; font-weight: 700; color: #475569; border-bottom: 2px solid #e2e8f0;">Pollutant</th>
      <th style="padding: 8px 12px; text-align: right; font-weight: 700; color: #475569; border-bottom: 2px solid #e2e8f0;">Concentration</th>
    </tr>
  </thead>
  <tbody>
    {pollutant_rows}
  </tbody>
</table>
''' if pollutant_rows else ''}

<!-- Health Precautions -->
<div style="background-color: #fffbeb; border: 1px solid #fde68a; border-radius: 8px; padding: 20px; margin-bottom: 28px;">
  <h3 style="color: #92400e; font-size: 15px; font-weight: 700; margin-top: 0; margin-bottom: 12px;">🛡️ Health Advisory & Protective Actions</h3>
  <ul style="margin: 0; padding-left: 20px; color: #78350f; font-size: 14px; line-height: 1.6;">
    {precautions_items}
  </ul>
</div>

<div style="text-align: center; margin-top: 24px;">
  <a class="btn" href="{settings.FRONTEND_URL}/dashboard">Open Live Dashboard →</a>
</div>
"""
    return _base_html(f"⚠️ Air Quality Alert: {category} ({aqi}) at {location}", content)


def hourly_report_email_html(
    full_name: str,
    location: str,
    aqi: int,
    category: str,
    aqi_system: str,
    provider: str,
    measurement_time: str,
    pollutants: Any,
    precautions: List[str],
    color: str = "#10b981",
) -> str:
    # Build pollutants table rows
    pollutant_rows = ""
    if pollutants:
        for p in pollutants:
            name = getattr(p, "display_name", None) or (p.get("display_name") if isinstance(p, dict) else str(p))
            val = getattr(p, "value", None) or (p.get("value") if isinstance(p, dict) else "")
            unit = getattr(p, "unit", None) or (p.get("unit") if isinstance(p, dict) else "")
            pollutant_rows += f"""
            <tr>
              <td style="padding: 8px 12px; border-bottom: 1px solid #e2e8f0; font-weight: 600; color: #334155;">{name}</td>
              <td style="padding: 8px 12px; border-bottom: 1px solid #e2e8f0; text-align: right; font-weight: 700; color: #0f172a;">{val} <span style="font-weight: 400; color: #64748b; font-size: 12px;">{unit}</span></td>
            </tr>
            """

    precautions_items = "".join(f"<li style='margin-bottom: 6px;'>{p}</li>" for p in precautions)

    content = f"""
<div style="background-color: #ecfdf5; border: 1px solid #a7f3d0; border-left: 5px solid #059669; border-radius: 8px; padding: 16px 20px; margin-bottom: 24px;">
  <span style="background-color: #059669; color: #ffffff; padding: 3px 10px; border-radius: 9999px; font-size: 11px; font-weight: 800; text-transform: uppercase; letter-spacing: 0.5px;">Hourly Report</span>
  <h2 style="color: #065f46; font-size: 18px; font-weight: 700; margin: 8px 0 4px 0;">Periodic Air Quality Summary</h2>
  <p style="color: #047857; font-size: 14px; margin: 0;">Location: <strong>{location}</strong></p>
</div>

<p style="color: #475569; font-size: 15px; margin-bottom: 20px;">Hi {full_name},</p>
<p style="color: #475569; font-size: 15px; margin-bottom: 24px;">
  Here is your scheduled 60-minute air quality update for <strong>{location}</strong>.
</p>

<!-- AQI Metric Display Card -->
<div style="background-color: #f8fafc; border: 1px solid #e2e8f0; border-radius: 12px; padding: 24px; text-align: center; margin-bottom: 24px;">
  <span style="color: #64748b; font-size: 12px; font-weight: 600; text-transform: uppercase; letter-spacing: 1px;">{aqi_system} Air Quality Index</span>
  <div style="font-size: 56px; font-weight: 900; color: {color}; line-height: 1.1; margin: 8px 0;">
    {aqi}
  </div>
  <div style="display: inline-block; background-color: {color}; color: #ffffff; font-weight: 700; font-size: 14px; padding: 4px 16px; border-radius: 9999px;">
    {category}
  </div>
</div>

<!-- Key Details -->
<table role="presentation" width="100%" style="margin-bottom: 24px; font-size: 13px;" cellpadding="0" cellspacing="0">
  <tr>
    <td style="padding: 6px 0; color: #64748b; width: 40%;">Monitored Location:</td>
    <td style="padding: 6px 0; color: #0f172a; font-weight: 600;">{location}</td>
  </tr>
  <tr>
    <td style="padding: 6px 0; color: #64748b;">Reported Time:</td>
    <td style="padding: 6px 0; color: #0f172a; font-weight: 600;">{measurement_time}</td>
  </tr>
  <tr>
    <td style="padding: 6px 0; color: #64748b;">Data Provider:</td>
    <td style="padding: 6px 0; color: #0f172a; font-weight: 600;">{provider}</td>
  </tr>
</table>

<!-- Pollutants Breakdown -->
{f'''
<h3 style="color: #0f172a; font-size: 15px; font-weight: 700; margin-bottom: 8px;">Current Pollutant Levels</h3>
<table role="presentation" width="100%" style="border: 1px solid #e2e8f0; border-radius: 8px; margin-bottom: 24px; font-size: 13px;" cellpadding="0" cellspacing="0">
  <thead>
    <tr style="background-color: #f8fafc;">
      <th style="padding: 8px 12px; text-align: left; font-weight: 700; color: #475569; border-bottom: 2px solid #e2e8f0;">Pollutant</th>
      <th style="padding: 8px 12px; text-align: right; font-weight: 700; color: #475569; border-bottom: 2px solid #e2e8f0;">Concentration</th>
    </tr>
  </thead>
  <tbody>
    {pollutant_rows}
  </tbody>
</table>
''' if pollutant_rows else ''}

<!-- Health Precautions -->
<div style="background-color: #f8fafc; border: 1px solid #e2e8f0; border-radius: 8px; padding: 20px; margin-bottom: 28px;">
  <h3 style="color: #334155; font-size: 15px; font-weight: 700; margin-top: 0; margin-bottom: 12px;">💡 Recommended Actions</h3>
  <ul style="margin: 0; padding-left: 20px; color: #475569; font-size: 14px; line-height: 1.6;">
    {precautions_items}
  </ul>
</div>

<div style="text-align: center; margin-top: 24px;">
  <a class="btn" href="{settings.FRONTEND_URL}/dashboard">View Detailed Analysis →</a>
</div>
"""
    return _base_html(f"AIRGUARD 60-Min Report: {category} (AQI {aqi}) at {location}", content)


def render_otp_email(
    full_name: str,
    otp: str,
    channel: str = "email",
    expiry_minutes: int = 10,
) -> tuple[str, str]:
    subject = "Your AIRGUARD Verification Code"
    html = otp_email_html(otp=otp, full_name=full_name, purpose=channel)
    return html, subject


def render_alert_email(
    full_name: str,
    location_name: str,
    aqi_value: int,
    aqi_category: str,
    message: str = "",
    is_test: bool = False,
) -> tuple[str, str]:
    prefix = "[TEST] " if is_test else ""
    subject = f"{prefix}⚠️ AIRGUARD Alert: {aqi_category} ({location_name})"
    html = alert_email_html(
        full_name=full_name,
        location=location_name,
        aqi=aqi_value,
        category=aqi_category,
        aqi_system="AQI",
        provider="AIRGUARD Live Intelligence",
        measurement_time="Just now",
        pollutants=[],
        precautions=["Monitor air quality and limit strenuous outdoor activities if symptoms occur."],
    )
    return html, subject
