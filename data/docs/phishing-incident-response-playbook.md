# Phishing Incident Response Playbook

## Triage a Reported Phishing Email

When a user reports a suspicious email, collect the original message with
full headers (as an attachment, not a forward). Analyze: sender address
and reply-to mismatch, SPF/DKIM/DMARC authentication results in the
headers, URLs (expand shorteners, check the real destination against the
display text), and attachments (hash them and check against threat
intelligence — never open them on an analyst workstation).

## Severity Classification

- **Low**: Generic phishing, no clicks, no credentials entered, blocked
  by the mail gateway for most recipients.
- **Medium**: Targeted content (spear phishing), delivered to multiple
  users, links clicked but no credential entry confirmed.
- **High**: Credentials entered on a phishing page, attachment executed,
  or executive/finance staff targeted with business email compromise (BEC)
  content such as urgent wire transfer requests.

## Containment Actions

1. Search the mail platform for all messages from the same sender,
   subject, or URL and quarantine every copy (purge from all mailboxes).
2. Block the sender domain and the phishing URL at the mail gateway,
   proxy, and DNS filter.
3. If credentials were entered: force a password reset, revoke all active
   sessions and refresh tokens, and review the account for attacker-created
   inbox rules (auto-forwarding rules are a classic persistence sign).
4. If an attachment was executed: isolate the endpoint and pivot to the
   malware incident playbook.

## Post-Incident Actions

Review sign-in logs for the affected accounts for 30 days after the
incident, looking for impossible-travel events and unfamiliar IP ranges.
Add the campaign's indicators (sender infrastructure, URLs, attachment
hashes) to the blocklist and detection rules. Send a short awareness note
to affected departments describing the lure used. Track metrics: time to
report, time to quarantine, and click rate per campaign.
