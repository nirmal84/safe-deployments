---
name: appconfig-rollback-investigator
description: >
  Investigation and rollback procedures for incidents correlated with an AWS AppConfig
  deployment. Activate when: a CloudWatch alarm fires within 30 minutes of a recent
  AppConfig deployment, or when an operator asks to inspect or roll back config.
---

# AppConfig rollback investigator

## Investigation phases

### Phase 1 — correlate incident to a config change

1. Call `list_deployments` for the affected application and environment.
   Pass `max_items=10` to see the last 10 deployments.
2. Find any deployment within 30 minutes before the alarm fired.
3. If found: call `get_deployment` for that `deployment_number`.
4. Call `get_config_version` for both current and previous version numbers.
5. Compare the two JSON objects. Identify what changed.
6. Assess correlation:
   - **HIGH** if the changed flag matches the failing code path
   - **MEDIUM** if timing matches but content is indirect
   - **LOW** otherwise

### Phase 2 — propose rollback (do not execute without operator confirmation)

Present to operator:
- Suspected deployment number and timestamp
- Exact diff: what value changed and from what to what
- Rollback target: previous version number and its content
- Estimated recovery time: agents pick up new config within 45 seconds

**ALWAYS wait for explicit operator confirmation before Phase 3.**

### Phase 3 — execute rollback (after operator confirms)

1. If deployment is still in progress: call `stop_deployment` first.
   Verify state is `ROLLED_BACK` before proceeding.
2. Call `start_deployment` with `configuration_version` set to the previous
   known-good version number.
   Always set description to: `Rollback: reverting deployment #N due to <alarm name>`
3. Wait 60 seconds then check CloudWatch alarm state.
4. Confirm new deployment is in `COMPLETE` state.
5. Report resolution to operator.

## AppConfig resource IDs for this application

> **Note:** These IDs are populated after CDK deployment. Run:
> ```bash
> aws cloudformation describe-stacks --stack-name SafeDeploymentsStack \
>   --query 'Stacks[0].Outputs' --output table
> ```

- `application_id`: *(from CDK output: AppConfigApplicationId)*
- `environment_id`: *(from CDK output: AppConfigEnvironmentId)*
- `profile_id`: *(from CDK output: AppConfigProfileId)*
- `deployment_strategy_id`: *(from CDK output: DeploymentStrategyId)*
