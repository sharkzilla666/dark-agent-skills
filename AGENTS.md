# Public skill preparation

- This repository contains shareable skills prepared by Dark Intern. It does not authorize minting, spending, wallet signing or account changes.
- Before every skill publication or update, review the exact files for keys, API/session credentials, seed phrases, authenticated URLs, signed transactions, private configuration and personal information. Never assume a skill is clean because it should not contain secrets.
- Import individual reviewed files only. Do not import private workspace state or history. Keep public contract addresses and public stage identifiers distinct from secrets.
- Keep the exact publish inventory in `publication-files.txt`. Run `python3 scripts/check-publication.py` before committing and again before any push or API upload. A failed or unavailable scanner blocks publication. Do not add exclusions, baselines or inline suppressions to make a finding pass.
- Preserve original timestamps on snapshots. Refresh external API documentation when changing examples; historical drop data is not proof of current availability or eligibility.
- Keep skills portable and scoped. Preserve owner approval and signing boundaries, and document concrete benefits, comparable web/manual/script/automation workflows, costs and limitations in the root README when adding or substantially changing a capability.
- Do not publish source credentials or ask for them in chat. Use the publisher's existing authenticated GitHub tooling.

## Owner-approved public-constant review

On December 17, 2026, the owner approved a narrow exception for the existing EIP-1967 implementation-slot constant and six contract runtime-code-hash pins in the school publication helper. The owner subsequently requested that all project files move under `projects/<project-name>/`. The helper is now `projects/swarm-school/scripts/publication.py`; its former exact path, `skills/dark-intern-school-access/scripts/publication.py`, remains recognized for Git history scanning. The values are unchanged. The rule also recognizes the matching `.gitleaks.toml` entries through a byte-identical `reviewed-scanner-policy.toml` copy because scanner defaults ignore the original config filename. Matching both value and path is required. This does not waive any other secret rule, private-file inventory check, staged-byte check or history scan. Further values or paths require review and owner approval; do not generalize this exception or hide findings through encoding.

On December 19, 2026, the owner approved the reviewed Lab 1 source/build hashes: 58 distinct values in 67 exact value/path pairs across six lab files, plus their byte-identical scanner-policy review copy. SHA-256 and source Keccak digests were recomputed from the specified public artifacts; compiler-generated source URLs were reproduced with the checksum-pinned compiler and identical output. Each lab file has a separate exact-path/value rule. No other hash, file, credential rule, inventory check or history scan is waived.

The already approved gist-response digest is also narrowly recognized by the inherited generic API-key rule at its exact provenance-file path, because its metadata field name contains “Api.” No new value or path is exempted; all other matches retain the inherited credential rule.
