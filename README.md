# Second Brain — AI Personal Knowledge & Productivity Assistant

> A production-quality AI-powered productivity system for **Productive Minds Consulting** built with LangChain, Streamlit, ChromaDB, and SQLite.

---

## 🚀 Quick Start

### 1. Install Dependencies
```bash
cd "ai agent"
pip install -r requirements.txt
```

### 2. Configure API Key
Create `.streamlit/secrets.toml`:
```toml
GROQ_API_KEY = "your_groq_api_key_here"
```
Get your **free** API key at [console.groq.com](https://console.groq.com).

Or use an environment variable:
```bash
set GROQ_API_KEY=your_key   # Windows
export GROQ_API_KEY=your_key  # Linux/Mac
```

### 3. Run the App
```bash
streamlit run app.py
```

Open [http://localhost:8501](http://localhost:8501) in your browser.

---

## 🏗️ Architecture

```
User → Streamlit UI
         ↓
   Productivity Coordinator  (RunnableBranch router)
         ↓
   ┌─────┬──────┬────────┬──────────┬──────────┐
   Email Notes  Tasks  Research  Knowledge  Briefing
   Agent Agent  Agent   Agent     Agent      Agent
         ↓                                    ↑
   Shared Memory Layer              RunnableParallel
         ↓
   SQLite (conversations, notes, tasks, preferences)
   ChromaDB (vector store for RAG)
```

## 📁 Project Structure

```
ai-productivity-assistant/
├── app.py                    # Streamlit entry point
├── config.py                 # API keys, paths, constants
├── requirements.txt
├── agents/
│   ├── coordinator.py        # RunnableBranch router
│   ├── knowledge_agent.py    # RAG (ChromaDB + Groq)
│   ├── research_agent.py     # DuckDuckGo + Wikipedia
│   ├── email_agent.py        # Email summarisation + mock
│   ├── notes_agent.py        # Notes management
│   ├── task_agent.py         # Task management
│   └── briefing_agent.py     # RunnableParallel briefing
├── tools/
│   ├── notes_manager.py      # LangChain @tools for notes
│   ├── task_manager.py       # LangChain @tools for tasks
│   ├── pdf_search_tool.py    # ChromaDB search tool
│   ├── briefing_generator.py # Briefing orchestrator
│   ├── stats_tool.py         # Productivity stats
│   └── python_tool.py        # Sandboxed Python execution
├── memory/
│   ├── db.py                 # SQLite (all tables + seeding)
│   └── long_term_memory.py   # User preferences
├── knowledge_base/
│   └── vector_store.py       # ChromaDB ingestion + retrieval
├── models/
│   └── schemas.py            # Pydantic models (DailyBriefing etc.)
├── data/sample_docs/         # 3 demo knowledge base files
└── utils/
    ├── helpers.py            # Export, formatting utilities
    └── styles.py             # Premium CSS design system
```

## ✨ Features

| Module | Description |
|---|---|
| 💬 AI Chat | Intelligent routing to the right agent |
| 📋 Daily Briefing | AI-generated structured morning summary |
| 📝 Notes | Full CRUD with search (SQLite) |
| ✅ Tasks | Task management with priority + due dates |
| 📚 Knowledge Base | RAG over uploaded PDFs/TXT (ChromaDB) |
| 🔍 Research | DuckDuckGo + Wikipedia internet search |
| 📧 Email | Summarisation + drafting (mock/Gmail) |
| 📊 Analytics | Plotly productivity charts |

## ☁️ Deploy on Streamlit Community Cloud

1. Push to a **public GitHub repository**
2. Go to [share.streamlit.io](https://share.streamlit.io) → New app
3. Select your repo, branch `main`, file `app.py`
4. In **Advanced Settings → Secrets**, add:
```toml
GROQ_API_KEY = "your_groq_api_key"
```
5. Click **Deploy** — live in ~2 minutes, free!

> **Note:** ChromaDB data is ephemeral on Streamlit Cloud (resets on restart). For persistent storage, use a cloud vector DB.

## 🛠 Requirements

- Python 3.10+
- Groq API key (free at console.groq.com)
- ~2 GB RAM for embedding model first load

## 📄 License

MIT License — Productive Minds Consulting
