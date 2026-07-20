# SOC Alert Triage and Escalation Procedures

## Alert Severity Matrix

- **P1 — Critical**: Confirmed active intrusion, ransomware execution,
  data exfiltration in progress, or compromise of domain controllers /
  identity infrastructure. Response: immediate page to on-call incident
  commander, war room within 15 minutes, containment authority granted.
- **P2 — High**: Confirmed malware on a single endpoint, credentials
  confirmed phished, or critical vulnerability actively exploited in the
  wild present on internet-facing systems. Response: work begins within
  1 hour, management notified same day.
- **P3 — Medium**: Suspicious activity requiring investigation (unusual
  logon patterns, policy violations, single blocked malware detection).
  Response: investigated within one business day.
- **P4 — Low**: Informational alerts, hygiene findings, false-positive
  tuning candidates. Response: batched weekly review.

## Standard Triage Workflow

1. **Validate**: is the alert a true positive? Check the raw event,
   enrich indicators against local threat-intel lists, review the asset's
   role and owner.
2. **Scope**: is it one host or many? Search the SIEM for the same
   indicator across the environment before declaring scope.
3. **Classify**: assign severity from the matrix above; when in doubt,
   classify one level higher.
4. **Act**: follow the relevant playbook (phishing, malware, ransomware,
   account compromise). Document every action with timestamps in the
   incident ticket.
5. **Close**: record root cause, artifacts, and tuning recommendations.
   No P1/P2 incident closes without a post-incident review.

## Escalation Rules

Escalate to the incident commander when: scope exceeds three hosts, any
domain administrator credential is involved, data exfiltration is
suspected, the incident affects OT/ICS or air-gapped segments, or
containment requires business-disruptive action (taking a production
service offline). Analysts are empowered to isolate any single endpoint
without prior approval; anything broader requires incident commander
sign-off.

## Handover Discipline

Shift handovers must include: open incidents with current status and next
action, pending containment approvals, and any tuning changes made during
the shift. An incident without a named owner is a process failure — every
open ticket has exactly one owner at all times.
