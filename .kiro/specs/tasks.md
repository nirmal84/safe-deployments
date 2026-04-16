# Implementation Tasks

## Phase 1: Infrastructure (CDK)
- [x] CDK stack with AppConfig (application, environment, profile, versions, strategy)
- [x] Cognito user pool, domain, resource server, app client
- [x] CloudWatch alarm and dashboard
- [x] IAM execution role for MCP server
- [x] VPC + ECS Fargate for ShopEasy with AppConfig Agent sidecar

## Phase 2: MCP Server
- [x] FastMCP server with 5 AppConfig tools
- [x] AgentCore Runtime deployment config
- [ ] Deploy to AgentCore Runtime (manual: `agentcore configure && agentcore deploy`)

## Phase 3: Gateway Setup
- [x] Gateway creation script with Cognito JWT auth
- [x] Gateway Target creation with tool schema (Method 2)
- [ ] Execute gateway setup after CDK deploy

## Phase 4: DevOps Agent
- [x] SKILL.md with investigation workflow
- [ ] Register MCP server in DevOps Agent console
- [ ] Allowlist 5 tools in Agent Space
- [ ] Upload SKILL.md to Agent Space

## Phase 5: Validation
- [x] MCP tool smoke tests
- [x] Incident simulation script
- [ ] End-to-end run: alarm → investigation → rollback → resolution
