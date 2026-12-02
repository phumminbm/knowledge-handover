'use strict';
const test = require('node:test');
const assert = require('node:assert');
const fs = require('node:fs');
const os = require('node:os');
const path = require('node:path');
const { execFileSync } = require('node:child_process');

const ROOT = path.join(__dirname, '..', '..');
const SCRIPT = path.join(ROOT, 'skills', 'knowledge-handover', 'scripts', 'build_pack_python.py');
const EXAMPLE = path.join(ROOT, 'examples', 'bank-reconciliation', 'knowledge.json');
const IMAGES = path.join(ROOT, 'examples', 'bank-reconciliation', 'images');

test('Python builder creates a complete ZIP with original images and source files', () => {
  const temp = fs.mkdtempSync(path.join(os.tmpdir(), 'kh-python-'));
  const attachments = path.join(temp, 'attachments', 'templates');
  const out = path.join(temp, 'out');
  fs.mkdirSync(attachments, { recursive: true });
  fs.writeFileSync(path.join(attachments, 'approval.csv'), 'field,value\nstatus,approved\n');
  const stdout = execFileSync('python3', [
    SCRIPT, EXAMPLE, '--images', IMAGES,
    '--attachments', path.join(temp, 'attachments'), '--out', out
  ], { encoding: 'utf8' });

  const match = stdout.match(/zip:\s+(.+)/);
  assert.ok(match, stdout);
  const zipPath = match[1].trim();
  const report = execFileSync('python3', ['-c',
    'import json,sys,zipfile; z=zipfile.ZipFile(sys.argv[1]); print(json.dumps({"bad":z.testzip(),"names":z.namelist(),"csv":z.read("KP-2026-0001/source-files/templates/approval.csv").decode(),"pack":json.loads(z.read("KP-2026-0001/knowledge.json"))}))',
    zipPath
  ], { encoding: 'utf8' });
  const result = JSON.parse(report);
  assert.strictEqual(result.bad, null);
  assert.ok(result.names.includes('KP-2026-0001/START-HERE.html'));
  assert.ok(result.names.includes('KP-2026-0001/PACK-FOR-AI.md'));
  assert.ok(result.names.includes('KP-2026-0001/visuals/P01-S01.png'));
  assert.ok(result.names.includes('KP-2026-0001/source-files/templates/approval.csv'));
  assert.ok(result.names.some((n) => /documents\/P01-.*\.docx$/.test(n)));
  assert.strictEqual(result.csv, 'field,value\nstatus,approved\n');
  assert.strictEqual(result.pack.attachments[0].sensitive_checked, false);
  const start = execFileSync('python3', ['-c',
    'import sys,zipfile; print(zipfile.ZipFile(sys.argv[1]).read("KP-2026-0001/START-HERE.html").decode())',
    zipPath
  ], { encoding: 'utf8' });
  assert.match(start, /data:image\/png;base64,/);
  fs.rmSync(temp, { recursive: true, force: true });
});
