"""
FastMCP server exposing 5 AWS AppConfig tools for incident investigation and rollback.
Deployed to AgentCore Runtime behind AgentCore Gateway with Cognito M2M auth.
"""
import boto3
import json
import os

from mcp.server.fastmcp import FastMCP

mcp = FastMCP('appconfig-rollback')
client = boto3.client('appconfig', region_name=os.environ.get('AWS_REGION', 'ap-southeast-2'))


@mcp.tool()
def list_deployments(application_id: str, environment_id: str, max_items: int = 5) -> dict:
    """List recent AppConfig deployments for an environment, newest first.
    Use this to find what changed recently when investigating an incident."""
    resp = client.list_deployments(
        ApplicationId=application_id,
        EnvironmentId=environment_id,
        MaxResults=max_items
    )
    return {'deployments': resp.get('Items', [])}


@mcp.tool()
def get_deployment(application_id: str, environment_id: str, deployment_number: int) -> dict:
    """Get full details of a specific deployment including config version, state and timestamps."""
    return client.get_deployment(
        ApplicationId=application_id,
        EnvironmentId=environment_id,
        DeploymentNumber=deployment_number
    )


@mcp.tool()
def get_config_version(application_id: str, profile_id: str, version_number: int) -> dict:
    """Get the raw JSON content of a hosted config version.
    Compare two versions to understand what changed between deployments."""
    resp = client.get_hosted_configuration_version(
        ApplicationId=application_id,
        ConfigurationProfileId=profile_id,
        VersionNumber=version_number
    )
    content = resp['Content'].read()
    try:
        parsed = json.loads(content)
    except Exception:
        parsed = content.decode('utf-8')
    return {'version': version_number, 'content': parsed}


@mcp.tool()
def start_deployment(
    application_id: str,
    environment_id: str,
    configuration_profile_id: str,
    configuration_version: int,
    deployment_strategy_id: str,
    description: str = ''
) -> dict:
    """Deploy a config version to an environment.
    For rollback: set configuration_version to the last known-good version number.
    Always include a description explaining why this deployment was triggered."""
    return client.start_deployment(
        ApplicationId=application_id,
        EnvironmentId=environment_id,
        DeploymentStrategyId=deployment_strategy_id,
        ConfigurationProfileId=configuration_profile_id,
        ConfigurationVersion=str(configuration_version),
        Description=description
    )


@mcp.tool()
def stop_deployment(application_id: str, environment_id: str, deployment_number: int) -> dict:
    """Stop an in-progress deployment.
    Use when a bad deployment is still rolling out and needs to be halted immediately."""
    return client.stop_deployment(
        ApplicationId=application_id,
        EnvironmentId=environment_id,
        DeploymentNumber=deployment_number
    )


if __name__ == '__main__':
    mcp.run(transport='streamable-http')
