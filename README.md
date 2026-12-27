# AI Insurance Claims Assistant 

A full-stack, production-ready SaaS application for insurance claims processing powered by Gemini AI.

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
4. Create a `.env` file in the `backend` folder (you can copy from `.env.example`):
   ```env
   # Default uses SQLite for easy setup. To use MySQL, change DATABASE_URL
   DATABASE_URL=sqlite:///./sql_app.db
   # Generate with: python -c "import secrets; print(secrets.token_hex(32))"
   SECRET_KEY=<paste-generated-64-char-hex-secret>
   ALGORITHM=HS256
   ACCESS_TOKEN_EXPIRE_MINUTES=1440
   GEMINI_API_KEY=your_gemini_api_key_here
   CORS_ORIGINS=http://localhost:5173
   ```
   > `SECRET_KEY` is required (minimum 32 characters; placeholder values are rejected at startup). Generate one with:
   > ```bash
   > python -c "import secrets; print(secrets.token_hex(32))"
   > ```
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
3. Run the development server:
   ```bash
   npm run dev
   ```
   The frontend will run on `http://localhost:5173`

## Usage

1. Open `http://localhost:5173` in your browser.
2. Register an account. You can choose to be a **Customer** or a **Manager**.
3. **Customer Flow**: Log in, view your dashboard, and submit a new claim with dummy details. The AI agent will asynchronously analyze the claim.
4. **Manager Flow**: Log out and register/log in as a Manager. View the comprehensive dashboard with AI risk distribution, select a claim, view the AI generated report, download the PDF, and approve or reject it.

## AI Agent Integration

The application utilizes Google's Gemini 1.5 Flash model. When a customer submits a claim, a background task sends the description, estimated amount, and claim type to the Gemini model. The model is prompted to act as an insurance expert and returns a JSON payload containing:
- Summary
- Suggested Category
- Missing Information
- Fraud Risk Score (Low, Medium, High)
- Recommendation for Manager

This data is immediately available to the manager for review.
