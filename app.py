import os

import requests
import streamlit as st

BACKEND_URL = os.getenv("BACKEND_URL", "https://med-ai-44vp.onrender.com/")


st.set_page_config(
    page_title="Med AI: Health Assistant",
    page_icon=":page_with_curl:",
    layout="wide",
)


if "chat_history" not in st.session_state:
    st.session_state.chat_history = [
        {
            "role": "assistant",
            "message": (
                "Upload a medical report PDF to begin. Once analyzed, "
                "you can ask questions about the report here."
            ),
        }
    ]

if "analysis_ready" not in st.session_state:
    st.session_state.analysis_ready = False

if "last_uploaded_name" not in st.session_state:
    st.session_state.last_uploaded_name = None

if "analysis_result" not in st.session_state:
    st.session_state.analysis_result = None

if "report_text" not in st.session_state:
    st.session_state.report_text = ""

if "chat_input" not in st.session_state:
    st.session_state.chat_input = ""


st.markdown(
    """
    <style>
        .stApp {
            background: linear-gradient(180deg, #f8fafc 0%, #eef2ff 100%);
        }

        .block-container {
            max-width: 900px;
            padding-top: 2.5rem;
            padding-bottom: 3rem;
        }

        .hero {
            text-align: center;
            margin-bottom: 2rem;
        }

        .hero h1 {
            font-size: 2.4rem;
            margin-bottom: 0.5rem;
            color: #0f172a;
        }

        .hero p {
            color: #475569;
            font-size: 1rem;
            margin: 0 auto;
            max-width: 620px;
            line-height: 1.6;
        }

        .card {
            background: rgba(255, 255, 255, 0.88);
            border: 1px solid rgba(148, 163, 184, 0.18);
            border-radius: 20px;
            padding: 1.4rem;
            box-shadow: 0 16px 40px rgba(15, 23, 42, 0.08);
            backdrop-filter: blur(8px);
            margin-bottom: 1.25rem;
        }

        .section-title {
            font-size: 1.05rem;
            font-weight: 600;
            color: #0f172a;
            margin-bottom: 0.35rem;
        }

        .section-copy {
            color: #64748b;
            font-size: 0.95rem;
            margin-bottom: 1rem;
        }

        .result-box {
            background: #f8fafc;
            border: 1px solid #dbe4f0;
            border-radius: 16px;
            padding: 1rem 1.1rem;
            color: #334155;
            line-height: 1.6;
        }

        .chat-bubble {
            padding: 0.9rem 1rem;
            border-radius: 16px;
            margin-bottom: 0.75rem;
            border: 1px solid transparent;
        }

        .chat-user {
            background: #e0e7ff;
            border-color: #c7d2fe;
            color: #312e81;
        }

        .chat-assistant {
            background: #f8fafc;
            border-color: #dbe4f0;
            color: #334155;
        }

        .chat-label {
            display: block;
            font-size: 0.78rem;
            font-weight: 600;
            letter-spacing: 0.02em;
            text-transform: uppercase;
            margin-bottom: 0.3rem;
            opacity: 0.8;
        }
    </style>
    """,
    unsafe_allow_html=True,
)


st.markdown(
    """
    <div class="hero">
        <h1>Med AI: Health Assistant</h1>
        <p>
            Upload a PDF medical report, preview the analysis area, and use the
            chat panel below for follow-up questions once backend logic is added.
        </p>
    </div>
    """,
    unsafe_allow_html=True,
)

st.caption("Powered by GPT-4o-mini · For educational use only")
st.warning("⚕️ This tool is for educational purposes only and does not provide medical advice. Always consult a licensed clinician.")

st.markdown('<div class="card">', unsafe_allow_html=True)
st.markdown('<div class="section-title">Upload Report</div>', unsafe_allow_html=True)
st.markdown(
    '<div class="section-copy">Select a PDF report to prepare it for analysis.</div>',
    unsafe_allow_html=True,
)

uploaded_file = st.file_uploader(
    "Upload your report",
    type=["pdf"],
    label_visibility="collapsed",
)

if uploaded_file is not None:
    st.session_state.last_uploaded_name = uploaded_file.name
    st.success(f"Uploaded successfully: {uploaded_file.name}")
else:
    st.session_state.analysis_ready = False
    st.session_state.last_uploaded_name = None
    st.session_state.analysis_result = None
    st.session_state.report_text = ""
    st.info("Upload a PDF medical report above to get started.")

analyze_clicked = st.button(
    "Analyze",
    use_container_width=True,
    type="primary",
    disabled=uploaded_file is None,
)

if analyze_clicked and uploaded_file is not None:
    with st.spinner("🔍 Extracting & analyzing medical report..."):
        try:
            response = requests.post(
                f"{BACKEND_URL}/upload",
                files={
                    "file": (
                        uploaded_file.name,
                        uploaded_file.getvalue(),
                        uploaded_file.type or "application/pdf",
                    )
                },
                timeout=90,
            )
            response.raise_for_status()
            response_json = response.json()
            if not response_json.get("summary"):
                st.session_state.analysis_ready = False
                st.error("API response did not include a valid summary.")
            else:
                st.session_state.report_text = response_json.get("report_text", "")
                st.session_state.analysis_result = {
                    "summary": response_json.get("summary", ""),
                    "key_findings": response_json.get("key_findings", []),
                    "abnormal_values": response_json.get("abnormal_values", []),
                    "advice": response_json.get("advice", ""),
                }
                st.session_state.analysis_ready = True
                if len(st.session_state.report_text) > 12000:
                    st.info("ℹ️ Partial analysis shown — report was trimmed to fit processing limits.")
        except requests.RequestException:
            st.session_state.analysis_ready = False
            st.error("Unable to reach the analysis server. Please make sure the backend is running and try again.")
        except ValueError:
            st.session_state.analysis_ready = False
            st.error("The server returned an unexpected response. Please try again.")

st.markdown("</div>", unsafe_allow_html=True)

st.markdown('<div class="card">', unsafe_allow_html=True)
st.markdown('<div class="section-title">Analysis Result</div>', unsafe_allow_html=True)
st.markdown(
    '<div class="section-copy">Summary output will appear here after analysis.</div>',
    unsafe_allow_html=True,
)

if st.session_state.analysis_ready and isinstance(st.session_state.analysis_result, dict):
    result = st.session_state.analysis_result

    st.markdown("**Summary**")
    st.markdown(f'<div class="result-box">{result.get("summary", "")}</div>', unsafe_allow_html=True)

    if result.get("key_findings"):
        st.markdown("**Key Findings**")
        findings_html = "".join(f"<li>{f}</li>" for f in result["key_findings"])
        st.markdown(f'<div class="result-box"><ul>{findings_html}</ul></div>', unsafe_allow_html=True)

    if result.get("abnormal_values"):
        st.markdown("**Abnormal Values**")
        abnormal_html = "".join(f"<li>🔴 {v}</li>" for v in result["abnormal_values"])
        st.markdown(f'<div class="result-box"><ul>{abnormal_html}</ul></div>', unsafe_allow_html=True)

    if result.get("advice"):
        st.markdown("**Advice / Questions for Your Doctor**")
        st.markdown(f'<div class="result-box">{result.get("advice", "")}</div>', unsafe_allow_html=True)
else:
    st.markdown(
        '<div class="result-box">No analysis has been run yet. Upload a PDF and click Analyze to populate this section.</div>',
        unsafe_allow_html=True,
    )

st.markdown("</div>", unsafe_allow_html=True)

st.markdown('<div class="card">', unsafe_allow_html=True)
st.markdown('<div class="section-title">Chat Assistant</div>', unsafe_allow_html=True)
st.markdown(
    '<div class="section-copy">Ask follow-up questions about the report in this conversation area.</div>',
    unsafe_allow_html=True,
)

for item in st.session_state.chat_history:
    role_class = "chat-user" if item["role"] == "user" else "chat-assistant"
    role_label = "You" if item["role"] == "user" else "AI"
    st.markdown(
        f"""
        <div class="chat-bubble {role_class}">
            <span class="chat-label">{role_label}</span>
            {item["message"]}
        </div>
        """,
        unsafe_allow_html=True,
    )

chat_col, send_col = st.columns([5, 1])

with chat_col:
    st.text_input(
        "Type your message",
        label_visibility="collapsed",
        key="chat_input",
    )

with send_col:
    send_clicked = st.button("Send", use_container_width=True)

if send_clicked and st.session_state.chat_input.strip():
    clean_message = st.session_state.chat_input.strip()
    st.session_state.chat_history.append({"role": "user", "message": clean_message})

    if not st.session_state.report_text:
        st.session_state.chat_history.append({
            "role": "assistant",
            "message": "Please upload and analyze a report first before asking questions.",
        })
    else:
        with st.spinner("Thinking..."):
            try:
                chat_response = requests.post(
                    f"{BACKEND_URL}/chat",
                    json={"report_text": st.session_state.report_text, "question": clean_message},
                    timeout=60,
                )
                chat_response.raise_for_status()
                answer = chat_response.json().get("answer", "No response received.")
            except requests.RequestException:
                answer = "Unable to reach the chat server. Please check that the backend is running."
            except ValueError:
                answer = "The server returned an unexpected response. Please try again."

        st.session_state.chat_history.append({"role": "assistant", "message": answer})

    st.session_state.chat_input = ""
    st.rerun()

st.markdown("</div>", unsafe_allow_html=True)
