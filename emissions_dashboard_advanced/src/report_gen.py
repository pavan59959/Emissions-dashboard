from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Image
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.pagesizes import A4, landscape
import streamlit as st
import os

def generate_pdf_report(output_path, title, summary_lines, chart_paths=None):
    doc = SimpleDocTemplate(output_path, pagesize=landscape(A4))
    styles = getSampleStyleSheet()
    story = []

    story.append(Paragraph(title, styles['Title']))
    story.append(Spacer(1, 12))

    for line in summary_lines:
        story.append(Paragraph(line, styles['Normal']))
        story.append(Spacer(1, 6))

    story.append(Spacer(1, 12))

    if chart_paths:
        for c in chart_paths:
            try:
                story.append(Image(c, width=500, height=250))
                story.append(Spacer(1, 12))
            except Exception:
                continue

    doc.build(story)
    return output_path


# --- Streamlit chat integration
if "chat_history" not in st.session_state:
    st.session_state.chat_history = []

user_input = st.text_input("Ask a question:", key="chat_input")
if st.button("Send") and user_input:
    try:
        # Suppose this is your local insight function
        local_answer = "Local dataset insight for: " + user_input

        # Optional OpenAI / web API call
        openai_key = os.getenv("OPENAI_API_KEY", "")
        final_answer = local_answer
        if openai_key:
            try:
                # Replace with real OpenAI call if needed
                final_answer = f"OpenAI answer simulated for: {user_input}\n\nLocal answer:\n{local_answer}"
            except Exception as e:
                final_answer = f"(OpenAI API failed: {e})\n\nLocal answer:\n{local_answer}"

        st.session_state.chat_history.append({"role": "assistant", "content": final_answer})
    except Exception as e:
        st.error(f"Error processing query: {e}")

# Display chat history
for msg in st.session_state.chat_history[::-1]:
    role = "Assistant" if msg['role'] == "assistant" else "You"
    st.markdown(f"**{role}:** {msg['content']}")
