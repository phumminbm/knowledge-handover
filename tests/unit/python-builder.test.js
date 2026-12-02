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
  const packPath = path.join(temp, 'knowledge.json');
  fs.mkdirSync(attachments, { recursive: true });
  fs.writeFileSync(path.join(attachments, 'approval.csv'), 'field,value\nstatus,approved\n');
  const pack = JSON.parse(fs.readFileSync(EXAMPLE, 'utf8'));
  pack.attachments = [{ file_name: 'approval.csv', original_path: 'templates/approval.csv', purpose: 'Approval template', process_id: 'P01', step_id: 'P01.S02', sensitive_checked: true }];
  fs.writeFileSync(packPath, JSON.stringify(pack));
  const stdout = execFileSync('python3', [
    SCRIPT, packPath, '--images', IMAGES,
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
  assert.strictEqual(result.pack.attachments[0].sensitive_checked, true);
  assert.strictEqual(result.pack.attachments[0].process_id, 'P01');
  const start = execFileSync('python3', ['-c',
    'import sys,zipfile; print(zipfile.ZipFile(sys.argv[1]).read("KP-2026-0001/START-HERE.html").decode())',
    zipPath
  ], { encoding: 'utf8' });
  assert.match(start, /data:image\/png;base64,/);
  fs.rmSync(temp, { recursive: true, force: true });
});


test('Python builder excludes an original source file until review is confirmed', () => {
  const temp = fs.mkdtempSync(path.join(os.tmpdir(), 'kh-python-unreviewed-'));
  const attachments = path.join(temp, 'attachments');
  const packPath = path.join(temp, 'knowledge.json');
  const out = path.join(temp, 'out');
  fs.mkdirSync(attachments, { recursive: true });
  fs.writeFileSync(path.join(attachments, 'private-example.csv'), 'name,price\\nExample,100\\n');
  const pack = JSON.parse(fs.readFileSync(EXAMPLE, 'utf8'));
  pack.attachments = [{ file_name: 'private-example.csv', original_path: 'private-example.csv', purpose: 'Example', sensitive_checked: false }];
  fs.writeFileSync(packPath, JSON.stringify(pack));
  const stdout = execFileSync('python3', [SCRIPT, packPath, '--attachments', attachments, '--out', out], { encoding: 'utf8' });
  const zipPath = stdout.match(/zip:\\s+(.+)/)[1].trim();
  const report = execFileSync('python3', ['-c', 'import json,sys,zipfile;z=zipfile.ZipFile(sys.argv[1]);p=json.loads(z.read("KP-2026-0001/knowledge.json"));print(json.dumps({"names":z.namelist(),"pack":p}))', zipPath], { encoding: 'utf8' });
  const result = JSON.parse(report);
  assert.ok(!result.names.includes('KP-2026-0001/source-files/private-example.csv'));
  assert.strictEqual(result.pack.attachments[0].pack_path, null);
  assert.match(stdout, /file excluded from ZIP/);
  fs.rmSync(temp, { recursive: true, force: true });
});
