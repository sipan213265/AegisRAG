# Account Compromise Response Playbook

## Detection Scenarios

Typical signals of a compromised account: impossible travel (logons from
two distant geographies within an implausible time window), logons from
anonymization infrastructure (Tor exit nodes, known VPN abuse ranges),
MFA fatigue patterns (dozens of push prompts followed by an approval at an
unusual hour), new inbox forwarding rules, and OAuth consent grants to
unknown applications.

## Immediate Response Steps

1. **Revoke sessions first, then reset the password.** Resetting the
   password alone does not invalidate active refresh tokens; revoke all
   sessions and tokens for the account in the identity provider.
2. Require re-registration of MFA methods if there is any indication the
   attacker added their own authenticator or phone number.
3. Review and remove attacker persistence: inbox rules, mail forwarding,
   delegate permissions, newly consented OAuth apps, and newly registered
   devices.
4. Check what the account accessed during the compromise window: mailbox
   items, SharePoint/file shares, and any administrative portals. This
   drives the data-impact assessment.

## Privileged Account Compromise

If the compromised account holds administrative privileges, treat the
incident as P1. Assume the attacker has attempted persistence beyond the
account itself: audit new accounts (Event ID 4720), group membership
changes (4728/4732), service principal and application credential
additions, and scheduled tasks or services created during the window.
Consider the identity platform's tier-0 assets (domain controllers,
identity sync servers) in scope until proven otherwise.

## MFA Fatigue and Social Engineering Notes

Where MFA fatigue is suspected, switch the affected user (and ideally the
organization) to phishing-resistant methods: number matching, FIDO2
security keys, or certificate-based authentication. Helpdesk verification
procedures should require callback to a number on record before any MFA
reset — attackers frequently target the helpdesk instead of the user.
