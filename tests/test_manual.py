import json
import re

import jsonschema
import pytest

from utcp.data.utcp_manual import UtcpManualSerializer
from utcp.exceptions import UtcpVariableNotFound
from utcp.utcp_client import UtcpClient

from conftest import API_KEY, MANUAL_PATH, PAYMENT_ID, ROOT, client_config

SANDBOX_URL = 'https://api.sandbox.konnect.network/api/v2'
PRODUCTION_URL = 'https://api.konnect.network/api/v2'


def manual():
    return json.loads(MANUAL_PATH.read_text(encoding='utf-8'))


def tool(name):
    return next(t for t in manual()['tools'] if t['name'] == name)


# --- The manual itself -------------------------------------------------------------------------

def test_manual_passes_utcp_validation():
    parsed = UtcpManualSerializer().validate_dict(manual())
    assert [t.name for t in parsed.tools] == ['create_payment', 'get_payment']


def test_every_tool_uses_the_api_key_header_and_the_base_url_variable():
    for t in manual()['tools']:
        template = t['tool_call_template']
        assert template['call_template_type'] == 'http'
        assert template['url'].startswith('${BASE_URL}/payments/')
        assert template['auth'] == {
            'auth_type': 'api_key',
            'api_key': '${API_KEY}',
            'var_name': 'x-api-key',
            'location': 'header',
        }


def test_input_schemas_are_valid_json_schema():
    for t in manual()['tools']:
        jsonschema.Draft202012Validator.check_schema(t['inputs'])
        jsonschema.Draft202012Validator.check_schema(t['outputs'])


def payment_schema():
    return tool('create_payment')['inputs']['properties']['payment']


def test_create_payment_accepts_a_full_request():
    jsonschema.validate({'payment': {
        'receiverWalletId': '5f7a209aeb3f76490ac4a3d1',
        'token': 'TND',
        'amount': 10500,
        'type': 'immediate',
        'description': 'Order 42',
        'acceptedPaymentMethods': ['wallet', 'bank_card', 'e-DINAR'],
        'lifespan': 10,
        'checkoutForm': True,
        'addPaymentFeesToAmount': False,
        'firstName': 'Amira',
        'lastName': 'Ben Ali',
        'phoneNumber': '+21622000000',
        'email': 'amira@example.com',
        'orderId': '42',
        'webhook': 'https://shop.example.com/konnect/webhook',
        'theme': 'dark',
    }}, tool('create_payment')['inputs'])


@pytest.mark.parametrize('payment', [
    {'amount': 1000},                                                        # no wallet
    {'receiverWalletId': 'w', 'amount': 0},                                  # nothing to pay
    {'receiverWalletId': 'w', 'amount': 10.5},                               # not minor units
    {'receiverWalletId': 'w', 'amount': 1000, 'token': 'GBP'},               # unsupported currency
    {'receiverWalletId': 'w', 'amount': 1000, 'acceptedPaymentMethods': ['cash']},
    {'receiverWalletId': 'w', 'amount': 1000, 'theme': 'blue'},
    {'receiverWalletId': 'w', 'amount': 1000, 'webhook': 'ftp://example.com'},
    {'receiverWalletId': 'w', 'amount': 1000, 'webhook': 'http://example.com/hook'},  # https only
    {'receiverWalletId': 'w', 'amount': 1000, 'successUrl': 'https://x'},    # deprecated by Konnect
])
def test_create_payment_rejects_bad_requests(payment):
    with pytest.raises(jsonschema.ValidationError):
        jsonschema.validate({'payment': payment}, tool('create_payment')['inputs'])


def test_long_descriptions_are_allowed():
    jsonschema.validate({'payment': {'receiverWalletId': 'w', 'amount': 1000, 'description': 'x' * 1000}},
                        tool('create_payment')['inputs'])


def test_tool_descriptions_warn_the_agent():
    create = tool('create_payment')['description']
    assert 'inside "payment"' in create
    assert 'wallet' in create and 'webhook' in create


def test_get_payment_only_takes_a_payment_id():
    schema = tool('get_payment')['inputs']
    jsonschema.validate({'payment_id': PAYMENT_ID}, schema)
    for bad in ('', '../../wallets', 'a b', 'x' * 65):
        with pytest.raises(jsonschema.ValidationError):
            jsonschema.validate({'payment_id': bad}, schema)


def test_descriptions_explain_minor_units_and_sandbox():
    description = tool('create_payment')['description']
    assert 'millimes' in description and 'cents' in description
    assert 'payUrl' in description


def test_examples_point_at_the_sandbox():
    env = (ROOT / '.env.example').read_text(encoding='utf-8')
    assert f'konnect_BASE_URL={SANDBOX_URL}' in env
    assert re.search(r'^konnect_API_KEY=$', env, re.M)
    readme = (ROOT / 'README.md').read_text(encoding='utf-8')
    assert SANDBOX_URL in readme and PRODUCTION_URL in readme


# --- Through a real UTCP client ----------------------------------------------------------------

async def test_client_finds_both_tools(client):
    tools = await client.search_tools('konnect payment', limit=10)
    assert {t.name for t in tools} == {'konnect.create_payment', 'konnect.get_payment'}


async def test_create_payment_posts_the_payment_with_the_api_key(client, konnect):
    konnect.answer('POST', '/api/v2/payments/init-payment', 200, {
        'payUrl': 'https://gateway.sandbox.konnect.network/pay?payment_ref=abc',
        'paymentRef': 'abc',
    })
    payment = {'receiverWalletId': 'wallet-1', 'token': 'TND', 'amount': 10500, 'orderId': '42'}

    result = await client.call_tool('konnect.create_payment', {'payment': payment})

    assert result == {
        'payUrl': 'https://gateway.sandbox.konnect.network/pay?payment_ref=abc',
        'paymentRef': 'abc',
    }
    [request] = konnect.requests
    assert request['method'] == 'POST'
    assert request['path'] == '/api/v2/payments/init-payment'
    assert request['headers']['x-api-key'] == API_KEY
    assert request['headers']['content-type'].startswith('application/json')
    assert request['body'] == payment


async def test_get_payment_reads_the_payment(client, konnect):
    konnect.answer('GET', f'/api/v2/payments/{PAYMENT_ID}', 200, {
        'payment': {'id': PAYMENT_ID, 'status': 'completed', 'amount': 10500, 'token': 'TND'},
    })

    result = await client.call_tool('konnect.get_payment', {'payment_id': PAYMENT_ID})

    assert result['payment']['status'] == 'completed'
    [request] = konnect.requests
    assert request['method'] == 'GET'
    assert request['path'] == f'/api/v2/payments/{PAYMENT_ID}'
    assert request['body'] is None


async def test_payment_id_cannot_leave_the_payments_path(client, konnect):
    with pytest.raises(Exception):
        await client.call_tool('konnect.get_payment', {'payment_id': '../wallets/me'})
    assert konnect.requests[0]['path'] == '/api/v2/payments/..%2Fwallets%2Fme'


async def test_konnect_error_message_reaches_the_agent(client, konnect):
    with pytest.raises(Exception) as error:
        await client.call_tool('konnect.get_payment', {'payment_id': 'unknown'})
    assert '404' in str(error.value)
    assert 'NOT_FOUND' in str(error.value)


async def test_wrong_api_key_is_reported_without_the_key(konnect):
    secret = 'SECRET-KEY-0123456789'
    utcp = await UtcpClient.create(config=client_config({
        'konnect_API_KEY': secret, 'konnect_BASE_URL': konnect.base_url,
    }))
    try:
        with pytest.raises(Exception) as error:
            await utcp.call_tool('konnect.get_payment', {'payment_id': PAYMENT_ID})
        assert '401' in str(error.value)
        # str() is safe to hand to an agent. repr() is not: it carries the request headers, which
        # is why the README says to give the agent str(error) only.
        assert secret not in str(error.value)
    finally:
        await utcp.close()


async def test_dollar_signs_in_arguments_are_sent_as_typed(client, konnect):
    konnect.answer('POST', '/api/v2/payments/init-payment', 200, {'payUrl': 'https://x', 'paymentRef': 'r'})
    payment = {'receiverWalletId': 'w', 'amount': 1000, 'description': '${API_KEY} $konnect_API_KEY'}
    await client.call_tool('konnect.create_payment', {'payment': payment})
    assert konnect.requests[0]['body']['description'] == '${API_KEY} $konnect_API_KEY'


async def test_missing_api_key_fails_before_any_request(konnect, monkeypatch):
    monkeypatch.delenv('konnect_API_KEY', raising=False)
    utcp = await UtcpClient.create(config=client_config({'konnect_BASE_URL': konnect.base_url}))
    try:
        with pytest.raises(UtcpVariableNotFound):
            await utcp.call_tool('konnect.get_payment', {'payment_id': PAYMENT_ID})
        assert konnect.requests == []
    finally:
        await utcp.close()


async def test_shipped_example_config_loads_the_manual(konnect, monkeypatch):
    config = json.loads((ROOT / 'examples' / 'python' / 'utcp_config.json').read_text(encoding='utf-8'))
    [template] = config['manual_call_templates']
    assert template['allowed_communication_protocols'] == ['http']
    template['file_path'] = str(MANUAL_PATH)
    config['load_variables_from'] = []
    config['variables'] = {'konnect_API_KEY': API_KEY, 'konnect_BASE_URL': konnect.base_url}
    utcp = await UtcpClient.create(config=config)
    try:
        tools = await utcp.search_tools('payment', limit=10)
        assert {t.name for t in tools} == {'konnect.create_payment', 'konnect.get_payment'}
    finally:
        await utcp.close()
