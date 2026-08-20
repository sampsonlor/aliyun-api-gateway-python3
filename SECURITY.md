# Security policy

## Supported versions

The latest released minor version receives security fixes. Pre-release and compatibility APIs may
change while the project is below version 1.0.

## Reporting a vulnerability

Please use GitHub's private vulnerability reporting or a private Security Advisory for this
repository. Do not open a public issue containing APP Keys, APP Secrets, signed production
requests, internal gateway hosts, or customer data.

If a credential has been committed, logged, or posted anywhere, revoke/rotate it immediately. Git
history cleanup is not a substitute for credential rotation.

## Security defaults

- HTTPS certificates and hostnames are verified with the operating system trust store.
- Credentials are redacted from the client representation.
- Authentication Headers cannot be overridden through ordinary request Headers.
- Header newline injection is rejected.
- Automatic retries are disabled to avoid replaying non-idempotent writes.
