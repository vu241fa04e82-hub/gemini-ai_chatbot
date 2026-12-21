import sqlite3
import uuid
import streamlit as st
from google import genai
from google.genai import types
from dotenv import load_dotenv
import os
from gtts import gTTS
from io import BytesIO

# -------------------------------
# 1. LOAD API KEY
# -------------------------------
# -------------------------------
# CHAT HISTORY DATABASE
# -------------------------------

DB_NAME = "chat_history.db"

def init_db():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS chats (
            chat_id TEXT PRIMARY KEY,
            title TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    cursor.execute("""
        CREATE TABLE IF NOT EXISTS messages (
            id INTEGER PRIMARY KEY AUTOINCREMENT,
            chat_id TEXT,
            role TEXT,
            content TEXT,
            created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
        )
    """)

    conn.commit()
    conn.close()


def create_chat():
    chat_id = str(uuid.uuid4())

    conn = sqlite3.connect(DB_NAME)
    conn.execute(
        "INSERT INTO chats (chat_id, title) VALUES (?, ?)",
        (chat_id, "New Chat")
    )
    conn.commit()
    conn.close()

    return chat_id


def save_message(chat_id, role, content):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    if role == "user":
        cursor.execute("""
            UPDATE chats
            SET title = ?
            WHERE chat_id = ? AND title = 'New Chat'
        """, (content[:40], chat_id))

    cursor.execute("""
        INSERT INTO messages (chat_id, role, content)
        VALUES (?, ?, ?)
    """, (chat_id, role, content))

    conn.commit()
    conn.close()


def get_chats():
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT chat_id, title
        FROM chats
        ORDER BY created_at DESC
    """)

    chats = cursor.fetchall()
    conn.close()
    return chats



def get_messages(chat_id):
    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    cursor.execute("""
        SELECT role, content
        FROM messages
        WHERE chat_id = ?
        ORDER BY id
    """, (chat_id,))

    messages = cursor.fetchall()
    conn.close()

    return [
        {"role": role, "content": content}
        for role, content in messages
    ]


# -------------------------------
# DELETE CHAT FUNCTION
# -------------------------------

def delete_chat(chat_id):

    conn = sqlite3.connect(DB_NAME)
    cursor = conn.cursor()

    cursor.execute(
        "DELETE FROM messages WHERE chat_id = ?",
        (chat_id,)
    )

    cursor.execute(
        "DELETE FROM chats WHERE chat_id = ?",
        (chat_id,)
    )

    conn.commit()
    conn.close()


# Initialize database
init_db()


if "chat_id" not in st.session_state:
    previous_chats = get_chats()

    if previous_chats:
        st.session_state.chat_id = previous_chats[0][0]
        st.session_state.messages = get_messages(
            st.session_state.chat_id
        )
    else:
        st.session_state.chat_id = create_chat()
        st.session_state.messages = []
load_dotenv()
API_KEY = os.getenv("GEMINI_API_KEY")

st.set_page_config(
    page_title="Gemini AI Assistant",
    page_icon="🤖",
    layout="wide"
)

if not API_KEY:
    st.error("Gemini API key not found. Check your .env file.")
    st.stop()

client = genai.Client(api_key=API_KEY)

MODEL = "gemini-3.5-flash-lite"

# -------------------------------
# 2. CUSTOM AI PERSONALITY
# -------------------------------

SYSTEM_PROMPT = """
You are a friendly and helpful AI assistant.
Your name is Gemini AI Assistant.
Explain difficult topics in simple language.
Help users with programming, education,
technology and general questions.
Give clear and useful answers.
"""

# -------------------------------
# 3. INITIALIZE CHAT HISTORY
# -------------------------------

if "messages" not in st.session_state:
    st.session_state.messages = []

if "regenerate" not in st.session_state:
    st.session_state.regenerate = False
if "pending_prompt" not in st.session_state:
    st.session_state.pending_prompt = None
# -------------------------------
# 4. FUNCTION TO GENERATE ANSWER
# -------------------------------

def generate_answer(messages):

    history = [
        types.Content(
            role="user",
            parts=[types.Part.from_text(text=SYSTEM_PROMPT)]
        )
    ]

    for message in messages:
        role = (
            "user"
            if message["role"] == "user"
            else "model"
        )

        history.append(
            types.Content(
                role=role,
                parts=[
                    types.Part.from_text(
                        text=message["content"]
                    )
                ]
            )
        )

    response = client.models.generate_content(
        model=MODEL,
        contents=history
    )

    return response.text or "No response generated."

# -------------------------------
# 5. HANDLE REGENERATE REQUEST
# -------------------------------

if st.session_state.regenerate:

    st.session_state.regenerate = False

    if (
        st.session_state.messages
        and st.session_state.messages[-1]["role"] == "assistant"
    ):
        previous_answer = st.session_state.messages[-1]["content"]

        with st.spinner("Generating a new answer..."):
            try:
                new_answer = generate_answer(
                    st.session_state.messages[:-1]
                )

                st.session_state.messages[-1]["content"] = new_answer

            except Exception as e:
                st.error(f"Regeneration failed: {e}")

# -------------------------------
# 6. SIDEBAR
# -------------------------------


# -------------------------------
# 6. SIDEBAR
# -------------------------------

with st.sidebar:

    st.title("🤖 Gemini AI")

    st.caption("Your personal AI assistant")

    st.divider()

    # ABOUT PROJECT
    st.subheader("About Project")

    st.write(
        "An intelligent chatbot developed using "
        "Python, Streamlit and Google Gemini AI."
    )

    st.divider()

    # NEW CHAT BUTTON
    if st.button("➕ New Chat", use_container_width=True):

        st.session_state.chat_id = create_chat()
        st.session_state.messages = []
        st.session_state.regenerate = False

        st.rerun()

    st.divider()

    # PREVIOUS CHATS
    st.subheader("📚 Previous Chats")

    previous_chats = get_chats()

    if not previous_chats:

        st.caption("No previous chats yet.")

    else:

        for chat_id, title in previous_chats:

            col1, col2 = st.columns([5, 1])

            # OPEN PREVIOUS CHAT
            with col1:

                if st.button(
                    title,
                    key=f"chat_{chat_id}",
                    use_container_width=True
                ):

                    st.session_state.chat_id = chat_id

                    st.session_state.messages = get_messages(
                        chat_id
                    )

                    st.session_state.regenerate = False

                    st.rerun()

            # DELETE CHAT
            with col2:

                if st.button(
                    "🗑️",
                    key=f"delete_{chat_id}"
                ):

                    delete_chat(chat_id)

                    # If currently open chat is deleted
                    if st.session_state.chat_id == chat_id:

                        st.session_state.chat_id = create_chat()

                        st.session_state.messages = []

                        st.session_state.regenerate = False

                    st.rerun()

    st.divider()

    # FEATURES
    st.subheader("✨ Features")

    st.write("💬 AI Conversations")
    st.write("🧠 Smart Responses")
    st.write("📚 Conversation History")
    st.write("🔄 Regenerate Responses")
    st.write("🎤 Voice Input")
    st.write("🔊 Voice Output")

    st.divider()

    # DOWNLOAD CHAT HISTORY
    
    # -------------------------------
    # DOWNLOAD CHAT HISTORY
    # -------------------------------

    st.divider()

    st.subheader("📥 Download Chat")

    if st.session_state.messages:

        chat_text = ""

        for message in st.session_state.messages:

            role = message["role"].capitalize()
            content = message["content"]

            chat_text += f"{role}:\n{content}\n\n"

        st.download_button(
            label="📥 Download Chat",
            data=chat_text,
            file_name="gemini_chat_history.txt",
            mime="text/plain",
            key="download_current_chat",
            use_container_width=True
        )

    else:
        st.info("No messages available to download.")




# -------------------------------
# 7. MAIN WEBPAGE
# -------------------------------

st.title("✨ Gemini AI Chatbot")

st.caption(
    "Ask anything and get intelligent answers "
    "powered by Google Gemini AI."
)

# -------------------------------
# 8. WELCOME SCREEN
# -------------------------------

if not st.session_state.messages:

    st.markdown("### 👋 Hello! Welcome!")

    st.write(
        "I am your personal AI assistant. "
        "How can I help you today?"
    )

    st.markdown("### 💡 Suggested Questions")

    suggestions = [
        "Explain Artificial Intelligence",
        "Write a Python program",
        "What is Machine Learning?",
        "Give me mini project ideas"
    ]

    cols = st.columns(2)

    for i, question in enumerate(suggestions):

        if cols[i % 2].button(
            question,
            use_container_width=True
        ):
            st.session_state.pending_prompt = question
            st.rerun()

# -------------------------------
# 9. DISPLAY CHAT HISTORY
# -------------------------------

for message in st.session_state.messages:

    with st.chat_message(message["role"]):
        st.markdown(message["content"])

# -------------------------------
# 10. REGENERATE BUTTON
# -------------------------------

if (
    st.session_state.messages
    and st.session_state.messages[-1]["role"] == "assistant"
):

    if st.button("🔄 Regenerate Response"):

        st.session_state.regenerate = True
        st.rerun()


# -------------------------------
# 11. VOICE INPUT
# -------------------------------

st.markdown("### 🎤 Ask using your voice")

audio_file = st.audio_input("Record your question")

if audio_file and st.button("🎯 Transcribe and Ask Gemini"):

    with st.spinner("Converting your voice into text..."):

        try:
            audio_bytes = audio_file.getvalue()

            transcription = client.models.generate_content(
                model=MODEL,
                contents=[
                    types.Part.from_bytes(
                        data=audio_bytes,
                        mime_type="audio/wav"
                    ),
                    "Transcribe the spoken words accurately. "
                    "Return only the transcribed text."
                ]
            )

            spoken_text = (transcription.text or "").strip()

            if spoken_text:
                st.success("Recognized: " + spoken_text)
                st.session_state.pending_prompt = spoken_text
                st.rerun()
            else:
                st.warning("No speech detected. Please try again.")

        except Exception as e:
            st.error(f"Voice recognition error: {e}")


# -------------------------------
# 12. CHAT INPUT AND GEMINI RESPONSE
# -------------------------------

# -------------------------------
# 12. CHAT INPUT AND GEMINI RESPONSE
# -------------------------------

# Initialize pending prompt
if "pending_prompt" not in st.session_state:
    st.session_state.pending_prompt = None

# Get typed question
prompt = st.chat_input("Or type your question here...")

# Check whether a voice question is waiting
if st.session_state.pending_prompt:
    prompt = st.session_state.pending_prompt
    st.session_state.pending_prompt = None

# Process the question
if prompt:

    # Display user's question
    with st.chat_message("user"):
        st.markdown(prompt)

    # SAVE USER QUESTION IMMEDIATELY
    st.session_state.messages.append({
        "role": "user",
        "content": prompt
    })

    save_message(
        st.session_state.chat_id,
        "user",
        prompt
    )

    # Generate Gemini response
    with st.chat_message("assistant"):

        with st.spinner("Gemini is thinking..."):

            try:
                answer = generate_answer(
                    st.session_state.messages
                )

                # Display Gemini response
                st.markdown(answer)

                # SAVE GEMINI RESPONSE
                st.session_state.messages.append({
                    "role": "assistant",
                    "content": answer
                })

                save_message(
                    st.session_state.chat_id,
                    "assistant",
                    answer
                )

                # TEXT TO SPEECH
                try:
                    audio_buffer = BytesIO()

                    speech = gTTS(
                        text=answer,
                        lang="en"
                    )

                    speech.write_to_fp(audio_buffer)

                    st.markdown("🔊 Listen to Gemini's answer:")

                    st.audio(
                        audio_buffer.getvalue(),
                        format="audio/mp3"
                    )

                except Exception as audio_error:
                    st.warning(
                        f"Audio generation unavailable: {audio_error}"
                    )

                # Refresh sidebar and chat history
                st.rerun()

            except Exception as e:
                st.error(f"Gemini error: {e}")

                st.warning(
                    "Your question has been saved in chat history. "
                    "Please try again after checking your internet connection."
                )


# -------------------------------
# 13. FOOTER
# -------------------------------

st.divider()

st.caption(
    "Powered by Google Gemini AI | "
    "Built using Python and Streamlit"
)
