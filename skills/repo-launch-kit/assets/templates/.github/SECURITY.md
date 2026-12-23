# Security Policy

## Supported versions

Security fixes go to the latest release and, where feasible, the previous minor
line. Older versions are community-supported.

| Version | Supported          |
| ------- | ------------------ |
| 1.x     | :white_check_mark: |
| < 1.0   | :x:                |

## Reporting a vulnerability

**Do not open a public issue.** Use a private channel:

- GitHub private vulnerability report: <https://github.com/OWNER/REPO/security/advisories/new>
- Email: **security@example.com** (state the version and a reproduction)

What happens after you write:

1. **Within 3 business days** — you get an acknowledgement, and a first
   assessment of severity.
2. **Within 30 days** — a fix, or a candid status and a target date.
3. We publish a security advisory and credit you, unless you ask not to be.

We will never take legal action against, or report to a host, someone who
researches and privately discloses in good faith against a system they own or
are authorised to test.

## Hardening notes users actually need

<!-- Replace with the 3-5 things that genuinely matter for YOUR threat model.
     Do not write general advice here; link to docs/security.md for that. -->

- Encrypt the database connection in production; the app stores credentials.
- The default seeded account exists only in development and is refused when
  `NODE_ENV=production`.
- Outbound requests to user-supplied URLs pass an SSRF filter; it is not a
  substitute for network egress rules.

## Scope

Vulnerabilities in an unpatched version, or in a configuration the README tells
you not to use, are bugs — open a normal issue and we will treat them as
high priority, but they are not advisories.
