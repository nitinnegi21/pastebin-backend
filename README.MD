# Pastebin-Lite

A simple pastebin application that allows users to create and share text snippets with optional expiry times and view limits.

## Features

- Create text pastes with arbitrary content
- Optional time-based expiry (TTL)
- Optional view-count limits
- Shareable URLs for each paste
- Clean, responsive UI

## Tech Stack

### Backend
- **Python 3.9+**
- **Flask** - Web framework
- **MongoDB** - Database for persistent storage
- **PyMongo** - MongoDB driver

### Frontend
- **React** - UI framework
- **Tailwind CSS** - Styling
- **Axios** - HTTP client

## Persistence Layer

This application uses **MongoDB** as its persistence layer. MongoDB was chosen because:

- It provides persistent storage that survives across serverless function invocations
- Native TTL support via TTL indexes for automatic document expiration
- Flexible schema for storing paste metadata
- Easy horizontal scaling for production use
- Atomic operations for view count increments

The application connects to MongoDB using the `MONGO_URI` environment variable. For deployment, you can use MongoDB Atlas (free tier available) or any other MongoDB hosting service.

## Running Locally

### Prerequisites

- Python 3.9 or higher
- Node.js 14+ and npm
- MongoDB instance (local or remote)

### Backend Setup

1. Navigate to the backend directory:
```bash
cd backend
```

2. Create a virtual environment:
```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

3. Install dependencies:
```bash
pip install -r requirements.txt
```

4. Create a `.env` file:
```bash
MONGO_URI=mongodb://localhost:27017/
PORT=5000
TEST_MODE=0
```

5. Start the Flask server:
```bash
python app.py
```

The backend will run on `http://localhost:5000`

### Frontend Setup

1. Navigate to the frontend directory:
```bash
cd frontend
```

2. Install dependencies:
```bash
npm install
```

3. Create a `.env` file:
```bash
REACT_APP_API_URL=http://localhost:5000
```

4. Start the development server:
```bash
npm start
```

The frontend will run on `http://localhost:3000`

## Deployment

### Backend Deployment (Vercel/Heroku/Railway)

1. Set environment variables:
   - `MONGO_URI`: Your MongoDB connection string
   - `TEST_MODE`: Set to `1` for test mode, `0` for production

2. For Vercel, create a `vercel.json`:
```json
{
  "builds": [
    {
      "src": "app.py",
      "use": "@vercel/python"
    }
  ],
  "routes": [
    {
      "src": "/(.*)",
      "dest": "app.py"
    }
  ]
}
```

### Frontend Deployment (Vercel)

1. Build the production bundle:
```bash
npm run build
```

2. Set the environment variable:
   - `REACT_APP_API_URL`: Your deployed backend URL

3. Deploy to Vercel:
```bash
vercel --prod
```

## API Documentation

### Health Check
```
GET /api/healthz
```
Returns `{ "ok": true }` with HTTP 200 if service is healthy.

### Create Paste
```
POST /api/pastes
Content-Type: application/json

{
  "content": "string (required)",
  "ttl_seconds": 60 (optional, integer >= 1),
  "max_views": 5 (optional, integer >= 1)
}
```

Response:
```json
{
  "id": "abc123",
  "url": "https://your-app.com/p/abc123"
}
```

### Get Paste (API)
```
GET /api/pastes/:id
```

Response:
```json
{
  "content": "string",
  "remaining_views": 4,
  "expires_at": "2026-01-01T00:00:00.000Z"
}
```

### View Paste (HTML)
```
GET /p/:id
```
Returns HTML page with paste content or 404 if unavailable.

## Test Mode

For automated testing, set `TEST_MODE=1` environment variable. This enables deterministic time testing using the `x-test-now-ms` header.

## Important Design Decisions

1. **View Counting**: API fetches (`/api/pastes/:id`) increment the view count, while HTML views (`/p/:id`) do not to avoid double-counting when users access via the web interface.

2. **MongoDB TTL Index**: Uses MongoDB's native TTL index feature for automatic cleanup of expired pastes.

3. **Atomic Operations**: View count increments use MongoDB's `$inc` operator to ensure thread-safety under concurrent access.

4. **Test Mode Support**: Implements deterministic time handling for automated testing via the `x-test-now-ms` header.

5. **HTML Escaping**: All paste content is HTML-escaped before rendering to prevent XSS attacks.

6. **Error Handling**: Consistent 404 responses for all unavailable paste scenarios (expired, view limit exceeded, not found).

## Project Structure

```
pastebin-lite/
├── backend/
│   ├── app.py              # Flask application
│   ├── requirements.txt    # Python dependencies
│   └── .env               # Environment variables
├── frontend/
│   ├── src/
│   │   ├── App.js         # Main React component
│   │   └── index.js       # Entry point
│   ├── package.json       # Node dependencies
│   └── .env              # Frontend environment variables
└── README.md             # This file
```

## License

MIT