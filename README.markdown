# Sentiment Analysis for B2B Support

A Flask-based web application for real-time and batch sentiment analysis of customer support text using Hugging Face's DistilBERT and VADER sentiment models. The project supports user authentication, real-time analysis via WebSocket, batch CSV uploads, and analytics visualization.

## Table of Contents
- [Features](#features)
- [Installation](#installation)
- [Usage](#usage)
- [API Documentation with Postman](#api-documentation-with-postman)
- [Contributing](#contributing)
- [License](#license)

## Features
- Real-time sentiment analysis with text input.
- Batch analysis of CSV files (max 10MB).
- User authentication (login/register/logout).
- Analytics dashboard with sentiment summaries and charts.
- Export analyzed data as CSV.
- WebSocket integration for live results.

## Installation
1. **Clone the Repository**:
   ```bash
   git clone https://github.com/your-username/sentiment-analysis.git
   cd sentiment-analysis
   ```

2. **Set Up a Virtual Environment**:
   ```bash
   python -m venv venv
   source venv/bin/activate  # On Windows: venv\Scripts\activate
   ```

3. **Install Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

4. **Initialize Databases**:
   - The application uses SQLite databases (`users.db` and `sentiment_data.db`).
   - Run the application to automatically initialize them:
     ```bash
     python app.py
     ```

5. **Run the Application**:
   ```bash
   python app.py
   ```
   - Access the app at `http://localhost:5000`.

## Usage
- **Register/Login**: Create an account or log in with `admin`/`password` (default credentials).
- **Analyze Text**: Enter text in the home page’s textarea for real-time sentiment analysis.
- **Batch Analysis**: Upload a CSV file with a `text` column for batch processing (authenticated users only).
- **View Analytics**: Check the `/analytics` page for sentiment summaries and charts.
- **Export Data**: Download analyzed data as a CSV from the `/analytics` page.

## API Documentation with Postman
To test the API endpoints, use Postman to interact with the application. A Postman collection is provided to simplify testing.

### Prerequisites
- Install [Postman](https://www.postman.com/downloads/).
- Clone this repository to access the Postman collection JSON file.

### Setting Up Postman
1. **Import the Collection**:
   - Download the Postman collection file: `sentiment-analysis.postman_collection.json` (available in the repository’s root).
   - In Postman, click **Import** > **File** > select `sentiment-analysis.postman_collection.json`.
   - This imports requests for all API endpoints (`/`, `/upload`, `/analytics`, `/login`, `/register`, `/logout`, `/export_analytics`).

2. **Set Up Environment Variables**:
   - In Postman, create a new environment (e.g., `Sentiment Analysis Local`).
   - Add the following variables:
     | Key          | Value                     | Description                              |
     |--------------|---------------------------|------------------------------------------|
     | `baseURL`    | `http://localhost:5000`   | Base URL of the running Flask app        |
     | `username`   | `admin`                   | Default username for testing             |
     | `password`   | `password`                | Default password for testing             |
     | `authToken`  | (empty initially)         | Session cookie for authenticated requests |
   - Save the environment and select it in Postman.

3. **Authentication**:
   - Send a `POST` request to `/login` using the `username` and `password` variables:
     - **URL**: `{{baseURL}}/login`
     - **Body** (x-www-form-urlencoded):
       ```
       username={{username}}
       password={{password}}
       ```
     - After a successful login, extract the session cookie (`session`) from the response headers.
     - In Postman, add a script to the `/login` request’s **Tests** tab to save the cookie:
       ```javascript
       const cookie = pm.response.headers.get('Set-Cookie');
       if (cookie) {
           const sessionCookie = cookie.split(';')[0];
           pm.environment.set('authToken', sessionCookie);
       }
       ```
     - For subsequent requests requiring authentication (`/upload`, `/analytics`, `/export_analytics`, `/logout`), include the `authToken` in the request headers:
       ```
       Cookie: {{authToken}}
       ```

4. **Example Requests**:
   - **Analyze Text (`POST /`)**:
     - **URL**: `{{baseURL}}/`
     - **Body** (x-www-form-urlencoded):
       ```
       text=This is a great product!
       ```
     - Response: HTML with sentiment results (parsed by Postman).
   - **Upload CSV (`POST /upload`)**:
     - **URL**: `{{baseURL}}/upload`
     - **Headers**: `Cookie: {{authToken}}`
     - **Body** (form-data):
       ```
       file: (select a CSV file with a "text" column)
       ```
     - Response: HTML with batch results or error message.
   - **View Analytics (`GET /analytics`)**:
     - **URL**: `{{baseURL}}/analytics`
     - **Headers**: `Cookie: {{authToken}}`
     - Response: HTML with analytics dashboard.
   - **Export Analytics (`GET /export_analytics`)**:
     - **URL**: `{{baseURL}}/export_analytics`
     - **Headers**: `Cookie: {{authToken}}`
     - Response: CSV file download.

5. **Testing Tips**:
   - Ensure the Flask app is running locally (`http://localhost:5000`).
   - Use a test CSV file with a `text` column, e.g.:
     ```csv
     text
     "This is a great product!"
     "I am very disappointed with the service."
     ```
   - Check Postman’s **Console** for request/response details.
   - If testing a deployed app, update `baseURL` to the deployed URL (e.g., `https://your-app.onrender.com`).

### Postman Collection
The collection includes all API endpoints with preconfigured requests. To share with your team:
- In Postman, click the “…” icon on the collection > **Share** > generate a shareable link or export as JSON.
- Ensure team members are invited to your Postman workspace if sharing privately.

For detailed Postman usage, refer to the [Postman Documentation](https://learning.postman.com/docs/getting-started/introduction/).[](https://learning.postman.com/docs/publishing-your-api/documenting-your-api/)

## Contributing
- Fork the repository.
- Create a new branch (`git checkout -b feature/your-feature`).
- Commit changes (`git commit -m "Add your feature"`).
- Push to the branch (`git push origin feature/your-feature`).
- Open a pull request.

See `CONTRIBUTING.md` for detailed guidelines.

## License
MIT License. See `LICENSE` for details.