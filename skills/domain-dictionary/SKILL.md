---
name: domain-dictionary
description: Author a correct InsightBot domain dictionary (with cross-file relationships where they exist) from preview_data output, then save it with save_domain_dict. Use whenever a session has uploaded data but no domain dictionary yet, before running deep-mode analysis.
---

# Authoring an InsightBot domain dictionary

A domain dictionary tells InsightBot's analysis engine what each column in
each uploaded file *means* in business terms, and how files relate to each
other. Deep-mode analysis quality depends directly on this — a vague or
wrong domain dictionary produces vague or wrong analysis. This skill is the
whole procedure: inspect the data, write the dictionary, save it.

Tools this skill uses: `preview_data`, `save_domain_dict`, `get_domain_dict`.
Run `upload_data_file` (and/or `connect_sample_data`) first if the session
has no data yet — this skill only covers authoring the dictionary for data
that's already loaded.

## When to use this

- A session has one or more files loaded (check with `get_session` — data
  source connected) but `get_domain_dict(session_id)` returns `{}`.
- The user is about to run `interpret_query` with `analysis_mode="deep_dive"`
  and no dictionary exists yet — deep mode benefits from one far more than
  slim mode does; author one first rather than proceeding without it.
- The user explicitly asks to (re)generate or fix a domain dictionary.

Don't re-author one that already exists unless the user asks — check
`get_domain_dict` first.

## Step 1 — Look at the actual data

Call `preview_data(session_id, all_files=true)`. This returns sample rows
for every file in the session in one call — that's the only evidence you
have, so use it carefully:

- Look at **every column** in **every file**, not just the obvious ones.
- If a column's meaning is unclear from 10 rows (e.g. a numeric ID column
  where you can't tell if values repeat), call `preview_data` again for
  just that file with a higher `num_rows` (e.g. 30–50) before guessing.
- Note which values are missing/blank across the sample — that's evidence
  for nullability, not just a data quality footnote.

You are inferring dtype and semantics from raw sample values, not reading
an authoritative pandas dtype the way InsightBot's own backend generator
does internally. That's fine — just hedge accordingly (see Step 3's rules)
and don't state something as certain that you only saw ten rows of.

## Step 2 — Spot relationships between files (do this before writing descriptions)

Compare column names **across every file** returned in Step 1. This step is
the difference between a domain dictionary that's just column glossaries
and one that actually helps multi-file analysis.

Look for:

1. **Exact or near-exact column name matches across two files** — e.g.
   `AccountId` appearing in both `Contact.pkl` and `Opportunity.pkl`, or
   `account_id` in both `orders.pkl` and `invoices.pkl`. This is the
   strongest signal.
2. **`<Entity>Id` / `<entity>_id`-shaped columns** in one file whose sample
   values resemble the primary-key-shaped values (often literally `Id`,
   `id`, or `<entity>_id`) in another file. The column *doesn't* have to be
   named identically — `CustomerId` in `Order.pkl` pointing at `Id` in
   `Customer.pkl` is exactly this pattern.
3. **Junction/relationship files** — a file whose name suggests it links two
   others (e.g. `OpportunityContactRole.pkl`, `AccountContactRelation.pkl`)
   almost always has two or more foreign keys, one to each side it relates.
4. **Business-domain naming conventions**, if recognizable — e.g. Salesforce
   exports commonly use `Account`, `Contact`, `Opportunity`, `Lead`,
   `OpportunityContactRole`, `PricebookEntry` with `Id` as every table's own
   primary key and `<Entity>Id` as every foreign key. If the files look like
   this pattern, it strongly predicts where the relationships are even
   before you check sample values.

For each relationship found, you'll record (in Step 4):
`child_dataset`, `child_column`, `parent_dataset`, `parent_column`,
`relationship_type`, `cardinality`, `business_meaning`.

- `relationship_type`: use `"aggregation"` by default (child references
  parent, no implied cascade-delete). Only use `"composition"` if the data
  or the user tells you the child cannot exist without the parent (e.g. an
  order's line items).
- `cardinality`: almost always `"many-to-one"` for a foreign-key column
  (many child rows can reference one parent row). Use `"one-to-one"` only
  when you have specific evidence each parent row maps to exactly one
  child row.

**If no cross-file relationships exist** (e.g. a session with a single
standalone file, or genuinely unrelated files), omit the `relationships`
key entirely rather than inventing one. Not every domain dictionary needs
it — the instruction is "if applicable," not "always."

## Step 3 — Write column and file descriptions

Apply these rules per column — they're the same rules InsightBot's own
backend uses internally when it generates a dictionary automatically, so
following them keeps your output consistent with the rest of the system:

- **Never restate the column name.** A description starting with "Column
  X…" or "The X field…" is wrong — describe what it *means*, not that it
  exists.
- **Use the evidence you actually saw**: sample values, apparent format,
  which rows had it blank. Don't invent business meaning the sample doesn't
  support.
- **IDs**: state which entity the ID identifies and whether it looks unique
  per row (e.g. "Unique identifier for each customer record").
- **Categorical-looking columns** (few distinct repeated values in the
  sample): name 3–8 of the actual values you saw and what they represent.
- **Dates/times**: state which business event the timestamp marks (created,
  order placed, delivery date — infer from the column name + surrounding
  columns), and the format you observed.
- **Numeric measures**: state the unit if inferable (currency, km, minutes,
  count, percentage, a 1–5 rating scale, etc.) — a bare "numeric value" is
  not a useful description.
- **When genuinely uncertain**, hedge explicitly: "appears to represent…",
  "likely a…" — based only on what Step 1 actually showed you. Don't
  present a guess as a fact.
- Keep each column description to 1–2 sentences. Same for file-level and
  domain-level descriptions.

## Step 4 — Assemble the exact JSON shape

This shape is validated by exact key names on the backend — get it right:

```json
{
  "domain": "1-2 sentence description of the overall dataset/business area",
  "data_set_files": {
    "<filename>.pkl": {
      "description": "1-2 sentence description of this specific file",
      "columns": {
        "<column_name>": "<dtype> | <business description>"
      },
      "underlying_conditions_about_dataset": [
        "any caveat or business rule worth flagging, e.g. 'one row per completed ride'"
      ]
    }
  },
  "relationships": {
    "foreign_keys": [
      {
        "child_dataset": "<filename>.pkl",
        "child_column": "<fk column in the child file>",
        "parent_dataset": "<filename>.pkl",
        "parent_column": "<key column in the parent file, usually Id>",
        "relationship_type": "aggregation",
        "cardinality": "many-to-one",
        "business_meaning": "<one sentence: what does this relationship represent>"
      }
    ]
  }
}
```

**Exact format rules — these are easy to get subtly wrong:**

- Every `data_set_files` key is the **exact `.pkl` filename** as it appeared
  in `preview_data`'s response (or `get_session`'s file list) — not the
  original upload filename, not without the extension.
- Each `columns` value is a **single string** in the literal form
  `"<dtype> | <description>"` (e.g. `"int64 | Unique identifier per row"`,
  `"string | Customer's full name"`, `"datetime | Order placement date"`) —
  it is **not** a nested object. `dtype` here is a plain descriptive word
  (`int`, `float`, `string`, `datetime`, `boolean`) based on what you
  observed — it does not need to be an exact pandas dtype name.
- `underlying_conditions_about_dataset` is always a **list of strings**,
  even if there's only one item (or leave it as an empty list `[]` if
  nothing notable applies).
- Omit the whole `relationships` key when Step 2 found nothing — don't
  include `"relationships": {"foreign_keys": []}`.

### Worked example

A session with `Account.pkl`, `Contact.pkl`, and
`OpportunityContactRole.pkl` (a junction file):

```json
{
  "domain": "CRM sales data covering customer accounts, individual contacts, and their roles on sales opportunities.",
  "data_set_files": {
    "Account.pkl": {
      "description": "One row per customer organization (company-level record).",
      "columns": {
        "Id": "string | Unique identifier for each account, referenced by Contact and other child records.",
        "Name": "string | The account's registered company name.",
        "Industry": "string | Business sector the account operates in, e.g. Technology, Healthcare, Retail."
      },
      "underlying_conditions_about_dataset": ["one row per account"]
    },
    "Contact.pkl": {
      "description": "One row per individual person associated with an account.",
      "columns": {
        "Id": "string | Unique identifier for each contact.",
        "AccountId": "string | References the account (Account.Id) this contact belongs to.",
        "Email": "string | The contact's email address; appears blank for some rows in the sample."
      },
      "underlying_conditions_about_dataset": ["one row per contact; a contact belongs to exactly one account"]
    },
    "OpportunityContactRole.pkl": {
      "description": "Junction table linking contacts to sales opportunities and the role each contact plays in the deal.",
      "columns": {
        "ContactId": "string | References the contact (Contact.Id) involved in the opportunity.",
        "OpportunityId": "string | References the sales opportunity this role applies to.",
        "Role": "string | The contact's role in the deal, e.g. Decision Maker, Influencer, Economic Buyer."
      },
      "underlying_conditions_about_dataset": ["a contact can have multiple roles across different opportunities"]
    }
  },
  "relationships": {
    "foreign_keys": [
      {
        "child_dataset": "Contact.pkl",
        "child_column": "AccountId",
        "parent_dataset": "Account.pkl",
        "parent_column": "Id",
        "relationship_type": "aggregation",
        "cardinality": "many-to-one",
        "business_meaning": "Each contact belongs to one account; an account can have many contacts."
      },
      {
        "child_dataset": "OpportunityContactRole.pkl",
        "child_column": "ContactId",
        "parent_dataset": "Contact.pkl",
        "parent_column": "Id",
        "relationship_type": "aggregation",
        "cardinality": "many-to-one",
        "business_meaning": "Each role record references the contact who holds that role."
      }
    ]
  }
}
```

Note `OpportunityContactRole.pkl`'s `OpportunityId` column isn't listed as
a foreign key here because no `Opportunity.pkl` file exists in this
session — don't record a relationship to a file that isn't present.

## Step 5 — Save it

Call `save_domain_dict(session_id, domain_dictionary)` with the object you
built. On success, tell the user briefly what you found (file count,
whether relationships were detected) rather than pasting the whole JSON
back into the conversation.

If you're refining an existing dictionary (from `get_domain_dict`), edit
the fields that need fixing and re-save the whole object — `save_domain_dict`
replaces the stored dictionary, it doesn't merge partial updates.
