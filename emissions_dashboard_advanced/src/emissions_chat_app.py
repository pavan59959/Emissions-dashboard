# chat_app.py
import os
import streamlit as st
from utils import load_data, prepare_sector_melt, query_data_insights

# Optional Gemini API
try:
    import google.generativeai as genai
    GEMINI_AVAILABLE = True
    genai.configure(api_key=os.getenv("GEMINI_API_KEY", ""))
except:
    GEMINI_AVAILABLE = False

st.set_page_config(page_title="Emissions Chat", layout="wide")
st.title("🌍 Emissions Data Chat & Explore")

st.markdown("""
Ask questions about the dataset:
- Local answers always work offline
- Gemini/OpenAI answers require `OPENAI_API_KEY` or `GEMINI_API_KEY`
""")

# Load dataset
try:
    df = load_data()
    df = prepare_sector_melt(df)
except Exception as e:
    st.error(f"Failed to load data: {e}")
    st.stop()

# Chat history
if "chat_history" not in st.session_state:
    st.session_state.chat_history = []

user_input = st.text_input("Ask me anything about the dataset:", key="chat_input")

if st.button("Send"):
    if user_input.strip():
        st.session_state.chat_history.append({"role":"user","content":user_input})
        local_answer = query_data_insights(df, user_input)
        final_answer = local_answer

        # Optional LLM answer
        if GEMINI_AVAILABLE and os.getenv("GEMINI_API_KEY"):
            try:
                preview = df.head(50).to_string()
                prompt = f"""
You are an emissions data expert.
User asked: {user_input}

Dataset preview:
{preview}

Answer concisely.
"""
                model = genai.GenerativeModel("gemini-1.5-flash")
                response = model.generate_content(prompt)
                final_answer = f"{response.text}\n\n(Local answer: {local_answer})"
            except Exception as e:
                final_answer = f"(Gemini API failed: {e})\n\nLocal answer:\n{local_answer}"

        st.session_state.chat_history.append({"role":"assistant","content":final_answer})

# Display chat history (latest on top)
for msg in st.session_state.chat_history[::-1]:
    role = "Assistant" if msg["role"]=="assistant" else "You"
    st.markdown(f"**{role}:** {msg['content']}")
