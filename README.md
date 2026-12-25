## Setup & Running Locally

### Prerequisites
- Python 3.11 or higher
- Node.js 18 or higher
- npm

### 1. Backend Setup

Open a terminal:

```powershell
cd backend

# Create virtual environment
python -m venv .venv

# Activate virtual environment
.\.venv\Scripts\Activate.ps1

# Install dependencies
python -m pip install -r requirements.txt

# Create environment configuration
Copy-Item .env.example .env

# Edit .env and add your AI provider API key