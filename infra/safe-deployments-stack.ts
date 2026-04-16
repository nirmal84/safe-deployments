import * as cdk from 'aws-cdk-lib';
import * as appconfig from 'aws-cdk-lib/aws-appconfig';
import * as cognito from 'aws-cdk-lib/aws-cognito';
import * as cloudwatch from 'aws-cdk-lib/aws-cloudwatch';
import * as iam from 'aws-cdk-lib/aws-iam';
import * as ec2 from 'aws-cdk-lib/aws-ec2';
import * as ecs from 'aws-cdk-lib/aws-ecs';
import * as ecsPatterns from 'aws-cdk-lib/aws-ecs-patterns';
import * as ecr_assets from 'aws-cdk-lib/aws-ecr-assets';
import * as logs from 'aws-cdk-lib/aws-logs';
import { Construct } from 'constructs';
import * as path from 'path';

export class SafeDeploymentsStack extends cdk.Stack {
  constructor(scope: Construct, id: string, props?: cdk.StackProps) {
    super(scope, id, props);

    // ---------------------------------------------------------------
    // 1. AWS AppConfig — application, environment, profile, strategy
    // ---------------------------------------------------------------
    const appConfigApp = new appconfig.CfnApplication(this, 'ShopEasyApp', {
      name: 'shopeasy',
      description: 'ShopEasy e-commerce platform feature flags',
    });

    const appConfigEnv = new appconfig.CfnEnvironment(this, 'ProductionEnv', {
      applicationId: appConfigApp.ref,
      name: 'production',
      description: 'Production environment for ShopEasy',
    });

    const configProfile = new appconfig.CfnConfigurationProfile(this, 'FeatureFlagsProfile', {
      applicationId: appConfigApp.ref,
      name: 'feature-flags',
      locationUri: 'hosted',
      type: 'AWS.AppConfig.FeatureFlags',
      description: 'Feature flag configuration for ShopEasy checkout flow',
    });

    // Baseline config version — flag OFF (safe state)
    const baselineVersion = new appconfig.CfnHostedConfigurationVersion(this, 'BaselineConfig', {
      applicationId: appConfigApp.ref,
      configurationProfileId: configProfile.ref,
      contentType: 'application/json',
      content: JSON.stringify({
        version: '1',
        flags: {
          new_checkout_flow_enabled: {
            name: 'new_checkout_flow_enabled',
          },
        },
        values: {
          new_checkout_flow_enabled: {
            enabled: false,
          },
        },
      }),
      description: 'Baseline — new checkout flow disabled',
    });

    // Bad config version — flag ON (triggers incident)
    const badVersion = new appconfig.CfnHostedConfigurationVersion(this, 'BadConfig', {
      applicationId: appConfigApp.ref,
      configurationProfileId: configProfile.ref,
      contentType: 'application/json',
      content: JSON.stringify({
        version: '1',
        flags: {
          new_checkout_flow_enabled: {
            name: 'new_checkout_flow_enabled',
          },
        },
        values: {
          new_checkout_flow_enabled: {
            enabled: true,
          },
        },
      }),
      description: 'Bad version — new checkout flow enabled (buggy)',
    });
    badVersion.addDependency(baselineVersion);

    // Deployment strategy — AllAtOnce for demo simplicity
    const deployStrategy = new appconfig.CfnDeploymentStrategy(this, 'AllAtOnceStrategy', {
      name: 'shopeasy-allatonce',
      deploymentDurationInMinutes: 0,
      growthFactor: 100,
      replicateTo: 'NONE',
      description: 'Instant deployment for demo — all traffic at once',
    });

    // Deploy baseline version
    const baselineDeployment = new appconfig.CfnDeployment(this, 'BaselineDeployment', {
      applicationId: appConfigApp.ref,
      environmentId: appConfigEnv.ref,
      deploymentStrategyId: deployStrategy.ref,
      configurationProfileId: configProfile.ref,
      configurationVersion: baselineVersion.ref,
      description: 'Initial deployment — new checkout flow disabled',
    });

    // ---------------------------------------------------------------
    // 2. Cognito — M2M auth for DevOps Agent -> AgentCore Gateway
    // ---------------------------------------------------------------
    const userPool = new cognito.UserPool(this, 'ShopEasyMcpPool', {
      userPoolName: 'shopeasy-mcp-pool',
      removalPolicy: cdk.RemovalPolicy.DESTROY,
    });

    const domain = userPool.addDomain('ShopEasyDomain', {
      cognitoDomain: {
        domainPrefix: `shopeasy-mcp-${cdk.Aws.ACCOUNT_ID}`,
      },
    });

    const resourceServer = userPool.addResourceServer('GatewayResourceServer', {
      identifier: 'shopeasy-gateway',
      userPoolResourceServerName: 'ShopEasy AppConfig Gateway',
      scopes: [
        new cognito.ResourceServerScope({
          scopeName: 'read',
          scopeDescription: 'Read AppConfig deployments',
        }),
        new cognito.ResourceServerScope({
          scopeName: 'write',
          scopeDescription: 'Start and stop deployments',
        }),
      ],
    });

    const readScope = cognito.OAuthScope.resourceServer(resourceServer, new cognito.ResourceServerScope({
      scopeName: 'read',
      scopeDescription: 'Read AppConfig deployments',
    }));
    const writeScope = cognito.OAuthScope.resourceServer(resourceServer, new cognito.ResourceServerScope({
      scopeName: 'write',
      scopeDescription: 'Start and stop deployments',
    }));

    const appClient = userPool.addClient('DevOpsAgentClient', {
      userPoolClientName: 'devops-agent-client',
      generateSecret: true,
      oAuth: {
        flows: { clientCredentials: true },
        scopes: [readScope, writeScope],
      },
      supportedIdentityProviders: [cognito.UserPoolClientIdentityProvider.COGNITO],
    });
    appClient.node.addDependency(resourceServer);

    // ---------------------------------------------------------------
    // 3. CloudWatch — alarm for checkout error rate
    // ---------------------------------------------------------------
    const checkoutErrorMetric = new cloudwatch.Metric({
      namespace: 'ShopEasy',
      metricName: 'CheckoutErrors',
      statistic: 'Sum',
      period: cdk.Duration.minutes(1),
    });

    const alarm = new cloudwatch.Alarm(this, 'CheckoutErrorAlarm', {
      alarmName: 'shopeasy-checkout-error-rate',
      alarmDescription: 'Checkout error rate above threshold — investigate AppConfig',
      metric: checkoutErrorMetric,
      threshold: 5,
      evaluationPeriods: 2,
      comparisonOperator: cloudwatch.ComparisonOperator.GREATER_THAN_THRESHOLD,
    });

    const dashboard = new cloudwatch.Dashboard(this, 'ShopEasyDashboard', {
      dashboardName: 'ShopEasy-Checkout-Health',
    });

    dashboard.addWidgets(
      new cloudwatch.AlarmWidget({
        title: 'Checkout Error Alarm',
        alarm,
        width: 12,
      }),
      new cloudwatch.GraphWidget({
        title: 'Checkout Errors Over Time',
        left: [checkoutErrorMetric],
        width: 12,
      }),
    );

    // ---------------------------------------------------------------
    // 4. IAM — MCP server execution role for AgentCore Runtime
    // ---------------------------------------------------------------
    const mcpServerRole = new iam.Role(this, 'McpServerExecutionRole', {
      roleName: 'appconfig-rollback-mcp-execution',
      assumedBy: new iam.CompositePrincipal(
        new iam.ServicePrincipal('bedrock.amazonaws.com'),
        new iam.ServicePrincipal('ecs-tasks.amazonaws.com'),
      ),
      description: 'Execution role for the AppConfig rollback MCP server on AgentCore Runtime',
    });

    mcpServerRole.addToPolicy(new iam.PolicyStatement({
      sid: 'AppConfigRead',
      effect: iam.Effect.ALLOW,
      actions: [
        'appconfig:ListDeployments',
        'appconfig:GetDeployment',
        'appconfig:GetHostedConfigurationVersion',
        'appconfig:ListApplications',
        'appconfig:ListEnvironments',
        'appconfig:ListConfigurationProfiles',
      ],
      resources: ['*'],
    }));

    mcpServerRole.addToPolicy(new iam.PolicyStatement({
      sid: 'AppConfigWrite',
      effect: iam.Effect.ALLOW,
      actions: [
        'appconfig:StartDeployment',
        'appconfig:StopDeployment',
      ],
      resources: [
        `arn:aws:appconfig:${this.region}:${this.account}:application/${appConfigApp.ref}*`,
      ],
    }));

    // ---------------------------------------------------------------
    // 5. VPC + ECS Fargate — ShopEasy app deployment
    // ---------------------------------------------------------------
    const vpc = new ec2.Vpc(this, 'ShopEasyVpc', {
      maxAzs: 2,
      natGateways: 1,
      vpcName: 'shopeasy-vpc',
    });

    const cluster = new ecs.Cluster(this, 'ShopEasyCluster', {
      vpc,
      clusterName: 'shopeasy-cluster',
      containerInsights: true,
    });

    const taskDef = new ecs.FargateTaskDefinition(this, 'ShopEasyTaskDef', {
      memoryLimitMiB: 512,
      cpu: 256,
    });

    // Grant AppConfig + CloudWatch access to the task
    taskDef.taskRole.addToPrincipalPolicy(new iam.PolicyStatement({
      actions: [
        'appconfig:GetLatestConfiguration',
        'appconfig:StartConfigurationSession',
      ],
      resources: ['*'],
    }));
    taskDef.taskRole.addToPrincipalPolicy(new iam.PolicyStatement({
      actions: ['cloudwatch:PutMetricData'],
      resources: ['*'],
    }));

    // AppConfig Agent sidecar container
    const appConfigAgentContainer = taskDef.addContainer('AppConfigAgent', {
      image: ecs.ContainerImage.fromRegistry('public.ecr.aws/aws-appconfig/aws-appconfig-agent:2.x'),
      essential: true,
      portMappings: [{ containerPort: 2772 }],
      environment: {
        SERVICE_REGION: this.region,
      },
      logging: new ecs.AwsLogDriver({
        streamPrefix: 'appconfig-agent',
        logRetention: logs.RetentionDays.ONE_WEEK,
      }),
    });

    // ShopEasy app container
    const shopEasyImage = new ecr_assets.DockerImageAsset(this, 'ShopEasyImage', {
      directory: path.join(__dirname, '..', 'shopeasy'),
    });

    const appContainer = taskDef.addContainer('ShopEasyApp', {
      image: ecs.ContainerImage.fromDockerImageAsset(shopEasyImage),
      essential: true,
      portMappings: [{ containerPort: 5000 }],
      environment: {
        AWS_REGION: this.region,
      },
      logging: new ecs.AwsLogDriver({
        streamPrefix: 'shopeasy-app',
        logRetention: logs.RetentionDays.ONE_WEEK,
      }),
    });
    appContainer.addContainerDependencies({
      container: appConfigAgentContainer,
      condition: ecs.ContainerDependencyCondition.START,
    });

    const fargateService = new ecsPatterns.ApplicationLoadBalancedFargateService(this, 'ShopEasyService', {
      cluster,
      taskDefinition: taskDef,
      desiredCount: 1,
      serviceName: 'shopeasy-checkout',
      publicLoadBalancer: true,
      listenerPort: 80,
    });

    fargateService.targetGroup.configureHealthCheck({
      path: '/health',
      interval: cdk.Duration.seconds(30),
    });

    // ---------------------------------------------------------------
    // Outputs
    // ---------------------------------------------------------------
    new cdk.CfnOutput(this, 'AppConfigApplicationId', {
      value: appConfigApp.ref,
      description: 'AppConfig Application ID',
      exportName: 'ShopEasyAppConfigAppId',
    });

    new cdk.CfnOutput(this, 'AppConfigEnvironmentId', {
      value: appConfigEnv.ref,
      description: 'AppConfig Environment ID',
      exportName: 'ShopEasyAppConfigEnvId',
    });

    new cdk.CfnOutput(this, 'AppConfigProfileId', {
      value: configProfile.ref,
      description: 'AppConfig Configuration Profile ID',
      exportName: 'ShopEasyAppConfigProfileId',
    });

    new cdk.CfnOutput(this, 'DeploymentStrategyId', {
      value: deployStrategy.ref,
      description: 'AppConfig Deployment Strategy ID',
      exportName: 'ShopEasyDeploymentStrategyId',
    });

    new cdk.CfnOutput(this, 'CognitoUserPoolId', {
      value: userPool.userPoolId,
      description: 'Cognito User Pool ID',
      exportName: 'ShopEasyCognitoPoolId',
    });

    new cdk.CfnOutput(this, 'CognitoClientId', {
      value: appClient.userPoolClientId,
      description: 'Cognito App Client ID for DevOps Agent',
      exportName: 'ShopEasyCognitoClientId',
    });

    new cdk.CfnOutput(this, 'CognitoDiscoveryUrl', {
      value: `https://cognito-idp.${this.region}.amazonaws.com/${userPool.userPoolId}/.well-known/openid-configuration`,
      description: 'Cognito OIDC Discovery URL for AgentCore Gateway inbound auth',
      exportName: 'ShopEasyCognitoDiscoveryUrl',
    });

    new cdk.CfnOutput(this, 'CognitoTokenUrl', {
      value: `https://${domain.domainName}.auth.${this.region}.amazoncognito.com/oauth2/token`,
      description: 'Cognito Token URL for DevOps Agent MCP registration',
      exportName: 'ShopEasyCognitoTokenUrl',
    });

    new cdk.CfnOutput(this, 'McpServerExecutionRoleArn', {
      value: mcpServerRole.roleArn,
      description: 'IAM Role ARN for MCP server on AgentCore Runtime',
      exportName: 'ShopEasyMcpServerRoleArn',
    });

    new cdk.CfnOutput(this, 'ShopEasyServiceUrl', {
      value: `http://${fargateService.loadBalancer.loadBalancerDnsName}`,
      description: 'ShopEasy ALB URL',
      exportName: 'ShopEasyServiceUrl',
    });

    new cdk.CfnOutput(this, 'CloudWatchAlarmName', {
      value: alarm.alarmName,
      description: 'CloudWatch alarm name for checkout error rate',
    });

    new cdk.CfnOutput(this, 'DashboardUrl', {
      value: `https://${this.region}.console.aws.amazon.com/cloudwatch/home?region=${this.region}#dashboards:name=ShopEasy-Checkout-Health`,
      description: 'CloudWatch Dashboard URL',
    });
  }
}
