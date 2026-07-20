# MITRE ATT&CK Primer for SOC Analysts

## What ATT&CK Is

MITRE ATT&CK is a knowledge base of adversary tactics and techniques based
on real-world observations. Tactics are the adversary's goals (the "why"),
techniques are how they achieve them (the "how"). SOC teams use ATT&CK as
a common language in alerts, detection rules, incident reports, and
coverage assessments.

## The Enterprise Tactics in Order

1. **Reconnaissance** — researching the target (TA0043).
2. **Resource Development** — building infrastructure, accounts (TA0042).
3. **Initial Access** — getting in: phishing (T1566), exploiting
   public-facing applications (T1190), valid accounts (T1078).
4. **Execution** — running attacker code: PowerShell (T1059.001),
   user execution of malicious files (T1204).
5. **Persistence** — surviving reboots: scheduled tasks (T1053), registry
   run keys (T1547.001), new accounts (T1136).
6. **Privilege Escalation** — gaining higher rights.
7. **Defense Evasion** — disabling tooling (T1562), clearing logs
   (T1070.001), obfuscation (T1027).
8. **Credential Access** — stealing secrets: LSASS dumping (T1003.001),
   Kerberoasting (T1558.003), brute force (T1110).
9. **Discovery** — mapping the environment internally.
10. **Lateral Movement** — moving between hosts: remote services such as
    RDP and SMB (T1021), pass-the-hash.
11. **Collection** — gathering target data.
12. **Command and Control** — communicating with implants, often over
    HTTPS (T1071.001) or DNS tunneling.
13. **Exfiltration** — stealing the data out (TA0010).
14. **Impact** — destruction or encryption, including data encrypted for
    impact / ransomware (T1486).

## How the SOC Uses It Day-to-Day

Tag every detection rule with its technique ID so coverage gaps become
visible on a heat map. During incidents, record observed techniques in the
ticket — post-incident, the technique list feeds purple-team exercises and
detection engineering priorities. When reading threat reports, extract the
techniques and check whether your telemetry would catch each one.
