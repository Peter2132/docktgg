from flask import Flask, request, jsonify
import requests
import os
import logging
from datetime import datetime

app = Flask(__name__)


logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

TELEGRAM_BOT_TOKEN = os.getenv('TELEGRAM_BOT_TOKEN')
TELEGRAM_CHAT_ID = os.getenv('TELEGRAM_CHAT_ID')

if not TELEGRAM_BOT_TOKEN:
    logger.error("CRITICAL: TELEGRAM_BOT_TOKEN environment variable is not set!")

if not TELEGRAM_CHAT_ID:
    logger.error("CRITICAL: TELEGRAM_CHAT_ID environment variable is not set!")

alert_cache = {}

def send_telegram_message(message, parse_mode='HTML'):
    """Отправка сообщения в Telegram"""
    if not TELEGRAM_BOT_TOKEN or not TELEGRAM_CHAT_ID:
        logger.error("Cannot send Telegram message: credentials not configured")
        return False
        
    url = f"https://api.telegram.org/bot{TELEGRAM_BOT_TOKEN}/sendMessage"
    payload = {
        'chat_id': TELEGRAM_CHAT_ID,
        'text': message,
        'parse_mode': parse_mode
    }
    
    try:
        response = requests.post(url, json=payload, timeout=10)
        if response.status_code == 200:
            logger.info("Telegram message sent successfully")
            return True
        else:
            logger.error(f"Telegram API error: {response.status_code} - {response.text}")
            return False
    except Exception as e:
        logger.error(f"Error sending Telegram message: {e}")
        return False

def send_email_alert(alert_data):
    """Имитация отправки email"""
    logger.info(f"EMAIL ALERT: {alert_data}")
    return True

def format_alert_message(alert):
    """Форматирование сообщения об алерте"""
    status = alert.get('status', 'unknown')  
    labels = alert.get('labels', {})
    annotations = alert.get('annotations', {})
    
    alertname = labels.get('alertname', 'Unknown Alert')
    severity = labels.get('severity', 'unknown')
    service = labels.get('service', 'unknown')
    
    summary = annotations.get('summary', 'No summary provided')
    description = annotations.get('description', 'No description provided')
    
    real_status = status  
    
    status_icons = {
        'firing': '🚨',
        'resolved': '✅', 
        'pending': '',
        'normal': ''
    }
    
    icon = status_icons.get(real_status, '📢')
    
    message = f"{icon} <b>Alert Status: {real_status.upper()}</b>\n\n"
    message += f"<b>Alert:</b> {alertname}\n"
    message += f"<b>Severity:</b> {severity.upper()}\n"
    message += f"<b>Service:</b> {service}\n"
    message += f"<b>Summary:</b> {summary}\n"
    
    if description and description != 'No description provided':
        message += f"<b>Description:</b> {description}\n"
    

    if real_status == 'pending':
        message += "\n <i>Alert is PENDING - monitoring if condition persists</i>\n"
    elif real_status == 'normal':
        message += "\n <i>Service is operating NORMALLY</i>\n"
    elif real_status == 'resolved':
        message += "\n✅ <i>Alert condition has been RESOLVED</i>\n"
    elif real_status == 'firing':
        message += "\n🚨 <i>Immediate attention REQUIRED</i>\n"
    
    message += f"<b>Time:</b> {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}\n"
    
    return message

@app.route('/alert', methods=['POST'])
def handle_alert():
    """Обработчик вебхуков от Alertmanager"""
    try:
        data = request.get_json()
        logger.info(f"Received alert: {data}")
        
        if not data:
            return jsonify({'status': 'error', 'message': 'No data received'}), 400
        
        alerts_sent = 0
        
        for alert in data.get('alerts', []):
            alert_key = f"{alert['labels'].get('alertname', '')}_{alert['labels'].get('service', '')}_{alert['labels'].get('severity', '')}"
            
            current_status = alert.get('status', 'unknown')
            cached_status = alert_cache.get(alert_key)

            logger.info(f"Processing alert: {alert_key}, Status: {current_status}")
            logger.info(f"Raw Alert JSON: {alert}") 

            if cached_status == current_status:
                logger.info(f"Skipping duplicate alert: {alert_key} - {current_status}")
                continue

            alert_cache[alert_key] = current_status

            telegram_message = format_alert_message(alert)
            telegram_success = send_telegram_message(telegram_message)

            if telegram_success:
                alerts_sent += 1
                logger.info(f"Alert sent successfully: {alert_key} - {current_status}")
            else:
                logger.error(f"Failed to send alert: {alert_key}")

        
        return jsonify({
            'status': 'success', 
            'alerts_processed': alerts_sent,
            'message': f'Processed {alerts_sent} alerts'
        })
        
    except Exception as e:
        logger.error(f"Error processing alert: {e}")
        return jsonify({'status': 'error', 'message': str(e)}), 500

@app.route('/health', methods=['GET'])
def health_check():
    """Health check для бота"""
    bot_status = "configured" if TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID else "misconfigured"
    
    return jsonify({
        'status': 'healthy',
        'service': 'telegram-alert-bot', 
        'bot_configuration': bot_status,
        'timestamp': datetime.now().isoformat()
    })

if __name__ == '__main__':
    if TELEGRAM_BOT_TOKEN and TELEGRAM_CHAT_ID:
        logger.info("Telegram Alert Bot starting with configured credentials")
    else:
        logger.warning("Telegram Alert Bot starting with missing credentials - alerts will fail!")
    
    app.run(host='0.0.0.0', port=8080, debug=False)