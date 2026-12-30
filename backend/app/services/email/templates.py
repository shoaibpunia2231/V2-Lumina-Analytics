"""HTML-escaped transactional email templates for Lumina Analytics."""

import html
from typing import Any, Dict, Tuple


def _esc(value: Any, default: str = "") -> str:
    """Safely escape any dynamic template value for HTML rendering."""
    if value is None:
        return html.escape(default, quote=True)
    return html.escape(str(value), quote=True)


def _safe_url(url: str | None) -> str:
    """Permit only safe HTTP(S) or root-relative action links inside emails."""
    if not url:
        return "#"
    stripped = str(url).strip()
    if stripped.startswith(("https://", "http://", "/")):
        return html.escape(stripped, quote=True)
    return "#"


def _wrap_base_layout(
    *,
    heading: str,
    badge: str,
    body_html: str,
    cta_label: str | None = None,
    cta_url: str | None = None,
    footer_note: str = "You received this notification from Lumina Analytics.",
) -> str:
    """Wrap body HTML in a consistent, responsive Lumina Analytics email layout."""
    cta_block = ""
    if cta_label and cta_url:
        cta_block = (
            f'<p style="margin:24px 0 8px 0;">'
            f'<a href="{_safe_url(cta_url)}" '
            f'style="display:inline-block;padding:10px 18px;border-radius:8px;'
            f'background:#0891b2;color:#ffffff;text-decoration:none;font-weight:600;font-size:14px;">'
            f"{_esc(cta_label)}</a></p>"
        )

    return f"""<!DOCTYPE html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta name="viewport" content="width=device-width,initial-scale=1.0" />
  <title>{_esc(heading)}</title>
</head>
<body style="margin:0;padding:24px;background:#0f172a;font-family:-apple-system,BlinkMacSystemFont,'Segoe UI',Roboto,sans-serif;color:#e2e8f0;">
  <table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="max-width:600px;margin:0 auto;background:#1e293b;border:1px solid #334155;border-radius:12px;overflow:hidden;">
    <tr>
      <td style="padding:20px 24px;border-bottom:1px solid #334155;background:#0f172a;">
        <span style="display:inline-block;padding:4px 10px;border-radius:999px;background:#083344;color:#22d3ee;font-size:11px;font-weight:700;letter-spacing:0.06em;text-transform:uppercase;">{_esc(badge)}</span>
        <h1 style="margin:12px 0 0 0;font-size:20px;line-height:1.3;color:#f8fafc;">{_esc(heading)}</h1>
      </td>
    </tr>
    <tr>
      <td style="padding:24px;font-size:14px;line-height:1.6;color:#cbd5e1;">
        {body_html}
        {cta_block}
      </td>
    </tr>
    <tr>
      <td style="padding:16px 24px;border-top:1px solid #334155;background:#0f172a;font-size:12px;color:#94a3b8;">
        {_esc(footer_note)}
      </td>
    </tr>
  </table>
</body>
</html>"""


def render_email_template(template_name: str, context: Dict[str, Any] | None = None) -> Tuple[str, str, str]:
    """Render `(subject, html_body, text_body)` with HTML-escaped variables."""
    ctx = context or {}
    name = template_name.strip().lower()

    if name == "welcome":
        user_name = _esc(ctx.get("full_name") or ctx.get("email"), "there")
        workspace_name = _esc(ctx.get("workspace_name"), "your workspace")
        dashboard_url = ctx.get("action_url") or "/dashboard"
        subject = "Welcome to Lumina Analytics"
        body = (
            f"<p>Hello {user_name},</p>"
            f"<p>Your Lumina Analytics account is ready and connected to <strong>{workspace_name}</strong>.</p>"
            f"<p>Upload datasets, run profiling and ETL pipelines, train AutoML models, and generate grounded AI reports.</p>"
        )
        html_body = _wrap_base_layout(
            heading="Welcome to Lumina Analytics",
            badge="Onboarding",
            body_html=body,
            cta_label="Open Dashboard",
            cta_url=dashboard_url,
        )
        text_body = f"Welcome to Lumina Analytics! Your account is ready for {ctx.get('workspace_name', 'your workspace')}."
        return subject, html_body, text_body

    if name == "password_reset":
        user_name = _esc(ctx.get("full_name"), "there")
        reset_url = ctx.get("action_url") or "/reset-password"
        subject = "Lumina Analytics Security Notice: Password Reset"
        body = (
            f"<p>Hello {user_name},</p>"
            "<p>A password reset was requested for your Lumina Analytics account.</p>"
            f"<p>The link below works once and expires in {_esc(ctx.get('expires_minutes'), '15')} minutes.</p>"
            "<p>If you did not request this, you can ignore this email. Your password has not changed.</p>"
        )
        html_body = _wrap_base_layout(
            heading="Password Reset Request",
            badge="Security",
            body_html=body,
            cta_label="Reset Password",
            cta_url=reset_url,
        )
        text_body = f"A password reset was requested for your Lumina Analytics account: {reset_url}"
        return subject, html_body, text_body

    if name == "payment_failed":
        workspace_name = _esc(ctx.get("workspace_name"), "your workspace")
        plan_name = _esc(ctx.get("plan_name"), "current plan")
        reason = _esc(ctx.get("message") or ctx.get("reason"), "Payment authorization failed.")
        billing_url = ctx.get("action_url") or "/dashboard/billing"
        subject = f"Action Required: Billing Payment Failed for {ctx.get('workspace_name', 'Workspace')}"
        body = (
            f"<p>We were unable to process the subscription payment for <strong>{workspace_name}</strong> ({plan_name}).</p>"
            f"<p>Details: {reason}</p>"
            "<p>Please update your payment method in Billing settings to prevent service interruption.</p>"
        )
        html_body = _wrap_base_layout(
            heading="Subscription Payment Failed",
            badge="Billing Alert",
            body_html=body,
            cta_label="Review Billing",
            cta_url=billing_url,
        )
        text_body = f"Payment failed for {ctx.get('workspace_name', 'your workspace')}: {ctx.get('message', '')}"
        return subject, html_body, text_body

    if name == "quota_warning":
        workspace_name = _esc(ctx.get("workspace_name"), "your workspace")
        metric_name = _esc(ctx.get("metric"), "resource quota")
        percent = _esc(ctx.get("percent"), "80")
        billing_url = ctx.get("action_url") or "/dashboard/billing"
        subject = f"Usage Warning: {ctx.get('metric', 'Quota')} at {ctx.get('percent', '80')}% capacity"
        body = (
            f"<p>Your workspace <strong>{workspace_name}</strong> has reached <strong>{percent}%</strong> "
            f"of its monthly <strong>{metric_name}</strong> quota.</p>"
            "<p>Consider reviewing usage or upgrading your subscription plan before hitting hard limits.</p>"
        )
        html_body = _wrap_base_layout(
            heading="Workspace Quota Warning",
            badge="Usage Alert",
            body_html=body,
            cta_label="View Usage & Plans",
            cta_url=billing_url,
        )
        text_body = f"Workspace {ctx.get('workspace_name', '')} reached {ctx.get('percent', '80')}% of {ctx.get('metric', 'quota')}."
        return subject, html_body, text_body

    if name == "report_ready":
        report_title = _esc(ctx.get("title"), "Executive Report")
        report_url = ctx.get("action_url") or "/dashboard/reports"
        subject = f"Report Ready: {ctx.get('title', 'Executive Report')}"
        body = (
            f"<p>Your generated report <strong>{report_title}</strong> is ready to view and export.</p>"
            "<p>Open the Reports hub to review executive insights or download PDF/CSV/JSON artifacts.</p>"
        )
        html_body = _wrap_base_layout(
            heading="Your Report Is Ready",
            badge="Reporting",
            body_html=body,
            cta_label="View Report",
            cta_url=report_url,
        )
        text_body = f"Your report '{ctx.get('title', 'Executive Report')}' is ready in Lumina Analytics."
        return subject, html_body, text_body

    if name == "job_failed":
        job_name = _esc(ctx.get("title") or ctx.get("job_type"), "Background Job")
        reason = _esc(ctx.get("message"), "The background task encountered an error during execution.")
        action_url = ctx.get("action_url") or "/dashboard/jobs"
        subject = f"Job Failed: {ctx.get('title') or ctx.get('job_type', 'Background Job')}"
        body = (
            f"<p>A background task (<strong>{job_name}</strong>) did not complete successfully.</p>"
            f"<p>Summary: {reason}</p>"
        )
        html_body = _wrap_base_layout(
            heading="Background Job Failed",
            badge="Job Alert",
            body_html=body,
            cta_label="Inspect Jobs",
            cta_url=action_url,
        )
        text_body = f"Job failed ({ctx.get('title', 'Job')}): {ctx.get('message', '')}"
        return subject, html_body, text_body

    # Generic "base" notification template
    title = _esc(ctx.get("title"), "Lumina Analytics Notification")
    message = _esc(ctx.get("message"), "You have a new update in Lumina Analytics.")
    badge = _esc(ctx.get("badge") or ctx.get("severity"), "Notification")
    action_url = ctx.get("action_url")
    cta_label = ctx.get("cta_label") or ("View Details" if action_url else None)
    subject = f"Lumina Analytics: {ctx.get('title', 'Notification')}"
    html_body = _wrap_base_layout(
        heading=ctx.get("title") or "Lumina Analytics Notification",
        badge=ctx.get("badge") or ctx.get("severity") or "Notification",
        body_html=f"<p>{message}</p>",
        cta_label=cta_label,
        cta_url=action_url,
    )
    text_body = f"{ctx.get('title', 'Notification')}: {ctx.get('message', '')}"
    return subject, html_body, text_body

