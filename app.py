"""
app.py — AI Personal Knowledge & Productivity Assistant ("Second Brain")
Premium Streamlit application for Productive Minds Consulting.
"""

import streamlit as st
import os, uuid, json, tempfile
from datetime import datetime
from pathlib import Path

# ── Page config (must be first Streamlit call) ────────────────────────────────
st.set_page_config(
    page_title="Second Brain | Productive Minds",
    page_icon="🧠",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Bootstrap DB + CSS ────────────────────────────────────────────────────────
from memory.db import initialize_db
initialize_db()

from utils.styles import get_css
st.markdown(get_css(), unsafe_allow_html=True)

# ── Session state ─────────────────────────────────────────────────────────────
def _init_state():
    defaults = {
        "session_id": str(uuid.uuid4())[:8],
        "messages": [],           # {role, content, ts}
        "page": "chat",
        "last_briefing": None,
        "kb_status": "",
        "show_thinking": False,
    }
    for k, v in defaults.items():
        if k not in st.session_state:
            st.session_state[k] = v

_init_state()

# ── Imports (after DB init) ───────────────────────────────────────────────────
from config import get_groq_api_key, APP_NAME, ORG_NAME
from memory.db import (
    get_all_notes, create_note, delete_note,
    get_all_tasks, add_task, complete_task, delete_task, get_task_stats,
    get_all_sessions, get_conversation,
)
from memory.long_term_memory import long_term_memory
from agents.coordinator import process_query
from knowledge_base.vector_store import ingest_file, get_collection_stats, auto_ingest_samples
from utils.helpers import format_briefing_as_markdown, export_to_txt, export_to_pdf

# Auto-ingest sample docs on first run
try:
    auto_ingest_samples()
except Exception:
    pass

# ── Helpers ───────────────────────────────────────────────────────────────────
def ts_now() -> str:
    return datetime.now().strftime("%H:%M")

def page_is(p: str) -> bool:
    return st.session_state.page == p

def set_page(p: str):
    st.session_state.page = p

api_ok = bool(get_groq_api_key())
kb_stats = get_collection_stats()
task_stats = get_task_stats()
notes_count = len(get_all_notes())

# ═══════════════════════════════════════════════════════════════════════════════
# SIDEBAR
# ═══════════════════════════════════════════════════════════════════════════════
with st.sidebar:
    # Minion logo URL
    minion_logo = "https://cdn-icons-png.flaticon.com/512/1864/1864514.png"
    st.markdown(f"""
    <div class="sb-brand">
      <div class="sb-logo"><img src="{minion_logo}" alt="Minion Logo"></div>
      <h1>Second Brain</h1>
      <p>Productive Minds Consulting</p>
    </div>
    """, unsafe_allow_html=True)

    # Status indicator
    status_color = "var(--success)" if api_ok else "var(--warning)"
    status_text  = "AI Online" if api_ok else "No API Key"
    st.markdown(f"""
    <div class="sb-status">
      <span class="status-dot" style="background:{status_color};box-shadow:0 0 6px {status_color};"></span>
      {status_text}
      &nbsp;|&nbsp; KB: {kb_stats.get('documents',0)} chunks
    </div>
    """, unsafe_allow_html=True)

    st.markdown('<div class="sb-divider"></div>', unsafe_allow_html=True)

    # Navigation
    nav_items = [
        ("chat",     "💬", "AI Chat"),
        ("briefing", "📋", "Daily Briefing"),
        ("notes",    "📝", "Notes"),
        ("tasks",    "✅", "Tasks"),
        ("kb",       "📚", "Knowledge Base"),
        ("analytics","📊", "Analytics"),
        ("history",  "🕐", "History"),
        ("settings", "⚙️",  "Settings"),
    ]
    st.markdown('<div class="sb-nav-section">Navigation</div>', unsafe_allow_html=True)
    for page_key, icon, label in nav_items:
        active_cls = "active" if page_is(page_key) else ""
        if st.button(
            f"{icon}  {label}",
            key=f"nav_{page_key}",
            use_container_width=True,
            help=label,
        ):
            set_page(page_key)

    st.markdown('<div class="sb-divider"></div>', unsafe_allow_html=True)

    # ── Quick Upload (always visible) ─────────────────────────────────────
    st.markdown('<div class="sb-nav-section">Quick Upload</div>', unsafe_allow_html=True)
    uploaded = st.file_uploader(
        "Drop PDF/TXT files", type=["pdf", "txt"],
        accept_multiple_files=True, label_visibility="collapsed",
    )
    if st.button("⚡ Build Knowledge Base", use_container_width=True):
        if uploaded:
            with st.spinner("Indexing documents…"):
                results = {}
                for f in uploaded:
                    with tempfile.NamedTemporaryFile(
                        suffix=Path(f.name).suffix, delete=False
                    ) as tmp:
                        tmp.write(f.read())
                        tmp_path = tmp.name
                    try:
                        n = ingest_file(tmp_path)
                        results[f.name] = f"✅ {n} chunks"
                    except Exception as e:
                        results[f.name] = f"❌ {e}"
                    finally:
                        os.unlink(tmp_path)
                st.session_state.kb_status = "\n".join(
                    f"{k}: {v}" for k, v in results.items()
                )
            st.success(st.session_state.kb_status)
        else:
            st.warning("Select files first.")

    st.markdown('<div class="sb-divider"></div>', unsafe_allow_html=True)

    # Clear chat
    if st.button("🗑️ Clear Chat", use_container_width=True):
        st.session_state.messages = []
        st.rerun()


# ═══════════════════════════════════════════════════════════════════════════════
# CUSTOM HEADER
# ═══════════════════════════════════════════════════════════════════════════════
page_titles = {
    "chat":     ("💬", "AI Chat",         "Ask me anything"),
    "briefing": ("📋", "Daily Briefing",  "Your AI-powered daily summary"),
    "notes":    ("📝", "Notes",           "Personal knowledge notes"),
    "tasks":    ("✅", "Tasks",           "Task management"),
    "kb":       ("📚", "Knowledge Base",  "Document search & upload"),
    "analytics":("📊", "Analytics",       "Productivity insights"),
    "history":  ("🕐", "History",         "Conversation log"),
    "settings": ("⚙️",  "Settings",        "Preferences"),
}
p_icon, p_title, p_sub = page_titles.get(st.session_state.page, ("🧠","Dashboard",""))

api_badge_html = (
    '<span class="header-badge online">● AI Online</span>'
    if api_ok else
    '<span class="header-badge" style="color:var(--warning);border-color:var(--warning);">⚠ No API Key</span>'
)

minion_logo = "https://cdn-icons-png.flaticon.com/512/1864/1864514.png"

st.markdown(f"""
<div class="app-header">
  <div class="header-left">
    <div class="header-logo"><img src="{minion_logo}" alt="Minion Logo"></div>
    <div>
      <div class="header-title">{p_title}</div>
      <div class="header-subtitle">{p_sub}</div>
    </div>
  </div>
  <div class="header-right">
    {api_badge_html}
    <span class="header-badge">🧠 {APP_NAME}</span>
    <span class="header-badge">{datetime.now().strftime('%b %d, %Y')}</span>
  </div>
</div>
""", unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════════════════
# PAGE: CHAT
# ═══════════════════════════════════════════════════════════════════════════════
if page_is("chat"):
    # Metrics strip
    completion_pct = task_stats.get("completion_rate", 0)
    st.markdown(f"""
    <div class="metric-strip">
      <div class="metric-card">
        <div class="metric-icon">✅</div>
        <div class="metric-value">{task_stats.get('pending',0)}</div>
        <div class="metric-label">Pending Tasks</div>
        <div class="metric-trend trend-down">⏳ {task_stats.get('high_priority_pending',0)} high priority</div>
      </div>
      <div class="metric-card">
        <div class="metric-icon">📝</div>
        <div class="metric-value">{notes_count}</div>
        <div class="metric-label">Personal Notes</div>
        <div class="metric-trend trend-up">📚 Knowledge stored</div>
      </div>
      <div class="metric-card">
        <div class="metric-icon">🎯</div>
        <div class="metric-value">{completion_pct}%</div>
        <div class="metric-label">Task Completion</div>
        <div class="metric-trend {'trend-up' if completion_pct>=60 else 'trend-down'}">
          {'↑ On track' if completion_pct>=60 else '↓ Needs focus'}
        </div>
      </div>
      <div class="metric-card">
        <div class="metric-icon">📚</div>
        <div class="metric-value">{kb_stats.get('documents',0)}</div>
        <div class="metric-label">KB Chunks Indexed</div>
        <div class="metric-trend trend-up">🔍 Ready for search</div>
      </div>
    </div>
    """, unsafe_allow_html=True)

    # Welcome if no messages
    if not st.session_state.messages:
        user_name = long_term_memory.get("user_name", "Consultant")
        hour = datetime.now().hour
        greeting = "Good morning" if hour < 12 else "Good afternoon" if hour < 17 else "Good evening"
        st.markdown(f"""
        <div class="info-card" style="text-align:center; padding:32px;">
          <div style="font-size:36px; margin-bottom:12px;">🧠</div>
          <div style="font-family:'Sora',sans-serif; font-size:20px; font-weight:700; color:var(--text-primary); margin-bottom:6px;">
            {greeting}, {user_name}!
          </div>
          <div style="color:var(--text-secondary); font-size:14px; margin-bottom:20px;">
            Your AI Second Brain is ready. Ask me anything about your notes, tasks, documents, or research.
          </div>
          <div style="display:flex; gap:10px; flex-wrap:wrap; justify-content:center;">
            <span style="background:var(--accent-soft); color:var(--accent); border:1px solid var(--border); border-radius:20px; padding:6px 14px; font-size:12.5px; font-weight:500;">📋 Prepare my morning briefing</span>
            <span style="background:var(--accent-soft); color:var(--accent); border:1px solid var(--border); border-radius:20px; padding:6px 14px; font-size:12.5px; font-weight:500;">🔍 Latest AI news</span>
            <span style="background:var(--accent-soft); color:var(--accent); border:1px solid var(--border); border-radius:20px; padding:6px 14px; font-size:12.5px; font-weight:500;">📝 Show my notes</span>
            <span style="background:var(--accent-soft); color:var(--accent); border:1px solid var(--border); border-radius:20px; padding:6px 14px; font-size:12.5px; font-weight:500;">✅ Show pending tasks</span>
          </div>
        </div>
        """, unsafe_allow_html=True)

    # Render chat history
    for msg in st.session_state.messages:
        role = msg["role"]
        content = msg["content"]
        ts = msg.get("ts", "")
        if role == "user":
            st.markdown(f"""
            <div class="chat-msg user">
              <div class="chat-avatar avatar-user">👤</div>
              <div>
                <div class="chat-bubble bubble-user">{content}</div>
                <div class="chat-meta" style="text-align:right">{ts}</div>
              </div>
            </div>
            """, unsafe_allow_html=True)
        else:
            # Render AI message with markdown support
            st.markdown(f"""
            <div class="chat-msg">
              <div class="chat-avatar avatar-ai">🧠</div>
              <div style="flex:1; min-width:0;">
                <div class="chat-bubble bubble-ai">
            """, unsafe_allow_html=True)
            st.markdown(content)
            st.markdown(f"""
                </div>
                <div class="chat-meta">{ts}</div>
              </div>
            </div>
            """, unsafe_allow_html=True)

            # Download for briefings
            if "Daily AI Briefing" in content or "briefing" in content.lower()[:40]:
                col_dl1, col_dl2, _ = st.columns([1, 1, 4])
                with col_dl1:
                    st.download_button(
                        "📄 TXT", export_to_txt(content),
                        file_name=f"briefing_{datetime.now().strftime('%Y%m%d')}.txt",
                        mime="text/plain", key=f"dl_txt_{ts}",
                    )
                with col_dl2:
                    st.download_button(
                        "📑 PDF", export_to_pdf(content),
                        file_name=f"briefing_{datetime.now().strftime('%Y%m%d')}.pdf",
                        mime="application/pdf", key=f"dl_pdf_{ts}",
                    )

    # Chat input
    if prompt := st.chat_input("💬  Ask your Second Brain anything…"):
        ts = ts_now()
        st.session_state.messages.append({"role": "user", "content": prompt, "ts": ts})

        # Thinking animation
        thinking_placeholder = st.empty()
        thinking_placeholder.markdown("""
        <div class="chat-msg">
          <div class="chat-avatar avatar-ai">🧠</div>
          <div class="thinking-dots">
            <span></span><span></span><span></span>
          </div>
        </div>
        """, unsafe_allow_html=True)

        with st.spinner(""):
            try:
                response = process_query(prompt, st.session_state.session_id)
            except Exception as e:
                response = f"⚠️ An error occurred: {e}\n\nPlease check your GROQ_API_KEY configuration."

        thinking_placeholder.empty()
        st.session_state.messages.append({"role": "assistant", "content": response, "ts": ts_now()})
        st.rerun()


# ═══════════════════════════════════════════════════════════════════════════════
# PAGE: DAILY BRIEFING
# ═══════════════════════════════════════════════════════════════════════════════
elif page_is("briefing"):
    col_btn, col_dl1, col_dl2 = st.columns([2, 1, 1])
    with col_btn:
        gen_btn = st.button("⚡ Generate Today's Briefing", use_container_width=True)

    if gen_btn or st.session_state.last_briefing:
        if gen_btn:
            with st.spinner("🧠 AI is gathering your briefing data…"):
                try:
                    from agents.briefing_agent import run_briefing_agent
                    result = run_briefing_agent()
                    briefing = result.get("briefing")
                    md = format_briefing_as_markdown(briefing)
                    st.session_state.last_briefing = {"briefing": briefing, "md": md}
                except Exception as e:
                    st.error(f"Briefing error: {e}")
                    st.session_state.last_briefing = None

        if st.session_state.last_briefing:
            b = st.session_state.last_briefing["briefing"]
            md = st.session_state.last_briefing["md"]

            with col_dl1:
                st.download_button("📄 TXT", export_to_txt(md),
                    file_name=f"briefing_{datetime.now().strftime('%Y%m%d')}.txt", mime="text/plain")
            with col_dl2:
                st.download_button("📑 PDF", export_to_pdf(md),
                    file_name=f"briefing_{datetime.now().strftime('%Y%m%d')}.pdf", mime="application/pdf")

            today = datetime.now().strftime("%A, %B %d, %Y")
            st.markdown(f'<div class="briefing-card"><div class="briefing-title">✦ Daily AI Briefing — {today}</div>', unsafe_allow_html=True)

            def brief_section(icon, title, items, color="var(--accent)"):
                if not items: return
                html = f'<div class="briefing-section" style="border-left-color:{color}"><h4>{icon} {title}</h4><ul style="margin:0; padding-left:18px;">'
                for it in items:
                    html += f"<li style='color:var(--text-primary); font-size:14px; margin-bottom:5px;'>{it}</li>"
                html += "</ul></div>"
                st.markdown(html, unsafe_allow_html=True)

            st.markdown(f"""
            <div class="briefing-section" style="border-left-color:var(--accent2)">
              <h4>☀️ TODAY'S OVERVIEW</h4>
              <p style="color:var(--text-primary); margin:0; font-size:14.5px; line-height:1.6;">{b.daily_summary}</p>
            </div>
            """, unsafe_allow_html=True)

            c1, c2 = st.columns(2)
            with c1:
                brief_section("✅", "PENDING TASKS", b.pending_tasks, "var(--warning)")
                brief_section("📚", "KNOWLEDGE HIGHLIGHTS", b.knowledge_highlights, "var(--accent2)")
            with c2:
                brief_section("📧", "IMPORTANT EMAILS", b.important_emails, "var(--success)")
                brief_section("🔍", "LATEST RESEARCH", b.latest_research, "#8b5cf6")

            brief_section("💡", "RECOMMENDATIONS", b.recommendations)

            if b.next_actions:
                html = '<div class="briefing-section" style="border-left-color:var(--accent)"><h4>🚀 NEXT ACTIONS</h4>'
                for i, a in enumerate(b.next_actions, 1):
                    html += f'<div style="display:flex;gap:12px;align-items:flex-start;margin-bottom:8px;"><span style="background:var(--accent);color:#fff;border-radius:50%;width:22px;height:22px;display:flex;align-items:center;justify-content:center;font-size:11px;font-weight:700;flex-shrink:0">{i}</span><span style="color:var(--text-primary);font-size:14px">{a}</span></div>'
                html += '</div>'
                st.markdown(html, unsafe_allow_html=True)

            st.markdown('</div>', unsafe_allow_html=True)
    else:
        st.markdown("""
        <div class="empty-state">
          <div class="empty-icon">📋</div>
          <div class="empty-title">No Briefing Yet</div>
          <div class="empty-desc">Click "Generate Today's Briefing" to get your personalised AI daily summary combining tasks, notes, emails, and research.</div>
        </div>
        """, unsafe_allow_html=True)


# ═══════════════════════════════════════════════════════════════════════════════
# PAGE: NOTES
# ═══════════════════════════════════════════════════════════════════════════════
elif page_is("notes"):
    c_add, c_list = st.columns([1, 2])

    with c_add:
        st.markdown('<div class="info-card"><div class="card-header"><div class="card-icon">📝</div>New Note</div>', unsafe_allow_html=True)
        note_title = st.text_input("Title", placeholder="Note title…", key="note_title_input")
        note_content = st.text_area("Content", placeholder="Write your note…", height=140, key="note_content_input")
        note_tags = st.text_input("Tags", placeholder="tag1, tag2", key="note_tags_input")
        if st.button("💾 Save Note", use_container_width=True):
            if note_title and note_content:
                nid = create_note(note_title.strip(), note_content.strip(), note_tags.strip())
                st.success(f"✅ Note saved! ID: {nid}")
                st.rerun()
            else:
                st.warning("Title and content are required.")
        st.markdown('</div>', unsafe_allow_html=True)

    with c_list:
        search_q = st.text_input("🔍 Search Notes", placeholder="Search by keyword…", key="notes_search")
        from memory.db import search_notes
        notes = search_notes(search_q) if search_q else get_all_notes()

        if not notes:
            st.markdown('<div class="empty-state"><div class="empty-icon">📝</div><div class="empty-title">No Notes Found</div><div class="empty-desc">Create your first note using the form.</div></div>', unsafe_allow_html=True)
        else:
            st.markdown(f"**{len(notes)} note(s)**")
            for n in notes:
                with st.expander(f"[{n['id']}] {n['title']}", expanded=False):
                    st.markdown(n["content"])
                    if n.get("tags"):
                        st.markdown(f"🏷 **Tags:** {n['tags']}")
                    st.caption(f"Updated: {n['updated'][:10]}")
                    if st.button(f"🗑️ Delete", key=f"del_note_{n['id']}"):
                        delete_note(n["id"])
                        st.rerun()
                    dl_data = export_to_txt(f"{n['title']}\n\n{n['content']}")
                    st.download_button("📄 Export", dl_data,
                        file_name=f"note_{n['id']}.txt", mime="text/plain", key=f"exp_note_{n['id']}")


# ═══════════════════════════════════════════════════════════════════════════════
# PAGE: TASKS
# ═══════════════════════════════════════════════════════════════════════════════
elif page_is("tasks"):
    c_add, c_list = st.columns([1, 2])

    with c_add:
        st.markdown('<div class="info-card"><div class="card-header"><div class="card-icon">✅</div>New Task</div>', unsafe_allow_html=True)
        task_title = st.text_input("Task", placeholder="Task description…", key="task_title_input")
        task_priority = st.selectbox("Priority", ["medium", "high", "low"], key="task_priority_select")
        task_due = st.date_input("Due Date (optional)", value=None, key="task_due_input")
        if st.button("➕ Add Task", use_container_width=True):
            if task_title:
                due_str = str(task_due) if task_due else ""
                tid = add_task(task_title.strip(), task_priority, due_str)
                st.success(f"✅ Task added! ID: {tid}")
                st.rerun()
            else:
                st.warning("Task title required.")
        st.markdown('</div>', unsafe_allow_html=True)

        # Stats mini-card
        st.markdown(f"""
        <div class="info-card" style="margin-top:16px">
          <div class="card-header"><div class="card-icon">📊</div>Stats</div>
          <div style="color:var(--text-secondary); font-size:13px; line-height:2">
            Total: <b style="color:var(--text-primary)">{task_stats['total']}</b><br>
            Pending: <b style="color:var(--warning)">{task_stats['pending']}</b><br>
            Completed: <b style="color:var(--success)">{task_stats['completed']}</b><br>
            Rate: <b style="color:var(--accent)">{task_stats['completion_rate']}%</b>
          </div>
        </div>
        """, unsafe_allow_html=True)

    with c_list:
        filter_status = st.selectbox("Show", ["pending", "all", "completed"], key="task_filter")
        status_arg = None if filter_status == "all" else filter_status
        tasks = get_all_tasks(status=status_arg)

        priority_meta = {
            "high":   ("🔴", "priority-high"),
            "medium": ("🟡", "priority-medium"),
            "low":    ("🟢", "priority-low"),
        }

        if not tasks:
            st.markdown('<div class="empty-state"><div class="empty-icon">✅</div><div class="empty-title">No Tasks Found</div><div class="empty-desc">Add your first task using the form.</div></div>', unsafe_allow_html=True)
        else:
            for t in tasks:
                p_emoji, p_cls = priority_meta.get(t["priority"], ("⚪",""))
                status_icon = "✅" if t["status"] == "completed" else "⏳"
                due_str = f" | 📅 {t['due_date']}" if t.get("due_date") else ""
                st.markdown(f"""
                <div class="task-item">
                  <span style="font-size:18px; flex-shrink:0">{status_icon}</span>
                  <div style="flex:1; min-width:0">
                    <div style="font-weight:600; font-size:14px; color:var(--text-primary)">{t['title']}</div>
                    <div style="font-size:12px; color:var(--text-muted)">{due_str}</div>
                  </div>
                  <span class="priority-badge {p_cls}">{t['priority'].upper()}</span>
                </div>
                """, unsafe_allow_html=True)
                bp, bd = st.columns([1, 1])
                with bp:
                    if t["status"] == "pending" and st.button("✅ Done", key=f"done_{t['id']}"):
                        complete_task(t["id"]); st.rerun()
                with bd:
                    if st.button("🗑️ Del", key=f"del_task_{t['id']}"):
                        delete_task(t["id"]); st.rerun()


# ═══════════════════════════════════════════════════════════════════════════════
# PAGE: KNOWLEDGE BASE
# ═══════════════════════════════════════════════════════════════════════════════
elif page_is("kb"):
    c1, c2 = st.columns([1, 2])
    with c1:
        st.markdown(f"""
        <div class="info-card">
          <div class="card-header"><div class="card-icon">📚</div>Knowledge Base</div>
          <div style="color:var(--text-secondary); font-size:13.5px; line-height:2">
            Documents indexed:<br>
            <b style="font-size:28px; font-family:'Space Grotesk',sans-serif; color:var(--accent)">{kb_stats.get('documents',0)}</b><br>chunks
          </div>
        </div>
        """, unsafe_allow_html=True)

        up_files = st.file_uploader("Upload Documents", type=["pdf","txt"], accept_multiple_files=True, key="kb_upload")
        if st.button("⚡ Index Documents", use_container_width=True):
            if up_files:
                with st.spinner("Indexing…"):
                    for f in up_files:
                        with tempfile.NamedTemporaryFile(suffix=Path(f.name).suffix, delete=False) as tmp:
                            tmp.write(f.read()); tmp_path = tmp.name
                        try:
                            n = ingest_file(tmp_path)
                            st.success(f"✅ {f.name}: {n} chunks indexed")
                        except Exception as e:
                            st.error(f"❌ {f.name}: {e}")
                        finally:
                            os.unlink(tmp_path)
                st.rerun()
            else:
                st.warning("Upload files first.")

    with c2:
        st.subheader("🔍 Search Knowledge Base")
        kb_query = st.text_input("Search query", placeholder="E.g. 'Project Alpha architecture decisions'", key="kb_query_input")
        if st.button("🔍 Search", key="kb_search_btn") and kb_query:
            from knowledge_base.vector_store import search_knowledge_base
            with st.spinner("Searching…"):
                results = search_knowledge_base(kb_query)
            if results:
                for i, r in enumerate(results, 1):
                    relevance = "HIGH" if r["score"] < 0.5 else "MED" if r["score"] < 0.8 else "LOW"
                    with st.expander(f"Result {i} — {r['source']} [{relevance}]"):
                        st.markdown(r["content"])
                        st.caption(f"Score: {r['score']}")
            else:
                st.info("No results. Try different keywords or upload more documents.")


# ═══════════════════════════════════════════════════════════════════════════════
# PAGE: ANALYTICS
# ═══════════════════════════════════════════════════════════════════════════════
elif page_is("analytics"):
    st.subheader("📊 Productivity Analytics")
    import plotly.graph_objects as go

    tasks_all = get_all_tasks()
    pending_count   = sum(1 for t in tasks_all if t["status"] == "pending")
    completed_count = sum(1 for t in tasks_all if t["status"] == "completed")
    high_count   = sum(1 for t in tasks_all if t["priority"] == "high")
    medium_count = sum(1 for t in tasks_all if t["priority"] == "medium")
    low_count    = sum(1 for t in tasks_all if t["priority"] == "low")

    PLOT_BG = "rgba(0,0,0,0)"
    PAPER_BG = "rgba(0,0,0,0)"
    FONT_COLOR = "#a0a0c0"
    ACCENT = "#6c63ff"
    ACCENT2 = "#00d4aa"

    c1, c2 = st.columns(2)
    with c1:
        fig1 = go.Figure(data=[go.Pie(
            labels=["Pending", "Completed"],
            values=[pending_count, completed_count],
            hole=0.55,
            marker=dict(colors=["#f59e0b", "#10b981"], line=dict(color="#0d0d14", width=2)),
            textfont=dict(color="#fff", size=13),
        )])
        fig1.update_layout(
            title_text="Task Status", title_font_color=FONT_COLOR,
            plot_bgcolor=PLOT_BG, paper_bgcolor=PAPER_BG,
            font=dict(color=FONT_COLOR), showlegend=True,
            legend=dict(font=dict(color=FONT_COLOR)),
            margin=dict(t=40, b=10, l=10, r=10),
            annotations=[dict(text=f"{task_stats['completion_rate']}%", x=0.5, y=0.5,
                font_size=22, font_color="#fff", showarrow=False)],
        )
        st.plotly_chart(fig1, use_container_width=True)

    with c2:
        fig2 = go.Figure(data=[go.Bar(
            x=["High", "Medium", "Low"],
            y=[high_count, medium_count, low_count],
            marker_color=["#ef4444", "#f59e0b", "#10b981"],
            text=[high_count, medium_count, low_count],
            textposition="outside", textfont=dict(color="#fff"),
        )])
        fig2.update_layout(
            title_text="Tasks by Priority", title_font_color=FONT_COLOR,
            plot_bgcolor=PLOT_BG, paper_bgcolor=PAPER_BG,
            font=dict(color=FONT_COLOR),
            yaxis=dict(gridcolor="rgba(255,255,255,0.06)", zerolinecolor="rgba(255,255,255,0.1)"),
            xaxis=dict(gridcolor="rgba(255,255,255,0.06)"),
            margin=dict(t=40, b=10, l=10, r=10),
        )
        st.plotly_chart(fig2, use_container_width=True)

    # Stats cards
    st.markdown(f"""
    <div class="metric-strip">
      <div class="metric-card"><div class="metric-icon">📋</div><div class="metric-value">{task_stats['total']}</div><div class="metric-label">Total Tasks</div></div>
      <div class="metric-card"><div class="metric-icon">✅</div><div class="metric-value">{completed_count}</div><div class="metric-label">Completed</div></div>
      <div class="metric-card"><div class="metric-icon">📝</div><div class="metric-value">{notes_count}</div><div class="metric-label">Notes</div></div>
      <div class="metric-card"><div class="metric-icon">📚</div><div class="metric-value">{kb_stats.get('documents',0)}</div><div class="metric-label">KB Chunks</div></div>
    </div>
    """, unsafe_allow_html=True)

    # AI-powered stats
    if st.button("🤖 Generate AI Productivity Report"):
        with st.spinner("Analysing…"):
            from tools.stats_tool import generate_productivity_report
            report = generate_productivity_report.invoke("")
        st.markdown(report)


# ═══════════════════════════════════════════════════════════════════════════════
# PAGE: HISTORY
# ═══════════════════════════════════════════════════════════════════════════════
elif page_is("history"):
    st.subheader("🕐 Conversation History")
    sessions = get_all_sessions()
    if not sessions:
        st.markdown('<div class="empty-state"><div class="empty-icon">🕐</div><div class="empty-title">No Conversations Yet</div><div class="empty-desc">Start chatting to see conversation history here.</div></div>', unsafe_allow_html=True)
    else:
        for s in sessions:
            sid = s["session_id"]
            started = s.get("started", "")[:16]
            with st.expander(f"Session {sid} — {started}"):
                msgs = get_conversation(sid, limit=30)
                for m in msgs:
                    role_icon = "👤" if m["role"] == "user" else "🧠"
                    ts = m.get("timestamp", "")[:16]
                    st.markdown(f"**{role_icon} {m['role'].title()}** _{ts}_")
                    st.markdown(m["content"][:400] + ("…" if len(m["content"]) > 400 else ""))
                    st.divider()


# ═══════════════════════════════════════════════════════════════════════════════
# PAGE: SETTINGS
# ═══════════════════════════════════════════════════════════════════════════════
elif page_is("settings"):
    st.subheader("⚙️ Settings & Preferences")
    prefs = long_term_memory.get_all()

    c1, c2 = st.columns(2)
    with c1:
        st.markdown('<div class="info-card"><div class="card-header"><div class="card-icon">👤</div>User Preferences</div>', unsafe_allow_html=True)
        user_name = st.text_input("Your Name", value=prefs.get("user_name","Consultant"), key="pref_name")
        report_style = st.selectbox("Report Style", ["concise","detailed"], index=0 if prefs.get("report_style","concise")=="concise" else 1, key="pref_style")
        current_proj = st.text_input("Current Project", value=prefs.get("current_project",""), key="pref_proj")
        fav_topics = st.text_input("Favourite Topics", value=prefs.get("favorite_topics",""), key="pref_topics")
        if st.button("💾 Save Preferences", use_container_width=True):
            long_term_memory.set("user_name", user_name)
            long_term_memory.set("report_style", report_style)
            long_term_memory.set("current_project", current_proj)
            long_term_memory.set("favorite_topics", fav_topics)
            st.success("✅ Preferences saved!")
        st.markdown('</div>', unsafe_allow_html=True)

    with c2:
        st.markdown('<div class="info-card"><div class="card-header"><div class="card-icon">🔑</div>API Configuration</div>', unsafe_allow_html=True)
        api_key_val = get_groq_api_key()
        if api_key_val:
            st.success(f"✅ GROQ_API_KEY configured ({api_key_val[:8]}…)")
        else:
            st.error("⚠️ No GROQ_API_KEY found")
            st.markdown("""
**To configure:**
1. Create `.streamlit/secrets.toml`:
```toml
GROQ_API_KEY = "your_key_here"
```
2. Or set environment variable:
```bash
set GROQ_API_KEY=your_key_here
```
3. Get your free key at [console.groq.com](https://console.groq.com)
            """)
        st.markdown('</div>', unsafe_allow_html=True)

        st.markdown('<div class="info-card" style="margin-top:16px"><div class="card-header"><div class="card-icon">📊</div>System Info</div>', unsafe_allow_html=True)
        st.markdown(f"""
<div style="color:var(--text-secondary); font-size:13px; line-height:2">
  Session ID: <code style="color:var(--accent)">{st.session_state.session_id}</code><br>
  KB Chunks: <b style="color:var(--text-primary)">{kb_stats.get('documents',0)}</b><br>
  Notes: <b style="color:var(--text-primary)">{notes_count}</b><br>
  Tasks: <b style="color:var(--text-primary)">{task_stats['total']}</b><br>
</div>
        """, unsafe_allow_html=True)
        st.markdown('</div>', unsafe_allow_html=True)
