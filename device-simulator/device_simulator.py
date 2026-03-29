"""
可穿戴设备模拟器 - Wearable Device Simulator
Simulates multiple patients with wearable devices sending health metrics via MQTT.
"""
import json
import time
import random
import math
import os
import sys
import signal
import logging
from datetime import datetime
from threading import Thread, Event

import paho.mqtt.client as mqtt
import numpy as np

logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(name)s] %(levelname)s - %(message)s')
logger = logging.getLogger('DeviceSimulator')

MQTT_BROKER = os.getenv('MQTT_BROKER', 'localhost')
MQTT_PORT = int(os.getenv('MQTT_PORT', '1883'))
NUM_PATIENTS = int(os.getenv('NUM_PATIENTS', '5'))
SAMPLE_RATE_HZ = float(os.getenv('SAMPLE_RATE_HZ', '1'))  # 1 Hz default
ABNORMAL_PROBABILITY = float(os.getenv('ABNORMAL_PROBABILITY', '0.05'))  # 5% chance

stop_event = Event()

# --- Physiological Data Generators ---

class VitalSignGenerator:
    """Generates realistic vital sign data with optional abnormal scenarios."""
    
    ABNORMAL_SCENARIOS = [
        'tachycardia',      # 心动过速 HR > 100
        'bradycardia',      # 心动过缓 HR < 60
        'hypoxemia',        # 低血氧 SpO2 < 90
        'hypertension',     # 高血压 BP > 140/90
        'fever',            # 发热 Temp > 38
    ]
    
    def __init__(self, patient_id: str):
        self.patient_id = patient_id
        self.base_hr = random.uniform(65, 85)
        self.base_spo2 = random.uniform(96, 99)
        self.base_sbp = random.uniform(110, 130)  # systolic
        self.base_dbp = random.uniform(70, 85)    # diastolic
        self.base_temp = random.uniform(36.2, 36.8)
        self.base_steps = 0
        self.active_scenario = None
        self.scenario_start = None
        self.scenario_duration = 0
        self._tick = 0
    
    def _maybe_trigger_abnormal(self):
        """Randomly trigger abnormal scenarios."""
        if self.active_scenario is None and random.random() < ABNORMAL_PROBABILITY:
            self.active_scenario = random.choice(self.ABNORMAL_SCENARIOS)
            self.scenario_start = self._tick
            self.scenario_duration = random.randint(10, 60)  # seconds
            logger.warning(f"Patient {self.patient_id}: Abnormal scenario triggered: {self.active_scenario}")
    
    def _is_abnormal_active(self):
        if self.active_scenario and (self._tick - self.scenario_start) < self.scenario_duration:
            return True
        if self.active_scenario:
            logger.info(f"Patient {self.patient_id}: Scenario {self.active_scenario} ended")
            self.active_scenario = None
        return False
    
    def generate_heart_rate(self) -> float:
        self._tick += 1
        self._maybe_trigger_abnormal()
        
        noise = np.random.normal(0, 2)
        # Circadian rhythm: lower at night, higher during day
        hour = datetime.now().hour
        circadian = 5 * math.sin((hour - 6) * math.pi / 12)
        
        hr = self.base_hr + circadian + noise
        
        if self._is_abnormal_active():
            if self.active_scenario == 'tachycardia':
                hr = random.uniform(110, 160)
            elif self.active_scenario == 'bradycardia':
                hr = random.uniform(40, 55)
        
        return round(max(30, min(200, hr)), 1)
    
    def generate_spo2(self) -> float:
        noise = np.random.normal(0, 0.3)
        spo2 = self.base_spo2 + noise
        
        if self._is_abnormal_active() and self.active_scenario == 'hypoxemia':
            spo2 = random.uniform(82, 89)
        
        return round(max(70, min(100, spo2)), 1)
    
    def generate_blood_pressure(self) -> dict:
        noise_sbp = np.random.normal(0, 3)
        noise_dbp = np.random.normal(0, 2)
        sbp = self.base_sbp + noise_sbp
        dbp = self.base_dbp + noise_dbp
        
        if self._is_abnormal_active() and self.active_scenario == 'hypertension':
            sbp = random.uniform(150, 200)
            dbp = random.uniform(95, 120)
        
        return {'systolic': round(sbp, 1), 'diastolic': round(dbp, 1)}
    
    def generate_temperature(self) -> float:
        noise = np.random.normal(0, 0.1)
        temp = self.base_temp + noise
        
        if self._is_abnormal_active() and self.active_scenario == 'fever':
            temp = random.uniform(38.0, 40.0)
        
        return round(max(35, min(42, temp)), 1)
    
    def generate_steps(self) -> int:
        hour = datetime.now().hour
        if 6 <= hour <= 22:
            steps = random.randint(0, 50)
        else:
            steps = random.randint(0, 2)
        self.base_steps += steps
        return self.base_steps
    
    def generate_all(self) -> dict:
        """Generate a complete vital signs reading."""
        bp = self.generate_blood_pressure()
        return {
            'patient_id': self.patient_id,
            'timestamp': datetime.utcnow().isoformat() + 'Z',
            'device_id': f'DEV-{self.patient_id}-001',
            'heart_rate': self.generate_heart_rate(),
            'spo2': self.generate_spo2(),
            'blood_pressure': bp,
            'temperature': self.generate_temperature(),
            'steps': self.generate_steps(),
            'abnormal': self.active_scenario is not None,
            'scenario': self.active_scenario,
        }


class DeviceSimulator:
    """Main simulator that manages multiple patient devices and publishes data via MQTT."""
    
    def __init__(self):
        self.patients = [f'P{i:04d}' for i in range(1, NUM_PATIENTS + 1)]
        self.generators = {pid: VitalSignGenerator(pid) for pid in self.patients}
        self.client = mqtt.Client(client_id=f'simulator-{random.randint(1000,9999)}', 
                                   protocol=mqtt.MQTTv311)
        self.client.on_connect = self._on_connect
        self.client.on_disconnect = self._on_disconnect
        self.connected = False
    
    def _on_connect(self, client, userdata, flags, rc):
        if rc == 0:
            self.connected = True
            logger.info(f"Connected to MQTT broker at {MQTT_BROKER}:{MQTT_PORT}")
        else:
            logger.error(f"Connection failed with code {rc}")
    
    def _on_disconnect(self, client, userdata, rc):
        self.connected = False
        logger.warning(f"Disconnected from MQTT broker (rc={rc})")
    
    def connect(self):
        """Connect to MQTT broker with retry."""
        max_retries = 10
        for attempt in range(max_retries):
            try:
                logger.info(f"Connecting to MQTT broker (attempt {attempt+1}/{max_retries})...")
                self.client.connect(MQTT_BROKER, MQTT_PORT, keepalive=60)
                self.client.loop_start()
                time.sleep(1)
                if self.connected:
                    return True
            except Exception as e:
                logger.warning(f"Connection attempt {attempt+1} failed: {e}")
                time.sleep(2)
        logger.error("Failed to connect to MQTT broker after all retries")
        return False
    
    def publish_data(self):
        """Publish vital signs for all patients."""
        for patient_id, generator in self.generators.items():
            data = generator.generate_all()
            topic = f'medical/vitals/{patient_id}'
            payload = json.dumps(data, ensure_ascii=False)
            
            result = self.client.publish(topic, payload, qos=1)
            if result.rc == mqtt.MQTT_ERR_SUCCESS:
                status = "⚠️ ABNORMAL" if data['abnormal'] else "✅"
                logger.debug(f"{status} Published to {topic}: HR={data['heart_rate']} SpO2={data['spo2']}")
            else:
                logger.error(f"Failed to publish to {topic}: rc={result.rc}")
    
    def run(self):
        """Main simulation loop."""
        if not self.connect():
            logger.error("Cannot start simulation without MQTT connection")
            return
        
        logger.info(f"Starting simulation: {NUM_PATIENTS} patients @ {SAMPLE_RATE_HZ}Hz")
        interval = 1.0 / SAMPLE_RATE_HZ
        
        while not stop_event.is_set():
            start = time.time()
            self.publish_data()
            elapsed = time.time() - start
            sleep_time = max(0, interval - elapsed)
            time.sleep(sleep_time)
        
        logger.info("Simulation stopped")
        self.client.loop_stop()
        self.client.disconnect()


def signal_handler(signum, frame):
    logger.info(f"Received signal {signum}, stopping...")
    stop_event.set()


def main():
    signal.signal(signal.SIGINT, signal_handler)
    signal.signal(signal.SIGTERM, signal_handler)
    
    simulator = DeviceSimulator()
    simulator.run()


if __name__ == '__main__':
    main()
