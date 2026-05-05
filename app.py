import streamlit as st

from agent import ask_ican, agent_executor

# -------------------------
# Page config
# -------------------------
st.set_page_config(
    page_title="ICAN Agent",
    page_icon="📡",
    layout="wide"
)

# -------------------------
# Sidebar
# -------------------------
with st.sidebar:
    st.markdown("### 📡 ICAN Agent")
    st.markdown("B2B Network Surveillance")
    st.divider()

    st.markdown("**Quick queries**")

    quick_queries = [
        "How many customers do we have?",
        "Is there any anomaly for BCA APN today?",
        "What is the root cause of active APN_COUNTER alerts for BCA?",
        "Show me KPI trend for M2MGBRATMBCA512",
        "Summarize all open alerts from the last 24 hours",
        "What detection rules are active for APN_COUNTER?",
    ]

    for q in quick_queries:
        if st.button(q, use_container_width=True):
            st.session_state.quick_query = q

    st.divider()

    # Show reasoning toggle
    st.markdown("**Settings**")
    show_reasoning = st.toggle("Show agent reasoning", value=False)
    st.session_state.show_reasoning = show_reasoning

# -------------------------
# Session state init
# -------------------------
if "messages" not in st.session_state:
    st.session_state.messages = [
        {
            "role": "assistant",
            "content": (
                "Hello. I'm ICAN, your B2B network surveillance agent.\n\n"
                "I can help you:\n"
                "- Check active alerts for any customer\n"
                "- Analyze APN KPI trends\n"
                "- Identify root causes from historical RCA data\n"
                "- List customers and their APNs\n\n"
                "Try asking: *'Is there any anomaly for BCA today?'*"
            )
        }
    ]

# -------------------------
# Render chat history
# -------------------------
for msg in st.session_state.messages:
    with st.chat_message(msg["role"]):
        st.markdown(msg["content"])
        # show reasoning steps if stored
        if msg.get("reasoning") and st.session_state.get("show_reasoning"):
            with st.expander("Agent reasoning steps"):
                st.code(msg["reasoning"], language="text")

# -------------------------
# Input handling
# -------------------------
user_input = st.chat_input("Ask about a customer, APN, or alert...")

# override with quick query if button clicked
if "quick_query" in st.session_state:
    user_input = st.session_state.pop("quick_query")

# -------------------------
# Agent execution
# -------------------------
if user_input:
    # show user message
    st.session_state.messages.append({"role": "user", "content": user_input})
    with st.chat_message("user"):
        st.markdown(user_input)

    # run agent and show response
    with st.chat_message("assistant"):
        with st.spinner("ICAN reasoning..."):
            # capture intermediate steps for reasoning display
            result = agent_executor.invoke({"input": user_input})
            answer = result["output"]

            # extract reasoning steps if available
            reasoning = ""
            if result.get("intermediate_steps"):
                for i, (action, observation) in enumerate(result["intermediate_steps"]):
                    reasoning += f"Step {i+1}:\n"
                    reasoning += f"  Tool: {action.tool}\n"
                    reasoning += f"  Input: {action.tool_input}\n"
                    reasoning += f"  Result: {str(observation)[:300]}...\n\n"

        st.markdown(answer)

        if reasoning and st.session_state.get("show_reasoning"):
            with st.expander("Agent reasoning steps"):
                st.code(reasoning, language="text")

    # store message with reasoning
    st.session_state.messages.append({
        "role": "assistant",
        "content": answer,
        "reasoning": reasoning,
    })