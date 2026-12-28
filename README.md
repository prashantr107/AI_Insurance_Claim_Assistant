# AI Insurance Claims Assistant

A full-stack application for insurance claims processing powered by Gemini AI.

## Architecture

- **Frontend**: React, Vite, Tailwind CSS, React Router, Chart.js, Axios
- **Backend**: FastAPI, SQLAlchemy, PyJWT, Google Generative AI (Gemini)
- **Database**: SQLite (Default) or MySQL
- **Reports**: PDF Generation using reportlab

## Pre-requisites

- Python 3.9+
- Node.js 18+ (for frontend)
- Gemini API Key

## Setup Instructions

### 1. Backend Setup

1. Open a terminal and navigate to the `backend` folder:
   ```bash
   cd backend
   ```
2. Create and activate a virtual environment:
   ```bash
   python -m venv venv
   # On Windows:
   venv\Scripts\activate
   # On macOS/Linux:
   source venv/bin/activate
   ```
3. Install dependencies:
   ```bash
   pip install -r requirements.txt
   ```
   Default uses SQLite for easy setup. To use MySQL, change `DATABASE_URL` in `.env`.
4. Create a `.env` file in the `backend` folder (copy from `backend/.env.example`):
   ```env
   # Database
   DATABASE_URL=sqlite:///./sql_app.db

   # Required: at least 32 characters, never use a placeholder in any environment.
   # Generate a strong secret with:
   #   python -c "import secrets; print(secrets.token_hex(32))"
   SECRET_KEY=<paste-generated-64-char-hex-secret>
   ALGORITHM=HS256
   ACCESS_TOKEN_EXPIRE_MINUTES=1440

   # Gemini AI
   GEMINI_API_KEY=your_gemini_api_key_here
   GEMINI_MODEL=gemini-1.5-flash

   # SMTP (for OTP emails)
   SMTP_HOST=smtp.gmail.com
   SMTP_PORT=587
   SMTP_USER=your-email@gmail.com
   SMTP_PASSWORD=your-app-password
   SMTP_FROM=your-email@gmail.com

   # CORS (comma-separated list of allowed frontend origins, no wildcard '*')
   CORS_ORIGINS=http://localhost:5173

   # Uploads
   UPLOAD_DIR=backend/uploads
   MAX_UPLOAD_SIZE=10485760
   MAX_FILES_PER_CLAIM=5
   ALLOWED_FILE_EXTENSIONS=.jpg,.jpeg,.png,.webp,.pdf
   ```
   > `SECRET_KEY` is required (minimum 32 characters; placeholder values are rejected at startup). Generate one with:
   ```bash
   python -c "import secrets; print(secrets.token_hex(32))"
   ```
   and set it in the `.env` file (never commit it to version control).

5. Run the FastAPI server:
   ```bash
   uvicorn main:app --reload
   ```
   The backend will run on `http://localhost:8000`

### 2. Frontend Setup

1. Open a new terminal and navigate to the `frontend` folder:
   ```bash
   cd frontend
   ```
2. Install dependencies:
   ```bash
   npm install
   ```
3. Create a `.env` file in the `frontend` folder (copy from `frontend/.env.example`):
   ```env
   VITE_API_URL=http://localhost:8000
   ```
3. Run the development server:
   ```bash
   npm run dev
   ```
   The frontend will run on `http://localhost:5173`

## Usage

1. Open `http://localhost:5173` in your browser.
2. **Register** an account. Public registration creates **Customer** accounts only; Manager accounts are created using the seed script.
3. **Customer Flow**: Log in, view your dashboard, and submit a new claim with dummy details. The AI agent will asynchronously analyze the claim.
4. **Manager Flow**: Log out and register/log in as a Manager (via seed_manager.py). View the dashboard with AI risk distribution, select a claim, view the AI generated report, download the PDF, and approve or reject it.

## Manager Setup

Run the seed script to create a Manager account:

```bash
python backend/seed_manager.py
```

The script creates a manager with email `manager@example.com` and password `managerpass123`.

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| `POST` | `/api/auth/send-otp` | Request OTP for registration/login |
| `POST` | `/api/auth/register` | Register with OTP verification |
| `POST` | `/api/auth/login` | Login with email/password |
| `GET` | `/api/auth/me` | Get current user info |
| `POST` | `/api/claims/` | Submit a new claim (Customer) |
| `GET` | `/api/claims/` | List claims (Manager sees all; Customer sees own) |
| `GET` | `/api/claims/{id}` | Get claim details |
| `PUT` | `/api/claims/{id}/approve` | Approve a pending claim (Manager) |
| `PUT` | `/api/claims/{id}/reject` | Reject a pending claim (Manager) |
| `GET` | `/api/claims/{id}/audit-log` | View audit log for a claim (Manager/owner) |
| `GET` | `/api/claims/{id}/report` | Download PDF report (Manager/owner) |
| `GET` | `/api/claims/{id}/documents/{doc_id}/image` | View claim document image |
| `GET` | `/api/claims/{id}/documents/{doc_id}` | Download claim document |

## AI Agent Integration

The application uses Google's Gemini 1.5 Flash model. When a customer submits a claim, a background task sends the description, estimated amount, and claim type to the Gemini model. The model is prompted to act as an insurance expert and returns a JSON payload containing:
- Summary
- Suggested Category
- Missing Information
- Fraud Risk Score (Low, Medium, High)
- Recommendation for Manager

This data is immediately available to the manager for review.

## Limitations

- The backend currently uses SQLite by default; for production, configure `DATABASE_URL` for MySQL/PostgreSQL.
- OTP emails require a working SMTP server; configure `SMTP_HOST`, `SMTP_PORT`, `SMTP_USER`, `SMTP_PASSWORD`, `SMTP_FROM` in the `.env` file, or use a local alternative like Mailpit.
- Gemini API calls require a valid `GEMINI_API_KEY` and `GEMINI_MODEL` in the `.env` file.
- File uploads are limited to `.jpg`, `.jpeg`, `.png`, `.webp`, `.pdf` extensions with a maximum size of 10 MB per file and 5 files per claim.

## Development

- Backend tests: `cd backend; python -m pytest -v`
- Frontend tests: `cd frontend; npm test`
- Linting/formatting: `cd backend; python -m ruff check . && python -m ruff format .`; `cd frontend; npm run lint`

## Credits

Built with FastAPI, SQLAlchemy, React, Vite, Tailwind CSS, and Google Gemini AI.