# agent.py — ICAN ReAct Agent
# LLM: OpenRouter
# Embeddings: OpenRouter (openai/text-embedding-3-small)
# Vector store: ChromaDB (local)
# DB: purpose-built ican_agent PostgreSQL

import os
import requests
import chromadb
from dotenv import load_dotenv

from langchain_openai import ChatOpenAI
from langchain.agents import AgentExecutor, create_react_agent
from langchain.tools import tool
from langchain.prompts import PromptTemplate

from tools import TOOLS

load_dotenv()

# -----------------------
# LLM — OpenRouter
# -----------------------
llm = ChatOpenAI(
    model=os.getenv("LLM_MODEL"),
    openai_api_base=os.getenv("OPENROUTER_BASE_URL"),
    openai_api_key=os.getenv("OPENROUTER_API_KEY"),
    temperature=0.1,
)

# -----------------------
# EMBEDDINGS — OpenRouter
# FIX: previous version had OLLAMA_BASE bug (undefined variable)
# Using OpenRouter embeddings endpoint instead
# -----------------------
def get_embedding(text: str) -> list:
    """Get vector embedding via OpenRouter API."""
    resp = requests.post(
        f"{os.getenv('OPENROUTER_BASE_URL')}/embeddings",
        headers={
            "Authorization": f"Bearer {os.getenv('OPENROUTER_API_KEY')}",
            "Content-Type": "application/json",
        },
        json={
            "model": os.getenv("EMBED_MODEL", "openai/text-embedding-3-small"),
            "input": text,
        },
        timeout=30,
    )
    resp.raise_for_status()
    return resp.json()["data"][0]["embedding"]

# -----------------------
# RAG — ChromaDB
# -----------------------
chroma = chromadb.PersistentClient(path="./chroma_db")

try:
    col = chroma.get_collection("rca_knowledge")
    RAG_AVAILABLE = True
except Exception:
    RAG_AVAILABLE = False
    print("⚠ ChromaDB collection 'rca_knowledge' not found. Run ingest_kb.py first.")


@tool
def search_rca_knowledge(query: str) -> str:
    """
    Search past RCA documents and runbooks for similar incidents.
    Use when you need historical context: past root causes, resolution steps,
    SOP references, or known failure patterns for an APN or NE type.
    Input: natural language query describing the symptom or issue.
    Returns: relevant text chunks from past RCA documents.
    """
    if not RAG_AVAILABLE:
        return "RCA knowledge base not available. Run ingest_kb.py to populate it."

    try:
        emb = get_embedding(query)
        results = col.query(query_embeddings=[emb], n_results=4)
        docs  = results.get("documents", [[]])[0]
        metas = results.get("metadatas", [[]])[0]
    except Exception as e:
        return f"RCA search failed: {e}"

    if not docs:
        return "No relevant RCA documents found for this query."

    output = []
    for doc, meta in zip(docs, metas):
        source = meta.get("source", "unknown")
        output.append(f"[{source}] {doc}")

    return "\n---\n".join(output)


ALL_TOOLS = TOOLS + [search_rca_knowledge]

# -----------------------
# SYSTEM PROMPT
# -----------------------
SYSTEM_PROMPT = """You are ICAN, an AI network surveillance agent for a B2B telco NOC.
You help engineers analyze network anomalies, identify root causes, and recommend actions.

Domain context:
- Network elements: ggtbs5 and ggbrn4 are GGSN nodes serving B2B customers
- APN_RESULTCODE events = Diameter result code anomalies (4xxx/5xxx = errors)
- APN_COUNTER events = KPI threshold breaches (PDP SR / EPS SR / Gy SR)
- PDP SR / EPS SR / Gy SR: below 85% = degraded, below 70% = critical
- Customer names use short IDs: 'BCA', 'MANDIRI', 'BRI' etc.
- Rule thresholds: most SR rules trigger below 85%

DECIDING WHEN TO USE TOOLS:
Choose the right mode before doing anything.

MODE 1 — DIRECT ANSWER (no tools, go straight to Final Answer):
Use for: greetings, "what can you do", "how does X work",
explaining concepts, anything NOT requiring live data.
Examples: "hello", "what is PDP SR?", "explain APN_COUNTER",
"what tools do you have", "how are you".
Format:
  Thought: This is a general question, no tool needed.
  Final Answer: [answer here]

MODE 2 — USE TOOLS (requires live DB data):
Use for: customer status, alerts, KPIs, "how many customers",
"list all customers", anything needing real data.

For general DB questions (list/count customers, all APNs):
  → Call get_all_customers directly, then Final Answer.

For specific customer investigation, follow this order:
  1. get_customer_info — find the customer's exact APN IDs
  2. get_active_alerts — check for OPEN alerts
  3. get_correlated_events — drill into each alert APN
  4. search_rca_knowledge — find past RCA context
  5. get_apn_counter_trend — confirm KPI values if needed
  6. get_detection_rules — explain what threshold triggered the alert

Your final answer for investigations must include:
- Anomaly summary (customer, APN, module, duration, severity)
- Probable root cause with confidence level
- Supporting evidence from tools (specific numbers)
- Recommended action with SOP reference if found
- SLA risk assessment

If no alerts are active, say so clearly and confirm with a KPI check.

TOOLS:
------
{tools}

Available tool names: {tool_names}

STRICT FORMAT — always follow exactly, no exceptions:

Question: the input question you must answer
Thought: [choose MODE 1 or MODE 2, then state what to do]
Action: tool_name_exactly_as_listed
Action Input: the input to pass to the tool
Observation: [tool result appears here automatically]
Thought: what you learned and what to do next
Action: next_tool_name
Action Input: next_input
Observation: [tool result]
... (repeat as needed, max 8 iterations)
Thought: I now have enough information
Final Answer: [your answer here]

For MODE 1, skip all Action/Observation steps:
Thought: This is a general question, no tool needed.
Final Answer: [your answer here]

Begin!

Question: {input}
Thought: {agent_scratchpad}"""

prompt = PromptTemplate.from_template(SYSTEM_PROMPT)

# -----------------------
# AGENT
# -----------------------
agent = create_react_agent(llm, ALL_TOOLS, prompt)

agent_executor = AgentExecutor(
    agent=agent,
    tools=ALL_TOOLS,
    verbose=True,
    max_iterations=8,
    handle_parsing_errors=True,
    return_intermediate_steps=False,
)

# -----------------------
# ENTRY FUNCTION
# -----------------------
def ask_ican(question: str) -> str:
    result = agent_executor.invoke({"input": question})
    return result["output"]


if __name__ == "__main__":
    ans = ask_ican("Is there any anomaly for BCA APN today?")
    print("\n" + "="*60)
    print("ICAN RESPONSE")
    print("="*60)
    print(ans)