## Summary

<!-- Describe the problem and resulting behavior. Keep the change focused; discuss new transport or policy features first. See CONTRIBUTING.md. -->

## Validation

<!-- List exact commands and results. Mark checks not run and explain why. -->

- Unit/subprocess tests:
- Compilation and diff checks:
- Inputs and revisions: synthetic / redistributable / private (description only).
- For backend compatibility: initialization, pagination, and complete direct-versus-wrapped results.

<!-- Static source review, offline accounting and successful discovery are separate from integration, runtime and billing evidence. Do not infer savings from catalog bytes. -->

## Checklist

- [ ] Changed behavior has regression coverage; tests need no real checkout, credentials or network.
- [ ] Relevant documentation reflects changed commands, contracts or limitations.
- [ ] No credentials, private commands, customer catalogs, raw local logs or personal paths are included.
- [ ] Security-sensitive details follow SECURITY.md rather than a public report.
