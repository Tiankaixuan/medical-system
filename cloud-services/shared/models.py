"""SQLAlchemy database models."""
from datetime import datetime
from flask_sqlalchemy import SQLAlchemy

db = SQLAlchemy()

class User(db.Model):
    __tablename__ = 'users'
    
    id = db.Column(db.Integer, primary_key=True)
    username = db.Column(db.String(64), unique=True, nullable=False, index=True)
    email = db.Column(db.String(128), unique=True, nullable=False)
    password_hash = db.Column(db.String(256), nullable=False)
    role = db.Column(db.String(32), nullable=False, default='patient')  # patient, doctor, admin
    full_name = db.Column(db.String(128))
    department = db.Column(db.String(64))  # for doctors
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    is_active = db.Column(db.Boolean, default=True)
    
    def to_dict(self):
        return {
            'id': self.id,
            'username': self.username,
            'email': self.email,
            'role': self.role,
            'full_name': self.full_name,
            'department': self.department,
            'created_at': self.created_at.isoformat(),
            'is_active': self.is_active,
        }


class Device(db.Model):
    __tablename__ = 'devices'
    
    id = db.Column(db.Integer, primary_key=True)
    device_id = db.Column(db.String(64), unique=True, nullable=False, index=True)
    patient_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    device_type = db.Column(db.String(32), default='wearable')
    status = db.Column(db.String(16), default='active')  # active, inactive, error
    last_heartbeat = db.Column(db.DateTime)
    firmware_version = db.Column(db.String(16))
    registered_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    patient = db.relationship('User', backref='devices')
    
    def to_dict(self):
        return {
            'id': self.id,
            'device_id': self.device_id,
            'patient_id': self.patient_id,
            'device_type': self.device_type,
            'status': self.status,
            'last_heartbeat': self.last_heartbeat.isoformat() if self.last_heartbeat else None,
            'firmware_version': self.firmware_version,
            'registered_at': self.registered_at.isoformat(),
        }


class Alert(db.Model):
    __tablename__ = 'alerts'
    
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.String(64), nullable=False, index=True)
    alert_level = db.Column(db.String(16), nullable=False)  # YELLOW, ORANGE, RED
    alert_type = db.Column(db.String(64))
    message = db.Column(db.Text)
    vital_data = db.Column(db.JSON)  # snapshot of vital signs
    acknowledged = db.Column(db.Boolean, default=False)
    acknowledged_by = db.Column(db.Integer, db.ForeignKey('users.id'), nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    
    def to_dict(self):
        return {
            'id': self.id,
            'patient_id': self.patient_id,
            'alert_level': self.alert_level,
            'alert_type': self.alert_type,
            'message': self.message,
            'vital_data': self.vital_data,
            'acknowledged': self.acknowledged,
            'created_at': self.created_at.isoformat(),
        }


class AuditLog(db.Model):
    __tablename__ = 'audit_logs'
    
    id = db.Column(db.Integer, primary_key=True)
    user_id = db.Column(db.Integer, db.ForeignKey('users.id'))
    action = db.Column(db.String(64), nullable=False)
    resource = db.Column(db.String(128))
    details = db.Column(db.Text)
    ip_address = db.Column(db.String(45))
    created_at = db.Column(db.DateTime, default=datetime.utcnow)


class MedicalReport(db.Model):
    __tablename__ = 'medical_reports'
    
    id = db.Column(db.Integer, primary_key=True)
    patient_id = db.Column(db.String(64), nullable=False, index=True)
    report_type = db.Column(db.String(32), default='daily')  # daily, weekly, incident
    title = db.Column(db.String(256))
    content = db.Column(db.Text)  # LLM generated text
    summary = db.Column(db.Text)
    pdf_url = db.Column(db.String(512))
    status = db.Column(db.String(16), default='draft')  # draft, review, approved, published
    created_by = db.Column(db.Integer)  # 0 = system generated
    reviewed_by = db.Column(db.Integer, nullable=True)
    created_at = db.Column(db.DateTime, default=datetime.utcnow)
    reviewed_at = db.Column(db.DateTime, nullable=True)
    
    def to_dict(self):
        return {
            'id': self.id,
            'patient_id': self.patient_id,
            'report_type': self.report_type,
            'title': self.title,
            'summary': self.summary,
            'status': self.status,
            'pdf_url': self.pdf_url,
            'created_at': self.created_at.isoformat(),
            'reviewed_at': self.reviewed_at.isoformat() if self.reviewed_at else None,
        }
