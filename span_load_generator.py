import argparse
import json
import time
import threading
import requests
import boto3
from botocore.auth import SigV4Auth
from botocore.awsrequest import AWSRequest
from urllib.parse import urlparse
from botocore.credentials import Credentials
from opentelemetry.proto.collector.trace.v1.trace_service_pb2 import ExportTraceServiceRequest
import span_factory
import urllib3 

# Disable Python Warnings
urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)


# --- Assume role helper ---
def assume_role(role_arn, session_name="otlp-span-generator"):
    sts = boto3.client("sts")
    response = sts.assume_role(RoleArn=role_arn, RoleSessionName=session_name)
    creds = response["Credentials"]
    print("[INFO] Assumed role successfully.")
    return {
        "access_key": creds["AccessKeyId"],
        "secret_key": creds["SecretAccessKey"],
        "session_token": creds["SessionToken"]
    }

# --- Send batch of spans ---
def send_batch(endpoint, batch_size, creds, region, proxy):
    # Create OTLP protobuf payload
    resource_spans = [span_factory.generate_trace(num_spans=batch_size)]
    request_proto = ExportTraceServiceRequest(resource_spans=resource_spans)
    body = request_proto.SerializeToString()

    headers = {"Content-Type": "application/x-protobuf"}

    # Sign the request with SigV4
    req = AWSRequest(method="POST", url=endpoint, data=body, headers=headers)
    SigV4Auth(creds, "xray", region).add_auth(req)
    signed_headers = dict(req.headers.items())

    print(f"[DEBUG] Sending batch of {batch_size} spans to {endpoint}")
    try:
        response = requests.post(endpoint, data=body, headers=signed_headers, proxies=proxy, verify=False)
        print(f"[INFO] Response Code: {response.status_code}")
        if response.status_code != 200:
            print(f"[WARN] Response Body: {response.text}")
    except Exception as e:
        print(f"[ERROR] Failed to send request: {e}")


# --- Load test loop ---
def run_load(endpoint, rate, batch_size, duration, concurrency, creds, region, proxy):
    if rate == 0:
        print(f"[INFO] Zero span rate. Sleeping for {duration} seconds.")
        time.sleep(duration)
        return

    stop_time = time.time() + duration
    interval = 1.0 / rate

    def worker():
        while time.time() < stop_time:
            send_batch(endpoint, batch_size, creds, region, proxy)
            time.sleep(interval)

    threads = [threading.Thread(target=worker) for _ in range(concurrency)]
    for t in threads: t.start()
    for t in threads: t.join()

# --- CLI ---
if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--endpoint", required=True, help="Full OTLP/HTTP endpoint (e.g., https://xyz.gamma-us-west-2.osis.amazonaws.com/v1/traces)")
    parser.add_argument("--role-arn", required=True, help="IAM role ARN to assume for SigV4")
    parser.add_argument("--scenario", required=True, help="Scenario name to run")
    parser.add_argument("-x", "--proxy", required=False, action="store_true", dest="proxy", default=False, help="Send request through Proxy on http://127.0.0.1:8080")
    parser.add_argument("--scenarios-file", default="scenarios.json", help="Path to scenarios file")
    args = parser.parse_args()

    if args.proxy == True:
        proxy = {
            'http' : 'http://127.0.0.1:8080',
            'https': 'http://127.0.0.1:8080',
        }
    else: 
        proxy = {}


    parsed_url = urlparse(args.endpoint)
    domain_parts = parsed_url.hostname.split(".")
    region = None
    for part in domain_parts:
        if part.startswith(('us-', 'eu-', 'ap-', 'sa-', 'ca-', 'me-', 'af-')):
            region = part
        break
    if not region:
        region = boto3.Session().region_name
    if not region:
        raise ValueError("Could not determine AWS region from endpoint or boto3")

    print(f"[INFO] Target Region: {region}")
    print(f"[INFO] Assuming role: {args.role_arn}")
    assumed = assume_role(args.role_arn)
    creds = Credentials(
        access_key=assumed["access_key"],
        secret_key=assumed["secret_key"],
        token=assumed["session_token"]
    )

    with open(args.scenarios_file, 'r') as f:
        scenario_data = json.load(f)

    scenario = next((s for s in scenario_data["scenarios"] if s["name"] == args.scenario), None)
    if not scenario:
        print(f"[ERROR] Scenario '{args.scenario}' not found in {args.scenarios_file}")
        exit(1)

    if "phases" in scenario:
        for phase in scenario["phases"]:
            print(f"[INFO] Running phase: {phase}")
            run_load(
                endpoint=args.endpoint,
                rate=phase["spans_per_second"],
                batch_size=phase["batch_size"],
                duration=phase["duration_seconds"],
                concurrency=phase["concurrency"],
                creds=creds,
                region=region,
                proxy=proxy
            )
    else:
        print(f"[INFO] Running scenario '{args.scenario}': {scenario}")
        run_load(
            endpoint=args.endpoint,
            rate=scenario["spans_per_second"],
            batch_size=scenario["batch_size"],
            duration=scenario["duration_seconds"],
            concurrency=scenario["concurrency"],
            creds=creds,
            region=region,
            proxy=proxy
        )
