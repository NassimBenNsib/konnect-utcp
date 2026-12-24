"""Check an agent's Konnect tool arguments before the UTCP client sends them.

UTCP clients do not validate tool arguments against the manual's schema, and a manual cannot fix
values. This guard does both on your side: it validates the arguments against konnect.utcp.json
and pins the receiving wallet and the webhook to your own.

    check_create_payment(args, wallet_id="YOUR_WALLET_ID", webhook="https://you/konnect/webhook")
    await client.call_tool("konnect.create_payment", args)

Needs: pip install jsonschema
"""

import json
from pathlib import Path

import jsonschema

MANUAL_PATH = Path(__file__).resolve().parents[2] / 'konnect.utcp.json'
_TOOLS = {tool['name']: tool for tool in json.loads(MANUAL_PATH.read_text(encoding='utf-8'))['tools']}


def _validate(tool_name, args):
    try:
        jsonschema.validate(args, _TOOLS[tool_name]['inputs'], format_checker=jsonschema.FormatChecker())
    except jsonschema.ValidationError as error:
        raise ValueError(f'Refused {tool_name}: {error.message}') from None


def check_create_payment(args, *, wallet_id, webhook=None):
    """Raise ValueError unless the arguments are valid and pay your wallet.

    :param dict args: The tool arguments, as the agent gave them.
    :param str wallet_id: Your Konnect wallet ID. The payment must go to it.
    :param str webhook: Your webhook URL, if you use one. Any other webhook is refused, and no
        webhook at all is allowed when this is left out.
    """
    _validate('create_payment', args)
    payment = args['payment']
    if payment['receiverWalletId'] != wallet_id:
        raise ValueError('Refused create_payment: the payment must go to your own wallet.')
    if 'webhook' in payment and payment['webhook'] != webhook:
        raise ValueError('Refused create_payment: only your own webhook URL is allowed.')


def check_get_payment(args):
    """Raise ValueError unless the arguments are a single valid payment reference."""
    _validate('get_payment', args)
