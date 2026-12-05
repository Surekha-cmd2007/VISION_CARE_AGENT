# Vision Care Agent – Multi-Agent AI System

## Overview

Vision Care Agent is an AI-powered multi-agent system designed to automate and manage business operations for an optical store.

The system uses multiple specialized AI agents that work together to understand customer requests, handle business operations, and coordinate approval workflows through a Telegram bot.

## Features

- **Multi-Agent Architecture:** Separate agents handle different business responsibilities.
- **Sales Agent:** Handles sales-related requests.
- **Marketing Agent:** Manages marketing-related requests.
- **Operations Agent:** Handles operational tasks.
- **Owner Approval:** Sends requests requiring approval to the business owner.
- **Request Management:** Maintains customer request information.
- **Telegram Integration:** Provides an interface for interacting with the AI system.
- **Conversation Handling:** Processes information provided across multiple messages.

## Agents

| Agent | Responsibility |
|---|---|
| Sales Agent | Handles sales-related requests |
| Marketing Agent | Handles marketing activities |
| Owner Approval Agent | Manages owner approval workflows |
| Operations Agent | Handles operational requests |
| Decline Agent | Handles requests that cannot be accepted |

## Technologies Used

- Python
- LangGraph
- LangChain
- Telegram Bot API
- Groq / LLM API
- ChromaDB
- Google Sheets API

## Project Structure

```text
MY_AGENT/
│
├── agents.py
├── app.py
├── graph.py
├── team.py
├── tools.py
├── requirements.txt
├── .env
├── .gitignore
│
└── data/
```

## Installation and Setup

### 1. Clone the repository

```bash
git clone https://github.com/Surekha-cmd2007/VISION_CARE_AGENT.git
```

### 2. Navigate to the project directory

```bash
cd VISION_CARE_AGENT
```

### 3. Create a virtual environment

```bash
python -m venv .venv
```

### 4. Activate the virtual environment

Windows:

```bash
.venv\Scripts\activate
```

### 5. Install dependencies

```bash
pip install -r requirements.txt
```

### 6. Configure environment variables

Create a `.env` file and add the API credentials required by the application.

Example:

```env
GROQ_API_KEY=your_api_key
```

Add other required credentials according to your application configuration.

### 7. Run the application

```bash
python app.py
```

## Workflow

1. A user sends a request through Telegram.
2. The AI system processes the conversation.
3. The appropriate specialized agent handles the request.
4. Requests requiring approval are forwarded to the owner.
5. The system processes the owner's approval or rejection.
6. The user receives the corresponding response.

## Security

- API keys and sensitive credentials are stored in environment variables.
- The `.env` file is excluded from Git tracking.
- Local databases and customer information are not included in the public repository.

## Author

**Surekha**

GitHub: [Surekha-cmd2007](https://github.com/Surekha-cmd2007)

---

*An AI-powered multi-agent system for intelligent business workflow automation.*