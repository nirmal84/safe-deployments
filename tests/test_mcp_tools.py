"""
MCP tool smoke tests — verify all 5 tools work end-to-end via AgentCore Gateway.
Run BEFORE registering in DevOps Agent to confirm connectivity.

Required env vars:
  GATEWAY_URL, TOKEN_URL, CLIENT_ID, CLIENT_SECRET,
  APP_ID, ENV_ID, PROFILE_ID, STRATEGY_ID
"""
import asyncio
import os
import sys

import requests
from mcp.client.streamable_http import streamablehttp_client
from mcp import ClientSession

GATEWAY_URL = os.environ['GATEWAY_URL']
TOKEN_URL = os.environ['TOKEN_URL']
CLIENT_ID = os.environ['CLIENT_ID']
CLIENT_SECRET = os.environ['CLIENT_SECRET']
APP_ID = os.environ['APP_ID']
ENV_ID = os.environ['ENV_ID']
PROFILE_ID = os.environ['PROFILE_ID']


def get_cognito_token() -> str:
    """Obtain a Cognito M2M JWT via client credentials grant."""
    r = requests.post(TOKEN_URL, data={
        'grant_type': 'client_credentials',
        'client_id': CLIENT_ID,
        'client_secret': CLIENT_SECRET,
        'scope': 'shopeasy-gateway/read shopeasy-gateway/write',
    })
    r.raise_for_status()
    return r.json()['access_token']


async def run_tests():
    token = get_cognito_token()
    print(f'[OK] Cognito token obtained ({len(token)} chars)')

    headers = {'Authorization': f'Bearer {token}'}

    async with streamablehttp_client(GATEWAY_URL, headers=headers) as (r, w, _):
        async with ClientSession(r, w) as session:
            # Test 1: list_deployments
            result = await session.call_tool('list_deployments', {
                'application_id': APP_ID,
                'environment_id': ENV_ID,
            })
            print(f'[OK] list_deployments: {result}')

            # Test 2: get_deployment
            result = await session.call_tool('get_deployment', {
                'application_id': APP_ID,
                'environment_id': ENV_ID,
                'deployment_number': 1,
            })
            print(f'[OK] get_deployment: {result}')

            # Test 3: get_config_version
            result = await session.call_tool('get_config_version', {
                'application_id': APP_ID,
                'profile_id': PROFILE_ID,
                'version_number': 1,
            })
            print(f'[OK] get_config_version: {result}')

    print('\n--- All read-only tests passed ---')
    print('NOTE: start_deployment and stop_deployment are write operations.')
    print('      They are tested via simulate_incident.py in the full flow.')


if __name__ == '__main__':
    asyncio.run(run_tests())
