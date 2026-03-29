"""
深度分析服务 - Analysis Service
Trend analysis, health scoring, root cause analysis.
"""
import os
import sys
import logging
import random
from datetime import datetime, timedelta
from flask import Flask, request, jsonify
from flask_cors import CORS

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from shared.config import Config
from shared.auth import auth_required

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger('AnalysisService')

app = Flask(__name__)
app.config.from_object(Config)
CORS(app)


@app.route('/health', methods=['GET'])
def health():
    return jsonify({'status': 'healthy', 'service': 'analysis-service'})


@app.route('/api/v1/health-score/<patient_id>', methods=['GET'])
@auth_required
def health_score(patient_id):
    """Calculate comprehensive health score for a patient."""
    # In production: query TDengine for recent data, run ML models
    # For demo: generate realistic scores
    
    scores = {
        'overall': random.randint(60, 95),
        'cardiovascular': random.randint(55, 98),
        'respiratory': random.randint(60, 98),
        'activity': random.randint(40, 95),
        'sleep_quality': random.randint(50, 95),
    }
    
    # Risk factors
    risk_factors = []
    if scores['cardiovascular'] < 70:
        risk_factors.append('Elevated cardiovascular risk detected')
    if scores['respiratory'] < 75:
        risk_factors.append('Respiratory function below optimal')
    if scores['activity'] < 60:
        risk_factors.append('Low physical activity level')
    
    # Trend (last 7 days)
    trend = [random.randint(60, 95) for _ in range(7)]
    trend_direction = 'stable'
    if trend[-1] > trend[0] + 5:
        trend_direction = 'improving'
    elif trend[-1] < trend[0] - 5:
        trend_direction = 'declining'
    
    return jsonify({
        'patient_id': patient_id,
        'scores': scores,
        'risk_factors': risk_factors,
        'trend': {
            'daily': trend,
            'direction': trend_direction,
        },
        'generated_at': datetime.utcnow().isoformat(),
    })


@app.route('/api/v1/trend/<patient_id>', methods=['GET'])
@auth_required
def trend_analysis(patient_id):
    """Analyze vital signs trends for a patient."""
    metric = request.args.get('metric', 'heart_rate')
    hours = request.args.get('hours', 24, type=int)
    
    # Generate mock trend data
    import math
    data_points = []
    base_values = {
        'heart_rate': 75, 'spo2': 97, 'systolic': 120,
        'diastolic': 80, 'temperature': 36.5,
    }
    base = base_values.get(metric, 75)
    
    for i in range(hours):
        t = datetime.utcnow() - timedelta(hours=hours - i)
        # Add circadian pattern + noise
        hour = t.hour
        circadian = 5 * math.sin((hour - 6) * math.pi / 12) if metric == 'heart_rate' else 0
        value = base + circadian + random.gauss(0, 2)
        data_points.append({
            'timestamp': t.isoformat(),
            'value': round(value, 2),
        })
    
    # Statistics
    values = [d['value'] for d in data_points]
    stats = {
        'mean': round(sum(values) / len(values), 2),
        'min': round(min(values), 2),
        'max': round(max(values), 2),
        'std': round((sum((v - sum(values)/len(values))**2 for v in values) / len(values)) ** 0.5, 2),
    }
    
    return jsonify({
        'patient_id': patient_id,
        'metric': metric,
        'period_hours': hours,
        'data_points': data_points,
        'statistics': stats,
    })


@app.route('/api/v1/anomaly-detection/<patient_id>', methods=['GET'])
@auth_required
def anomaly_detection(patient_id):
    """Run anomaly detection on patient data."""
    # In production: load trained model, run inference
    # For demo: simulate results
    
    anomalies = []
    if random.random() > 0.5:
        anomalies.append({
            'timestamp': (datetime.utcnow() - timedelta(hours=2)).isoformat(),
            'metric': 'heart_rate',
            'value': 142,
            'expected_range': [50, 120],
            'severity': 'high',
            'description': 'Heart rate spike detected - possible tachycardia',
        })
    if random.random() > 0.7:
        anomalies.append({
            'timestamp': (datetime.utcnow() - timedelta(hours=5)).isoformat(),
            'metric': 'spo2',
            'value': 88,
            'expected_range': [92, 100],
            'severity': 'critical',
            'description': 'SpO2 dropped below critical threshold',
        })
    
    return jsonify({
        'patient_id': patient_id,
        'anomalies_detected': len(anomalies),
        'anomalies': anomalies,
        'model_version': 'v1.0-demo',
        'analyzed_at': datetime.utcnow().isoformat(),
    })


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5004)
