from flask import Flask, render_template, request, jsonify, redirect, url_for
from database import get_db
import os
import cv2
import numpy as np
import base64
from datetime import datetime
from services.face_service import face_service

app = Flask(__name__)
app.secret_key = 'super_secret_key_attendance'

@app.route('/')
def login():
    return render_template('login.html')

@app.route('/dashboard')
def dashboard():
    conn = get_db()
    cursor = conn.cursor()
    # Fetch some stats for the dashboard
    cursor.execute('SELECT COUNT(*) FROM users WHERE is_active=1')
    total_students = cursor.fetchone()[0]
    
    cursor.execute("SELECT COUNT(DISTINCT user_id) FROM attendance WHERE date(timestamp) = date('now', 'localtime')")
    present_today = cursor.fetchone()[0]
    
    conn.close()
    
    stats = {
        'total_students': total_students,
        'present_today': present_today,
        'absent_today': total_students - present_today,
        'scans_today': present_today
    }
    return render_template('dashboard.html', stats=stats)

@app.route('/students')
def students():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM users')
    users = cursor.fetchall()
    conn.close()
    return render_template('students.html', students=users)

@app.route('/api/students', methods=['POST'])
def add_student():
    data = request.json
    try:
        conn = get_db()
        cursor = conn.cursor()
        
        # Save face image if provided
        face_path = None
        if data.get('face_image'):
            img_data = base64.b64decode(data['face_image'].split(',')[1])
            nparr = np.frombuffer(img_data, np.uint8)
            img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
            
            # Register face in FaceService
            success, msg = face_service.register_face(data['student_code'], img)
            if success:
                face_path = f"face_data/{data['student_code']}.npy"
            else:
                return jsonify({'success': False, 'message': f'فشل في التعرف على الوجه: {msg}'}), 400

        cursor.execute('''
            INSERT INTO users (student_code, full_name, department, rfid_tag, face_image_path)
            VALUES (?, ?, ?, ?, ?)
        ''', (data['student_code'], data['full_name'], data['department'], data.get('rfid_tag'), face_path))
        
        conn.commit()
        conn.close()
        return jsonify({'success': True, 'message': 'تم إضافة الطالب بنجاح'})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/students/<int:id>', methods=['DELETE'])
def delete_student(id):
    try:
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute('DELETE FROM users WHERE id = ?', (id,))
        conn.commit()
        conn.close()
        return jsonify({'success': True})
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/face_scanner')
def face_scanner():
    return render_template('face_scanner.html')

@app.route('/rfid_scanner')
def rfid_scanner():
    return render_template('rfid_scanner.html')

@app.route('/api/rfid', methods=['POST'])
def scan_rfid():
    data = request.json
    rfid = data.get('rfid')
    
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('SELECT * FROM users WHERE rfid_tag = ?', (rfid,))
    user = cursor.fetchone()
    
    if user:
        # Check if already scanned today
        cursor.execute("SELECT id FROM attendance WHERE user_id = ? AND date(timestamp) = date('now', 'localtime')", (user['id'],))
        if cursor.fetchone():
            conn.close()
            return jsonify({'success': True, 'already_scanned': True, 'user': dict(user)})
            
        cursor.execute('INSERT INTO attendance (user_id, scan_method, status) VALUES (?, ?, ?)', (user['id'], 'RFID', 'PRESENT'))
        conn.commit()
        conn.close()
        return jsonify({'success': True, 'already_scanned': False, 'user': dict(user)})
        
    conn.close()
    return jsonify({'success': False, 'message': 'بطاقة غير معروفة'}), 404

@app.route('/api/recognize', methods=['POST'])
def recognize_face():
    data = request.json
    if 'image' not in data:
        return jsonify({'success': False, 'message': 'No image provided'}), 400
        
    img_data = base64.b64decode(data['image'].split(',')[1])
    nparr = np.frombuffer(img_data, np.uint8)
    img = cv2.imdecode(nparr, cv2.IMREAD_COLOR)
    
    student_id, box, confidence = face_service.recognize_face(img)
    
    if student_id:
        conn = get_db()
        cursor = conn.cursor()
        cursor.execute('SELECT * FROM users WHERE student_code = ?', (student_id,))
        user = cursor.fetchone()
        
        if user:
            # Check if already scanned today
            cursor.execute("SELECT id FROM attendance WHERE user_id = ? AND date(timestamp) = date('now', 'localtime')", (user['id'],))
            already_scanned = cursor.fetchone() is not None
            
            if not already_scanned:
                cursor.execute('INSERT INTO attendance (user_id, scan_method, status) VALUES (?, ?, ?)', (user['id'], 'FACE', 'PRESENT'))
                conn.commit()
            
            conn.close()
            return jsonify({
                'success': True, 
                'user': dict(user), 
                'confidence': confidence,
                'already_scanned': already_scanned,
                'time': datetime.now().strftime("%I:%M %p")
            })
            
    return jsonify({'success': False, 'message': 'لم يتم التعرف على الوجه'})

@app.route('/api/recent_logs')
def recent_logs():
    conn = get_db()
    cursor = conn.cursor()
    cursor.execute('''
        SELECT u.full_name, u.department, a.timestamp, a.scan_method, a.status 
        FROM attendance a
        JOIN users u ON a.user_id = u.id
        ORDER BY a.timestamp DESC LIMIT 10
    ''')
    logs = [dict(row) for row in cursor.fetchall()]
    conn.close()
    return jsonify(logs)

@app.route('/reports')
def reports():
    return render_template('reports.html')

if __name__ == '__main__':
    # Ensure directories exist
    os.makedirs('face_data', exist_ok=True)
    app.run(host='0.0.0.0', port=8888, debug=True)
