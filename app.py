from flask import Flask, render_template, request, redirect, url_for, session, jsonify
import os
import psycopg2
import psycopg2.extras
from functools import wraps

app = Flask(__name__)
app.secret_key = os.getenv('FLASK_SECRET_KEY', 'change-me-in-production')

DB_CONFIG = {
    'host': os.getenv('DB_HOST', '127.0.0.1'),
    'port': int(os.getenv('DB_PORT', '5432')),
    'database': os.getenv('DB_NAME', 'Ministry of Digital Leisure'),
    'user': os.getenv('DB_USER', 'postgres'),
    'password': os.getenv('DB_PASSWORD', '')
}

def get_db():
    return psycopg2.connect(**DB_CONFIG)

# ── Декораторы защиты маршрутов ──
def login_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'username' not in session:
            return redirect(url_for('login'))
        return f(*args, **kwargs)
    return decorated

def partner_required(f):
    @wraps(f)
    def decorated(*args, **kwargs):
        if 'partner_id' not in session:
            return redirect(url_for('partner_login'))
        return f(*args, **kwargs)
    return decorated

# ═══════════════════════════════════════════
#  ADMIN AUTH
# ═══════════════════════════════════════════

@app.route('/', methods=['GET', 'POST'])
def login():
    error = None
    if request.method == 'POST':
        username = request.form.get('username', '').strip()
        password = request.form.get('password', '').strip()
        try:
            conn = get_db()
            cur = conn.cursor()
            cur.execute("SELECT fn_authenticate_user(%s, %s)", (username, password))
            result = cur.fetchone()[0]
            cur.close()
            conn.close()
            if result:
                session['username'] = username
                return redirect(url_for('dashboard'))
            else:
                error = 'Неверный логин или пароль'
        except Exception as e:
            error = f'Ошибка подключения к БД: {e}'
    return render_template('login.html', error=error)

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('login'))

# ═══════════════════════════════════════════
#  PARTNER AUTH
# ═══════════════════════════════════════════

@app.route('/partner', methods=['GET', 'POST'])
def partner_login():
    if 'partner_id' in session:
        return redirect(url_for('partner_dashboard'))
    error = None
    if request.method == 'POST':
        partner_id = request.form.get('partner_id', '').strip()
        password   = request.form.get('password', '').strip()
        try:
            pid = int(partner_id)
            conn = get_db()
            cur  = conn.cursor()
            cur.execute("SELECT fn_login_partner(%s::INTEGER, %s)", (pid, password))
            result = cur.fetchone()[0]
            if result:
                cur.execute("SELECT company_name FROM Tech_Partners WHERE partner_id = %s::INTEGER", (pid,))
                row = cur.fetchone()
                cur.close(); conn.close()
                session['partner_id']   = pid
                session['partner_name'] = row[0] if row else f'Партнёр #{pid}'
                return redirect(url_for('partner_dashboard'))
            else:
                cur.close(); conn.close()
                error = 'Неверный ID компании или пароль'
        except ValueError:
            error = 'ID компании должен быть числом (например: 101)'
        except Exception as e:
            error = f'Ошибка: {e}'
    return render_template('partner_login.html', error=error)

@app.route('/partner/logout')
def partner_logout():
    session.pop('partner_id', None)
    session.pop('partner_name', None)
    return redirect(url_for('partner_login'))

# ═══════════════════════════════════════════
#  PARTNER DASHBOARD
# ═══════════════════════════════════════════

@app.route('/partner/dashboard')
@partner_required
def partner_dashboard():
    partner_id   = session['partner_id']
    partner_name = session['partner_name']
    try:
        conn = get_db()
        cur  = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cur.execute("SELECT * FROM fn_get_partner_dashboard(%s::INTEGER)", (partner_id,))
        projects = cur.fetchall()
        # Используем fn_get_partner_requests для получения заявок партнёра
        cur.execute("SELECT * FROM fn_get_partner_requests(%s::INTEGER)", (partner_id,))
        requests_list = cur.fetchall()
        cur.close(); conn.close()
        return render_template('partner_dashboard.html',
                               partner_name=partner_name,
                               partner_id=partner_id,
                               projects=list(projects),
                               requests_list=list(requests_list))
    except Exception as e:
        return f"Ошибка загрузки данных: {e}", 500

@app.route('/partner/api/create_request', methods=['POST'])
@partner_required
def partner_create_request():
    data       = request.get_json()
    project_id = int(data.get('project_id'))
    req_type   = data.get('request_type')
    details    = data.get('details', '')
    amount     = float(data.get('amount', 0) or 0)
    partner_id = session['partner_id']
    try:
        conn = get_db()
        cur  = conn.cursor()
        cur.execute(
            "CALL pr_create_partner_request(%s::INTEGER, %s::INTEGER, %s::VARCHAR, %s::TEXT, %s::DECIMAL)",
            (partner_id, project_id, req_type, details, amount)
        )
        conn.commit()
        notices = conn.notices[:]
        cur.close(); conn.close()
        msg = notices[-1] if notices else 'Запрос успешно отправлен администратору.'
        return jsonify({'success': True, 'message': msg})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

# ═══════════════════════════════════════════
#  ADMIN DASHBOARD
# ═══════════════════════════════════════════

@app.route('/dashboard')
@login_required
def dashboard():
    return render_template('dashboard.html', username=session['username'])

@app.route('/api/partner_requests', methods=['POST'])
@login_required
def get_partner_requests():
    try:
        conn = get_db()
        cur  = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        # Используем новую функцию fn_get_all_partner_requests
        cur.execute("SELECT * FROM fn_get_all_partner_requests(NULL)")
        rows = cur.fetchall()
        cur.close(); conn.close()
        result = []
        for row in rows:
            d = dict(row)
            if d.get('created_at'):       d['created_at']       = str(d['created_at'])
            if d.get('requested_amount'): d['requested_amount'] = float(d['requested_amount'])
            result.append(d)
        return jsonify({'success': True, 'data': result})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

@app.route('/api/process_request', methods=['POST'])
@login_required
def process_request():
    data       = request.get_json()
    request_id = int(data.get('request_id'))
    action     = data.get('action')
    comment    = data.get('comment', '')
    try:
        conn = get_db()
        cur  = conn.cursor()
        # Теперь это ФУНКЦИЯ (возвращает TEXT с OK:/ERROR: префиксом)
        cur.execute(
            "SELECT fn_process_partner_request(%s::INTEGER, %s::VARCHAR, %s::TEXT)",
            (request_id, action, comment)
        )
        result_text = cur.fetchone()[0]
        conn.commit()
        cur.close(); conn.close()
        # fn возвращает 'OK: ...' или 'ERROR: ...'
        if result_text.startswith('OK:'):
            return jsonify({'success': True,  'message': result_text[4:].strip()})
        else:
            return jsonify({'success': False, 'message': result_text[7:].strip()})
    except Exception as e:
        try: conn.rollback()
        except: pass
        return jsonify({'success': False, 'message': str(e)})

# ═══════════════════════════════════════════
#  ADMIN API — функции и процедуры
# ═══════════════════════════════════════════

@app.route('/api/check_budget', methods=['POST'])
@login_required
def check_budget():
    data = request.get_json()
    project_id = int(data.get('project_id'))
    amount = float(data.get('amount'))
    try:
        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT fn_check_budget_integrity(%s::INTEGER, %s::DECIMAL)", (project_id, amount))
        result = cur.fetchone()[0]
        cur.close(); conn.close()
        if result:
            return jsonify({'success': True, 'result': True,  'message': '✅ Бюджет в норме — финансирование допустимо.'})
        else:
            return jsonify({'success': True, 'result': False, 'message': '❌ Превышен лимит бюджета департамента!'})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

@app.route('/api/security_score', methods=['POST'])
@login_required
def security_score():
    data = request.get_json()
    dept_id = int(data.get('dept_id'))
    try:
        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT name, fn_get_department_security_score(%s::INTEGER) as score FROM Departments WHERE department_id = %s::INTEGER", (dept_id, dept_id))
        row = cur.fetchone()
        cur.close(); conn.close()
        if row:
            return jsonify({'success': True, 'name': row[0], 'score': float(row[1])})
        else:
            return jsonify({'success': False, 'message': 'Департамент не найден'})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

@app.route('/api/partner_report', methods=['POST'])
@login_required
def partner_report():
    try:
        conn = get_db()
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cur.execute("SELECT * FROM fn_get_partner_performance_report()")
        rows = cur.fetchall()
        cur.close(); conn.close()
        return jsonify({'success': True, 'data': [dict(r) for r in rows]})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

@app.route('/api/index_funding', methods=['POST'])
@login_required
def index_funding():
    data = request.get_json()
    dept_id    = int(data.get('dept_id'))
    percentage = float(data.get('percentage'))
    try:
        conn = get_db()
        conn.autocommit = False
        cur = conn.cursor()
        cur.execute("CALL pr_index_department_funding(%s::INTEGER, %s::DECIMAL)", (dept_id, percentage))
        conn.commit()
        notices = conn.notices[:]
        cur.close(); conn.close()
        msg = notices[-1] if notices else 'Процедура выполнена успешно.'
        return jsonify({'success': True, 'message': msg})
    except Exception as e:
        try: conn.rollback()
        except: pass
        return jsonify({'success': False, 'message': str(e)})

@app.route('/api/archive_project', methods=['POST'])
@login_required
def archive_project():
    data = request.get_json()
    project_id = int(data.get('project_id'))
    try:
        conn = get_db()
        conn.autocommit = False
        cur = conn.cursor()
        cur.execute("CALL pr_archive_digital_project(%s::INTEGER)", (project_id,))
        conn.commit()
        notices = conn.notices[:]
        cur.close(); conn.close()
        msg = notices[-1] if notices else 'Проект успешно архивирован.'
        return jsonify({'success': True, 'message': msg})
    except Exception as e:
        try: conn.rollback()
        except: pass
        return jsonify({'success': False, 'message': str(e)})

@app.route('/api/renew_certificates', methods=['POST'])
@login_required
def renew_certificates():
    data = request.get_json()
    project_type = data.get('project_type')
    years = int(data.get('years'))
    try:
        conn = get_db()
        cur = conn.cursor()
        cur.execute("CALL pr_renew_expiring_certificates(%s::VARCHAR, %s::INTEGER)", (project_type, years))
        conn.commit()
        notices = conn.notices[:]
        cur.close(); conn.close()
        msg = notices[-1] if notices else 'Сертификаты обновлены.'
        return jsonify({'success': True, 'message': msg})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})
    
@app.route('/api/project_certificates', methods=['POST'])
@login_required
def project_certificates():
    try:
        conn = get_db()
        cur = conn.cursor(cursor_factory=psycopg2.extras.RealDictCursor)
        cur.execute("SELECT * FROM vw_project_certificates")
        rows = cur.fetchall()
        cur.close()
        conn.close()

        result = []
        for row in rows:
            d = dict(row)
            # Преобразуем даты в строки (если они есть)
            if d.get('issue_date'):
                d['issue_date'] = str(d['issue_date'])
            if d.get('expiry_date'):
                d['expiry_date'] = str(d['expiry_date'])
            result.append(d)

        return jsonify({'success': True, 'data': result})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

@app.route('/api/register', methods=['POST'])
@login_required
def register_user():
    data = request.get_json()
    username = data.get('username')
    password = data.get('password')
    try:
        conn = get_db()
        cur = conn.cursor()
        cur.execute("SELECT fn_register_user(%s, %s)", (username, password))
        conn.commit()
        cur.close(); conn.close()
        return jsonify({'success': True, 'message': f'Пользователь «{username}» зарегистрирован.'})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})

@app.route('/api/set_partner_password', methods=['POST'])
@login_required
def set_partner_password():
    data       = request.get_json()
    partner_id = int(data.get('partner_id'))
    password   = data.get('password')
    try:
        conn = get_db()
        cur  = conn.cursor()
        cur.execute("SELECT fn_set_partner_password(%s::INTEGER, %s)", (partner_id, password))
        conn.commit()
        cur.close(); conn.close()
        return jsonify({'success': True, 'message': f'Пароль для партнёра #{partner_id} установлен.'})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)})



if __name__ == '__main__':
    app.run(debug=True, port=5000)