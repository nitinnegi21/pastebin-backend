from flask import Flask, request, jsonify, send_from_directory
from flask_cors import CORS
from pymongo import MongoClient
from datetime import datetime, timedelta
import uuid
import os
import time

app = Flask(__name__, static_folder='build', static_url_path='')
CORS(app)

# MongoDB setup
MONGO_URI = os.environ.get('MONGO_URI', 'mongodb://localhost:27017/')
client = MongoClient(MONGO_URI)
db = client['pastebin']
pastes_collection = db['pastes']

# Create index for automatic expiry
pastes_collection.create_index('expires_at', expireAfterSeconds=0)

TEST_MODE = os.environ.get('TEST_MODE') == '1'

def get_current_time():
    """Get current time, respecting test mode"""
    if TEST_MODE:
        test_now_ms = request.headers.get('x-test-now-ms')
        if test_now_ms:
            return datetime.fromtimestamp(int(test_now_ms) / 1000)
    return datetime.utcnow()

@app.route('/api/healthz', methods=['GET'])
def health_check():
    """Health check endpoint"""
    try:
        # Test database connection
        client.admin.command('ping')
        return jsonify({"ok": True}), 200
    except Exception as e:
        return jsonify({"ok": False, "error": str(e)}), 500

@app.route('/api/pastes', methods=['POST'])
def create_paste():
    """Create a new paste"""
    try:
        data = request.get_json()
        
        # Validate content
        if not data or 'content' not in data:
            return jsonify({"error": "content is required"}), 400
        
        content = data.get('content')
        if not isinstance(content, str) or not content.strip():
            return jsonify({"error": "content must be a non-empty string"}), 400
        
        # Validate ttl_seconds
        ttl_seconds = data.get('ttl_seconds')
        expires_at = None
        if ttl_seconds is not None:
            if not isinstance(ttl_seconds, int) or ttl_seconds < 1:
                return jsonify({"error": "ttl_seconds must be an integer >= 1"}), 400
            current_time = get_current_time()
            expires_at = current_time + timedelta(seconds=ttl_seconds)
        
        # Validate max_views
        max_views = data.get('max_views')
        if max_views is not None:
            if not isinstance(max_views, int) or max_views < 1:
                return jsonify({"error": "max_views must be an integer >= 1"}), 400
        
        # Generate unique ID
        paste_id = str(uuid.uuid4())[:8]
        
        # Create paste document
        paste_doc = {
            '_id': paste_id,
            'content': content,
            'created_at': get_current_time(),
            'expires_at': expires_at,
            'max_views': max_views,
            'view_count': 0
        }
        
        pastes_collection.insert_one(paste_doc)
        
        # Generate URL
        base_url = request.host_url.rstrip('/')
        paste_url = f"{base_url}/p/{paste_id}"
        
        return jsonify({
            "id": paste_id,
            "url": paste_url
        }), 201
        
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/api/pastes/<paste_id>', methods=['GET'])
def get_paste(paste_id):
    """Get a paste by ID (counts as a view)"""
    try:
        current_time = get_current_time()
        
        # Find paste
        paste = pastes_collection.find_one({'_id': paste_id})
        
        if not paste:
            return jsonify({"error": "Paste not found"}), 404
        
        # Check if expired by time
        if paste.get('expires_at') and paste['expires_at'] <= current_time:
            return jsonify({"error": "Paste has expired"}), 404
        
        # Check if view limit exceeded
        max_views = paste.get('max_views')
        if max_views is not None and paste['view_count'] >= max_views:
            return jsonify({"error": "View limit exceeded"}), 404
        
        # Increment view count
        pastes_collection.update_one(
            {'_id': paste_id},
            {'$inc': {'view_count': 1}}
        )
        
        # Calculate remaining views
        remaining_views = None
        if max_views is not None:
            remaining_views = max(0, max_views - paste['view_count'] - 1)
        
        # Format expires_at
        expires_at = None
        if paste.get('expires_at'):
            expires_at = paste['expires_at'].isoformat() + 'Z'
        
        return jsonify({
            "content": paste['content'],
            "remaining_views": remaining_views,
            "expires_at": expires_at
        }), 200
        
    except Exception as e:
        return jsonify({"error": str(e)}), 500

@app.route('/p/<paste_id>', methods=['GET'])
def view_paste_html(paste_id):
    """View paste as HTML"""
    try:
        current_time = get_current_time()
        
        # Find paste
        paste = pastes_collection.find_one({'_id': paste_id})
        
        if not paste:
            return '''
                <!DOCTYPE html>
                <html>
                <head><title>Paste Not Found</title></head>
                <body style="font-family: sans-serif; text-align: center; padding: 50px;">
                    <h1>404 - Paste Not Found</h1>
                    <p>This paste does not exist or has been deleted.</p>
                </body>
                </html>
            ''', 404
        
        # Check if expired by time
        if paste.get('expires_at') and paste['expires_at'] <= current_time:
            return '''
                <!DOCTYPE html>
                <html>
                <head><title>Paste Expired</title></head>
                <body style="font-family: sans-serif; text-align: center; padding: 50px;">
                    <h1>404 - Paste Expired</h1>
                    <p>This paste has expired and is no longer available.</p>
                </body>
                </html>
            ''', 404
        
        # Check if view limit exceeded (don't increment for HTML view)
        max_views = paste.get('max_views')
        if max_views is not None and paste['view_count'] >= max_views:
            return '''
                <!DOCTYPE html>
                <html>
                <head><title>View Limit Exceeded</title></head>
                <body style="font-family: sans-serif; text-align: center; padding: 50px;">
                    <h1>404 - View Limit Exceeded</h1>
                    <p>This paste has reached its view limit.</p>
                </body>
                </html>
            ''', 404
        
        # Escape HTML to prevent XSS
        import html
        safe_content = html.escape(paste['content'])
        
        # Build info section
        info_html = ''
        if max_views is not None:
            remaining = max(0, max_views - paste['view_count'])
            info_html += f'<div style="background: #fff3cd; padding: 10px; margin: 10px 0; border-radius: 5px;">Remaining views: {remaining}</div>'
        
        if paste.get('expires_at'):
            expires_str = paste['expires_at'].strftime('%Y-%m-%d %H:%M:%S UTC')
            info_html += f'<div style="background: #f8d7da; padding: 10px; margin: 10px 0; border-radius: 5px;">Expires: {expires_str}</div>'
        
        html_content = f'''
            <!DOCTYPE html>
            <html>
            <head>
                <meta charset="UTF-8">
                <meta name="viewport" content="width=device-width, initial-scale=1.0">
                <title>View Paste</title>
            </head>
            <body style="font-family: sans-serif; max-width: 900px; margin: 0 auto; padding: 20px;">
                <h1>Pastebin-Lite</h1>
                {info_html}
                <pre style="background: #f5f5f5; padding: 20px; border-radius: 5px; overflow-x: auto; white-space: pre-wrap; word-wrap: break-word;">{safe_content}</pre>
            </body>
            </html>
        '''
        
        return html_content, 200
        
    except Exception as e:
        return f'''
            <!DOCTYPE html>
            <html>
            <head><title>Error</title></head>
            <body style="font-family: sans-serif; text-align: center; padding: 50px;">
                <h1>Error</h1>
                <p>{html.escape(str(e))}</p>
            </body>
            </html>
        ''', 500

# Serve React app
@app.route('/', defaults={'path': ''})
@app.route('/<path:path>')
def serve_react(path):
    if path != "" and os.path.exists(os.path.join(app.static_folder, path)):
        return send_from_directory(app.static_folder, path)
    else:
        return send_from_directory(app.static_folder, 'index.html')

if __name__ == '__main__':
    port = int(os.environ.get('PORT', 5000))
    app.run(host='0.0.0.0', port=port, debug=False)