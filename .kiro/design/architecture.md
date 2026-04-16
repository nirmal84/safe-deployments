# Architecture Design — Safe Deployments Demo

## System Context

This demo shows how AWS DevOps Agent can autonomously investigate and remediate
a production incident caused by a bad AppConfig deployment, using MCP tools
accessed through AgentCore Gateway with Cognito M2M authentication.

## Component Architecture

### 1. Config Store — AWS AppConfig
- **Application**: `shopeasy`
- **Environment**: `production`
- **Profile**: `feature-flags` (type: `AWS.AppConfig.FeatureFlags`)
- **Versions**: v1 (flag OFF, safe), v2 (flag ON, buggy)
- **Strategy**: `AllAtOnce` (0 min duration, 100% growth)

### 2. Application — ShopEasy (Flask on ECS Fargate)
- Flask app with `/checkout` endpoint
- Polls AppConfig Agent sidecar on `localhost:2772`
- Emits `ShopEasy/CheckoutErrors` CloudWatch metric
- Deployed to ECS Fargate behind ALB
- AppConfig Agent runs as sidecar container

### 3. Observability — CloudWatch
- **Alarm**: `shopeasy-checkout-error-rate` — Sum > 5 over 2x 1-min periods
- **Dashboard**: `ShopEasy-Checkout-Health` — alarm widget + error graph

### 4. MCP Server — FastMCP on AgentCore Runtime
- 5 tools: `list_deployments`, `get_deployment`, `get_config_version`, `start_deployment`, `stop_deployment`
- Python + boto3, transport: `streamable-http`
- IAM SigV4 inbound auth (default for AgentCore Runtime)

### 5. API Gateway — AgentCore Gateway
- Protocol: MCP
- Inbound auth: Cognito JWT (custom JWT authorizer)
- Outbound auth: IAM (Gateway execution role → Runtime)
- Target: FastMCP Runtime endpoint

### 6. Authentication — Cognito M2M
- User Pool: `shopeasy-mcp-pool`
- Resource Server: `shopeasy-gateway` with scopes `read`, `write`
- App Client: `devops-agent-client` (client credentials grant)
- Scopes: `shopeasy-gateway/read shopeasy-gateway/write`

### 7. Agent — AWS DevOps Agent
- Skill: `appconfig-rollback-investigator`
- Triggers: CloudWatch alarm → investigation → rollback proposal → operator approval → execution
- MCP registration: Gateway URL + OAuth client credentials

## Auth Flow

```
DevOps Agent
    |
    | 1. POST /oauth2/token (client_credentials)
    v
  Cognito
    |
    | 2. JWT with scopes
    v
DevOps Agent
    |
    | 3. MCP call + Bearer JWT
    v
AgentCore Gateway
    |
    | 4. Validate JWT against Cognito discovery URL
    | 5. IAM SigV4 to Runtime
    v
FastMCP Server
    |
    | 6. boto3 → AppConfig API
    v
  AWS AppConfig
```

## CDK Stack Structure

Single stack `SafeDeploymentsStack` provisions all resources:
- AppConfig (application, environment, profile, versions, strategy, deployment)
- Cognito (user pool, domain, resource server, app client)
- CloudWatch (alarm, dashboard)
- IAM (MCP server execution role)
- VPC (2 AZs, 1 NAT gateway)
- ECS Fargate (cluster, task def with app + sidecar, ALB service)

## Key Design Decisions

| Decision | Rationale |
|----------|-----------|
| AllAtOnce deployment strategy | Demo simplicity — instant propagation |
| Single CDK stack | One-click deploy/destroy for demo purposes |
| Cognito M2M (not IAM) for Gateway auth | Demonstrates real-world pattern for cross-account agent access |
| Method 2 (schema upfront) for Gateway Target | Avoids browser OAuth consent flow, immediate Ready status |
| Flask (not Lambda) for ShopEasy | Demonstrates AppConfig Agent sidecar pattern on ECS |
| `OAUTH_ENABLE_RFC8707=false` | Cognito does not support RFC 8707 resource parameter |
