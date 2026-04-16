#!/usr/bin/env node
import * as cdk from 'aws-cdk-lib';
import { SafeDeploymentsStack } from './safe-deployments-stack';

const app = new cdk.App();

new SafeDeploymentsStack(app, 'SafeDeploymentsStack', {
  env: {
    account: process.env.CDK_DEFAULT_ACCOUNT,
    region: process.env.CDK_DEFAULT_REGION || 'ap-southeast-2',
  },
  description: 'Safe Deployments Demo — AppConfig rollback via DevOps Agent + AgentCore Gateway + MCP',
});

app.synth();
