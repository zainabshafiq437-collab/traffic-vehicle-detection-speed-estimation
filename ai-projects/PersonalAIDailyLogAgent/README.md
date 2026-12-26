# Personal AI Daily Log Agent (Make.com + Gemini + Google Sheets)

A no-code personal assistant that turns a short email into an organised daily record.

I email myself a log message with a subject starting with `LOG:`, for example:

`LOG: Aaj students ko Python parhaya`

The automation reads it, an AI model chooses a category, and a new row is added to a private Google Sheet.

## How it works

```
Gmail (Watch emails, query: subject:LOG)
        |
        v
Google Gemini AI (Simple text prompt) -> returns one category
        |
        v
Google Sheets (Add a Row) -> Date | Category | Details
```

- **Gmail, Watch emails:** picks up new emails whose subject contains `LOG`.
- **Google Gemini AI:** classifies the text into one of: MS Study, Teaching, Attendance, Tajweed, Tafseer, Learning, Other. The prompt tells it to reply with the category name only.
- **Google Sheets, Add a Row:** writes the email date, the AI category and the email subject.
- **Schedule:** runs once every 24 hours (1440 minutes) to stay inside the free plan limits.

## Screenshots

**Scenario in Make.com (Active, runs once a day):**

![Scenario](1-scenario.png)

**Result in Google Sheets (test data):**

![Sheet](2-sheet.png)

## Result

Example test row (private sheet, not shared):

| Date | Category | Details |
|---|---|---|
| 2026-12-23 | Teaching | LOG: students ko python parhaya |

## Problems I faced and how I solved them

1. **Telegram is blocked in Pakistan.** My first plan was a Telegram bot, but Telegram could not log in from my phone. I checked and found it is blocked in Pakistan, so I changed the channel.
2. **WhatsApp needs the Meta Business Cloud API,** which is complicated for a small personal project, so I did not use it.
3. **Solution: Gmail as the "chat".** Email works without a VPN or a business account.
4. **Gmail "Simple filter" had no search field.** I switched the filter type to "Gmail filter" and used the query `subject:LOG`, so only log emails are picked up.
5. **Wiring the AI module in the middle.** Dragging the connection did not work for me, so I deleted the modules and re-added them one after another using the "+" button. The Gmail fields then became available for mapping.
6. **No API key needed.** I used Make's built-in "Simple text prompt" Gemini module, which runs on Make's AI tokens, so I did not have to create or store a key.
7. **Free plan limits.** The free plan has a small monthly operation limit, so I set the schedule to once every 24 hours instead of every 15 minutes.

## Limitations (honest notes)

- It uses Gmail, not WhatsApp or Telegram.
- Categories are chosen by an AI model and can be wrong; I have only tested a few English and Roman Urdu messages.
- The date column shows UTC time, not Pakistan time.
- It runs once a day on the free plan, so rows appear after the next run.
- Built with the help of an AI assistant, as a learning project.

## Privacy

The Google Sheet is private. No passwords, API keys or tokens are stored in this repository.

## Tools

Make.com (free plan), Gmail, Google Gemini AI module, Google Sheets.

## What I learned

- How to design a small automation: trigger, AI step, and output.
- Checking real-world limits before choosing a tool (Telegram is blocked in Pakistan, WhatsApp needs a business API).
- Using filters (`subject:LOG from:me to:me`) so only the right emails are processed, and testing to catch mistakes (an unrelated email was picked up in one test, which I fixed).
- Working inside free-plan limits (schedule once a day, no paid API key).

## Next ideas

- **Study notes generator:** an email like `NOTES: <topic>` would produce study notes and send them back. I did not add this yet because it needs a paid API key for a stronger AI model. I plan to add it later (for example with the Claude API) when I can afford API access. AI-written notes must always be checked against a real textbook or teacher.
- Write the date in Pakistan time.
- Add a daily summary email of what I studied and taught.
