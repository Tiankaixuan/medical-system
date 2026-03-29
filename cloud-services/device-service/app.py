"""
设备服务 - Device Service
Device registration, heartbeat monitoring, OTA management.
"""
import os
import sys
import logging
from datetime import datetime, timedelta
from flask import Flask, request, jsonify
from flask_cors import CORS

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from shared.config import Config
from shared.models import db, Device, User
from shared.auth import auth_required, role_required

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger('DeviceService')

app = Flask(__name__)
app.config.from_object(Config)
CORS(app)
db.init_app(app)

with app.app_context():
    try:
        db.create_all()
    except Exception as e:
        logger.warning(f"DB init: {e}")


@app.route('/health', methods=['GET'])
def health():
    return jsonify({'status': 'healthy', 'service': 'device-service'})


@app.route('/api/v1/register', methods=['POST'])
@auth_required
def register_device():
    data = request.get_json()
    device = Device(
        device_id=data['device_id'],
        patient_id=data.get('patient_id'),
        device_type=data.get('device_type', 'wearable'),
        firmware_version=data.get('firmware_version', '1.0.0'),
        status='active',
    )
    db.session.add(device)
    db.session.commit()
    logger.info(f"Device registered: {device.device_id}")
    return jsonify({'device': device.to_dict()}), 201


@app.route('/api/v1/devices', methods=['GET'])
@auth_required
def list_devices():
    query = Device.query
    patient_id = request.args.get('patient_id')
    if patient_id:
        query = query.filter_by(patient_id=patient_id)
    devices = query.order_by(Device.registered_at.desc()).limit(100).all()
    return jsonify({'devices': [d.to_dict() for d in devices]})


@app.route('/api/v1/devices/<device_id>', methods=['GET'])
@auth_required
def get_device(device_id):
    device = Device.query.filter_by(device_id=device_id).first_or_404()
    return jsonify({'device': device.to_dict()})


@app.route('/api/v1/devices/<device_id>/heartbeat', methods=['POST'])
def heartbeat(device_id):
    """Device heartbeat endpoint."""
    device = Device.query.filter_by(device_id=device_id).first()
    if not device:
        return jsonify({'error': 'Device not found'}), 404
    device.last_heartbeat = datetime.utcnow()
    device.status = 'active'
    db.session.commit()
    return jsonify({'status': 'ok'})


@app.route('/api/v1/stats', methods=['GET'])
@auth_required
def device_stats():
    """Get device statistics."""
    total = Device.query.count()
    active = Device.query.filter(
        Device.last_heartbeat > datetime.utcnow() - timedelta(minutes=5)
    ).count() if Device.query.first() else 0
    
    # Count unique patients
    patients = db.session.query(Device.patient_id).distinct().count()
    
    return jsonify({
        'total_devices': total,
        'active_devices': active,
        'total_patients': patients,
    })


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5002)
