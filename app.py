
import os
import json
import uuid
import datetime
from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from werkzeug.utils import secure_filename
from config import Config
from ai_service import analyze_contract

app = Flask(__name__, static_folder='static')
CORS(app)

# 提供 /css/ 和 /js/ 路径的静态文件
@app.route('/css/<path:filename>')
def serve_css(filename):
    return send_from_directory(os.path.join(app.root_path, 'static', 'css'), filename)

@app.route('/js/<path:filename>')
def serve_js(filename):
    return send_from_directory(os.path.join(app.root_path, 'static', 'js'), filename)

app.config['MAX_CONTENT_LENGTH'] = Config.MAX_CONTENT_LENGTH
app.config['UPLOAD_FOLDER'] = Config.UPLOAD_FOLDER
app.config['REVIEWS_FOLDER'] = Config.REVIEWS_FOLDER
app.config['OUTPUTS_FOLDER'] = Config.OUTPUTS_FOLDER

os.makedirs(Config.UPLOAD_FOLDER, exist_ok=True)
os.makedirs(Config.REVIEWS_FOLDER, exist_ok=True)
os.makedirs(Config.OUTPUTS_FOLDER, exist_ok=True)


def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in Config.ALLOWED_EXTENSIONS


def _load_reviews():
    """加载所有审查记录"""
    reviews = []
    if not os.path.exists(Config.REVIEWS_FOLDER):
        return reviews
    for fname in os.listdir(Config.REVIEWS_FOLDER):
        if fname.endswith('.json'):
            try:
                with open(os.path.join(Config.REVIEWS_FOLDER, fname), 'r', encoding='utf-8') as f:
                    data = json.load(f)
                    reviews.append(data)
            except:
                pass
    reviews.sort(key=lambda x: x.get('updated_at', ''), reverse=True)
    return reviews


def _save_review(data):
    """保存审查记录"""
    fname = f"{data['id']}.json"
    with open(os.path.join(Config.REVIEWS_FOLDER, fname), 'w', encoding='utf-8') as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def _read_file_content(filepath):
    """读取上传文件的内容（文本提取）"""
    ext = filepath.rsplit('.', 1)[1].lower() if '.' in filepath else ''
    try:
        if ext == 'txt':
            with open(filepath, 'r', encoding='utf-8', errors='ignore') as f:
                return f.read()
        elif ext in ('docx', 'doc'):
            try:
                from docx import Document
                doc = Document(filepath)
                return '\n'.join([p.text for p in doc.paragraphs if p.text.strip()])
            except ImportError:
                return "[提示：需要安装 python-docx 库才能解析 Word 文件]"
        elif ext == 'pdf':
            try:
                from PyPDF2 import PdfReader
                reader = PdfReader(filepath)
                return '\n'.join([page.extract_text() or '' for page in reader.pages])
            except ImportError:
                return "[提示：需要安装 PyPDF2 库才能解析 PDF 文件]"
    except:
        return "[文件读取失败]"
    return ""


# ====== API 路由 ======

@app.route('/')
def index():
    return app.send_static_file('index.html')


@app.route('/api/reviews', methods=['GET'])
def get_reviews():
    """获取所有审查记录列表"""
    reviews = _load_reviews()
    # 只返回摘要信息
    summary = [{
        'id': r['id'],
        'project_name': r.get('project_name', '未命名项目'),
        'supplier': r.get('supplier', ''),
        'estimate_amount': r.get('estimate_amount', ''),
        'budget_amount': r.get('budget_amount', ''),
        'contract_price': r.get('contract_price', ''),
        'supplier_source': r.get('supplier_source', ''),
        'status': r.get('status', '草稿'),
        'overall_risk': (r.get('result') or {}).get('checklist', {}).get('overall_risk', ''),
        'created_at': r.get('created_at', ''),
        'updated_at': r.get('updated_at', ''),
        'file_name': r.get('file_name', ''),
    } for r in reviews]
    return jsonify(summary)


@app.route('/api/reviews', methods=['POST'])
def create_review():
    """创建新审查"""
    data = request.json
    review_id = str(uuid.uuid4())[:8]
    now = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    review = {
        'id': review_id,
        'project_name': data.get('project_name', ''),
        'supplier': data.get('supplier', ''),
        'estimate_amount': data.get('estimate_amount', ''),
        'budget_amount': data.get('budget_amount', ''),
        'contract_price': data.get('contract_price', ''),
        'supplier_source': data.get('supplier_source', ''),
        'department': data.get('department', ''),
        'procurement_method': data.get('procurement_method', ''),
        'contract_type': data.get('contract_type', ''),
        'reviewer': data.get('reviewer', ''),
        'review_type': data.get('review_type', 'procurement'),
        'linked_review_id': data.get('linked_review_id', ''),
        'file_name': '',
        'file_path': '',
        'status': '草稿',
        'result': None,
        'created_at': now,
        'updated_at': now,
    }
    _save_review(review)
    return jsonify(review)


@app.route('/api/reviews/<review_id>', methods=['GET'])
def get_review(review_id):
    """获取单个审查详情"""
    reviews = _load_reviews()
    for r in reviews:
        if r['id'] == review_id:
            return jsonify(r)
    return jsonify({'error': '未找到'}), 404


@app.route('/api/reviews/<review_id>', methods=['PUT'])
def update_review(review_id):
    """更新审查信息"""
    reviews = _load_reviews()
    for i, r in enumerate(reviews):
        if r['id'] == review_id:
            data = request.json
            reviews[i].update(data)
            reviews[i]['updated_at'] = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            _save_review(reviews[i])
            return jsonify(reviews[i])
    return jsonify({'error': '未找到'}), 404


@app.route('/api/reviews/<review_id>', methods=['DELETE'])
def delete_review(review_id):
    """删除审查"""
    fpath = os.path.join(Config.REVIEWS_FOLDER, f"{review_id}.json")
    if os.path.exists(fpath):
        os.remove(fpath)
    return jsonify({'ok': True})


@app.route('/api/upload', methods=['POST'])
def upload_file():
    """上传合同文件"""
    if 'file' not in request.files:
        return jsonify({'error': '未选择文件'}), 400
    file = request.files['file']
    review_id = request.form.get('review_id', '')
    if file.filename == '':
        return jsonify({'error': '未选择文件'}), 400
    if file and allowed_file(file.filename):
        ext = file.filename.rsplit('.', 1)[1].lower()
        safe_name = f"{review_id}_{secure_filename(file.filename)}"
        filepath = os.path.join(Config.UPLOAD_FOLDER, safe_name)
        file.save(filepath)

        text = _read_file_content(filepath)

        return jsonify({
            'ok': True,
            'file_name': file.filename,
            'file_path': safe_name,
            'text_preview': text[:500] + '...' if len(text) > 500 else text,
            'text_length': len(text),
        })
    return jsonify({'error': '不支持的文件类型'}), 400


@app.route('/api/analyze', methods=['POST'])
def start_analyze():
    """执行 AI 审查"""
    data = request.json
    review_id = data.get('review_id', '')
    file_path = data.get('file_path', '')
    basic_info = data.get('basic_info', {})
    review_type = data.get('review_type', 'procurement')

    reviews = _load_reviews()
    review = None
    for r in reviews:
        if r['id'] == review_id:
            review = r
            break
    if not review:
        return jsonify({'error': '审查记录未找到'}), 404

    # 读取文本
    text = ''
    if file_path:
        full_path = os.path.join(Config.UPLOAD_FOLDER, file_path)
        if os.path.exists(full_path):
            text = _read_file_content(full_path)

    if not text:
        text = data.get('contract_text', '')

    # 加载关联采购审查结果（用于合同审查引用）
    linked_findings = None
    linked_id = data.get('linked_review_id', '') or review.get('linked_review_id', '')
    if linked_id and review_type == 'contract':
        for r in _load_reviews():
            if r['id'] == linked_id:
                chk = r.get('result', {}).get('checklist', {})
                if chk:
                    linked_findings = {
                        'project_name': r.get('project_name', ''),
                        'key_findings': chk.get('key_findings', []),
                        'recommendations': chk.get('recommendations', []),
                        'overall_risk': chk.get('overall_risk', ''),
                    }
                break

    # 调用 AI（区分采购审查/合同审查，传递关联审查上下文）
    result = analyze_contract(text, basic_info, review_type, linked_findings)

    review['result'] = result
    review['status'] = '已完成' if 'error' not in result else '需复核'
    review['updated_at'] = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
    _save_review(review)

    return jsonify(result)


@app.route('/api/reviews/<review_id>/report', methods=['GET'])
def get_report(review_id):
    """获取审查报告"""
    reviews = _load_reviews()
    for r in reviews:
        if r['id'] == review_id:
            return jsonify(r)
    return jsonify({'error': '未找到'}), 404


@app.route('/api/config', methods=['GET'])
def get_config():
    """获取当前 AI 配置状态"""
    return jsonify({
        'api_type': Config.AI_API_TYPE,
        'api_base': Config.AI_API_BASE,
        'model': Config.AI_MODEL,
        'configured': bool(Config.AI_API_KEY) and Config.AI_API_KEY != '这里填你的API密钥'
    })


@app.route('/api/config', methods=['POST'])
def update_config():
    """更新 AI 配置（仅运行时生效）"""
    data = request.json
    if 'api_key' in data:
        Config.AI_API_KEY = data['api_key']
    if 'api_base' in data:
        Config.AI_API_BASE = data['api_base']
    if 'model' in data:
        Config.AI_MODEL = data['model']
    return jsonify({'ok': True})


@app.route('/api/reviews/<review_id>/checklist', methods=['PUT'])
def update_checklist(review_id):
    """保存用户对审查清单的手动修改"""
    data = request.json
    reviews = _load_reviews()
    for i, r in enumerate(reviews):
        if r['id'] == review_id:
            if r.get('result') and r['result'].get('checklist'):
                r['result']['checklist']['sections'] = data.get('sections', r['result']['checklist']['sections'])
                # 重新计算 summary
                summary = {"total_items": 39, "compliant": 0, "non_compliant": 0, "pending": 0, "na": 0, "risk_high": 0, "risk_medium": 0, "risk_low": 0}
                for sec in r['result']['checklist']['sections']:
                    for item in sec.get('items', []):
                        c = item.get('is_compliant', '')
                        if c == '是': summary['compliant'] += 1
                        elif c == '否': summary['non_compliant'] += 1
                        elif c == '待确认': summary['pending'] += 1
                        elif c == '不适用': summary['na'] += 1
                        rl = item.get('risk_level', '')
                        if rl == '高': summary['risk_high'] += 1
                        elif rl == '中': summary['risk_medium'] += 1
                        elif rl == '低': summary['risk_low'] += 1
                r['result']['checklist']['summary'] = summary
                r['status'] = '已完成'
                r['updated_at'] = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
                _save_review(r)
                return jsonify(r)
    return jsonify({'error': '未找到'}), 404


@app.route('/api/reviews/<review_id>/publish', methods=['POST'])
def publish_report(review_id):
    """发布/定稿审查报告"""
    reviews = _load_reviews()
    for i, r in enumerate(reviews):
        if r['id'] == review_id:
            r['status'] = '已定稿'
            r['updated_at'] = datetime.datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            _save_review(r)
            return jsonify(r)
    return jsonify({'error': '未找到'}), 404




@app.route('/api/analyze_codex', methods=['POST'])
def start_codex_analysis():
    """Codex 分析：保存待分析请求，由 Codex 读取后写入结果"""
    data = request.json
    review_id = data.get('review_id', '')
    
    # 创建待分析标记文件
    flag_path = os.path.join(Config.REVIEWS_FOLDER, f"{review_id}.pending")
    with open(flag_path, 'w') as f:
        f.write('pending')
    
    return jsonify({'ok': True, 'message': '已提交给 Codex 分析，请告知 Codex 开始审查'})


if __name__ == '__main__':
    port = int(os.environ.get('PORT', Config.FLASK_PORT))
    print(f"启动合同审查 AI 工具...")
    print(f"访问地址: http://0.0.0.0:{port}")
    print(f"API 状态: {'已配置' if Config.AI_API_KEY != '这里填你的API密钥' else '未配置（使用演示数据）'}")
    app.run(
        host='0.0.0.0',
        port=port,
        debug=Config.FLASK_DEBUG
    )


@app.route('/api/download/<review_id>')
def download_file(review_id):
    """下载审查关联的文件"""
    reviews = _load_reviews()
    for r in reviews:
        if r['id'] == review_id:
            file_path = r.get('file_path', '')
            file_name = r.get('file_name', '')
            if file_path:
                full_path = os.path.join(Config.UPLOAD_FOLDER, file_path)
                if os.path.exists(full_path):
                    from flask import send_file
                    return send_file(full_path, as_attachment=True, download_name=file_name or file_path)
            return jsonify({'error': '文件未找到'}), 404
    return jsonify({'error': '审查记录未找到'}), 404
