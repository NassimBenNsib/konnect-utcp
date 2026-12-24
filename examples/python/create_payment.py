"""Create a Konnect sandbox payment through the UTCP manual, then read it back.

    pip install utcp utcp-http utcp-file jsonschema
    cp .env.example .env        # then fill in konnect_API_KEY
    python examples/python/create_payment.py <your-wallet-id>

Run it from the repository root, where konnect.utcp.json and .env are.
"""

import asyncio
import sys
from pathlib import Path

from utcp.utcp_client import UtcpClient

sys.path.insert(0, str(Path(__file__).resolve().parent))
from konnect_guard import check_create_payment, check_get_payment  # noqa: E402


async def main(wallet_id: str) -> None:
    client = await UtcpClient.create(config='examples/python/utcp_config.json')
    try:
        args = {
            'payment': {
                'receiverWalletId': wallet_id,
                'token': 'TND',
                'amount': 10500,  # 10.500 TND, in millimes
                'description': 'UTCP test payment',
                'orderId': 'utcp-test-1',
            },
        }
        # When an agent fills in the arguments, this refuses another wallet or webhook.
        check_create_payment(args, wallet_id=wallet_id)
        created = await client.call_tool('konnect.create_payment', args)
        print('Pay here:', created['payUrl'])

        lookup = {'payment_id': created['paymentRef']}
        check_get_payment(lookup)
        payment = await client.call_tool('konnect.get_payment', lookup)
        print('Status:', payment['payment']['status'])
    except Exception as error:
        # Give an agent str(error) only: repr(error) holds the request headers and the API key.
        sys.exit(f'Konnect refused the call: {error}')
    finally:
        await client.close()


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit('usage: python examples/python/create_payment.py <your-wallet-id>')
    asyncio.run(main(sys.argv[1]))
