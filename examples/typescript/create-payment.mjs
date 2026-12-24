// Create a Konnect sandbox payment through the UTCP manual, then read it back.
//
//   npm install @utcp/sdk @utcp/http @utcp/file @utcp/dotenv-loader
//   cp .env.example .env        # then fill in konnect_API_KEY
//   node examples/typescript/create-payment.mjs <your-wallet-id>
//
// Run it from the repository root, where konnect.utcp.json and .env are.
import { UtcpClient } from '@utcp/sdk';
import '@utcp/http';
import '@utcp/file';
import '@utcp/dotenv-loader';
import { existsSync, readFileSync } from 'node:fs';

import { hideUtcpSecrets } from './hide-secrets.mjs';

const walletId = process.argv[2];
if (!walletId) {
  console.error('usage: node examples/typescript/create-payment.mjs <your-wallet-id>');
  process.exit(1);
}

// Keep the API key out of the console, where @utcp/http would print it on a failed call.
const env = !existsSync('.env') ? {} : Object.fromEntries(
  readFileSync('.env', 'utf8').split(/\r?\n/).map((line) => line.match(/^\s*([\w.-]+)\s*=\s*(.*)$/)).filter(Boolean).map((m) => [m[1], m[2].trim()]),
);
hideUtcpSecrets([env.konnect_API_KEY, process.env.konnect_API_KEY]);

const client = await UtcpClient.create(process.cwd(), {
  load_variables_from: [{ variable_loader_type: 'dotenv', env_file_path: './.env' }],
  manual_call_templates: [{
    name: 'konnect',
    call_template_type: 'file',
    file_path: './konnect.utcp.json',
    allowed_communication_protocols: ['http'],
  }],
});

try {
  const args = {
    payment: {
      receiverWalletId: walletId,
      token: 'TND',
      amount: 10500, // 10.500 TND, in millimes
      description: 'UTCP test payment',
      orderId: 'utcp-test-1',
    },
  };
  // When an agent fills in the arguments, check that the money goes to your wallet first.
  if (args.payment.receiverWalletId !== walletId || 'webhook' in args.payment) {
    throw new Error('Refused: the payment must go to your own wallet, with no other webhook.');
  }
  const created = await client.callTool('konnect.create_payment', args);
  console.log('Pay here:', created.payUrl);

  const payment = await client.callTool('konnect.get_payment', { payment_id: created.paymentRef });
  console.log('Status:', payment.payment.status);
} catch (error) {
  // Give an agent error.message only: it holds Konnect's answer and no request headers.
  console.error('Konnect refused the call:', error.message);
  process.exitCode = 1;
} finally {
  await client.close();
}
