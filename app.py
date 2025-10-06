from flask import Flask, render_template, request, jsonify, session, redirect, url_for
from flask_pymongo import PyMongo
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from bson.objectid import ObjectId
from datetime import datetime
import os

app = Flask(__name__)
app.config['SECRET_KEY'] = '1234567890'
app.config['MONGO_URI'] = 'mongodb+srv://shaikabdulrahiman:BITTU@abdul.phqgiob.mongodb.net/?retryWrites=true&w=majority&appName=abdul'
app.config['UPLOAD_FOLDER'] = 'static/uploads'
app.config['MAX_CONTENT_LENGTH'] = 16 * 1024 * 1024  # 16MB max file size

mongo = PyMongo(app)

# Ensure upload folder exists
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

ALLOWED_EXTENSIONS = {'png', 'jpg', 'jpeg', 'gif', 'webp'}

def allowed_file(filename):
    return '.' in filename and filename.rsplit('.', 1)[1].lower() in ALLOWED_EXTENSIONS

# ==================== CUSTOMER ROUTES ====================

@app.route('/')
def index():
    return render_template('index.html')

@app.route('/customer/register', methods=['GET', 'POST'])
def customer_register():
    if request.method == 'POST':
        data = request.json
        
        # Check if user already exists
        if mongo.db.customers.find_one({'email': data['email']}):
            return jsonify({'success': False, 'message': 'Email already registered'}), 400
        
        # Create new customer
        customer = {
            'name': data['name'],
            'email': data['email'],
            'phone': data['phone'],
            'password': generate_password_hash(data['password']),
            'created_at': datetime.utcnow()
        }
        
        mongo.db.customers.insert_one(customer)
        return jsonify({'success': True, 'message': 'Registration successful'})
    
    return render_template('customer_register.html')

@app.route('/customer/login', methods=['GET', 'POST'])
def customer_login():
    if request.method == 'POST':
        data = request.json
        customer = mongo.db.customers.find_one({'email': data['email']})
        
        if customer and check_password_hash(customer['password'], data['password']):
            session['customer_id'] = str(customer['_id'])
            session['customer_name'] = customer['name']
            session['user_type'] = 'customer'
            return jsonify({'success': True, 'message': 'Login successful'})
        
        return jsonify({'success': False, 'message': 'Invalid credentials'}), 401
    
    return render_template('customer_login.html')

@app.route('/customer/dashboard')
def customer_dashboard():
    if 'customer_id' not in session:
        return redirect(url_for('customer_login'))
    
    return render_template('customer_dashboard.html')

@app.route('/customer/menu')
def customer_menu():
    if 'customer_id' not in session:
        return redirect(url_for('customer_login'))
    
    items = list(mongo.db.menu_items.find({'available': True}))
    for item in items:
        item['_id'] = str(item['_id'])
    
    return render_template('customer_menu.html', items=items)

@app.route('/customer/book-table', methods=['GET', 'POST'])
def book_table():
    if 'customer_id' not in session:
        return redirect(url_for('customer_login'))
    
    if request.method == 'POST':
        data = request.json
        
        booking = {
            'customer_id': session['customer_id'],
            'customer_name': session['customer_name'],
            'date': data['date'],
            'time': data['time'],
            'guests': int(data['guests']),
            'special_request': data.get('special_request', ''),
            'status': 'pending',
            'created_at': datetime.utcnow()
        }
        
        result = mongo.db.bookings.insert_one(booking)
        return jsonify({'success': True, 'booking_id': str(result.inserted_id)})
    
    return render_template('customer_booking.html')

@app.route('/customer/bookings')
def customer_bookings():
    if 'customer_id' not in session:
        return redirect(url_for('customer_login'))
    
    bookings = list(mongo.db.bookings.find({'customer_id': session['customer_id']}).sort('created_at', -1))
    for booking in bookings:
        booking['_id'] = str(booking['_id'])
    
    return jsonify({'success': True, 'bookings': bookings})

@app.route('/customer/feedback', methods=['POST'])
def submit_feedback():
    if 'customer_id' not in session:
        return jsonify({'success': False, 'message': 'Not authenticated'}), 401
    
    data = request.json
    
    feedback = {
        'customer_id': session['customer_id'],
        'customer_name': session['customer_name'],
        'rating': int(data['rating']),
        'comment': data['comment'],
        'response': None,
        'created_at': datetime.utcnow()
    }
    
    mongo.db.feedbacks.insert_one(feedback)
    return jsonify({'success': True, 'message': 'Feedback submitted successfully'})

# ==================== OWNER ROUTES ====================

@app.route('/owner/login', methods=['GET', 'POST'])
def owner_login():
    if request.method == 'POST':
        data = request.json
        
        # Static credentials for owner
        if data['username'] == 'admin' and data['password'] == 'admin123':
            session['owner'] = True
            session['user_type'] = 'owner'
            return jsonify({'success': True, 'message': 'Login successful'})
        
        return jsonify({'success': False, 'message': 'Invalid credentials'}), 401
    
    return render_template('owner_login.html')

@app.route('/owner/dashboard')
def owner_dashboard():
    if 'owner' not in session:
        return redirect(url_for('owner_login'))
    
    # Get statistics
    total_items = mongo.db.menu_items.count_documents({})
    pending_bookings = mongo.db.bookings.count_documents({'status': 'pending'})
    total_feedbacks = mongo.db.feedbacks.count_documents({})
    total_customers = mongo.db.customers.count_documents({})
    
    stats = {
        'total_items': total_items,
        'pending_bookings': pending_bookings,
        'total_feedbacks': total_feedbacks,
        'total_customers': total_customers
    }
    
    return render_template('owner_dashboard.html', stats=stats)

@app.route('/owner/menu', methods=['GET'])
def owner_menu():
    if 'owner' not in session:
        return redirect(url_for('owner_login'))
    
    items = list(mongo.db.menu_items.find())
    for item in items:
        item['_id'] = str(item['_id'])
    
    return render_template('owner_menu.html', items=items)

@app.route('/owner/menu/add', methods=['POST'])
def add_menu_item():
    if 'owner' not in session:
        return jsonify({'success': False, 'message': 'Not authenticated'}), 401
    
    name = request.form.get('name')
    description = request.form.get('description')
    price = request.form.get('price')
    category = request.form.get('category')
    
    image_path = 'default.jpg'
    if 'image' in request.files:
        file = request.files['image']
        if file and allowed_file(file.filename):
            filename = secure_filename(file.filename)
            filename = f"{datetime.utcnow().timestamp()}_{filename}"
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], filename))
            image_path = filename
    
    item = {
        'name': name,
        'description': description,
        'price': float(price),
        'category': category,
        'image': image_path,
        'likes': [],
        'available': True,
        'created_at': datetime.utcnow()
    }
    
    mongo.db.menu_items.insert_one(item)
    return jsonify({'success': True, 'message': 'Item added successfully'})

@app.route('/owner/menu/delete/<item_id>', methods=['DELETE'])
def delete_menu_item(item_id):
    if 'owner' not in session:
        return jsonify({'success': False, 'message': 'Not authenticated'}), 401
    
    mongo.db.menu_items.delete_one({'_id': ObjectId(item_id)})
    return jsonify({'success': True, 'message': 'Item deleted successfully'})

@app.route('/owner/menu/toggle/<item_id>', methods=['PUT'])
def toggle_menu_item(item_id):
    if 'owner' not in session:
        return jsonify({'success': False, 'message': 'Not authenticated'}), 401
    
    item = mongo.db.menu_items.find_one({'_id': ObjectId(item_id)})
    mongo.db.menu_items.update_one(
        {'_id': ObjectId(item_id)},
        {'$set': {'available': not item['available']}}
    )
    return jsonify({'success': True, 'message': 'Item updated successfully'})


@app.route('/customer/menu/like/<item_id>', methods=['POST'])
def like_menu_item(item_id):
    if 'customer_id' not in session:
        return jsonify({'success': False, 'message': 'Not authenticated'}), 401

    customer_id = session['customer_id']
    item = mongo.db.menu_items.find_one({'_id': ObjectId(item_id)})
    if not item:
        return jsonify({'success': False, 'message': 'Item not found'}), 404

    likes = item.get('likes', [])
    if customer_id in likes:
        # unlike
        mongo.db.menu_items.update_one({'_id': ObjectId(item_id)}, {'$pull': {'likes': customer_id}})
        action = 'unliked'
    else:
        # like
        mongo.db.menu_items.update_one({'_id': ObjectId(item_id)}, {'$push': {'likes': customer_id}})
        action = 'liked'

    item = mongo.db.menu_items.find_one({'_id': ObjectId(item_id)})
    like_count = len(item.get('likes', []))
    return jsonify({'success': True, 'action': action, 'likes': like_count})

@app.route('/owner/bookings')
def owner_bookings():
    if 'owner' not in session:
        return redirect(url_for('owner_login'))
    
    bookings = list(mongo.db.bookings.find().sort('created_at', -1))
    for booking in bookings:
        booking['_id'] = str(booking['_id'])
    
    return render_template('owner_bookings.html', bookings=bookings)

@app.route('/owner/bookings/update/<booking_id>', methods=['PUT'])
def update_booking_status(booking_id):
    if 'owner' not in session:
        return jsonify({'success': False, 'message': 'Not authenticated'}), 401
    
    data = request.json
    mongo.db.bookings.update_one(
        {'_id': ObjectId(booking_id)},
        {'$set': {'status': data['status']}}
    )
    return jsonify({'success': True, 'message': 'Booking updated successfully'})

@app.route('/owner/feedbacks')
def owner_feedbacks():
    if 'owner' not in session:
        return redirect(url_for('owner_login'))
    
    feedbacks = list(mongo.db.feedbacks.find().sort('created_at', -1))
    for feedback in feedbacks:
        feedback['_id'] = str(feedback['_id'])
    
    return render_template('owner_feedbacks.html', feedbacks=feedbacks)

@app.route('/owner/feedbacks/respond/<feedback_id>', methods=['PUT'])
def respond_feedback(feedback_id):
    if 'owner' not in session:
        return jsonify({'success': False, 'message': 'Not authenticated'}), 401
    
    data = request.json
    mongo.db.feedbacks.update_one(
        {'_id': ObjectId(feedback_id)},
        {'$set': {'response': data['response'], 'responded_at': datetime.utcnow()}}
    )
    return jsonify({'success': True, 'message': 'Response submitted successfully'})

# ==================== COMMON ROUTES ====================

@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('index'))

if __name__ == '__main__':
    app.run(debug=True, port=5000)