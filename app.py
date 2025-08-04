from flask import Flask, request, render_template, redirect, url_for, flash, send_file
from flask_login import LoginManager, UserMixin, login_user, login_required, logout_user, current_user
from flask_socketio import SocketIO, emit
from transformers import pipeline
from textblob import TextBlob
from vaderSentiment.vaderSentiment import SentimentIntensityAnalyzer
import pandas as pd
import sqlite3
from werkzeug.security import generate_password_hash, check_password_hash
import logging
from io import StringIO, BytesIO

app = Flask(__name__)
app.secret_key = 'your-secret-key-123'  # Replace with a secure key in production
socketio = SocketIO(app)
login_manager = LoginManager()
login_manager.init_app(app)
login_manager.login_view = 'login'

# Logging setup
logging.basicConfig(filename='app.log', level=logging.INFO)
logger = logging.getLogger(__name__)

# Initialize sentiment analysis tools
try:
    logger.info("Loading Hugging Face model...")
    sentiment_analyzer = pipeline("sentiment-analysis", model="distilbert-base-uncased-finetuned-sst-2-english")
    vader_analyzer = SentimentIntensityAnalyzer()
    logger.info("Models loaded successfully.")
except Exception as e:
    logger.error(f"Failed to load models: {e}")
    raise

# User database setup
def init_user_db():
    conn = sqlite3.connect('users.db')
    c = conn.cursor()
    c.execute('''CREATE TABLE IF NOT EXISTS users
                 (id INTEGER PRIMARY KEY, username TEXT UNIQUE, password TEXT)''')
    try:
        c.execute("INSERT INTO users (username, password) VALUES (?, ?)",
                  ('admin', generate_password_hash('password')))
        conn.commit()
    except sqlite3.IntegrityError:
        pass  # User already exists
    conn.close()

# Sentiment database setup
def init_sentiment_db():
    conn = sqlite3.connect('sentiment_data.db')
    c = conn.cursor()
    # Check existing schema
    c.execute("PRAGMA table_info(sentiments)")
    columns = [col[1] for col in c.fetchall()]
    required_columns = ['id', 'text', 'sentiment', 'score', 'vader_compound', 'timestamp']
    
    # If table exists but missing required columns (e.g., id), recreate it
    if columns and not all(col in columns for col in required_columns):
        logger.warning("Incorrect schema detected in sentiments table. Checking for data before recreating.")
        c.execute("SELECT COUNT(*) FROM sentiments")
        row_count = c.fetchone()[0]
        if row_count > 0:
            logger.warning(f"Existing {row_count} records in sentiments table will be lost due to schema update.")
        c.execute("DROP TABLE IF EXISTS sentiments")
    
    # Create table with id as primary key
    c.execute('''CREATE TABLE IF NOT EXISTS sentiments
                 (id INTEGER PRIMARY KEY AUTOINCREMENT,
                  text TEXT,
                  sentiment TEXT,
                  score REAL,
                  vader_compound REAL,
                  timestamp DATETIME DEFAULT CURRENT_TIMESTAMP)''')
    conn.commit()
    conn.close()

# User class for Flask-Login
class User(UserMixin):
    def __init__(self, username, id):
        self.id = id
        self.username = username

@login_manager.user_loader
def load_user(user_id):
    conn = sqlite3.connect('users.db')
    c = conn.cursor()
    c.execute("SELECT id, username FROM users WHERE id = ?", (user_id,))
    user_data = c.fetchone()
    conn.close()
    if user_data:
        return User(username=user_data[1], id=user_data[0])
    return None

@app.route('/register', methods=['GET', 'POST'])
def register():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        if not username or not password:
            flash('Username and password are required.', 'error')
            return render_template('register.html')
        
        conn = sqlite3.connect('users.db')
        c = conn.cursor()
        try:
            c.execute("INSERT INTO users (username, password) VALUES (?, ?)",
                      (username, generate_password_hash(password)))
            conn.commit()
            flash('Registration successful! Please log in.', 'success')
            return redirect(url_for('login'))
        except sqlite3.IntegrityError:
            flash('Username already exists.', 'error')
        finally:
            conn.close()
    return render_template('register.html')

@app.route('/login', methods=['GET', 'POST'])
def login():
    if current_user.is_authenticated:
        return redirect(url_for('index'))
    if request.method == 'POST':
        username = request.form.get('username')
        password = request.form.get('password')
        conn = sqlite3.connect('users.db')
        c = conn.cursor()
        c.execute("SELECT id, username, password FROM users WHERE username = ?", (username,))
        user_data = c.fetchone()
        conn.close()
        if user_data and check_password_hash(user_data[2], password):
            user = User(username=user_data[1], id=user_data[0])
            login_user(user)
            flash('Logged in successfully!', 'success')
            return redirect(url_for('index'))
        flash('Invalid username or password.', 'error')
    return render_template('login.html')

@app.route('/logout')
@login_required
def logout():
    logout_user()
    flash('Logged out successfully.', 'success')
    return redirect(url_for('login'))

@app.route('/', methods=['GET', 'POST'])
def index():
    if request.method == 'POST':
        text = request.form.get('text', '').strip()
        if not text:
            logger.warning("Empty text input received.")
            return render_template('index.html', error="Please enter text.")
        
        try:
            # Hugging Face analysis
            logger.info(f"Analyzing text: {text[:50]}...")
            result = sentiment_analyzer(text)[0]
            sentiment = result['label'].capitalize()
            score = result['score']
            
            # VADER analysis
            vader_result = vader_analyzer.polarity_scores(text)
            vader_compound = vader_result['compound']
            
            # Save to database
            conn = sqlite3.connect('sentiment_data.db')
            c = conn.cursor()
            c.execute("INSERT INTO sentiments (text, sentiment, score, vader_compound) VALUES (?, ?, ?, ?)",
                      (text, sentiment, score, vader_compound))
            conn.commit()
            conn.close()
            
            logger.info(f"Text analysis successful: sentiment={sentiment}, score={score}, vader_compound={vader_compound}")
            
            # Emit real-time result via WebSocket
            socketio.emit('sentiment_result', {
                'text': text,
                'sentiment': sentiment,
                'score': score,
                'vader_compound': vader_compound
            })
            
            return render_template('index.html', text=text, sentiment=sentiment, score=score, vader_compound=vader_compound)
        except Exception as e:
            logger.error(f"Error processing text: {str(e)}")
            return render_template('index.html', error=f"Error analyzing text: {str(e)}")
    return render_template('index.html')

@socketio.on('analyze_text')
def handle_analyze_text(data):
    text = data.get('text', '').strip()
    if not text:
        socketio.emit('sentiment_result', {'error': 'Text input cannot be empty.'})
        return
    try:
        result = sentiment_analyzer(text)[0]
        sentiment = result['label'].capitalize()
        score = result['score']
        vader_result = vader_analyzer.polarity_scores(text)
        vader_compound = vader_result['compound']
        conn = sqlite3.connect('sentiment_data.db')
        c = conn.cursor()
        c.execute('INSERT INTO analyses (user_id, text, sentiment, score, vader_compound) VALUES (?, ?, ?, ?, ?)',
                 (current_user.id if current_user.is_authenticated else None, text, sentiment, score, vader_compound))
        conn.commit()
        conn.close()
        socketio.emit('sentiment_result', {
            'text': text,
            'sentiment': sentiment,
            'score': score,
            'vader_compound': vader_compound
        })
        logging.info(f"WebSocket analyzing text: {text}, Sentiment: {sentiment}, Score: {score}, VADER: {vader_compound}")
    except Exception as e:
        socketio.emit('sentiment_result', {'error': f'Error analyzing text: {str(e)}'})
        logging.error(f"WebSocket error analyzing text: {str(e)}")
        
        
@app.route('/upload', methods=['POST'])
@login_required
def upload():
    try:
        logger.info(f"Upload request received from user: {current_user.username}")
        logger.info(f"Request headers: {dict(request.headers)}")
        logger.info(f"Request files: {list(request.files.keys())}")

        if 'file' not in request.files:
            logger.warning("No file part in request.")
            flash('No file provided.', 'error')
            return redirect(url_for('index'))

        file = request.files['file']
        logger.info(f"File name: {file.filename}, MIME type: {file.mimetype}")

        if file.filename == '':
            logger.warning("No file selected.")
            flash('No file selected.', 'error')
            return redirect(url_for('index'))

        # Check file size (10MB limit)
        file.seek(0, 2)
        file_size = file.tell()
        file.seek(0)
        logger.info(f"File size: {file_size} bytes")
        if file_size > 10 * 1024 * 1024:
            logger.warning(f"File too large: {file_size} bytes")
            flash('File size exceeds 10MB limit.', 'error')
            return redirect(url_for('index'))

        # Process file if it's a CSV
        if file.filename.endswith('.csv'):
            try:
                df = pd.read_csv(file, encoding='utf-8')
            except UnicodeDecodeError:
                logger.info("Trying latin1 encoding due to UTF-8 failure")
                file.seek(0)
                try:
                    df = pd.read_csv(file, encoding='latin1')
                except Exception as e:
                    logger.error(f"Failed to read CSV: {str(e)}")
                    flash(f'Error reading CSV file: {str(e)}', 'error')
                    return redirect(url_for('index'))
            except Exception as e:
                logger.error(f"Failed to read CSV: {str(e)}")
                flash(f'Error reading CSV file: {str(e)}', 'error')
                return redirect(url_for('index'))

            if 'text' not in df.columns:
                logger.error("CSV file missing 'text' column")
                flash('CSV file must contain a "text" column.', 'error')
                return redirect(url_for('index'))

            results = []
            for text in df['text']:
                if not isinstance(text, str) or not text.strip():
                    logger.warning(f"Skipping invalid text: {text}")
                    continue
                try:
                    result = sentiment_analyzer(text)[0]
                    vader_result = vader_analyzer.polarity_scores(text)
                    sentiment = result['label'].capitalize()
                    score = result['score']
                    vader_compound = vader_result['compound']

                    results.append({
                        'text': text,
                        'sentiment': sentiment,
                        'score': score,
                        'vader_compound': vader_compound
                    })

                    # Save to database
                    conn = sqlite3.connect('sentiment_data.db')
                    c = conn.cursor()
                    c.execute("INSERT INTO sentiments (text, sentiment, score, vader_compound) VALUES (?, ?, ?, ?)",
                              (text, sentiment, score, vader_compound))
                    conn.commit()
                    conn.close()

                    logger.info(f"Processed text: {text[:50]}... sentiment={sentiment}")
                except Exception as e:
                    logger.error(f"Error processing text: {str(e)}")
                    continue

            if not results:
                logger.warning("No valid text entries processed.")
                flash('No valid text entries found in CSV.', 'error')
                return redirect(url_for('index'))

            # Save results to CSV
            df_results = pd.DataFrame(results)
            df_results.to_csv('analyzed_results.csv', index=False)
            logger.info(f"Batch analysis completed: {len(results)} entries processed.")

            flash('CSV file uploaded and analyzed successfully.', 'success')
            return render_template('index.html', batch_results=results)
        else:
            # For non-CSV files, provide feedback
            logger.info(f"Non-CSV file uploaded: {file.filename}")
            flash(f'File "{file.filename}" uploaded, but only CSV files can be analyzed for sentiment.', 'info')
            return redirect(url_for('index'))

    except Exception as e:
        logger.error(f"Unexpected error in upload: {str(e)}")
        flash(f'Error processing file: {str(e)}', 'error')
        return redirect(url_for('index'))

@app.route('/analytics')
@login_required
def analytics():
    try:
        conn = sqlite3.connect('sentiment_data.db')
        df = pd.read_sql_query("SELECT * FROM sentiments", conn)
        conn.close()
        
        # Initialize summary and avg_scores
        summary = {'Positive': 0, 'Negative': 0, 'Neutral': 0}
        avg_scores = {'Positive': 0.0, 'Negative': 0.0, 'Neutral': 0.0}
        
        if not df.empty:
            # Sentiment summary
            sentiment_counts = df['sentiment'].value_counts().to_dict()
            for sentiment in summary:
                summary[sentiment] = sentiment_counts.get(sentiment, 0)
            
            # Average scores
            avg_scores.update(df.groupby('sentiment')['score'].mean().fillna(0.0).to_dict())
            
            # Time-series data for chart
            df['timestamp'] = pd.to_datetime(df['timestamp'])
            time_series = df.groupby([df['timestamp'].dt.date, 'sentiment']).size().unstack().fillna(0).to_dict()
            
            # Date range for filtering
            min_date = df['timestamp'].min().strftime('%Y-%m-%d')
            max_date = df['timestamp'].max().strftime('%Y-%m-%d')
        else:
            time_series = {'Positive': {}, 'Negative': {}, 'Neutral': {}}
            min_date = None
            max_date = None
        
        # Raw data for table
        sentiments = df.to_dict('records')
        
        logger.info(f"Analytics loaded: {len(sentiments)} entries")
        return render_template('analytics.html', summary=summary, avg_scores=avg_scores, time_series=time_series, sentiments=sentiments, min_date=min_date, max_date=max_date)
    except Exception as e:
        logger.error(f"Analytics error: {str(e)}")
        return render_template('analytics.html', error=f"Error loading analytics: {str(e)}", summary={'Positive': 0, 'Negative': 0, 'Neutral': 0}, avg_scores={'Positive': 0.0, 'Negative': 0.0, 'Neutral': 0.0}, time_series={'Positive': {}, 'Negative': {}, 'Neutral': {}}, sentiments=[], min_date=None, max_date=None)

@app.route('/delete_analysis/<int:id>', methods=['POST'])
@login_required
def delete_analysis(id):
    try:
        conn = sqlite3.connect('sentiment_data.db')
        c = conn.cursor()
        # Check if record exists
        c.execute("SELECT id FROM sentiments WHERE id = ?", (id,))
        if not c.fetchone():
            conn.close()
            logger.warning(f"Attempted to delete non-existent record ID: {id}")
            flash(f'Analysis record with ID {id} not found.', 'error')
            return redirect(url_for('analytics'))
        
        # Delete record
        c.execute("DELETE FROM sentiments WHERE id = ?", (id,))
        conn.commit()
        conn.close()
        logger.info(f"User {current_user.username} deleted analysis record ID: {id}")
        flash('Analysis record deleted successfully.', 'success')
        return redirect(url_for('analytics'))
    except Exception as e:
        logger.error(f"Error deleting analysis record ID {id}: {str(e)}")
        flash(f'Error deleting analysis record: {str(e)}', 'error')
        return redirect(url_for('analytics'))

@app.route('/delete_all_analyses', methods=['POST'])
@login_required
def delete_all_analyses():
    try:
        conn = sqlite3.connect('sentiment_data.db')
        c = conn.cursor()
        # Check if table has records
        c.execute("SELECT COUNT(*) FROM sentiments")
        row_count = c.fetchone()[0]
        if row_count == 0:
            conn.close()
            logger.info("No records to delete in sentiments table")
            flash('No analysis records to delete.', 'info')
            return redirect(url_for('analytics'))
        
        # Delete all records
        c.execute("DELETE FROM sentiments")
        conn.commit()
        conn.close()
        logger.info(f"User {current_user.username} deleted all {row_count} analysis records")
        flash('All analysis records deleted successfully.', 'success')
        return redirect(url_for('analytics'))
    except Exception as e:
        logger.error(f"Error deleting all analysis records: {str(e)}")
        flash(f'Error deleting all analysis records: {str(e)}', 'error')
        return redirect(url_for('analytics'))

@app.route('/export_analytics')
@login_required
def export_analytics():
    try:
        conn = sqlite3.connect('sentiment_data.db')
        # Query all sentiments for the current user is not applicable here since user_id isn't in sentiments
        # Instead, export all records or filter by a date range if needed
        df = pd.read_sql_query("SELECT id, text, sentiment, score, vader_compound, timestamp FROM sentiments", conn)
        conn.close()

        if df.empty:
            flash('No analysis data available to export.', 'error')
            logging.warning('Export failed: No analysis data available')
            return redirect(url_for('analytics'))

        # Use BytesIO for in-memory CSV
        output = BytesIO()
        df.to_csv(output, index=False, encoding='utf-8')
        output.seek(0)

        logging.info('Successfully exported analytics to CSV')
        return send_file(
            output,
            mimetype='text/csv',
            as_attachment=True,
            download_name='analyzed_results.csv'
        )
    except Exception as e:
        flash(f'Error exporting analytics: {str(e)}', 'error')
        logging.error(f'Error exporting analytics: {str(e)}')
        return redirect(url_for('analytics'))

if __name__ == '__main__':
    init_user_db()
    init_sentiment_db()
    socketio.run(app, debug=True)