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

Copy [`.env.example`](.env.example) to `.env` and fill in the key.

If you register the manual under another name, the prefix changes. UTCP turns every character that is not a letter, digit or `_` into `_`, doubles each `_`, then adds one `_`. So `pay` gives `pay_API_KEY`, and `konnect_prod` or `konnect-prod` gives `konnect__prod_API_KEY`.

UTCP also substitutes `$NAME` and `${NAME}` inside config values, and the Python `.env` loader expands `${NAME}` in `.env` values. If your key contains a `$`, set it as an environment variable rather than in the config or `.env`.

### Python

```sh
pip install utcp utcp-http utcp-file
```

```python
import asyncio

from utcp.utcp_client import UtcpClient


async def main():
    client = await UtcpClient.create(config={
        "load_variables_from": [{"variable_loader_type": "dotenv", "env_file_path": ".env"}],
        "manual_call_templates": [{
            "name": "konnect",
            "call_template_type": "file",
            "file_path": "./konnect.utcp.json",
            "allowed_communication_protocols": ["http"],
        }],
    })
    try:
        created = await client.call_tool("konnect.create_payment", {
            "payment": {"receiverWalletId": "YOUR_WALLET_ID", "token": "TND", "amount": 10500},
        })
        print(created["payUrl"])
    finally:
        await client.close()


asyncio.run(main())
```

Relative paths are read from the folder you run the program in. You can also load the manual straight from GitHub instead of a local file:

```python
{"name": "konnect", "call_template_type": "http", "http_method": "GET",
 "url": "https://raw.githubusercontent.com/NassimBenNsib/konnect-utcp/main/konnect.utcp.json",
 "allowed_communication_protocols": ["http"]}
```

Pin a commit instead of `main` in the URL if you don't want later changes to reach your agent unreviewed.

The same config is in [`examples/python/utcp_config.json`](examples/python/utcp_config.json), and a full run is in [`examples/python/create_payment.py`](examples/python/create_payment.py).

### TypeScript

```sh
npm install @utcp/sdk @utcp/http @utcp/file
```

See [`examples/typescript/create-payment.mjs`](examples/typescript/create-payment.mjs). The manual config is the same as in Python, and `UtcpClient.create(process.cwd(), config)` takes the folder that relative paths start from. The example reads `.env` with Node's own `process.loadEnvFile` (Node 22 or later), and the client then takes the key from `process.env`. That way the key it hides from the console is exactly the key it sends.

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

A UTCP manual tells the agent how to call the API, and then **the agent fills in the whole request**. Nothing in the manual can fix values, and **neither UTCP client checks the arguments against the manual's schema**: whatever the agent sends goes to Konnect.

- **The receiving wallet is chosen by the agent.** An agent that a customer message has manipulated could create a payment link that pays **someone else's wallet**, and send it to your customer.
- **The webhook URL is chosen by the agent.** Konnect calls it and sends the payer back to it.
- **`get_payment` is not limited to your wallet.** Konnect returns any payment by its reference. Check `receiverWallet` before you treat a payment as yours.
- **Arguments outside `payment` become query parameters.** If an agent puts the payment fields at the top level, they end up in the URL, and from there in logs.

So check every call on your side before the client sends it. [`examples/python/konnect_guard.py`](examples/python/konnect_guard.py) does this. It validates the arguments against `konnect.utcp.json` and refuses any wallet or webhook that is not yours:

```python
from konnect_guard import check_create_payment

check_create_payment(args, wallet_id="YOUR_WALLET_ID", webhook="https://you.example/konnect/webhook")
await client.call_tool("konnect.create_payment", args)
```

The TypeScript example does the same wallet check before `callTool`. When the agent reads text from customers or anyone else, prefer [konnect-mcp-server](https://github.com/NassimBenNsib/konnect-mcp-server): it fixes the wallet and the webhook in its own settings, and it marks whether a payment went to your wallet.

### Keep the API key out of logs and out of the agent

UTCP adds the key to each request from the variable, so it never appears in the tool inputs. It can still leak through errors:

- **TypeScript:** `@utcp/http` logs every failed call with `console.error`, and what it prints includes the request headers, **`x-api-key` among them**. Call `hideUtcpSecrets([apiKey])` from [`examples/typescript/hide-secrets.mjs`](examples/typescript/hide-secrets.mjs) before you create the client, with the exact value the client will send (read it from the same place), or keep that process's console output out of your logs. It throws if it gets no key, rather than hiding nothing.
- **Python:** `str(error)` holds Konnect's answer and no key, but `repr(error)` holds the request headers, key included. Give the agent `str(error)` only, never `repr(error)` or the error object itself.
- **Both:** the error you hand the agent should be its message only. That is Konnect's answer, for example `401 … Invalid Api Key`.

## What it does not do

Only what Konnect's public API documents: create a payment and read it. There are no refunds, transfers or wallet operations. Konnect's deprecated `successUrl`, `failUrl` and `silentWebhook` fields are left out of the schema on purpose. The schema refuses them when you validate against it, as `konnect_guard.py` does.

## Development

The tests load the manual with the real UTCP clients and call a fake Konnect API on `127.0.0.1`. They check the method, path, `x-api-key` header and body of each request, and the error reporting. They need no Konnect account and no network.

```sh
python -m pip install -r requirements-dev.txt
python -m pytest          # Python client and the guard
npm ci && npm test        # TypeScript client
```

## License

[MIT](LICENSE.md). Konnect is a trademark of its owner. Its name and logo are used here only to say what this manual works with.
