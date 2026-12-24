// Loads konnect.utcp.json with the TypeScript UTCP client and calls a fake Konnect API.
import assert from 'node:assert/strict';
import { spawn } from 'node:child_process';
import { createServer } from 'node:http';
import { dirname, resolve } from 'node:path';
import { after, before, test } from 'node:test';
import { fileURLToPath } from 'node:url';

import { UtcpClient } from '@utcp/sdk';
import '@utcp/http';
import '@utcp/file';

const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), '..', '..');
const API_KEY = 'test-api-key';
const requests = [];
let server;
let baseUrl;

before(async () => {
  server = createServer((req, res) => {
    let raw = '';
    req.on('data', (chunk) => (raw += chunk));
    req.on('end', () => {
      requests.push({ method: req.method, url: req.url, key: req.headers['x-api-key'], body: raw ? JSON.parse(raw) : null });
      const body = req.method === 'POST'
        ? { payUrl: 'https://gateway.sandbox.konnect.network/pay?payment_ref=abc', paymentRef: 'abc' }
        : { payment: { id: 'abc', status: 'completed' } };
      if (req.url.endsWith('/fail') || (body && req.method === 'POST' && raw.includes('fail-wallet'))) {
        res.writeHead(401, { 'Content-Type': 'application/json' });
        res.end(JSON.stringify({ errors: [{ code: 'AUTHENTICATE_TOKEN_INVALID', message: 'Error: Invalid Api Key' }] }));
        return;
      }
      res.writeHead(200, { 'Content-Type': 'application/json' });
      res.end(JSON.stringify(body));
    });
  });
  await new Promise((done) => server.listen(0, '127.0.0.1', done));
  baseUrl = `http://127.0.0.1:${server.address().port}/api/v2`;
});

after(() => server.close());

async function client() {
  return UtcpClient.create(ROOT, {
    variables: { konnect_API_KEY: API_KEY, konnect_BASE_URL: baseUrl },
    manual_call_templates: [{
      name: 'konnect',
      call_template_type: 'file',
      file_path: './konnect.utcp.json',
      allowed_communication_protocols: ['http'],
    }],
  });
}

test('the TypeScript client creates and reads a payment', async () => {
  const utcp = await client();
  try {
    const payment = { receiverWalletId: 'wallet-1', token: 'TND', amount: 10500 };
    const created = await utcp.callTool('konnect.create_payment', { payment });
    assert.equal(created.paymentRef, 'abc');
    const read = await utcp.callTool('konnect.get_payment', { payment_id: 'abc' });
    assert.equal(read.payment.status, 'completed');

    assert.deepEqual(requests.slice(0, 2), [
      { method: 'POST', url: '/api/v2/payments/init-payment', key: API_KEY, body: payment },
      { method: 'GET', url: '/api/v2/payments/abc', key: API_KEY, body: null },
    ]);
  } finally {
    await utcp.close?.();
  }
});

test('hideUtcpSecrets keeps the API key out of the logs of a failed call', async () => {
  const secret = 'SECRET-KEY-0123456789';
  const script = `
    import { hideUtcpSecrets } from ${JSON.stringify(new URL('../../examples/typescript/hide-secrets.mjs', import.meta.url).href)};
    import { UtcpClient } from '@utcp/sdk';
    import '@utcp/http';
    import '@utcp/file';
    hideUtcpSecrets([${JSON.stringify(secret)}]);
    const client = await UtcpClient.create(${JSON.stringify(ROOT)}, {
      variables: { konnect_API_KEY: ${JSON.stringify(secret)}, konnect_BASE_URL: ${JSON.stringify(baseUrl)} },
      manual_call_templates: [{ name: 'konnect', call_template_type: 'file', file_path: './konnect.utcp.json', allowed_communication_protocols: ['http'] }],
    });
    try { await client.callTool('konnect.get_payment', { payment_id: 'fail' }); }
    catch (error) { console.error('caught:', error); }
    await client.close();
  `;
  const child = await new Promise((done) => {
    const proc = spawn(process.execPath, ['--input-type=module', '-e', script], { cwd: ROOT });
    let out = '';
    proc.stdout.on('data', (d) => (out += d));
    proc.stderr.on('data', (d) => (out += d));
    proc.on('close', (code) => done({ code, out }));
  });
  assert.match(child.out, /401|HTTP/);
  assert.ok(!child.out.includes(secret), 'the API key was printed');
});

test('hideUtcpSecrets refuses to run without a secret to hide', async () => {
  const { hideUtcpSecrets } = await import('../../examples/typescript/hide-secrets.mjs');
  assert.throws(() => hideUtcpSecrets([undefined, '']), /secret/);
});

test('the TypeScript example never prints a quoted API key from .env', async () => {
  const { cpSync, mkdtempSync, writeFileSync } = await import('node:fs');
  const { tmpdir } = await import('node:os');
  const { join } = await import('node:path');
  const secret = 'SECRET-KEY-QUOTED-42';
  const dir = mkdtempSync(join(tmpdir(), 'konnect-utcp-'));
  cpSync(join(ROOT, 'konnect.utcp.json'), join(dir, 'konnect.utcp.json'));
  writeFileSync(join(dir, '.env'), `# test\nexport konnect_API_KEY="${secret}"\nkonnect_BASE_URL='${baseUrl}'\n`);
  const example = join(ROOT, 'examples', 'typescript', 'create-payment.mjs');
  const env = { ...process.env };
  delete env.konnect_API_KEY;
  delete env.konnect_BASE_URL;
  const run = await new Promise((done) => {
    const proc = spawn(process.execPath, [example, 'fail-wallet'], { cwd: dir, env });
    let out = '';
    proc.stdout.on('data', (d) => (out += d));
    proc.stderr.on('data', (d) => (out += d));
    proc.on('close', (code) => done({ code, out }));
  });
  assert.ok(requests.some((r) => r.key === secret), 'the example did not reach the fake Konnect with the key');
  assert.ok(!run.out.includes(secret), `the API key was printed:\n${run.out}`);
});
