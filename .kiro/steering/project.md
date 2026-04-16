# Project Steering — Safe Deployments Demo

## Project Identity
- **Name**: safe-deployments (AppConfig Rollback via DevOps Agent)
- **Language**: TypeScript (CDK infra), Python (MCP server, Flask app, tests)
- **Framework**: AWS CDK v2, FastMCP, Flask
- **Target**: AWS (ap-southeast-2 default, configurable)

## Coding Conventions
- CDK: TypeScript strict mode, CfnOutput for all resource IDs
- Python: Type hints, docstrings on public functions
- Shell scripts: set -euo pipefail, explicit region flags
- Environment variables for all configurable values

## Architecture Principles
- Single CDK stack for one-click deploy
- Least-privilege IAM (read/write separation)
- Cognito M2M for agent-to-gateway auth
- IAM SigV4 for gateway-to-runtime auth
- Sidecar pattern for AppConfig Agent on ECS

## Testing Strategy
- `test_mcp_tools.py`: End-to-end MCP tool verification via Gateway
- `simulate_incident.py`: Full incident lifecycle simulation
- CDK synth validation before deploy

## Deployment
```bash
# One-click deploy
npx cdk deploy --require-approval never

# Post-deploy: deploy MCP server to AgentCore Runtime
cd mcp-server && agentcore configure && agentcore deploy

# Post-deploy: create Gateway + Target (see infra/setup_gateway.py)
python infra/setup_gateway.py

# Tear down
npx cdk destroy
```
