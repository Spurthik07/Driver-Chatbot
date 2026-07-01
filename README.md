# Mining Chatbot Assistant

A Python-based chatbot assistant developed using **Flask**, **MySQL**, and **Google Gemini API**. The application retrieves information from a structured database and generates intelligent responses through a conversational interface.

## Features

- AI-powered chatbot interface
- Flask web application
- MySQL database integration
- Google Gemini API integration
- Interactive and responsive chatbot UI
- Secure configuration using environment variables
- Easy to extend with additional datasets

---

## Tech Stack

- Python
- Flask
- MySQL
- Google Gemini API
- HTML
- CSS
- JavaScript (Basic)

---

## Project Structure

```
Mining-Chatbot/
│
├── app.py
├── db_chat.py
├── requirements.txt
├── .env.example
├── README.md
├── static/
├── templates/
└── .gitignore
```

---

## Installation

### Clone the repository

```bash
git clone https://github.com/yourusername/Mining-Chatbot.git
cd Mining-Chatbot
```

### Install dependencies

```bash
pip install -r requirements.txt
```

### Configure environment variables

Rename `.env.example` to `.env` and add your own credentials.

Example:

```env
GEMINI_API_KEY=your_api_key
MYSQL_HOST=localhost
MYSQL_USER=root
MYSQL_PASSWORD=your_password
MYSQL_DATABASE=test-db
```

### Run the application

```bash
python app.py
```

The application will start locally and can be accessed through your browser.

---

## Database

The original database used during development is **not included** in this repository because it was based on internship-related sample data that cannot be shared publicly.

To run the application, create your own MySQL database with the required schema or use your own sample data.

---

## Security

Sensitive information such as API keys and local configuration files are intentionally excluded from this repository.

---

## Future Improvements

- Authentication and user management
- Conversation history
- Better error handling
- Docker support
- Deployment on cloud platforms

---


GitHub: https://github.com/Spurthik07