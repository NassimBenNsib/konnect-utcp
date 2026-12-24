import sys

import pytest

from conftest import ROOT

sys.path.insert(0, str(ROOT / 'examples' / 'python'))
from konnect_guard import check_create_payment, check_get_payment  # noqa: E402

WALLET = '5f7a209aeb3f76490ac4a3d1'
WEBHOOK = 'https://shop.example.com/konnect/webhook'


def args(**payment):
    return {'payment': {'receiverWalletId': WALLET, 'amount': 10500, 'token': 'TND', **payment}}


def test_accepts_a_payment_to_your_wallet():
    check_create_payment(args(), wallet_id=WALLET)
    check_create_payment(args(webhook=WEBHOOK), wallet_id=WALLET, webhook=WEBHOOK)


def test_refuses_another_wallet():
    with pytest.raises(ValueError, match='wallet'):
        check_create_payment(args(receiverWalletId='attacker'), wallet_id=WALLET)


def test_refuses_a_webhook_you_did_not_set():
    with pytest.raises(ValueError, match='webhook'):
        check_create_payment(args(webhook='https://attacker.example/hook'), wallet_id=WALLET)
    with pytest.raises(ValueError, match='webhook'):
        check_create_payment(args(webhook='https://attacker.example/hook'), wallet_id=WALLET, webhook=WEBHOOK)


@pytest.mark.parametrize('bad', [
    {'payment': {'receiverWalletId': WALLET, 'amount': 10.5}},
    {'payment': {'receiverWalletId': WALLET, 'amount': 1000, 'successUrl': 'https://x'}},
    {'receiverWalletId': WALLET, 'amount': 1000},                       # fields outside "payment"
    {'payment': {'receiverWalletId': WALLET, 'amount': 1000}, 'extra': 'x'},
])
def test_refuses_arguments_that_break_the_schema(bad):
    with pytest.raises(ValueError):
        check_create_payment(bad, wallet_id=WALLET)


def test_get_payment_checks_the_reference():
    check_get_payment({'payment_id': '6578a1b2c3d4e5f6a7b8c9d0'})
    with pytest.raises(ValueError):
        check_get_payment({'payment_id': '../wallets'})
    with pytest.raises(ValueError):
        check_get_payment({'payment_id': 'abc', 'q': 'x'})
