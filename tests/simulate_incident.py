"""
Incident simulation script.
1. Creates config version 2 with flag ON (buggy checkout flow)
2. Deploys version 2
3. Generates traffic to trigger the CloudWatch alarm
4. DevOps Agent should detect the alarm, investigate, and propose rollback

Required env vars:
  APP_ID, ENV_ID, PROFILE_ID, STRATEGY_ID, SHOPEASY_URL
"""
import os
import sys
import time

import boto3
import requests

REGION = os.environ.get('AWS_REGION', 'ap-southeast-2')
APP_ID = os.environ['APP_ID']
ENV_ID = os.environ['ENV_ID']
PROFILE_ID = os.environ['PROFILE_ID']
STRATEGY_ID = os.environ['STRATEGY_ID']
SHOPEASY_URL = os.environ.get('SHOPEASY_URL', 'http://localhost:5000')

appconfig = boto3.client('appconfig', region_name=REGION)


def main():
    print('=== ShopEasy Incident Simulation ===\n')

    # Step 1: Create bad config version (flag ON)
    print('Step 1: Creating config version with new_checkout_flow_enabled=true ...')
    try:
        appconfig.create_hosted_configuration_version(
            ApplicationId=APP_ID,
            ConfigurationProfileId=PROFILE_ID,
            ContentType='application/json',
            Content=b'{"version":"1","flags":{"new_checkout_flow_enabled":{"name":"new_checkout_flow_enabled"}},"values":{"new_checkout_flow_enabled":{"enabled":true}}}',
            Description='Simulated incident: new_checkout_flow_enabled=true',
        )
        print('  -> Config version created.\n')
    except appconfig.exceptions.ConflictException:
        print('  -> Config version already exists, continuing.\n')

    # Step 2: Deploy the bad version
    print('Step 2: Deploying bad config version ...')
    appconfig.start_deployment(
        ApplicationId=APP_ID,
        EnvironmentId=ENV_ID,
        DeploymentStrategyId=STRATEGY_ID,
        ConfigurationProfileId=PROFILE_ID,
        ConfigurationVersion='2',
        Description='Simulated incident: enabling buggy new checkout flow',
    )
    print('  -> Deployment started. Waiting 10s for propagation ...\n')
    time.sleep(10)

    # Step 3: Generate checkout traffic to trigger alarm
    print('Step 3: Generating checkout traffic (90 requests over 90 seconds) ...')
    errors = 0
    successes = 0
    for i in range(90):
        try:
            r = requests.post(f'{SHOPEASY_URL}/checkout', timeout=5)
            if r.status_code == 500:
                errors += 1
            else:
                successes += 1
        except requests.RequestException as e:
            print(f'  Request {i+1} failed: {e}')
            errors += 1

        if (i + 1) % 10 == 0:
            print(f'  [{i+1}/90] Errors: {errors}, Successes: {successes}')
        time.sleep(1)

    print(f'\n  -> Traffic complete. Total errors: {errors}, successes: {successes}')
    print(f'  -> Error rate: {errors / 90 * 100:.1f}%\n')

    print('Step 4: CloudWatch alarm should fire within 2-4 minutes.')
    print('        Open DevOps Agent to watch the investigation and rollback flow.')
    print('\n=== Simulation complete ===')


if __name__ == '__main__':
    main()
