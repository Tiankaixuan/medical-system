"""
用户服务 - User Service
Handles user registration, login, role management.
"""
import os
import sys
import logging
from flask import Flask, request, jsonify
from flask_cors import CORS

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from shared.config import Config
from shared.models import db, User
from shared.auth import hash_password, verify_password, generate_token, auth_required, role_required

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger('UserService')

app = Flask(__name__)
app.config.from_object(Config)
CORS(app)
db.init_app(app)

with app.app_context():
    try:
        db.create_all()
        # Create default admin if not exists
        if not User.query.filter_by(username='admin').first():
            admin = User(
                username='admin',
                email='admin@medical-iot.com',
                password_hash=hash_password('admin123'),
                role='admin',
                full_name='System Admin',
            )
            db.session.add(admin)
            
            # Create demo doctor
            doctor = User(
                username='doctor',
                email='doctor@medical-iot.com',
                password_hash=hash_password('doctor123'),
                role='doctor',
                full_name='Dr. Zhang Wei',
                department='Cardiology',
            )
            db.session.add(doctor)
            
            # Create demo patient
            patient = User(
                username='patient',
                email='patient@medical-iot.com',
                password_hash=hash_password('patient123'),
                role='patient',
                full_name='Li Ming',
            )
            db.session.add(patient)
            
            db.session.commit()
            logger.info("Default users created: admin/admin123, doctor/doctor123, patient/patient123")
    except Exception as e:
        logger.warning(f"DB init warning: {e}")


@app.route('/health', methods=['GET'])
def health():
    return jsonify({'status': 'healthy', 'service': 'user-service'})


@app.route('/api/v1/register', methods=['POST'])
def register():
    data = request.get_json()
    if not data or not data.get('username') or not data.get('password'):
        return jsonify({'error': 'Username and password required'}), 400
    
    if User.query.filter_by(username=data['username']).first():
        return jsonify({'error': 'Username already exists'}), 409
    
    user = User(
        username=data['username'],
        email=data.get('email', f"{data['username']}@medical-iot.com"),
        password_hash=hash_password(data['password']),
        role=data.get('role', 'patient'),
        full_name=data.get('full_name', ''),
        department=data.get('department'),
    )
    db.session.add(user)
    db.session.commit()
    
    token = generate_token(user.id, user.role)
    logger.info(f"User registered: {user.username} (role={user.role})")
    
    return jsonify({
        'message': 'Registration successful',
        'user': user.to_dict(),
        'token': token,
    }), 201


@app.route('/api/v1/login', methods=['POST'])
def login():
    data = request.get_json()
    if not data or not data.get('username') or not data.get('password'):
        return jsonify({'error': 'Username and password required'}), 400
    
    user = User.query.filter_by(username=data['username']).first()
    if not user or not verify_password(data['password'], user.password_hash):
        return jsonify({'error': 'Invalid credentials'}), 401
    
    if not user.is_active:
        return jsonify({'error': 'Account disabled'}), 403
    
    token = generate_token(user.id, user.role)
    logger.info(f"User logged in: {user.username}")
    
    return jsonify({
        'message': 'Login successful',
        'user': user.to_dict(),
        'token': token,
    })


@app.route('/api/v1/users', methods=['GET'])
@role_required('admin', 'doctor')
def list_users():
    role = request.args.get('role')
    query = User.query
    if role:
        query = query.filter_by(role=role)
    users = query.order_by(User.created_at.desc()).limit(100).all()
    return jsonify({'users': [u.to_dict() for u in users]})


@app.route('/api/v1/users/<int:user_id>', methods=['GET'])
@auth_required
def get_user(user_id):
    user = User.query.get_or_404(user_id)
    return jsonify({'user': user.to_dict()})


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5001)
