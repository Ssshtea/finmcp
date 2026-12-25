import openai
import streamlit as st

from agent.runner import answer_question

MAX_QUESTIONS_PER_SESSION = 15  # basic guard so a demo can't burn the free-tier quota

EXAMPLES = [
    "Why was my spending higher in October than in September?",
    "Which subscriptions might I have forgotten about?",
    "Did I get charged twice for anything?",
    "What did I spend last month?",
    "Show me transactions over Rs 5000",
]

st.set_page_config(page_title="FinMCP", page_icon="💰")
st.session_state.setdefault("messages", [])  # what the page displays
st.session_state.setdefault("history", [])   # what the agent remembers
st.session_state.setdefault("asked", 0)


def render(m):
    with st.chat_message(m["role"]):
        st.markdown(m["content"])
        if m.get("tools"):
            with st.expander(f"Tools used ({len(m['tools'])})"):
                for t in m["tools"]:
                    flag = "  -> ERROR" if t["is_error"] else ""
                    st.code(f"{t['name']}({t['args']}){flag}", language=None)
        if m.get("meta"):
            st.caption(m["meta"])


st.title("FinMCP")
st.caption("Ask questions about a synthetic bank statement. "
           "Answers come from verified tools, not guesses.")

with st.sidebar:
    st.header("Try asking")
    for example in EXAMPLES:
        if st.button(example):
            st.session_state.pending = example
    st.divider()
    if st.button("Clear chat"):
        st.session_state.messages = []
        st.session_state.history = []
        st.rerun()
    st.caption("All data is synthetic. No real financial information is used.")

for m in st.session_state.messages:
    render(m)

prompt = st.chat_input("Ask about your spending...") or st.session_state.pop("pending", None)

if prompt:
    if st.session_state.asked >= MAX_QUESTIONS_PER_SESSION:
        st.warning("Question limit reached for this session. Refresh the page to start a new one.")
        st.stop()

    user_msg = {"role": "user", "content": prompt}
    st.session_state.messages.append(user_msg)
    render(user_msg)

    with st.spinner("Thinking..."):
        try:
            result, history, model_label = answer_question(prompt, st.session_state.history)
        except openai.APIError as e:
            st.error(f"The language model returned an error: {e}")
            st.stop()
        except Exception as e:
            st.error(f"Something went wrong: {e}")
            st.stop()

    st.session_state.history = history
    st.session_state.asked += 1
    reply = {
        "role": "assistant",
        "content": result.answer,
        "tools": [{"name": t.name, "args": t.args, "is_error": t.is_error}
                  for t in result.tool_calls],
        "meta": f"{result.steps} step(s) · "
                f"{result.prompt_tokens + result.completion_tokens} tokens · {model_label}",
    }
    st.session_state.messages.append(reply)
    render(reply)