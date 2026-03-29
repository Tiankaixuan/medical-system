"""
API Gateway - 统一入口
Routes requests to backend microservices, handles JWT auth, rate limiting.
"""
import os
import json
import time
import logging
from flask import Flask, request, jsonify, g
from flask_cors import CORS
from collections import defaultdict

sys_path = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
import sys
if sys_path not in sys.path:
    sys.path.insert(0, sys_path)

from shared.config import Config
from shared.auth import auth_required, decode_token

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger('APIGateway')

app = Flask(__name__)
app.config.from_object(Config)
CORS(app)

# Simple in-memory rate limiter
rate_limit_store = defaultdict(list)
RATE_LIMIT = 100  # requests per minute
RATE_WINDOW = 60  # seconds

# Service registry (in production, use service discovery)
SERVICES = {
    'user': os.getenv('USER_SERVICE_URL', 'http://user-service:5001'),
    'device': os.getenv('DEVICE_SERVICE_URL', 'http://device-service:5002'),
    'data': os.getenv('DATA_INGEST_URL', 'http://data-ingest:5003'),
    'analysis': os.getenv('ANALYSIS_SERVICE_URL', 'http://analysis-service:5004'),
    'report': os.getenv('REPORT_SERVICE_URL', 'http://report-service:5005'),
    'notification': os.getenv('NOTIFICATION_SERVICE_URL', 'http://notification-service:5006'),
    'ml': os.getenv('ML_SERVICE_URL', 'http://ml-inference:5007'),
}


def check_rate_limit(client_ip: str) -> bool:
    """Simple rate limiting check."""
    now = time.time()
    requests = rate_limit_store[client_ip]
    # Clean old entries
    rate_limit_store[client_ip] = [t for t in requests if now - t < RATE_WINDOW]
    if len(rate_limit_store[client_ip]) >= RATE_LIMIT:
        return False
    rate_limit_store[client_ip].append(now)
    return True


@app.before_request
def before_request():
    """Pre-request middleware: rate limiting, logging."""
    client_ip = request.remote_addr or 'unknown'
    
    # Rate limiting
    if not check_rate_limit(client_ip):
        return jsonify({'error': 'Rate limit exceeded', 'retry_after': RATE_WINDOW}), 429
    
    # Request logging
    g.request_start = time.time()
    logger.info(f"{request.method} {request.path} from {client_ip}")


@app.after_request
def after_request(response):
    """Post-request middleware: audit logging, CORS."""
    if hasattr(g, 'request_start'):
        elapsed = time.time() - g.request_start
        logger.info(f"Response: {response.status_code} ({elapsed:.3f}s)")
    return response


# --- Health Check ---
@app.route('/health', methods=['GET'])
def health():
    return jsonify({
        'status': 'healthy',
        'service': 'api-gateway',
        'timestamp': time.time(),
    })


# --- Auth Routes (proxied to user-service) ---
@app.route('/api/v1/auth/login', methods=['POST'])
def login():
    """Proxy login to user-service."""
    import requests as req
    try:
        resp = req.post(f"{SERVICES['user']}/api/v1/login", json=request.get_json(), timeout=5)
        return jsonify(resp.json()), resp.status_code
    except Exception as e:
        logger.error(f"User service error: {e}")
        return jsonify({'error': 'Service unavailable'}), 503


@app.route('/api/v1/auth/register', methods=['POST'])
def register():
    """Proxy register to user-service."""
    import requests as req
    try:
        resp = req.post(f"{SERVICES['user']}/api/v1/register", json=request.get_json(), timeout=5)
        return jsonify(resp.json()), resp.status_code
    except Exception as e:
        return jsonify({'error': 'Service unavailable'}), 503


# --- Generic Service Proxy ---
@app.route('/api/v1/<service>/<path:subpath>', methods=['GET', 'POST', 'PUT', 'DELETE'])
@auth_required
def proxy_service(service, subpath):
    """Generic proxy to backend services."""
    import requests as req
    
    if service not in SERVICES:
        return jsonify({'error': f'Unknown service: {service}'}), 404
    
    url = f"{SERVICES[service]}/api/v1/{subpath}"
    headers = {k: v for k, v in request.headers if k.lower() != 'host'}
    
    try:
        resp = req.request(
            method=request.method,
            url=url,
            headers=headers,
            json=request.get_json(silent=True),
            params=request.args,
            timeout=10,
        )
        return jsonify(resp.json()) if resp.content else ('', resp.status_code), resp.status_code
    except req.exceptions.ConnectionError:
        return jsonify({'error': f'{service} service unavailable'}), 503
    except Exception as e:
        logger.error(f"Proxy error: {e}")
        return jsonify({'error': 'Internal gateway error'}), 500


# --- Dashboard API (aggregated data) ---
@app.route('/api/v1/dashboard/overview', methods=['GET'])
@auth_required
def dashboard_overview():
    """Get aggregated dashboard data."""
    import requests as req
    
    overview = {
        'total_patients': 0,
        'active_devices': 0,
        'active_alerts': 0,
        'data_points_today': 0,
    }
    
    try:
        # Get device stats
        resp = req.get(f"{SERVICES['device']}/api/v1/stats", timeout=3)
        if resp.ok:
            overview.update(resp.json())
    except Exception:
        pass
    
    try:
        # Get alert stats
        resp = req.get(f"{SERVICES['data']}/api/v1/alerts/stats", timeout=3)
        if resp.ok:
            overview.update(resp.json())
    except Exception:
        pass
    
    return jsonify(overview)


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5000, debug=False)
