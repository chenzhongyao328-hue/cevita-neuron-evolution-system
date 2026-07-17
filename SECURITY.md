# Security Policy

## Supported public versions

The current public tester line is Cevita Core `0.3.25` with Wisdom Tree `0.5.0`.

## Reporting a vulnerability

Do not open a public issue containing passwords, tokens, private memory, customer data, system paths that expose personal information, or a working exploit against another person's computer.

Open a minimal GitHub issue that states a security report is available, without sensitive details. The project owner can then provide a private reporting route.

## Security boundaries

- Cevita does not bypass operating-system permissions.
- Background upload is disabled by policy in the public tester configuration.
- Raw private memory is not part of the public source repository.
- Installers and release assets should be verified against the published SHA-256 values before execution.
- High-risk deletion, credential, payment, publishing, and system actions remain user-controlled.

