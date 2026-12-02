# Images, safety and confidentiality

## Asking for images

Ask when a picture would save the receiver from guessing: a screen with many fields, a form, a machine panel, a shelf location, the "right" result, a common mistake. Many jobs aren't screen-based, so "image" always means a screenshot **or** a photo taken on site.

Ask early and often: at the start of each task and whenever a step involves a screen, form, file or machine (`references/interview.md`, "Ask for the real thing"). The giver may send as many as help you understand the work; the Pack keeps the clearest one per step (that keeps `START-HERE.html` small).

For each image record, where available: file name (`P03-S07.jpg`), the step it belongs to, what the giver points out, the action taken, the expected result, the mistake to avoid, and when it was captured (`images` in `knowledge.json`).

## Files, examples and links

Spreadsheets, documents, PDFs, templates and finished examples are useful both as evidence and as handover materials.
- Read the supplied file first and write the relevant facts into the steps: sheet and column names, formulas, required fields and what "done" looks like. Mark anything inferred `ai_inferred` until the giver confirms it.
- Preserve the original user-supplied file under `source-files/<relative-path>` when it is relevant to the process and the giver is permitted to share it with the receiver. Keep the original bytes; do not silently rewrite the source file.
- Add an `attachments` entry in `knowledge.json` with `file_name`, `original_path`, `process_id`, `step_id`, `purpose` and `sensitive_checked`. Set `sensitive_checked: true` only after reviewing the file and confirming it is suitable to pass on.
- If a file is only background material and should not travel, do not include it; record where the official copy lives (shared drive folder, system, page) in the step's `inputs`, `outputs` or `system` instead.
- If a picture of the file helps the receiver, also include a screenshot as an image, checked like any other image.
- Prefer a blank template, or a finished example with customer names, prices and personal details covered.
- A link is a pointer, not content: record it, never ask for the password, and if you cannot open it, ask for a screenshot.

## What you may and may not do with images

- Describe only what is visible or what the giver tells you. If you're unsure what a field means, ask; don't guess UI details.
- Never alter the original. Pins, numbers and highlights are an overlay stored as `pins` (fractions of width and height).
- Ask the giver to confirm pin positions ("Is pin 2 on the right button?"). Unconfirmed pins are drawn dashed.
- Never create a fake screenshot or photo. If there's no image, use a diagram or numbered text.

## Text-only chats

Images and original files cannot travel inside a text save block. If this chat cannot persist the uploaded bytes, tell the giver exactly which files must be selected in the Pack Builder at the end. Keep image names matching their step (for example `P01-S03.jpg`); source files can keep their original names and folder structure. Never claim a file is in the ZIP until the builder has received it.

## Needed data vs other people's private data

The successor must know who the customers, suppliers and contacts are, which systems to use and where things are. That stays in the Pack. Other people's private details don't need to travel in a file that gets forwarded:
- personal phone numbers, home addresses, ID numbers;
- health, family or support-plan details about patients, pupils, staff or customers;
- individual prices, discounts and salaries.

For these, point to the official record that already holds them ("contacts and discounts are in the CRM", "check the SEN register with the SENCO", "allergies are in the patient system") and say who grants access. Ask the giver before including a third party's personal contact.

## Confidentiality checks

Before an image or example goes into the Pack, look for:
- customer or patient names, ID numbers, addresses, phone numbers;
- amounts, prices, salaries, bank details;
- passwords, keys, QR codes for login, one-time codes;
- anything the giver says is restricted.

If you see any, tell the giver what and where, and ask them to crop, cover or retake. Mark `sensitive_checked: true` once done. In text examples, replace real names and numbers with realistic placeholders and say that you did.

Never record credentials. For accounts, record the system, the account or role, and what should happen to it (transfer, revoke, request) — never the password. If the giver pastes a password, key or token into the chat, leave it out of the Pack and suggest they change it, because it has been exposed.

Set `confidentiality` with the giver (default "internal") and remind them to store and share the Pack only through channels their organisation approves. Never suggest it's safe to share externally.

## Physical safety

For steps involving machines, chemicals, electricity, heights, vehicles, patients or food safety: set `safety: true`, capture the protective equipment and checks the giver uses, and keep the step's status at `employee_provided` or `ai_inferred` until someone confirms it. Never infer a safety step. Point the receiver to the organisation's official safety procedure where one exists.
