# Ransomware Incident Response Playbook

## Detection Indicators

Common early indicators of a ransomware incident include: mass file
renaming with unusual extensions, a sudden spike in file-write operations
on file servers, shadow copy deletion commands (`vssadmin delete shadows`),
disabled security tooling, and ransom notes (README/DECRYPT files) appearing
in multiple directories. SIEM correlation rules should alert on any process
executing shadow copy deletion combined with high-volume file modification.

## Immediate Containment (First 30 Minutes)

1. Isolate affected hosts from the network immediately — disconnect the
   network cable or use EDR network-containment features. Do NOT power off
   machines: memory contains encryption keys and forensic evidence.
2. Disable the affected user and service accounts observed in the activity.
3. Block identified command-and-control (C2) addresses at the firewall and
   proxy.
4. Identify and protect backups: disconnect backup storage from the network
   and verify backup integrity before the attacker reaches them.
5. Declare a security incident and activate the incident response team per
   the escalation matrix.

## Investigation Steps

Determine patient zero by tracing the earliest signs of encryption or
suspicious authentication. Review VPN logs, phishing reports, and exposed
RDP services as the most common initial access vectors. Map lateral
movement through authentication logs (Windows Event ID 4624 type 3 and
type 10 logons) and look for use of administrative tools such as PsExec,
WMI, or RDP between hosts. Preserve disk images and memory dumps of key
systems before remediation.

## Eradication and Recovery

Rebuild compromised hosts from known-good images rather than trusting
cleanup. Reset ALL credentials that may have been exposed, starting with
domain administrator, service accounts, and the krbtgt account (reset
twice). Restore data from verified offline backups. Only reconnect systems
after EDR coverage is confirmed and detection rules for the observed TTPs
are in place.

## Communication and Legal

Notify legal counsel and management immediately. Depending on jurisdiction
and data affected, regulatory notification deadlines may apply (e.g. 72
hours under GDPR for personal-data breaches). Law enforcement engagement is
recommended. Paying the ransom is strongly discouraged: it does not
guarantee recovery and may violate sanctions regulations.
