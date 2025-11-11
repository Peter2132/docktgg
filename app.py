from flask import Flask, Response, request, jsonify
import prometheus_client
from prometheus_client import Counter, Histogram, Gauge, generate_latest
import random
import time
import threading
import sqlite3
import os
from datetime import datetime
import logging

app = Flask(__name__)


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


def init_db():
    conn = sqlite3.connect('metrics.db')
    cursor = conn.cursor()
    cursor.execute('''
        CREATE TABLE IF NOT EXISTS metrics_state (
            metric_name TEXT PRIMARY KEY,
            value REAL,
            updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    ''')
    conn.commit()
    conn.close()

init_db()


def save_metric(name, value):
    try:
        conn = sqlite3.connect('metrics.db')
        cursor = conn.cursor()
        cursor.execute('''
            INSERT OR REPLACE INTO metrics_state (metric_name, value, updated_at)
            VALUES (?, ?, ?)
        ''', (name, value, datetime.now()))
        conn.commit()
        conn.close()
    except Exception as e:
        logger.error(f"Error saving metric {name}: {e}")

def load_metric(name, default=0):
    try:
        conn = sqlite3.connect('metrics.db')
        cursor = conn.cursor()
        cursor.execute('SELECT value FROM metrics_state WHERE metric_name = ?', (name,))
        result = cursor.fetchone()
        conn.close()
        return result[0] if result else default
    except Exception as e:
        logger.error(f"Error loading metric {name}: {e}")
        return default


REQUEST_COUNT = Counter(
    'http_requests_total', 
    'Total HTTP Requests', 
    ['method', 'endpoint', 'status_code']
)

REQUEST_DURATION = Histogram(
    'http_request_duration_seconds',
    'HTTP request duration in seconds',
    ['method', 'endpoint'],
    buckets=[0.01, 0.05, 0.1, 0.5, 1.0, 2.0]
)

MEMORY_USAGE = Gauge(
    'memory_usage_bytes',
    'Memory usage of the application'
)


ACTIVE_USERS = Gauge(
    'app_active_users',
    'Number of currently active users'
)

ORDERS_PROCESSING = Gauge(
    'app_orders_processing',
    'Number of orders currently being processed'
)

DATABASE_SIZE = Gauge(
    'app_database_size_bytes',
    'Size of application database in bytes'
)


ACTIVE_USERS.set(load_metric('active_users', 50))
ORDERS_PROCESSING.set(load_metric('orders_processing', 5))
DATABASE_SIZE.set(load_metric('database_size', 1024000))


user_sessions = {}
order_queue = []

@app.before_request
def before_request():
    request.start_time = time.time()

@app.after_request
def after_request(response):
    if hasattr(request, 'start_time'):
        duration = time.time() - request.start_time
        REQUEST_DURATION.labels(
            method=request.method,
            endpoint=request.endpoint or 'unknown'
        ).observe(duration)
    
    REQUEST_COUNT.labels(
        method=request.method,
        endpoint=request.path,
        status_code=response.status_code
    ).inc()
    
    return response

def update_metrics():
    """Фоновая задача для обновления метрик"""
    while True:
        try:
            
            active_count = random.randint(45, 155)
            ACTIVE_USERS.set(active_count)
            save_metric('active_users', active_count)
            
            
            orders_count = random.randint(3, 22)
            ORDERS_PROCESSING.set(orders_count)
            save_metric('orders_processing', orders_count)
            
           
            db_size = os.path.getsize('metrics.db') if os.path.exists('metrics.db') else 1024000
            DATABASE_SIZE.set(db_size)
            save_metric('database_size', db_size)
            
            
            memory_used = random.randint(100000000, 500000000) 
            MEMORY_USAGE.set(memory_used)
            
            time.sleep(10) 
            
        except Exception as e:
            logger.error(f"Error in metrics update: {e}")
            time.sleep(30)

@app.route('/')
def home():
    """Главная страница"""
    time.sleep(random.uniform(0.01, 0.1))  
    return jsonify({
        'status': 'success',
        'message': 'Welcome to Monitoring App',
        'endpoints': {
            '/metrics': 'Prometheus metrics',
            '/api/users': 'User management',
            '/api/orders': 'Order processing',
            '/health': 'Health check'
        }
    })

@app.route('/api/users')
def get_users():
    """API для работы с пользователями"""

    time.sleep(random.uniform(0.05, 0.2))
    

    user_id = f"user_{random.randint(1000, 9999)}"
    user_sessions[user_id] = time.time()
    

    current_time = time.time()
    expired_users = [uid for uid, ts in user_sessions.items() if current_time - ts > 600]
    for uid in expired_users:
        user_sessions.pop(uid, None)
    
    return jsonify({
        'active_users': len(user_sessions),
        'total_sessions_today': random.randint(500, 1500)
    })

@app.route('/api/orders', methods=['GET', 'POST'])
def handle_orders():
    """API для работы с заказами"""
    if request.method == 'POST':
 
        time.sleep(random.uniform(0.1, 0.3))
        order_id = f"order_{random.randint(10000, 99999)}"
        order_queue.append({'id': order_id, 'created_at': time.time()})
        

        if len(order_queue) > 25:
            order_queue.pop(0)
            
        return jsonify({'order_id': order_id, 'status': 'processing'})
    
    else:

        time.sleep(random.uniform(0.05, 0.15))
        return jsonify({
            'orders_processing': len(order_queue),
            'recent_orders': [o['id'] for o in order_queue[-5:]]
        })

@app.route('/health')
def health_check():
    """Health check endpoint"""
    return jsonify({
        'status': 'healthy',
        'timestamp': datetime.now().isoformat(),
        'version': '1.0.0'
    })

@app.route('/metrics')
def metrics():
    """Endpoint для Prometheus"""
    return Response(generate_latest(), mimetype='text/plain')

@app.route('/simulate/error')
def simulate_error():
    """Эндпоинт для симуляции ошибок (для тестирования алертов)"""
    time.sleep(2.0)  
    return jsonify({'error': 'Simulated high latency'}), 500



if __name__ == '__main__':

    metrics_thread = threading.Thread(target=update_metrics, daemon=True)
    metrics_thread.start()
    
    logger.info("Starting Flask application with metrics...")
    app.run(host='0.0.0.0', port=5000, debug=False)