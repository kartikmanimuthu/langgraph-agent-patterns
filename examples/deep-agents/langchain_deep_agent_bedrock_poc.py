# %% [markdown]
# # LangChain DeepAgents — Advanced Features (Bedrock Edition)
# 
# This notebook demonstrates advanced capabilities of **LangChain DeepAgents** using AWS Bedrock:
# 1. **Backends**: `FilesystemBackend` for local file I/O.
# 2. **Sub-agents**: Usage of specific sub-agents (e.g., `research_subagent`) for task delegation.
# 3. **Human-in-the-loop (HITL)**: Configuration of interrupts for sensitive tools.
# 
# Reference: [LangChain DeepAgents Documentation](https://docs.langchain.com/oss/python/deepagents/)

# %%
!pip install deepagents tavily-python langchain-aws langgraph langgraph-checkpoint-sqlite

# %%
import os
from typing import Literal
from dotenv import load_dotenv
from tavily import TavilyClient

# DeepAgents imports
try:
    from deepagents import create_deep_agent
    from deepagents.backends import FilesystemBackend
except ImportError:
    print("⚠ DeepAgents package not found or structure mismatch.")

# LangChain / LangGraph imports
import logging
from langchain_core.globals import set_debug, set_verbose
from langchain.agents import create_agent
from langchain.agents.middleware import TodoListMiddleware, HumanInTheLoopMiddleware
from langchain.agents.middleware.summarization import SummarizationMiddleware
from deepagents.middleware import FilesystemMiddleware, SubAgentMiddleware
from deepagents.middleware.patch_tool_calls import PatchToolCallsMiddleware
from langchain_anthropic.middleware import AnthropicPromptCachingMiddleware
from langchain.chat_models import init_chat_model
from langchain_anthropic import ChatAnthropic
from langgraph.checkpoint.sqlite import SqliteSaver
from langgraph.types import Command

# Enable Verbose Logging & Tracing (Understanding every step)
# This allows you to monitor exactly what Claude is 'thinking' and doing.
os.environ["LANGCHAIN_TRACING_V2"] = "true"
os.environ["LANGCHAIN_PROJECT"] = "DeepAgent-Bedrock-POC"

logging.basicConfig(level=logging.INFO)
set_debug(True)       # Shows detailed prompt and chain execution
set_verbose(True)     # Enables internal logging for many LangChain components

# Load environment variables
load_dotenv()

# %%
# --- Configuration ---
AWS_REGION = os.getenv("AWS_REGION", "us-east-1")
BEDROCK_MODEL_ID = os.getenv("BEDROCK_MODEL_ID", "anthropic.claude-3-5-sonnet-20241022")
TAVILY_API_KEY = os.getenv("TAVILY_API_KEY")

print(f"AWS Region: {AWS_REGION}")
print(f"Model ID: {BEDROCK_MODEL_ID}")

if not TAVILY_API_KEY:
    print("⚠ Warning: TAVILY_API_KEY is not set. Web search will fail.")

# %%
# --- 1. Initialize LLM (Bedrock) ---
print(f"Initializing LLM...")
try:
    model = init_chat_model(
        model=BEDROCK_MODEL_ID,
        model_provider="bedrock",
        region_name=AWS_REGION,
        temperature=0.0,
        max_tokens=4096, # Increased to prevent truncation of long reports
    )
    print("✓ Bedrock LLM initialized")
except Exception as e:
    print(f"⚠ Bedrock initialization failed: {e}")
    # Fallback to standard Claude (requires ANTHROPIC_API_KEY)
    model = ChatAnthropic(model="claude-3-5-sonnet-20241022", max_tokens=4096)

# %%
# --- 2. Create Tools ---
tavily_client = TavilyClient(api_key=TAVILY_API_KEY) if TAVILY_API_KEY else None

def internet_search(
    query: str,
    max_results: int = 5,
    topic: Literal["general", "news", "finance"] = "general",
    include_raw_content: bool = False,
):
    """Run a web search"""
    if not tavily_client:
        return "Error: TAVILY_API_KEY not found."
        
    return tavily_client.search(
        query,
        max_results=max_results,
        include_raw_content=include_raw_content,
        topic=topic,
    )

# %%
# --- 3. Define Sub-agents ---
# A specialized sub-agent for research tasks to keep the main context clean
research_subagent = {
    "name": "research_agent",
    "description": "Delegates detailed web research tasks to a specialist.",
    "system_prompt": """You are a specialized research assistant. 
1. Conduct max 2 rounds of targeted searches to answer the query.
2. If you have core information about founders, dates, and major milestones, STOP and summarize.
3. Be concise and do not continue searching indefinitely.""",
    "tools": [internet_search],
}

# %%
# --- 4. Create Deep Agent with Explicit Middleware ---

# Define the orchestrator's core instructions
# We include the BASE_AGENT_PROMPT to ensure the model knows how to use its tools
BASE_AGENT_PROMPT = "In order to complete the objective that the user asks of you, you have access to a number of standard tools."

orchestrator_instructions = f"""You are a senior research manager. 
1. Your goal is to coordinate a research project by delegating searching to your 'research_agent'.
2. After getting findings, you MUST write a polished summary report to './langchain_history.md' using the 'write_file' tool.
3. IMPORTANT: You must provide the full summary text in the 'content' parameter of the 'write_file' tool.

{BASE_AGENT_PROMPT}
"""

# 1. Initialize Backend (for FilesystemMiddleware)
backend = FilesystemBackend(root_dir=".", virtual_mode=False)

# 2. Define Middleware Stack (The "Required" components for a DeepAgent)
middleware_stack = [
    # Manages to-do lists and task tracking
    TodoListMiddleware(),
    
    # Provides file I/O capabilities (write_file, etc.) via the backend
    FilesystemMiddleware(backend=backend),
    
    # Enables delegation to the sub-agents defined in section 3
    SubAgentMiddleware(
        default_model=model,
        subagents=[research_subagent],
        # Sub-agents get their own set of standard middleware
        default_middleware=[
            TodoListMiddleware(),
            FilesystemMiddleware(backend=backend),
            SummarizationMiddleware(model=model, trigger=("tokens", 100000), keep=("messages", 5)),
            PatchToolCallsMiddleware(),
        ]
    ),
    
    # Keeps context history small by summarizing old messages
    SummarizationMiddleware(
        model=model,
        trigger=("tokens", 100000), # Trigger when context reaches certain token count
        keep=("messages", 6),       # Keep most recent messages intact
        trim_tokens_to_summarize=None,
    ),
    
    # Optimizes prompt handling for Anthropic models
    AnthropicPromptCachingMiddleware(unsupported_model_behavior="ignore"),
    
    # Ensures tool calls are well-formatted and IDs match
    PatchToolCallsMiddleware(),
    
    # Human-in-the-loop: Pause for specific tools if needed (Commented out)
    # HumanInTheLoopMiddleware(interrupt_on={"write_file": True})
]

# Initialize SqliteSaver for state persistence (persists to a local file)
import sqlite3
# Open a connection to the SQLite database
conn = sqlite3.connect("checkpoints.sqlite", check_same_thread=False)
checkpointer = SqliteSaver(conn)

print("\nCreating Deep Agent with EXPLICIT Middleware Stack...")

# We use create_agent (lower-level factory) to have full control over the middleware list
agent = create_agent(
    model=model,
    system_prompt=orchestrator_instructions,
    middleware=middleware_stack,
    checkpointer=checkpointer,
    debug=True # Enable graph debugging to see node transitions
)
print("✓ Deep Agent created with all required middleware and debug mode ENABLED")

# %%
# --- 5. Run the Agent (Interactive Mode) ---

query = "Research the history of LangChain and write a summary to 'langchain_history.md'."
print(f"\nUser Query: {query}\n")

# Use a recursion limit and a unique thread ID for a fresh start
config = {"recursion_limit": 50, "configurable": {"thread_id": "history_research_v6"}}

# Loop to run the agent
print("running agent...")

# The agent will now output 'updates', showing specifically which node is running
for event in agent.stream(
    {"messages": [{"role": "user", "content": query}]},
    config=config,
    stream_mode="updates" # Highly recommended for step-by-step understanding
):
    # Print the specific node/middleware that just executed
    for node_name, output in event.items():
        print(f"\n>>> EXECUTING NODE: {node_name}")
        print(output)

# %%
# --- 6. Resume from Interrupt (HITL) --- (Commented out)
# print("\n--- Handling Interrupts (Loop) ---")
# snapshot = agent.get_state(config)
# while snapshot.next:
#     ... (loop logic) ...


# %%
# --- 7. Verify Output ---
import os
output_file = "langchain_history.md"

if os.path.exists(output_file):
    print(f"\n✓ Success! File '{output_file}' was created.")
    with open(output_file, "r") as f:
        print(f"--- File Content Preview ---\n{f.read()[:500]}...")
else:
    print(f"\n✗ File '{output_file}' was NOT created. Check for errors above.")
