# Hosts, saving, building and delivery

## Check what the current chat can do

Inspect the tools available in this session; never infer capabilities from the product name or plan. ChatGPT Chat and Claude Chat may be able to create downloadable files when their code/file tools are enabled. The user does not need to be in Codex, Claude Code or Cowork for a ZIP to be returned.

| Capability in this session | What to do |
|---|---|
| Read images and uploaded files | Read the real material first; map each file to the relevant process or step. |
| Create files and run Python | Prefer the bundled `scripts/build_pack_python.py` builder. This works with Python's standard library and does not require Node.js. |
| Create files and run Node.js | Use `scripts/build_pack.js`; it remains the reference builder. |
| Create downloadable files but no runtime | Write the save block and use the browser Pack Builder. |
| Text-only chat | Give the cumulative save block and Pack Builder link. The user must add their images and original files there. |
| Attach files back to the chat | Attach the completed ZIP directly. If unavailable, explain where it was created and provide the supported download route. |

Do not claim a ZIP was created or attached unless the file exists and the host reports it as available to the user.

## Three build routes

### 1. Python runtime (preferred for ordinary AI chats)

Use the Python builder included in this skill. It uses only the Python standard library and produces the same Pack layout as the Node/browser builders.

```bash
python scripts/build_pack_python.py knowledge.json \
  --images ./images \
  --attachments ./source-files \
  --out ./out
```

The builder writes `./out/<pack_id>/` and `./out/knowledge-handover_<pack_id>_<date>.zip`. Both `--images` and `--attachments` are optional. The alias `--files` is also accepted for `--attachments`. It accepts raw `knowledge.json` or a complete save block text file. Check warnings before delivering, especially missing images, missing original files and confidentiality checks.

When the chat can create downloadable files, attach the ZIP to the same conversation. ChatGPT or Claude Chat does not need to be replaced by a coding product; the current session only needs access to Python/file creation.

### 2. Node.js runtime

```bash
node scripts/build_pack.js knowledge.json \
  --images ./images \
  --attachments ./source-files \
  --out ./out
```

This writes the same folder and ZIP structure. Use it when Node is available; it is not a requirement for ordinary Chat.

### 3. Browser Pack Builder (fallback)

When the current chat cannot create the ZIP itself, send the user to the Pack Builder — the bundled `assets/pack-builder.html` or its web link. The user pastes the latest save block and drops in both images and original files (PDF, Word, Excel, CSV and other source files), then downloads the ZIP. Processing happens in their browser; nothing is uploaded.

The browser builder stores image files under `visuals/` and embeds display copies in `START-HERE.html`. Other uploaded files are stored unchanged under `source-files/` only after the giver confirms they have been reviewed and may be handed over. Unreviewed files are listed in `knowledge.json` but excluded from the ZIP.

## Save blocks and binary files

- At the end of every session, after each finished task, and before anything long: output the latest cumulative save block, including everything captured so far.
- Bump `version` every time and add a `change_log` entry.
- Generate `pack_id` once and keep it forever.
- Save blocks carry structured knowledge and file metadata; they cannot carry the actual image, spreadsheet, document or PDF bytes.
- Never tell the user that a binary file is in the Pack merely because it was discussed or parsed in chat. The file must be available to the builder as an uploaded file or a local file.
- If the host can write files, save uploaded images and source files alongside `knowledge.json` and build the ZIP. Otherwise, tell the giver exactly which files must be added in the browser Pack Builder.
- If a save block is too long, split it per task. The Pack Builder accepts several blocks from the same pack.

## Delivering the Pack

Give the giver:
1. The ZIP named `knowledge-handover_<pack_id>_<date>.zip`. Attach it directly to the same chat when file downloads are supported.
2. The ready-to-send message from `handover_message`, also written to `handover-message.txt`.
3. A brief note on unresolved warnings and the need to share the Pack only through channels approved by the organisation. Include urgent items only when the Pack has handover items.

The receiver can attach the ZIP to any AI chat and say "teach me from this pack", or open `START-HERE.html` in a browser. `START-HERE.html` and `PACK-FOR-AI.md` are also standalone fallbacks.

