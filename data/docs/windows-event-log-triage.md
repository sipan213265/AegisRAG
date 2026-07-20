# Windows Event Log Triage Guide

## Authentication Events

- **Event ID 4624** — successful logon. Key field is Logon Type:
  type 2 = interactive (console), type 3 = network (file shares, some
  lateral movement), type 10 = RemoteInteractive (RDP). A type 10 logon
  from an unusual source IP is a priority lead during lateral-movement
  hunts.
- **Event ID 4625** — failed logon. A burst of 4625 events against one
  account indicates password guessing; the same burst spread across many
  accounts with one or two attempts each indicates password spraying.
- **Event ID 4740** — account locked out. Correlate with preceding 4625
  events to find the source of the failed attempts.
- **Event ID 4768/4769** — Kerberos TGT and service-ticket requests. A
  high volume of 4769 requests for many different services from a single
  host can indicate Kerberoasting.

## Privilege and Account Management

- **Event ID 4672** — special privileges assigned at logon (admin-level
  token). Unexpected 4672 events for standard users warrant investigation.
- **Event ID 4720** — user account created. Outside of provisioning
  windows, new local accounts on servers are a common persistence sign.
- **Event ID 4728/4732** — member added to a security-enabled group.
  Alert on additions to Domain Admins, Enterprise Admins, and local
  Administrators.

## Process and Execution Telemetry

- **Event ID 4688** — process creation (enable command-line logging).
  Hunt for encoded PowerShell (`-enc`), LOLBins such as certutil and
  mshta, and office applications spawning shells (winword.exe →
  powershell.exe is a classic phishing execution chain).
- **Sysmon Event ID 1** — richer process creation with hashes and parent
  process. **Sysmon Event ID 3** — network connections per process, useful
  to catch C2 beaconing from unexpected binaries.

## Log Tampering

- **Event ID 1102** — audit log cleared. This is almost never legitimate
  on servers and should page the on-call analyst immediately. Treat it as
  an active-intrusion indicator and pivot to full host investigation.
