# Adding or updating a skill

1. Create `skills/<skill-name>/SKILL.md`. Use lowercase-kebab-case for the folder and for the `name:` in the frontmatter, and keep them identical.
2. Write a `description:` that says **what it does and when to use it**: Claude decides whether to load the skill from it.
3. Put long reference material in sibling files (`references/`, `scripts/`, `templates/`) and link them from `SKILL.md`, so it stays short.
4. Add a `README.md` to the skill folder with an **Environment variables** section: a table of every variable the skill needs (name, required?, default, what it is) and where a local `.env` would go. Write "None required." if there are none.
5. Register the skill under a plugin in [`.claude-plugin/marketplace.json`](.claude-plugin/marketplace.json), and add a row to the table in [README.md](README.md).
6. Open a PR.

## Never commit

- Any `.env` / `.env.example` file, API keys, tokens, passwords, private keys.
- Internal hostnames/IPs, customer names or emails, real data samples.
- Build output, caches, zips, test reports.
