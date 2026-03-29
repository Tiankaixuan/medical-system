"""
数据接收服务 - Data Ingest Service
Receives data from edge gateway, stores in time-series DB and forwards to Kafka.
"""
import os
import sys
import json
import logging
import threading
from datetime import datetime
from flask import Flask, request, jsonify
from flask_cors import CORS

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from shared.config import Config
from shared.models import db, Alert

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger('DataIngest')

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
    return jsonify({'status': 'healthy', 'service': 'data-ingest'})


@app.route('/api/v1/ingest', methods=['POST'])
def ingest_data():
    """Receive vital signs data from edge gateway."""
    data = request.get_json()
    if not data:
        return jsonify({'error': 'No data provided'}), 400
    
    patient_id = data.get('patient_id', 'unknown')
    vital_data = data.get('data', data)
    
    # Store alert if abnormal
    if data.get('abnormal') or data.get('level_value', 0) > 0:
        alert = Alert(
            patient_id=patient_id,
            alert_level=data.get('alert_level', 'YELLOW'),
            alert_type=data.get('alerts', ['Unknown'])[0] if data.get('alerts') else 'Unknown',
            message=json.dumps(data.get('alerts', []), ensure_ascii=False),
            vital_data=vital_data,
        )
        db.session.add(alert)
        db.session.commit()
        logger.warning(f"Alert stored for {patient_id}: {alert.alert_level}")
    
    # In production: write to TDengine via taos connector
    # For demo: log and store in PostgreSQL
    logger.info(f"Ingested data for {patient_id}: HR={vital_data.get('heart_rate')}, "
               f"SpO2={vital_data.get('spo2')}")
    
    return jsonify({'status': 'accepted', 'patient_id': patient_id})


@app.route('/api/v1/alerts', methods=['GET'])
def list_alerts():
    """List recent alerts."""
    limit = request.args.get('limit', 50, type=int)
    level = request.args.get('level')
    patient_id = request.args.get('patient_id')
    
    query = Alert.query
    if level:
        query = query.filter_by(alert_level=level)
    if patient_id:
        query = query.filter_by(patient_id=patient_id)
    
    alerts = query.order_by(Alert.created_at.desc()).limit(limit).all()
    return jsonify({'alerts': [a.to_dict() for a in alerts]})


@app.route('/api/v1/alerts/stats', methods=['GET'])
def alert_stats():
    """Get alert statistics."""
    from sqlalchemy import func
    
    total = Alert.query.count()
    active = Alert.query.filter_by(acknowledged=False).count()
    
    by_level = db.session.query(
        Alert.alert_level, func.count(Alert.id)
    ).group_by(Alert.alert_level).all()
    
    return jsonify({
        'total_alerts': total,
        'active_alerts': active,
        'alerts_by_level': {level: count for level, count in by_level},
    })


@app.route('/api/v1/alerts/<int:alert_id>/acknowledge', methods=['POST'])
def acknowledge_alert(alert_id):
    """Acknowledge an alert."""
    alert = Alert.query.get_or_404(alert_id)
    alert.acknowledged = True
    db.session.commit()
    return jsonify({'alert': alert.to_dict()})


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5003)
