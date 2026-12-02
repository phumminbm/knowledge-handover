# Privacy

knowledge-handover has no server, no account and no analytics. This page explains where your handover data goes.

## The skill

The skill is a set of instructions and scripts that run inside the AI app you choose (Claude, ChatGPT, Codex, Gemini, or another). What you type and the images you share are processed by that app under **its** privacy terms and your organisation's agreement with it. This project receives nothing.

The skill tells the AI to:
- never record passwords, keys or one-time codes, and to tell you to change any secret you paste;
- point to the official record (CRM, patient system, register) instead of copying personal contact details, health information, salaries or prices;
- check screenshots, photos and original source files for sensitive information, and ask you to crop, cover or exclude material that should not be passed on;
- include relevant original PDFs, Word, Excel, CSV and other supplied files only when the giver is permitted to share them with the receiver. The AI app processes uploads under its own privacy terms.

## The Pack Builder and START-HERE.html

Both are single HTML files that run entirely in your browser. The Pack Builder accepts images and original source files; it uses them to build the ZIP locally and makes no upload requests. The hosted Pack Builder on GitHub Pages is the same file; GitHub serves it, so GitHub sees that the page was requested, but not what you paste or add to it.

## Knowledge Packs

A Pack contains whatever the giver chose to pass on, including original files in source-files/. Treat it as an internal document: review its contents and store or send it only through channels your organisation approves, such as its shared drive, rather than personal email or public links.

## Contact

Questions about this page: open an issue. Security problems: see [SECURITY.md](SECURITY.md).
