<p align="center"><img src="assets/banner.png" alt="konnect-utcp" width="100%"></p>

# konnect-utcp

[![CI](https://github.com/NassimBenNsib/konnect-utcp/actions/workflows/ci.yml/badge.svg)](https://github.com/NassimBenNsib/konnect-utcp/actions/workflows/ci.yml)
![UTCP 1.x](https://img.shields.io/badge/UTCP-1.x-c2f915)
![License MIT](https://img.shields.io/badge/license-MIT-blue)

A [UTCP](https://www.utcp.io) manual for the [Konnect](https://konnect.network) payment API. AI agents can use it to create Konnect payment links and check payments, by calling the Konnect API directly with no server in between.

It is one file, [`konnect.utcp.json`](konnect.utcp.json), with two tools:

| Tool | Konnect call | What it does |
| --- | --- | --- |
| `create_payment` | `POST /payments/init-payment` | Creates a payment and returns the link to pay (`payUrl`) and its reference (`paymentRef`). |
| `get_payment` | `GET /payments/{payment_id}` | Reads a payment: its status, amount, amount paid so far, currency and receiving wallet. |

Each tool's inputs are described in JSON Schema, so the agent knows the field names, which fields are required, the currencies and the payment methods. The descriptions also tell it that amounts are in **minor units**: millimes for TND (10.500 TND = `10500`) and cents for EUR and USD.

> This is an unofficial community manual. It is not made or supported by Konnect.

## Set up

You need two values, which UTCP reads from your environment, a `.env` file or the client config. UTCP prefixes each variable with the manual's name, so for a manual named `konnect` they are:

| Variable | Value |
| --- | --- |
| `konnect_API_KEY` | Your Konnect API key, from the Konnect dashboard ([sandbox](https://dashboard.sandbox.konnect.network) or [production](https://dashboard.konnect.network)). |
| `konnect_BASE_URL` | `https://api.sandbox.konnect.network/api/v2` for tests, or `https://api.konnect.network/api/v2` for real payments. |

Copy [`.env.example`](.env.example) to `.env` and fill in the key. If you register the manual under another name, change the prefix to match: for example, `pay_API_KEY` for a manual named `pay`.

### Python

```sh
pip install utcp utcp-http utcp-file
```

```python
from utcp.utcp_client import UtcpClient

client = await UtcpClient.create(config={
    "load_variables_from": [{"variable_loader_type": "dotenv", "env_file_path": ".env"}],
    "manual_call_templates": [{
        "name": "konnect",
        "call_template_type": "file",
        "file_path": "./konnect.utcp.json",
        "allowed_communication_protocols": ["http"],
    }],
})

created = await client.call_tool("konnect.create_payment", {
    "payment": {"receiverWalletId": "YOUR_WALLET_ID", "token": "TND", "amount": 10500},
})
print(created["payUrl"])
```

The same config is in [`examples/python/utcp_config.json`](examples/python/utcp_config.json), and a full run is in [`examples/python/create_payment.py`](examples/python/create_payment.py).

### TypeScript

```sh
npm install @utcp/sdk @utcp/http @utcp/file @utcp/dotenv-loader
```

See [`examples/typescript/create-payment.mjs`](examples/typescript/create-payment.mjs). The config is the same as in Python.

### Two settings that are easy to miss

- **`allowed_communication_protocols: ["http"]`.** Since UTCP 1.1, a manual loaded from a file may only call tools of the same protocol unless you allow others. Without this line, the client loads **no tools** and only logs a warning.
- **`call_template_type: "file"`** needs the `utcp-file` (Python) or `@utcp/file` (TypeScript) package. The older `text` type no longer takes a `file_path`.

## Try it in the sandbox

With `konnect_BASE_URL` set to the sandbox, open the `payUrl` and pay with a Konnect test card:

| Card | Number | Expiry | CVC | Result |
| --- | --- | --- | --- | --- |
| Visa | 4509 2111 1111 1119 | 12/26 | 748 | Succeeds |
| MasterCard | 5440 2127 1111 1110 | 12/26 | 665 | Succeeds |
| MasterCard | 5471 2511 1111 1116 | 11/23 | 858 | Fails |

From Konnect's [environments page](https://docs.konnect.network/docs/en/overview/environments). If an expiry date has passed, check that page for new cards.

## Security: read this before giving it to an agent

A UTCP manual tells the agent how to call the API, and then **the agent fills in the whole request**. Nothing in the manual can fix values the way a server can:

- **The receiving wallet is chosen by the agent.** An agent that a customer message has manipulated could create a payment link that pays **someone else's wallet**, and send it to your customer.
- **The webhook URL is chosen by the agent.** Konnect calls it and sends the payer back to it.
- **`get_payment` is not limited to your wallet.** Konnect returns any payment by its reference. Check `receiverWallet` before you treat a payment as yours.

Use this manual with agents and inputs you trust: your own scripts, internal tools, or a back office. When the agent reads text from customers or anyone else, use [konnect-mcp-server](https://github.com/NassimBenNsib/konnect-mcp-server) instead. It fixes the wallet and the webhook in its own settings, and it marks whether a payment went to your wallet.

Your API key stays out of the agent's hands: UTCP adds it to each request from the variable, and it never appears in the tool inputs.

## What it does not do

Only what Konnect's public API documents: create a payment and read it. There are no refunds, transfers or wallet operations. Konnect's deprecated `successUrl`, `failUrl` and `silentWebhook` fields are left out on purpose, and the schema rejects them.

## Development

The tests load the manual with the real UTCP clients and call a fake Konnect API on `127.0.0.1`. They check the method, path, `x-api-key` header and body of each request, and the error reporting. They need no Konnect account and no network.

```sh
python -m pip install -r requirements-dev.txt
python -m pytest          # Python client
npm install && npm test   # TypeScript client
```

## License

[MIT](LICENSE.md). Konnect is a trademark of its owner. Its name and logo are used here only to say what this manual works with.
