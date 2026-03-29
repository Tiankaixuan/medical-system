"""
通知服务 - Notification Service
WebSocket real-time push, SMS/email alerts, message templates.
"""
import os
import sys
import json
import logging
from datetime import datetime
from flask import Flask, request, jsonify
from flask_cors import CORS
from flask_sock import Sock

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from shared.config import Config

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger('NotificationService')

app = Flask(__name__)
app.config.from_object(Config)
CORS(app)
sock = Sock(app)

# In-memory WebSocket connections
ws_clients = {}  # {client_id: ws}


@app.route('/health', methods=['GET'])
def health():
    return jsonify({'status': 'healthy', 'service': 'notification-service'})


@sock.route('/ws/alerts')
def alerts_websocket(ws):
    """WebSocket endpoint for real-time alert push."""
    client_id = f"client-{len(ws_clients)}"
    ws_clients[client_id] = ws
    logger.info(f"WebSocket client connected: {client_id}")
    
    try:
        while True:
            msg = ws.receive()
            if msg is None:
                break
            # Handle ping/pong
            if msg == 'ping':
                ws.send('pong')
    except Exception:
        pass
    finally:
        ws_clients.pop(client_id, None)
        logger.info(f"WebSocket client disconnected: {client_id}")


def broadcast_alert(alert_data: dict):
    """Broadcast alert to all connected WebSocket clients."""
    message = json.dumps(alert_data, ensure_ascii=False)
    disconnected = []
    for client_id, ws in ws_clients.items():
        try:
            ws.send(message)
        except Exception:
            disconnected.append(client_id)
    for cid in disconnected:
        ws_clients.pop(cid, None)


@app.route('/api/v1/notify', methods=['POST'])
def send_notification():
    """Send a notification via configured channels."""
    data = request.get_json()
    notification_type = data.get('type', 'alert')  # alert, info, report
    channel = data.get('channel', 'websocket')  # websocket, sms, email
    recipients = data.get('recipients', [])
    message = data.get('message', '')
    
    result = {'sent': [], 'failed': []}
    
    if channel == 'websocket':
        # Broadcast via WebSocket
        broadcast_alert({
            'type': notification_type,
            'message': message,
            'data': data.get('data', {}),
            'timestamp': datetime.utcnow().isoformat(),
        })
        result['sent'].append('websocket')
    
    elif channel == 'sms':
        # In production: integrate SMS gateway
        logger.info(f"SMS notification (mock): {recipients} - {message}")
        result['sent'].extend(recipients)
    
    elif channel == 'email':
        # In production: integrate email service
        logger.info(f"Email notification (mock): {recipients} - {message}")
        result['sent'].extend(recipients)
    
    return jsonify({'result': result})


@app.route('/api/v1/templates', methods=['GET'])
def list_templates():
    """List notification templates."""
    templates = [
        {'id': 'alert_critical', 'name': 'Critical Alert', 'channel': 'all',
         'template': '🚨 紧急告警: 患者 {patient_id} {alert_type}，当前值 {value}，请立即处理!'},
        {'id': 'alert_warning', 'name': 'Warning Alert', 'channel': 'websocket',
         'template': '⚠️ 警告: 患者 {patient_id} {alert_type}，当前值 {value}'},
        {'id': 'report_ready', 'name': 'Report Ready', 'channel': 'email',
         'template': '📋 患者 {patient_id} 的{report_type}报告已生成，请审核。'},
        {'id': 'device_offline', 'name': 'Device Offline', 'channel': 'websocket',
         'template': '📡 设备 {device_id} 离线，请检查连接状态。'},
    ]
    return jsonify({'templates': templates})


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5006)
