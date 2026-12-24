// Loads konnect.utcp.json with the TypeScript UTCP client and calls a fake Konnect API.
import assert from 'node:assert/strict';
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

    assert.deepEqual(requests, [
      { method: 'POST', url: '/api/v2/payments/init-payment', key: API_KEY, body: payment },
      { method: 'GET', url: '/api/v2/payments/abc', key: API_KEY, body: null },
    ]);
  } finally {
    await utcp.close?.();
  }
});
