# 🚀 Proposal Engine

**AI-Powered Sales Automation & E-Signature Platform**

Proposal Engine is a high-performance, asynchronous Python platform designed to automate the B2B sales lifecycle. It leverages **GPT-4** to generate tailored business proposals and features a built-in **E-Signature engine** for seamless document closing.

---

## ✨ Core Highlights

*   **🤖 AI Genius:** Instant generation of Executive Summaries, ROI projections, and Scopes of Work using OpenAI.
*   **✍️ Built-in Signing:** Legally binding digital signatures with automated **Certificate of Completion** PDFs.
*   **🏢 Multi-Tenant:** Enterprise-grade workspace isolation with Role-Based Access Control (RBAC).
*   **📊 Smart CRM:** Lead scoring, pipeline tracking, and real-time engagement analytics.
*   **🔔 Live Updates:** Real-time notifications via WebSockets when proposals are viewed or signed.

---

## 🛠 Tech Stack

*   **Runtime:** Python 3.11 + FastAPI (High Performance)
*   **Data:** PostgreSQL + SQLAlchemy 2.0 (Async)
*   **Workers:** Celery + Redis (Task Orchestration)
*   **AI:** OpenAI GPT-4 Integration
*   **Documents:** WeasyPrint (HTML to PDF)
*   **DevOps:** Docker & Docker Compose

---

## 📂 Architecture Overview

```text
app/
├── api/             # RESTful Endpoints & WebSocket Logic
├── core/            # AI Engine, PDF Generator & Security
├── models/          # Database Schemas
├── tasks/           # Background Jobs (AI & Reminders)
└── services/        # Central Business Logic
```

---

## 🚀 Quick Start

1.  **Clone the Repository:**
    ```bash
    git clone https://github.com/user/proposal-engine.git
    cd proposal-engine
    ```

2.  **Configure Environment:**
    Create a `.env` file based on `.env.example`. You only need your `OPENAI_API_KEY` to start.

3.  **Launch with Docker:**
    ```bash
    docker-compose up --build
    ```

Access the interactive API documentation at `http://localhost:8000/docs`.

---

## 🛡 Security & Compliance

*   **Data Isolation:** Strict workspace-level data partitioning.
*   **Audit Trails:** Comprehensive activity logging for all signing events.
*   **Integrity:** Tamper-evident SHA-256 integrity hashes for generated documents.

---

## 📜 License

This project is licensed under the MIT License - see the [LICENSE](LICENSE) file for details.

*Built with ❤️ for modern sales teams.*
