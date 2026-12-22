# Security and privacy policy

Frisky's core promise is that a partner's mood is never revealed without consent.
A leak of mood data is treated like a security vulnerability.

## Reporting

Please report privacy or security issues **privately** via
[GitHub private vulnerability reporting](https://docs.github.com/en/code-security/security-advisories/guidance-on-reporting-and-writing-information-about-vulnerabilities/privately-reporting-a-security-vulnerability)
on this repository. Do not open a public issue.

## Leaked credentials

If you notice a token, password or other credential in this repository, its history, an issue or a PR,
report it privately as above. Maintainers revoke it first and then clean the history (see SEC-4 in the
[security guidelines](docs/guidelines/security.md)).

## Scope

In scope: any path by which a mood, rule or partner identity reaches entities, attributes, logs, events,
notifications or diagnostics contrary to [`07-privacy-and-storage.md`](docs/specification/07-privacy-and-storage.md).

Out of scope: access by Home Assistant administrators to storage files and backups (documented limitation).
