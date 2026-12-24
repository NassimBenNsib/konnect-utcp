"""Create a Konnect sandbox payment through the UTCP manual, then read it back.

    pip install utcp utcp-http utcp-file
    cp .env.example .env        # then fill in konnect_API_KEY
    python examples/python/create_payment.py <your-wallet-id>

Run it from the repository root, where konnect.utcp.json and .env are.
"""

import asyncio
import sys

from utcp.utcp_client import UtcpClient


async def main(wallet_id: str) -> None:
    client = await UtcpClient.create(config='examples/python/utcp_config.json')
    try:
        created = await client.call_tool('konnect.create_payment', {
            'payment': {
                'receiverWalletId': wallet_id,
                'token': 'TND',
                'amount': 10500,  # 10.500 TND, in millimes
                'description': 'UTCP test payment',
                'orderId': 'utcp-test-1',
            },
        })
        print('Pay here:', created['payUrl'])

        payment = await client.call_tool('konnect.get_payment', {'payment_id': created['paymentRef']})
        print('Status:', payment['payment']['status'])
    finally:
        await client.close()


if __name__ == '__main__':
    if len(sys.argv) != 2:
        sys.exit('usage: python examples/python/create_payment.py <your-wallet-id>')
    asyncio.run(main(sys.argv[1]))
