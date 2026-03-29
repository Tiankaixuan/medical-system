"""
边缘计算网关 - Edge Computing Gateway
Subscribes to MQTT vital signs, performs real-time anomaly detection,
and forwards aggregated data to cloud via Kafka.
"""
import json
import os
import time
import logging
import signal
from datetime import datetime, timedelta
from threading import Event, Lock
from collections import defaultdict, deque

import paho.mqtt.client as mqtt

logging.basicConfig(level=logging.INFO, format='%(asctime)s [EdgeGateway] %(levelname)s - %(message)s')
logger = logging.getLogger('EdgeGateway')

MQTT_BROKER = os.getenv('MQTT_BROKER', 'localhost')
MQTT_PORT = int(os.getenv('MQTT_PORT', '1883'))
KAFKA_BOOTSTRAP = os.getenv('KAFKA_BOOTSTRAP_SERVERS', 'localhost:9092')

# Threshold rules for anomaly detection
THRESHOLDS = {
    'heart_rate': {'min': 50, 'max': 120, 'critical_min': 40, 'critical_max': 160},
    'spo2': {'min': 92, 'critical_min': 85},
    'systolic': {'min': 90, 'max': 140, 'critical_min': 80, 'critical_max': 180},
    'diastolic': {'min': 60, 'max': 90, 'critical_min': 50, 'critical_max': 120},
    'temperature': {'min': 36.0, 'max': 37.5, 'critical_min': 35.0, 'critical_max': 40.0},
}

ALERT_LEVELS = {0: 'NORMAL', 1: 'YELLOW', 2: 'ORANGE', 3: 'RED'}

stop_event = Event()


class DataBuffer:
    """Sliding window buffer for patient data."""
    
    def __init__(self, window_size=60):
        self.window_size = window_size
        self.buffers = defaultdict(lambda: deque(maxlen=window_size))
        self.lock = Lock()
    
    def add(self, patient_id: str, data: dict):
        with self.lock:
            self.buffers[patient_id].append({
                'timestamp': data['timestamp'],
                'heart_rate': data['heart_rate'],
                'spo2': data['spo2'],
                'systolic': data['blood_pressure']['systolic'],
                'diastolic': data['blood_pressure']['diastolic'],
                'temperature': data['temperature'],
            })
    
    def get_recent(self, patient_id: str, n=10) -> list:
        with self.lock:
            buf = list(self.buffers[patient_id])
            return buf[-n:] if len(buf) >= n else buf


class AnomalyDetector:
    """Rule-based + statistical anomaly detection engine."""
    
    def __init__(self):
        self.data_buffer = DataBuffer(window_size=60)
        self.alert_counts = defaultdict(int)  # track consecutive abnormal readings
    
    def check_thresholds(self, data: dict) -> tuple:
        """Check vital signs against thresholds. Returns (alert_level, alerts_list)."""
        alerts = []
        max_level = 0
        
        checks = [
            ('heart_rate', data['heart_rate']),
            ('spo2', data['spo2']),
            ('systolic', data['blood_pressure']['systolic']),
            ('diastolic', data['blood_pressure']['diastolic']),
            ('temperature', data['temperature']),
        ]
        
        for metric, value in checks:
            t = THRESHOLDS.get(metric, {})
            
            # Critical check
            if 'critical_min' in t and value < t['critical_min']:
                alerts.append(f"{metric}={value} below critical threshold ({t['critical_min']})")
                max_level = max(max_level, 3)  # RED
            elif 'critical_max' in t and value > t['critical_max']:
                alerts.append(f"{metric}={value} above critical threshold ({t['critical_max']})")
                max_level = max(max_level, 3)
            # Warning check
            elif 'min' in t and value < t['min']:
                alerts.append(f"{metric}={value} below warning threshold ({t['min']})")
                max_level = max(max_level, 2)  # ORANGE
            elif 'max' in t and value > t['max']:
                alerts.append(f"{metric}={value} above warning threshold ({t['max']})")
                max_level = max(max_level, 1)  # YELLOW
        
        return max_level, alerts
    
    def check_statistical(self, patient_id: str, data: dict) -> list:
        """Statistical anomaly detection using sliding window."""
        alerts = []
        recent = self.data_buffer.get_recent(patient_id, n=10)
        
        if len(recent) < 5:
            return alerts
        
        # Check for sudden heart rate change
        hrs = [r['heart_rate'] for r in recent]
        mean_hr = sum(hrs) / len(hrs)
        if abs(data['heart_rate'] - mean_hr) > 30:
            alerts.append(f"Heart rate sudden change: {data['heart_rate']} vs mean {mean_hr:.1f}")
        
        # Check for SpO2 dropping trend
        spo2s = [r['spo2'] for r in recent[-5:]]
        if all(spo2s[i] > spo2s[i+1] for i in range(len(spo2s)-1)):
            alerts.append("SpO2 has a consistent dropping trend")
        
        return alerts
    
    def process(self, data: dict) -> dict:
        """Process a single reading and return alert info."""
        patient_id = data['patient_id']
        
        # Add to buffer
        self.data_buffer.add(patient_id, data)
        
        # Threshold checks
        level, threshold_alerts = self.check_thresholds(data)
        
        # Statistical checks
        stat_alerts = self.check_statistical(patient_id, data)
        all_alerts = threshold_alerts + stat_alerts
        
        # Track consecutive abnormal readings
        if level >= 2:
            self.alert_counts[patient_id] += 1
        else:
            self.alert_counts[patient_id] = 0
        
        # Escalate if sustained abnormality
        if self.alert_counts[patient_id] >= 5 and level < 3:
            level = max(level, 2)
            all_alerts.append(f"Sustained abnormality: {self.alert_counts[patient_id]} consecutive readings")
        
        return {
            'patient_id': patient_id,
            'timestamp': data['timestamp'],
            'alert_level': ALERT_LEVELS[level],
            'level_value': level,
            'alerts': all_alerts,
            'data': data,
        }


class EdgeGateway:
    """Main edge gateway orchestrator."""
    
    def __init__(self):
        self.detector = AnomalyDetector()
        self.client = mqtt.Client(client_id=f'edge-gw-{os.getpid()}', protocol=mqtt.MQTTv311)
        self.client.on_connect = self._on_connect
        self.client.on_message = self._on_message
        self.client.on_disconnect = self._on_disconnect
        self.connected = False
        self.stats = {'received': 0, 'alerts': 0, 'forwarded': 0}
        self._try_kafka = True
        self.kafka_producer = None
    
    def _init_kafka(self):
        """Try to initialize Kafka producer."""
        try:
            from kafka import KafkaProducer
            self.kafka_producer = KafkaProducer(
                bootstrap_servers=KAFKA_BOOTSTRAP.split(','),
                value_serializer=lambda v: json.dumps(v, ensure_ascii=False).encode('utf-8'),
                retries=3,
            )
            logger.info(f"Kafka producer initialized: {KAFKA_BOOTSTRAP}")
        except Exception as e:
            logger.warning(f"Kafka unavailable, running in local mode: {e}")
            self._try_kafka = False
    
    def _on_connect(self, client, userdata, flags, rc):
        if rc == 0:
            self.connected = True
            client.subscribe('medical/vitals/#', qos=1)
            logger.info("Connected to MQTT broker, subscribed to medical/vitals/#")
        else:
            logger.error(f"MQTT connection failed: rc={rc}")
    
    def _on_disconnect(self, client, userdata, rc):
        self.connected = False
        logger.warning(f"Disconnected from MQTT broker (rc={rc})")
    
    def _on_message(self, client, userdata, msg):
        """Handle incoming MQTT message."""
        self.stats['received'] += 1
        
        try:
            data = json.loads(msg.payload.decode('utf-8'))
        except json.JSONDecodeError as e:
            logger.error(f"Invalid JSON on {msg.topic}: {e}")
            return
        
        # Run anomaly detection
        result = self.detector.process(data)
        
        # Log alerts
        if result['level_value'] > 0:
            self.stats['alerts'] += 1
            level = result['alert_level']
            patient = result['patient_id']
            alerts_str = '; '.join(result['alerts'])
            logger.warning(f"🚨 [{level}] Patient {patient}: {alerts_str}")
            
            # Immediately forward abnormal data to cloud
            self._forward_to_cloud(result, abnormal=True)
        else:
            # Normal data - will be aggregated and sent periodically
            pass
        
        # Always forward to cloud (aggregated in production, every reading in demo)
        self._forward_to_cloud(result, abnormal=False)
        self.stats['forwarded'] += 1
    
    def _forward_to_cloud(self, result: dict, abnormal: bool):
        """Forward data to cloud via Kafka or local logging."""
        topic = 'raw-data'
        if abnormal:
            topic = 'alerts'
        
        message = {
            'source': 'edge-gateway',
            'abnormal': abnormal,
            **result,
        }
        
        if self.kafka_producer:
            try:
                self.kafka_producer.send(topic, message)
            except Exception as e:
                logger.error(f"Kafka send failed: {e}")
        else:
            # Local mode: just log
            if abnormal:
                logger.info(f"[LOCAL] Alert for {result['patient_id']}: {result['alert_level']}")
    
    def connect_mqtt(self) -> bool:
        """Connect to MQTT broker with retry."""
        for attempt in range(10):
            try:
                logger.info(f"Connecting to MQTT broker (attempt {attempt+1})...")
                self.client.connect(MQTT_BROKER, MQTT_PORT, keepalive=60)
                self.client.loop_start()
                time.sleep(1)
                if self.connected:
                    return True
            except Exception as e:
                logger.warning(f"MQTT connect attempt {attempt+1} failed: {e}")
                time.sleep(2)
        return False
    
    def run(self):
        """Main gateway loop."""
        # Initialize Kafka (optional)
        self._init_kafka()
        
        # Connect to MQTT
        if not self.connect_mqtt():
            logger.error("Cannot start edge gateway without MQTT connection")
            return
        
        logger.info("Edge gateway running. Press Ctrl+C to stop.")
        
        # Periodic stats logging
        last_stats = time.time()
        while not stop_event.is_set():
            time.sleep(1)
            if time.time() - last_stats >= 30:
                logger.info(f"Stats: received={self.stats['received']}, "
                          f"alerts={self.stats['alerts']}, "
                          f"forwarded={self.stats['forwarded']}")
                last_stats = time.time()
        
        logger.info("Shutting down edge gateway...")
        self.client.loop_stop()
        self.client.disconnect()
        if self.kafka_producer:
            self.kafka_producer.close()


def signal_handler(signum, frame):
    stop_event.set()


def main():
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    gateway = EdgeGateway()
    gateway.run()


if __name__ == '__main__':
    main()
