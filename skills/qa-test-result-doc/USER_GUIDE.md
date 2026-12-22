# User guide: QA Test Result Document

For QA engineers. No coding needed.

## 1. Before you start

Have these ready if you can (Claude will ask for anything missing):

- the ticket ID or link
- what you tested and the result for each acceptance criterion: **Pass**, **Pass with issues**, **Fail** or **Blocked**
- screenshots, API payloads or video links, especially for Fail and Blocked
- your name and the environment (Dev, QA, UAT, Staging, ...)

## 2. First-time setup: connect your tracker

You do this once.

1. Type `/qa-test-result-doc` followed by your ticket, for example `/qa-test-result-doc PROJ-123`.
2. If no tracker is connected, Claude asks which one you use (Jira, Azure DevOps, GitHub, or other) and shows a **Connect** card.
3. Click it and sign in with **your own account**. If the sign-in page lets you choose permissions, choose **read-only**. The skill only reads the card.
4. Go back to the chat. Claude carries on.

Good to know:

- Never type a password, token or API key into the chat.
- If you cannot connect, or your tracker has no connector, say so. Paste the card title, type, link and acceptance criteria instead.
- You only see tickets your own account can see.

## 3. Create a document

1. Send the ticket ID or link.
2. Claude reads the card and tells you what it found in one line.
3. Claude sends **one message** listing anything missing. Reply in shorthand:
   `AC1 pass. AC2 fail, typo in the error message. AC3 blocked, reset service down. Env QA. Tester Asha Rao.`
4. Attach your evidence and say which criterion each file belongs to.
5. Claude shows a short draft: what was tested, a results table, the overall result and a summary.
6. Say **generate**, or tell Claude what to change.
7. You receive a `.docx` file. Attach it to the ticket.

## 4. How the overall result is chosen

For stories, the worst result wins: any Fail gives **Fail**, otherwise any Blocked gives **Blocked**, otherwise any Pass with issues gives **Pass with issues**, otherwise **Pass**. You can override it in the draft step. For bugs and tasks, you state the result.

## 5. Evidence rules

- **Fail and Blocked** need evidence, or you must say you are leaving it out.
- **Pass** evidence is optional.
- **Screenshots:** say which criterion each one shows. Claude captions them.
- **API payloads:** paste request and response text. Replace secrets with `********`. Claude warns about tokens, passwords and email addresses.
- **Videos:** Word cannot play them. Give a shared link (SharePoint, OneDrive, Google Drive, Teams, Loom).

## 6. Add your company name, logo and colours (optional)

Without this, the document has a neutral professional look and no logo. To brand it, save this as `qa-settings.json` and attach it when you ask for a document:

```json
{
  "branding": {
    "company": "Acme Corp",
    "logo": "/path/to/logo.png",
    "primary_color": "0F766E",
    "accent_color": "0F766E"
  },
  "tester": "Asha Rao",
  "environment": "QA"
}
```

- `company` appears in the header when no logo is given, and in the footer.
- `logo` is a PNG or JPG. A wide logo on a transparent or white background works best.
- Colours are six-digit hex codes without `#`.
- `tester` and `environment` save you typing them each time.

You can also just tell Claude: "use our logo and the colour 0F766E" and attach the logo.

## 7. Change something afterwards

Tell Claude what to change, for example "AC2 is now Pass, here is the new screenshot". It rebuilds the same file. Please do not edit result words in Word, because the colours will not update.

## 8. Troubleshooting

| What you see | What to do |
|---|---|
| Claude cannot read the ticket | Check you have access to its project, reconnect the tracker, or paste the details |
| "Story has no acceptance criteria" | Paste the criteria or list the scenarios you tested. Each becomes a page |
| "Fail has no evidence" | Attach evidence, or say "no evidence" |
| "Sensitive data found" | Replace the secret with `********`, or confirm it is safe |
| Logo not shown | Use a PNG or JPG and give the full file path or attach it |
| Colour rejected | Use six hex digits such as `1F3A5F` |
| Date looks wrong | Say the date in words, for example "November 4, 2026" |

## 9. What the skill will not do

- Change, comment on, or move your ticket.
- Invent results, criteria or titles.
- Store your sign-in details.
