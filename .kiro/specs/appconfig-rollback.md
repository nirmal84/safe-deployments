# AppConfig Rollback via DevOps Agent — Product Spec

## Overview
A demonstration of AWS DevOps Agent using MCP tools hosted behind AgentCore Gateway to
detect, investigate, and roll back AWS AppConfig deployments during a simulated production incident.

## User Stories

### US-1: Feature Flag Controlled Checkout
**As a** platform operator,
**I want** the checkout flow behavior controlled by an AppConfig feature flag,
**so that** I can toggle features at runtime without code deployments.

#### Acceptance Criteria
- [ ] ShopEasy Flask app polls AppConfig Agent sidecar on localhost:2772
- [ ] `new_checkout_flow_enabled` flag controls checkout behavior
- [ ] Flag OFF = stable checkout (success), Flag ON = buggy checkout (80% error rate)
- [ ] App emits CloudWatch `CheckoutErrors` metric on every request

### US-2: Automated Incident Detection
**As a** DevOps engineer,
**I want** a CloudWatch alarm that fires when checkout errors exceed threshold,
**so that** the DevOps Agent can automatically begin investigation.

#### Acceptance Criteria
- [ ] CloudWatch alarm `shopeasy-checkout-error-rate` fires at > 5 errors in 2 evaluation periods
- [ ] DevOps Agent picks up the alarm within 2 minutes of firing
- [ ] Agent correlates alarm with recent AppConfig deployment via CloudTrail

### US-3: MCP-Powered Investigation
**As a** DevOps Agent,
**I want** MCP tools to inspect AppConfig deployments and config versions,
**so that** I can identify what changed and propose a rollback.

#### Acceptance Criteria
- [ ] 5 MCP tools available: list_deployments, get_deployment, get_config_version, start_deployment, stop_deployment
- [ ] Tools accessible via AgentCore Gateway with Cognito M2M JWT auth
- [ ] Agent can diff current vs previous config version to identify the change

### US-4: Safe Rollback with Operator Approval
**As a** DevOps Agent,
**I want** to propose a rollback and wait for operator confirmation before executing,
**so that** automated remediation has human oversight.

#### Acceptance Criteria
- [ ] Agent presents: suspected deployment, exact diff, rollback target, estimated recovery time
- [ ] Rollback only executes after explicit operator confirmation
- [ ] Rollback deploys previous known-good config version
- [ ] CloudWatch alarm returns to OK within 90 seconds of rollback

### US-5: One-Click CDK Deployment
**As a** developer,
**I want** to deploy the entire demo with a single `cdk deploy` command,
**so that** setup is repeatable and infrastructure-as-code.

#### Acceptance Criteria
- [ ] Single CDK stack provisions: AppConfig, Cognito, CloudWatch, IAM, VPC, ECS Fargate
- [ ] All resource IDs output as CloudFormation exports
- [ ] Stack deploys in < 10 minutes
- [ ] Stack can be torn down cleanly with `cdk destroy`

## Architecture
```
CloudWatch Alarm
       |
       v
DevOps Agent --> Cognito (M2M JWT) --> AgentCore Gateway --> FastMCP Server
       |                                                          |
       v                                                          v
  SKILL.md                                                   AWS AppConfig
  (investigation                                          (feature-flags profile)
   workflow)                                                      |
                                                                  v
                                                          ShopEasy Flask App
                                                          (ECS Fargate + ALB)
```

## Out of Scope
- Production-grade deployment strategies (canary, linear) — demo uses AllAtOnce
- Multi-region or multi-account setup
- Custom CloudWatch dashboards beyond basic error monitoring
- Persistent storage or database backing for ShopEasy
