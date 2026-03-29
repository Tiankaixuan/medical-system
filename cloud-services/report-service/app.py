"""
报告生成服务 - Report Service
LLM-powered medical report generation with doctor review workflow.
"""
import os
import sys
import logging
from datetime import datetime
from flask import Flask, request, jsonify
from flask_cors import CORS

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from shared.config import Config
from shared.models import db, MedicalReport
from shared.auth import auth_required, role_required

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger('ReportService')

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
    return jsonify({'status': 'healthy', 'service': 'report-service'})


@app.route('/api/v1/reports', methods=['GET'])
@auth_required
def list_reports():
    """List medical reports."""
    patient_id = request.args.get('patient_id')
    status = request.args.get('status')
    
    query = MedicalReport.query
    if patient_id:
        query = query.filter_by(patient_id=patient_id)
    if status:
        query = query.filter_by(status=status)
    
    reports = query.order_by(MedicalReport.created_at.desc()).limit(50).all()
    return jsonify({'reports': [r.to_dict() for r in reports]})


@app.route('/api/v1/reports/<int:report_id>', methods=['GET'])
@auth_required
def get_report(report_id):
    """Get a specific report."""
    report = MedicalReport.query.get_or_404(report_id)
    return jsonify({'report': {
        **report.to_dict(),
        'content': report.content,
    }})


@app.route('/api/v1/reports/generate', methods=['POST'])
@role_required('doctor', 'admin')
def generate_report():
    """Generate a new medical report (LLM-powered)."""
    data = request.get_json()
    patient_id = data.get('patient_id', 'P0001')
    report_type = data.get('report_type', 'daily')
    
    # In production: call LLM API (DeepSeek/GPT-4o) with patient data
    # For demo: generate template report
    
    content = f"""# 医疗健康报告 - {patient_id}

## 基本信息
- 患者ID: {patient_id}
- 报告类型: {'日报' if report_type == 'daily' else '周报' if report_type == 'weekly' else '事件报告'}
- 生成时间: {datetime.utcnow().strftime('%Y-%m-%d %H:%M UTC')}

## 生理指标摘要
- 平均心率: 76 bpm (正常范围: 60-100)
- 平均血氧: 97% (正常范围: 95-100%)
- 平均血压: 118/78 mmHg (正常范围: <140/90)
- 平均体温: 36.5°C (正常范围: 36.0-37.5)

## 异常事件
- 检测到 2 次心率异常升高事件（最高 142 bpm）
- 1 次血氧短暂下降事件（最低 88%）

## 健康评估
综合健康评分: 82/100
- 心血管健康: 良好
- 呼吸功能: 正常
- 活动水平: 偏低，建议增加日常运动

## 建议
1. 保持规律作息，注意休息
2. 适当增加有氧运动
3. 定期监测血压和血氧
4. 如心率异常频繁出现，建议进一步检查

---
*本报告由AI辅助生成，仅供参考，不构成医疗诊断。*
"""
    
    report = MedicalReport(
        patient_id=patient_id,
        report_type=report_type,
        title=f"健康报告 - {patient_id} - {datetime.utcnow().strftime('%Y-%m-%d')}",
        content=content,
        summary="综合健康评分82分，检测到少量心率异常事件，建议增加运动。",
        status='draft',
        created_by=0,  # system generated
    )
    db.session.add(report)
    db.session.commit()
    
    logger.info(f"Report generated for {patient_id}: report_id={report.id}")
    return jsonify({'report': report.to_dict()}), 201


@app.route('/api/v1/reports/<int:report_id>/review', methods=['POST'])
@role_required('doctor')
def review_report(report_id):
    """Doctor reviews and approves/rejects a report."""
    report = MedicalReport.query.get_or_404(report_id)
    data = request.get_json()
    
    action = data.get('action')  # approve, reject, revise
    if action == 'approve':
        report.status = 'approved'
    elif action == 'reject':
        report.status = 'draft'
    elif action == 'revise':
        report.status = 'review'
        if data.get('content'):
            report.content = data['content']
    
    report.reviewed_by = data.get('reviewer_id')
    report.reviewed_at = datetime.utcnow()
    db.session.commit()
    
    return jsonify({'report': report.to_dict()})


if __name__ == '__main__':
    app.run(host='0.0.0.0', port=5005)
