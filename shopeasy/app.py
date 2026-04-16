"""
ShopEasy — minimal Flask app with feature-flag-controlled checkout.
Polls AppConfig Agent sidecar on localhost:2772 for runtime configuration.
Emits CloudWatch metrics for checkout success/failure.
"""
import os
import random

import boto3
import requests
from flask import Flask, jsonify

app = Flask(__name__)
cw = boto3.client('cloudwatch', region_name=os.environ.get('AWS_REGION', 'ap-southeast-2'))

APPCONFIG_AGENT_URL = (
    'http://localhost:2772/applications/shopeasy'
    '/environments/production/configurations/feature-flags'
)


def get_config() -> dict:
    """Poll AppConfig Agent sidecar on localhost."""
    try:
        r = requests.get(APPCONFIG_AGENT_URL, timeout=1)
        return r.json()
    except Exception:
        return {'new_checkout_flow_enabled': {'enabled': False}}


def emit_metric(error: bool) -> None:
    cw.put_metric_data(
        Namespace='ShopEasy',
        MetricData=[{
            'MetricName': 'CheckoutErrors',
            'Value': 1 if error else 0,
            'Unit': 'Count'
        }]
    )


@app.route('/health')
def health():
    return jsonify({'status': 'healthy'}), 200


@app.route('/checkout', methods=['POST'])
def checkout():
    config = get_config()
    use_new_flow = config.get('new_checkout_flow_enabled', {}).get('enabled', False)

    if use_new_flow:
        # Simulate buggy new checkout flow — 80% error rate
        if random.random() < 0.8:
            emit_metric(error=True)
            return jsonify({'error': 'checkout failed — new flow bug'}), 500

    emit_metric(error=False)
    return jsonify({'status': 'ok', 'order_id': f'ORD-{random.randint(10000, 99999)}'}), 200


@app.route('/config')
def show_config():
    """Debug endpoint — shows current feature flag state."""
    return jsonify(get_config()), 200


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000)
