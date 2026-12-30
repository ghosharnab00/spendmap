# Security

Spend Map handles sensitive data, so please report problems privately.

- Report a vulnerability through GitHub's "Report a vulnerability" button on the Security tab. Please do not open a public issue for security problems.
- Never include real bank messages, balances or account numbers in any report. Redact them first.

Design points that matter for security are in [docs/architecture.md](docs/architecture.md#security-model): local only, loopback binding, optional login, no outbound calls unless you turn on Claude mode in the Ask tab.
