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

const walletId = process.argv[2];
if (!walletId) {
  console.error('usage: node examples/typescript/create-payment.mjs <your-wallet-id>');
  process.exit(1);
}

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
  const created = await client.callTool('konnect.create_payment', {
    payment: {
      receiverWalletId: walletId,
      token: 'TND',
      amount: 10500, // 10.500 TND, in millimes
      description: 'UTCP test payment',
      orderId: 'utcp-test-1',
    },
  });
  console.log('Pay here:', created.payUrl);

  const payment = await client.callTool('konnect.get_payment', { payment_id: created.paymentRef });
  console.log('Status:', payment.payment.status);
} finally {
  await client.close();
}
