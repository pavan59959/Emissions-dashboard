import os
import streamlit as st
import pandas as pd
from utils import load_data, query_data_insights

# Optional: Gemini API
try:
    import google.generativeai as genai
    GEMINI_AVAILABLE = True
    genai.configure(api_key=os.getenv("GEMINI_API_KEY", ""))
except:
    GEMINI_AVAILABLE = False

st.subheader("Chat & Explore")
st.markdown(
    "Ask about the data or request web-backed info. "
    "(For web-backed answers, set OPENAI_API_KEY or GEMINI_API_KEY as environment variables)"
)

if "chat_history" not in st.session_state:
    st.session_state.chat_history = []

# Load dataset
DATA_PATH = "../data/emissions_sample.csv"  # Adjust relative path from src/
df = load_data(DATA_PATH)

# User input
user_input = st.text_input("Ask me anything about the dataset", key="chat_input")

if st.button("Send", key="sendbtn"):
    if user_input:
        st.session_state.chat_history.append({"role": "user", "content": user_input})

        # 1️⃣ Local dataset answer
        try:
            local_answer = query_data_insights(df, question=user_input)
        except Exception as e:
            local_answer = f"(Local analysis failed: {e})"

        # 2️⃣ Optional Gemini/OpenAI API answer
        final_answer = local_answer
        if GEMINI_AVAILABLE and os.getenv("GEMINI_API_KEY"):
            try:
                dataset_preview = df.head(50).to_string()
                prompt = f"""
You are an emissions data expert.
User asked: {user_input}

Use this dataset for context:
{dataset_preview}

Answer clearly and concisely.
"""
                model = genai.GenerativeModel("gemini-1.5-flash")
                response = model.generate_content(prompt)
                final_answer = f"{response.text}\n\n(Local answer: {local_answer})"
            except Exception as e:
                final_answer = f"(Gemini API failed: {e})\n\nLocal answer:\n{local_answer}"

        st.session_state.chat_history.append({"role": "assistant", "content": final_answer})

# Display chat history
for msg in st.session_state.chat_history[::-1]:
    if msg["role"] == "assistant":
        st.markdown(f"**Assistant:** {msg['content']}")
    else:
        st.markdown(f"**You:** {msg['content']}")
