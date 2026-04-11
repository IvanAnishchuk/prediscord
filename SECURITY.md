# Security Policy

## Reporting a Vulnerability

If you discover a security vulnerability, please report it via
[GitHub Security Advisories](https://github.com/IvanAnishchuk/prediscord/security/advisories/new).

Please do **not** open a public issue for security vulnerabilities.

## Scope

This tool downloads files from Discord's official API endpoints and
extracts zip archives to the user's Discord config directory. Security
concerns include:

- Zip extraction path traversal (mitigated by Python's `zipfile` defaults)
- Network requests to Discord CDN (HTTPS only, follows redirects)
- Writing to user's `~/.config/discord/` directory
