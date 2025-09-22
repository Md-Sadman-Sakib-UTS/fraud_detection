import * as path from "path";
import * as cdk from "aws-cdk-lib";
import { Construct } from "constructs";
import * as iam from "aws-cdk-lib/aws-iam";
import * as lambda from "aws-cdk-lib/aws-lambda";
import * as sagemaker from "aws-cdk-lib/aws-sagemaker";
import * as apigwv2 from "aws-cdk-lib/aws-apigatewayv2";
import * as integrations from "aws-cdk-lib/aws-apigatewayv2-integrations";

export class InfraStack extends cdk.Stack {
  constructor(scope: Construct, id: string, props?: cdk.StackProps) {
    super(scope, id, props);

    // ---- Inputs via `cdk -c` ----
    const dataBucket = this.node.tryGetContext("DataBucket");
    const modelKey = this.node.tryGetContext("ModelKey") ?? "models/fraud/model.tar.gz";
    if (!dataBucket) {
      throw new Error("Context param 'DataBucket' is required. Pass -c DataBucket=<bucket-name>");
    }
    const modelDataUrl = `s3://${dataBucket}/${modelKey}`;

    // ---- SageMaker model (sklearn inference) ----
    // ap-southeast-2 sklearn image (1.2-1, python3)
    const imageUri = `783357654285.dkr.ecr.${this.region}.amazonaws.com/sagemaker-scikit-learn:1.2-1-cpu-py3`;

    // Execution role used by the container to read model.tar.gz and write logs
    const smExecRole = new iam.Role(this, "SageMakerExecRole", {
      roleName: "FraudWatchSageMakerExecRole", // stable so bucket policy can reference it
      assumedBy: new iam.ServicePrincipal("sagemaker.amazonaws.com"),
      description: "Exec role for FraudWatch sklearn inference container",
    });

    // Broad S3 read (ok for demo), plus explicit bucket-scoped statements
    smExecRole.addManagedPolicy(iam.ManagedPolicy.fromAwsManagedPolicyName("AmazonS3ReadOnlyAccess"));
    smExecRole.addToPolicy(new iam.PolicyStatement({
      actions: ["s3:GetObject", "s3:GetObjectVersion"],
      resources: [`arn:aws:s3:::${dataBucket}/*`],
    }));
    smExecRole.addToPolicy(new iam.PolicyStatement({
      actions: ["s3:ListBucket", "s3:GetBucketLocation"],
      resources: [`arn:aws:s3:::${dataBucket}`],
    }));

    // CloudWatch logs
    smExecRole.addToPolicy(new iam.PolicyStatement({
      actions: ["logs:CreateLogGroup", "logs:CreateLogStream", "logs:PutLogEvents"],
      resources: ["*"],
    }));

    // Optional KMS (not needed for SSE-S3)
    const kmsKeyArn = this.node.tryGetContext("KmsKeyArn");
    if (kmsKeyArn) {
      smExecRole.addToPolicy(new iam.PolicyStatement({
        actions: ["kms:Decrypt", "kms:DescribeKey"],
        resources: [kmsKeyArn],
      }));
    }

    // IMPORTANT: tell the sklearn container what to import and where it sits in the extracted model dir
    const model = new sagemaker.CfnModel(this, "FraudWatchModel", {
      executionRoleArn: smExecRole.roleArn,
      primaryContainer: {
        image: imageUri,
        mode: "SingleModel",
        modelDataUrl,
        environment: {
          SAGEMAKER_PROGRAM: "inference.py",
          SAGEMAKER_SUBMIT_DIRECTORY: "/opt/ml/model/code",
        },
      },
      // modelName is optional; omit to let SageMaker name it uniquely
    });

    // ---- Serverless endpoint (scale-to-zero) ----
    const endpointName = "fraudwatch-endpoint";
    const endpointConfig = new sagemaker.CfnEndpointConfig(this, "FraudWatchEndpointConfig", {
      productionVariants: [
        {
          modelName: model.attrModelName,
          variantName: "AllTraffic",
          serverlessConfig: { maxConcurrency: 1, memorySizeInMb: 3072 }, // 3 GB for quicker cold start
        },
      ],
    });

    const endpoint = new sagemaker.CfnEndpoint(this, "FraudWatchEndpoint", {
      endpointConfigName: endpointConfig.attrEndpointConfigName,
      endpointName,
    });
    // Ensure ordering
    endpoint.node.addDependency(endpointConfig);
    endpointConfig.node.addDependency(model);

    // ---- Lambda proxy -> SageMaker Runtime ----
    const predictFn = new lambda.Function(this, "PredictProxy", {
      runtime: lambda.Runtime.PYTHON_3_11,
      handler: "handler.handler",
      code: lambda.Code.fromAsset(path.join(__dirname, "..", "..", "lambdas", "predict_proxy")),
      timeout: cdk.Duration.seconds(29),
      environment: { ENDPOINT_NAME: endpointName },
    });
    predictFn.addToRolePolicy(new iam.PolicyStatement({
      actions: ["sagemaker:InvokeEndpoint", "sagemaker:InvokeEndpointAsync"],
      resources: ["*"],
    }));
    // Create Lambda after the endpoint resources
    predictFn.node.addDependency(endpoint);

    // ---- HTTP API (/predict) ----
    const httpApi = new apigwv2.HttpApi(this, "FraudWatchApi", {
      corsPreflight: {
        allowOrigins: ["*"],
        allowMethods: [apigwv2.CorsHttpMethod.GET, apigwv2.CorsHttpMethod.POST, apigwv2.CorsHttpMethod.OPTIONS],
        allowHeaders: ["*"],
      },
    });
    const integration = new integrations.HttpLambdaIntegration("PredictIntegration", predictFn);
    httpApi.addRoutes({
      path: "/predict",
      methods: [apigwv2.HttpMethod.POST],
      integration,
    });

    new cdk.CfnOutput(this, "ApiUrl", { value: `${httpApi.apiEndpoint}/predict` });
    new cdk.CfnOutput(this, "EndpointName", { value: endpointName });
    new cdk.CfnOutput(this, "ModelDataUrl", { value: modelDataUrl });
    new cdk.CfnOutput(this, "SageMakerRoleArn", { value: smExecRole.roleArn });
  }
}
