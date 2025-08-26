# OpenTelemetry Span Load Generator

A Python tool for generating high-volume OpenTelemetry trace data to test observability systems and AWS X-Ray endpoints.

## Features

- Generate synthetic OpenTelemetry spans with realistic attributes
- Support for multiple load testing scenarios
- AWS SigV4 authentication for secure endpoint access
- Configurable concurrency and batch sizes
- Multi-phase testing scenarios

## Requirements

- Python 3.7+
- AWS credentials configured
- Required Python packages:
  ```
  opentelemetry-proto
  requests
  boto3
  ```

## Installation

1. Clone the repository
2. Install dependencies:
   ```bash
   pip3 install opentelemetry-proto requests boto3
   ```

## Usage

```bash
python3 span_load_generator.py \
  --endpoint https://your-endpoint.amazonaws.com/v1/traces \
  --role-arn arn:aws:iam::123456789012:role/YourRole \
  --scenario base
```

### Parameters

- `--endpoint`: Full OTLP/HTTP endpoint URL
- `--role-arn`: IAM role ARN for SigV4 authentication
- `--scenario`: Scenario name from scenarios.json
- `--scenarios-file`: Path to scenarios file (default: scenarios.json)

## Scenarios

The tool includes predefined load testing scenarios:

- **e2e**: Light testing (96 spans/sec for 10s)
- **base**: Standard load (5,120 spans/sec for 5min)
- **sus**: Sustained load (10,240 spans/sec for 15min)
- **burst**: High burst (192,000 spans/sec for 5min)
- **recovery**: Multi-phase with recovery period
- **long**: Extended duration test (96,000 spans/sec for 1hr)

## Configuration

Modify `scenarios.json` to customize test scenarios:

```json
{
  "name": "custom",
  "spans_per_second": 1000,
  "duration_seconds": 60,
  "batch_size": 100,
  "concurrency": 5
}
```

## Generated Data

Each span includes:
- Realistic trace hierarchies (root + child spans)
- HTTP method, user ID, environment attributes
- AWS cloud metadata (account, region, platform)
- Randomized service names and operations