"""
Post-CDK setup: Create AgentCore Gateway and Gateway Target.

Run after CDK deploy and MCP server deployment to AgentCore Runtime.

Usage:
  export DISCOVERY_URL=<from CDK output: CognitoDiscoveryUrl>
  export CLIENT_ID=<from CDK output: CognitoClientId>
  export RUNTIME_ARN=<from agentcore deploy output>
  python infra/setup_gateway.py
"""
import json
import os
import sys

import boto3

REGION = os.environ.get('AWS_REGION', 'ap-southeast-2')
DISCOVERY_URL = os.environ['DISCOVERY_URL']
CLIENT_ID = os.environ['CLIENT_ID']
RUNTIME_ARN = os.environ['RUNTIME_ARN']

gw = boto3.client('bedrock-agentcore-control', region_name=REGION)

# Tool schema for all 5 MCP tools
TOOL_SCHEMA = [
    {
        'name': 'list_deployments',
        'description': 'List recent AppConfig deployments for an environment, newest first.',
        'inputSchema': {
            'type': 'object',
            'properties': {
                'application_id': {'type': 'string', 'description': 'AppConfig application ID'},
                'environment_id': {'type': 'string', 'description': 'AppConfig environment ID'},
                'max_items': {'type': 'integer', 'default': 5, 'description': 'Max deployments to return'},
            },
            'required': ['application_id', 'environment_id'],
        },
    },
    {
        'name': 'get_deployment',
        'description': 'Get full details of a specific deployment including config version, state and timestamps.',
        'inputSchema': {
            'type': 'object',
            'properties': {
                'application_id': {'type': 'string', 'description': 'AppConfig application ID'},
                'environment_id': {'type': 'string', 'description': 'AppConfig environment ID'},
                'deployment_number': {'type': 'integer', 'description': 'Deployment number to inspect'},
            },
            'required': ['application_id', 'environment_id', 'deployment_number'],
        },
    },
    {
        'name': 'get_config_version',
        'description': 'Get the raw JSON content of a hosted config version. Compare two versions to understand what changed.',
        'inputSchema': {
            'type': 'object',
            'properties': {
                'application_id': {'type': 'string', 'description': 'AppConfig application ID'},
                'profile_id': {'type': 'string', 'description': 'AppConfig configuration profile ID'},
                'version_number': {'type': 'integer', 'description': 'Config version number'},
            },
            'required': ['application_id', 'profile_id', 'version_number'],
        },
    },
    {
        'name': 'start_deployment',
        'description': 'Deploy a config version to an environment. For rollback: set configuration_version to the last known-good version.',
        'inputSchema': {
            'type': 'object',
            'properties': {
                'application_id': {'type': 'string', 'description': 'AppConfig application ID'},
                'environment_id': {'type': 'string', 'description': 'AppConfig environment ID'},
                'configuration_profile_id': {'type': 'string', 'description': 'AppConfig configuration profile ID'},
                'configuration_version': {'type': 'integer', 'description': 'Config version to deploy'},
                'deployment_strategy_id': {'type': 'string', 'description': 'Deployment strategy ID'},
                'description': {'type': 'string', 'default': '', 'description': 'Deployment description'},
            },
            'required': ['application_id', 'environment_id', 'configuration_profile_id', 'configuration_version', 'deployment_strategy_id'],
        },
    },
    {
        'name': 'stop_deployment',
        'description': 'Stop an in-progress deployment. Use when a bad deployment is still rolling out.',
        'inputSchema': {
            'type': 'object',
            'properties': {
                'application_id': {'type': 'string', 'description': 'AppConfig application ID'},
                'environment_id': {'type': 'string', 'description': 'AppConfig environment ID'},
                'deployment_number': {'type': 'integer', 'description': 'Deployment number to stop'},
            },
            'required': ['application_id', 'environment_id', 'deployment_number'],
        },
    },
]


def main():
    print('Creating AgentCore Gateway ...')
    gw_response = gw.create_gateway(
        name='shopeasy-appconfig-gateway',
        description='MCP gateway for AppConfig rollback tools — Cognito M2M auth',
        protocolType='MCP',
        authorizerConfiguration={
            'customJWTAuthorizer': {
                'discoveryUrl': DISCOVERY_URL,
                'allowedClients': [CLIENT_ID],
            }
        },
    )
    gateway_id = gw_response['gatewayId']
    gateway_url = gw_response['gatewayUrl']
    print(f'  Gateway ID:  {gateway_id}')
    print(f'  Gateway URL: {gateway_url}')

    print('\nCreating Gateway Target (Method 2 — schema upfront) ...')
    gw.create_gateway_target(
        gatewayIdentifier=gateway_id,
        name='appconfig-rollback-runtime',
        description='FastMCP server on AgentCore Runtime',
        targetConfiguration={
            'mcpServer': {
                'serverEndpointConfig': {
                    'httpEndpoint': {
                        'url': f'https://bedrock-agentcore.{REGION}.amazonaws.com/runtimes/{RUNTIME_ARN}/invocations'
                    }
                },
                'toolSchema': {
                    'toolSpecList': TOOL_SCHEMA,
                },
            }
        },
        credentialProviderConfigurations=[
            {
                'credentialProviderType': 'GATEWAY_IAM_ROLE',
            }
        ],
    )
    print('  Target created — status should be Ready immediately.\n')

    print('=== Gateway Setup Complete ===')
    print(f'Gateway URL (for DevOps Agent MCP registration): {gateway_url}')
    print(f'\nNext steps:')
    print(f'  1. Register this URL as an MCP server in DevOps Agent')
    print(f'  2. Allowlist the 5 tools in the Agent Space')
    print(f'  3. Upload devops-agent/SKILL.md to the Agent Space')


if __name__ == '__main__':
    main()
