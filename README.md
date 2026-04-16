# Safe Deployments — AppConfig Rollback via AWS DevOps Agent

End-to-end demo: AWS DevOps Agent detects a production incident, investigates via MCP tools
on AgentCore Gateway, and rolls back an AWS AppConfig deployment — all without a code deploy.

## Scenario

**ShopEasy** is a minimal e-commerce app whose checkout flow is controlled by an AppConfig feature flag.
When an operator flips `new_checkout_flow_enabled` to `true`, the buggy new checkout path causes an 80%
error rate. CloudWatch fires an alarm. DevOps Agent picks it up, calls the MCP tools to inspect the
config diff, proposes a rollback, and (after operator approval) executes it. The alarm clears within 90 seconds.

## Architecture

```
CloudWatch Alarm ──> DevOps Agent ──> Cognito (M2M JWT)
                         │
                         ▼
                   AgentCore Gateway ──> FastMCP Server (AgentCore Runtime)
                                              │
                                              ▼
                                        AWS AppConfig ──> ShopEasy (ECS Fargate)
```

| Layer        | Component              | Role                                          |
|-------------|------------------------|-----------------------------------------------|
| Config      | AWS AppConfig          | Feature flags served via Agent sidecar         |
| App         | ShopEasy (Flask/ECS)   | Checkout endpoint controlled by feature flag   |
| Observability | CloudWatch           | Error rate alarm triggers investigation        |
| MCP Server  | FastMCP (Python)       | 5 AppConfig tools on AgentCore Runtime         |
| Gateway     | AgentCore Gateway      | HTTPS MCP endpoint with Cognito JWT auth       |
| Auth        | Cognito M2M            | Client credentials grant for DevOps Agent      |
| Agent       | AWS DevOps Agent       | Investigates alarm, proposes and executes rollback |

## Quick Start — One-Click Deploy

### Prerequisites
- AWS CLI configured with appropriate permissions
- Node.js 18+ and npm
- AWS CDK CLI (`npm install -g aws-cdk`)
- Docker (for building the ShopEasy container)
- Python 3.12+ (for MCP server and tests)

### Step 1: Deploy Infrastructure

```bash
# Install dependencies
npm install

# Bootstrap CDK (first time only)
npx cdk bootstrap

# Deploy everything
npx cdk deploy --require-approval never
```

This creates: AppConfig (app, environment, profile, versions, strategy), Cognito (user pool,
domain, resource server, client), CloudWatch (alarm, dashboard), IAM roles, VPC, and ECS Fargate
service with AppConfig Agent sidecar.

Note the stack outputs — you'll need them for subsequent steps.

### Step 2: Deploy MCP Server to AgentCore Runtime

```bash
cd mcp-server
pip install -r requirements.txt
agentcore configure --entrypoint server.py --requirements-file requirements.txt \
  --protocol MCP --name appconfig-rollback-mcp --non-interactive
agentcore deploy
# Note the Runtime ARN from the output
cd ..
```

### Step 3: Create AgentCore Gateway

```bash
export DISCOVERY_URL=<CognitoDiscoveryUrl from CDK output>
export CLIENT_ID=<CognitoClientId from CDK output>
export RUNTIME_ARN=<from agentcore deploy output>
python infra/setup_gateway.py
```

### Step 4: Register in DevOps Agent

1. Open the DevOps Agent console
2. Navigate to **Capability Providers > MCP Servers**
3. Register the Gateway URL with OAuth Client Credentials:
   - **Client ID**: `<CognitoClientId from CDK output>`
   - **Client Secret**: retrieve with `aws cognito-idp describe-user-pool-client`
   - **Exchange URL**: `<CognitoTokenUrl from CDK output>`
   - **Scope**: `shopeasy-gateway/read shopeasy-gateway/write`
4. Allowlist the 5 tools in your Agent Space
5. Upload `devops-agent/SKILL.md` as a skill (type: Incident RCA + Incident Mitigation)

### Step 5: Run the Demo

```bash
# Set environment variables from CDK outputs
export APP_ID=<AppConfigApplicationId>
export ENV_ID=<AppConfigEnvironmentId>
export PROFILE_ID=<AppConfigProfileId>
export STRATEGY_ID=<DeploymentStrategyId>
export SHOPEASY_URL=<ShopEasyServiceUrl>

# Simulate the incident
python tests/simulate_incident.py
```

Watch the DevOps Agent investigate the alarm, identify the bad config change, propose a rollback,
and execute it after your approval.

## Project Structure

```
safe-deployments/
├── infra/                          # CDK infrastructure + setup scripts
│   ├── app.ts                      # CDK app entry point
│   ├── safe-deployments-stack.ts   # Main CDK stack
│   ├── setup_gateway.py            # Post-deploy: AgentCore Gateway creation
│   └── iam_policy.json             # Reference IAM policy for MCP server
├── mcp-server/                     # FastMCP server (5 AppConfig tools)
│   ├── server.py
│   ├── requirements.txt
│   └── agentcore/agentcore.json
├── shopeasy/                       # Flask app (feature-flag checkout)
│   ├── app.py
│   ├── requirements.txt
│   └── Dockerfile
├── devops-agent/                   # DevOps Agent skill
│   └── SKILL.md
├── tests/                          # Smoke tests + incident simulation
│   ├── test_mcp_tools.py
│   └── simulate_incident.py
├── .kiro/                          # Kiro IDE project files
│   ├── specs/                      # Product specs and tasks
│   ├── design/                     # Architecture design docs
│   └── steering/                   # Project steering config
├── cdk.json                        # CDK configuration
├── tsconfig.json                   # TypeScript config
└── package.json                    # Node.js dependencies
```

## MCP Tools

| Tool | Purpose |
|------|---------|
| `list_deployments` | Find recent config changes during investigation |
| `get_deployment` | Inspect deployment details (version, state, timestamps) |
| `get_config_version` | Read raw config JSON to diff versions |
| `start_deployment` | Deploy a config version (rollback = deploy previous version) |
| `stop_deployment` | Halt an in-progress bad deployment |

## Known Issues

| Issue | Fix |
|-------|-----|
| `insufficient scope` error | Verify scope format is `identifier/scopeName`, not URL-based |
| Gateway stuck in "Needs Auth" | Use Method 2 (schema upfront) — see `setup_gateway.py` |
| RFC 8707 `resource` param rejected | Set `OAUTH_ENABLE_RFC8707=false` in MCP client env |
| AgentCore Runtime cold start (10-15s) | Acceptable for incident response; use ECS for sub-second |

## Cleanup

```bash
npx cdk destroy
```

This removes all AWS resources created by the stack.
