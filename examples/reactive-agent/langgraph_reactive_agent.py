# %% [markdown]
# # Reflective Development Agent with LangGraph
# 
# This notebook implements a **Reflective Development Agent** using LangGraph and AWS Bedrock.
# The agent follows the pattern: **Plan → Generate → Execute → Reflect → Revise**
# 
# ### Key Features
# 1. **Planning**: Breaks down tasks into executable steps
# 2. **Code Generation**: Writes code based on task requirements
# 3. **Execution**: Runs code/commands and captures output
# 4. **Reflection**: Analyzes results and provides feedback
# 5. **Revision**: Iteratively improves based on reflection
# 6. **Iteration Limits**: Prevents infinite loops (max 5 iterations)
# 
# ### Pre-requisites
# - AWS Credentials configured
# - `boto3`, `langchain-aws`, `langgraph`, `tavily-python` installed
# - `.env` file with `AWS_REGION`, `BEDROCK_MODEL_ID`, and `TAVILY_API_KEY`

# %%
# Install dependencies (uncomment if needed)
# %pip install -qU langgraph langchain langchain-aws langchain-community boto3 python-dotenv pydantic tavily-python

# %% [markdown]
# ## 1. Setup and Configuration

# %%
import os
import subprocess
import datetime
from typing import List, Optional, Annotated, Literal
from dotenv import load_dotenv
import operator

from langchain.chat_models import init_chat_model
from langchain_core.messages import BaseMessage, HumanMessage, AIMessage, SystemMessage
from langchain_core.prompts import ChatPromptTemplate, MessagesPlaceholder
from langchain_core.tools import tool
from langchain_community.tools.tavily_search import TavilySearchResults
from pydantic import BaseModel, Field

from langgraph.graph import StateGraph, END, START
from langgraph.graph.message import add_messages
from langgraph.prebuilt import ToolNode
from langgraph.checkpoint.memory import MemorySaver

# Load environment variables
load_dotenv()

AWS_REGION = os.getenv("AWS_REGION", "us-east-1")
BEDROCK_MODEL_ID = os.getenv("BEDROCK_MODEL_ID", "anthropic.claude-3-5-sonnet-20241022")
TAVILY_API_KEY = os.getenv("TAVILY_API_KEY")

print(f"AWS Region: {AWS_REGION}")
print(f"Model ID: {BEDROCK_MODEL_ID}")

# Initialize Bedrock LLM
try:
    llm = init_chat_model(
        model=BEDROCK_MODEL_ID,
        model_provider="bedrock",
        region_name=AWS_REGION,
        temperature=0.0,
        max_tokens=4096,
    )
    print("✓ Bedrock LLM initialized")
except Exception as e:
    print(f"⚠ Bedrock initialization failed: {e}")

# %% [markdown]
# ## 2. Define State Schema

# %%
from typing import TypedDict

class DevelopmentState(TypedDict):
    """State for the reflective development agent."""
    messages: Annotated[List[BaseMessage], add_messages]
    task_description: str
    code: str
    execution_output: str
    errors: List[str]
    reflection: str
    iteration_count: int
    next_action: str
    is_complete: bool

# %% [markdown]
# ## 3. Helper Functions

# %%
def truncate_output(text: str, max_chars: int = 300) -> str:
    """Truncate text to max_chars for readable output."""
    if not text:
        return ""
    if len(text) > max_chars:
        return text[:max_chars] + "..."
    return text

def print_event(event_type: str):
    """Print an event label in consistent format."""
    print(f"\n[Event: {event_type}]")

def print_thinking(agent_name: str, message: str):
    """Print agent thinking/reasoning in a formatted way."""
    print(f"\n💭 {agent_name} Thinking: {message}")

def print_result(agent_name: str, result: str, max_chars: int = 500):
    """Print agent result with truncation."""
    truncated = truncate_output(result, max_chars)
    print(f"--- {agent_name} Result: {truncated}")

print("✓ Helper functions defined")

# %% [markdown]
# ## 4. Define Tools

# %%
# --- File System Tools ---
@tool
def read_file(file_path: str) -> str:
    """Read content from a file."""
    try:
        with open(file_path, 'r') as f:
            return f.read()
    except Exception as e:
        return f"Error reading file: {e}"

@tool
def write_file(file_path: str, content: str) -> str:
    """Write content to a file (overwrites existing)."""
    try:
        # Ensure directory exists
        os.makedirs(os.path.dirname(file_path) if os.path.dirname(file_path) else ".", exist_ok=True)
        with open(file_path, 'w') as f:
            f.write(content)
        return f"Successfully written to '{file_path}'."
    except Exception as e:
        return f"Error writing file: {e}"

@tool
def list_directory(path: str = ".") -> str:
    """List contents of a directory."""
    try:
        items = os.listdir(path)
        return "\n".join(items) if items else "(Empty directory)"
    except Exception as e:
        return f"Error: {e}"

# --- Terminal Command Tool ---
@tool
def execute_terminal_command(command: str) -> str:
    """Execute a terminal command and return output. Use with caution."""
    try:
        result = subprocess.run(
            command, 
            shell=True, 
            capture_output=True, 
            text=True,
            timeout=30
        )
        output = ""
        if result.stdout:
            output += f"STDOUT:\n{result.stdout}\n"
        if result.stderr:
            output += f"STDERR:\n{result.stderr}\n"
        output += f"Exit Code: {result.returncode}"
        return output if output.strip() else "Command executed successfully (no output)"
    except subprocess.TimeoutExpired:
        return "Error: Command timed out (30s limit)"
    except Exception as e:
        return f"Error executing command: {e}"

# --- Web Search Tool ---
web_search = TavilySearchResults(max_results=3)

# List of all tools
tools = [read_file, write_file, list_directory, execute_terminal_command, web_search]
tool_node = ToolNode(tools)

# %% [markdown]
# ## 4. Define Agent Nodes

# %%
# --- Planning Node ---
class PlanStep(BaseModel):
    step: str = Field(description="Description of the step")
    
class Plan(BaseModel):
    steps: List[PlanStep] = Field(description="List of steps to complete the task")
    
planner_prompt = ChatPromptTemplate.from_messages([
    ("system", """You are a development planning agent. 
Given a task, create a clear step-by-step plan to accomplish it.
Focus on actionable steps that can be executed using available tools:
- read_file, write_file, list_directory
- execute_terminal_command
- web_search (tavily_search_results_json)

Be specific and practical. Each step should be executable."""),
    ("human", "{task}")
])

structured_planner = llm.with_structured_output(Plan)

def plan_node(state: DevelopmentState) -> dict:
    """Generate a plan for the development task."""
    task = state["task_description"]
    print(f"\n--- PLANNER: Creating plan for: {truncate_output(task, 100)} ---")
    print_thinking("PLANNER", "Analyzing task requirements and creating step-by-step plan...")
    
    chain = planner_prompt | structured_planner
    plan = chain.invoke({"task": task})
    
    plan_text = "\n".join([f"  {i+1}. {step.step}" for i, step in enumerate(plan.steps)])
    print(f"--- PLANNER: Plan created ---")
    print(plan_text)
    print_event("planner")
    
    return {
        "messages": [AIMessage(content=f"Plan created:\n{plan_text}")],
        "next_action": "generate"
    }

# --- Generate Node ---
generate_prompt = ChatPromptTemplate.from_messages([
    ("system", """You are an expert code generator. 
Based on the task and plan, generate the required code or content.
Use the available tools to accomplish the task.

Available tools: read_file, write_file, list_directory, execute_terminal_command, tavily_search_results_json

If you need to search for information, use the web search tool.
If you need to write files, use the write_file tool.
If you need to run commands, use execute_terminal_command.

IMPORTANT: You MUST use tools to accomplish the task. Do not just describe what you would do."""),
    MessagesPlaceholder(variable_name="messages"),
    ("human", "Execute the next step of the plan. Current iteration: {iteration}")
])

generator_llm = llm.bind_tools(tools)

def generate_node(state: DevelopmentState) -> dict:
    """Generate code or execute tools based on the plan."""
    iteration = state.get("iteration_count", 0)
    print(f"\n--- EXECUTOR: Working on task (iteration {iteration + 1}) ---")
    print_thinking("EXECUTOR", "Determining next action and selecting appropriate tools...")
    
    chain = generate_prompt | generator_llm
    response = chain.invoke({
        "messages": state["messages"],
        "iteration": iteration + 1
    })
    
    # Show what action was taken
    if hasattr(response, 'tool_calls') and response.tool_calls:
        for tool_call in response.tool_calls:
            print(f"💭 EXECUTOR: Using tool '{tool_call['name']}' with args: {truncate_output(str(tool_call.get('args', {})), 200)}")
    elif response.content:
        print_result("EXECUTOR", response.content)
    
    print_event("executor")
    
    return {
        "messages": [response],
        "iteration_count": iteration + 1
    }

# --- Reflection Node ---
class Reflection(BaseModel):
    analysis: str = Field(description="Analysis of what was done and the results")
    issues: str = Field(description="Any issues or errors found, or 'None' if no issues", default="None")
    suggestions: str = Field(description="Suggestions for improvement, or 'None' if no suggestions", default="None")
    is_complete: bool = Field(description="Whether the task is fully complete")

reflect_prompt = ChatPromptTemplate.from_messages([
    ("system", """You are a quality assurance agent reviewing development work.
Analyze the execution results and provide constructive feedback.

Original Task: {task}

Review the conversation history and tool outputs.
1. Did the agent accomplish the task?
2. Are there any errors or issues?
3. What improvements could be made?
4. Is the task complete?

Be specific and actionable in your feedback."""),
    MessagesPlaceholder(variable_name="messages"),
    ("human", "Review the work done so far.")
])

structured_reflector = llm.with_structured_output(Reflection)

def reflect_node(state: DevelopmentState) -> dict:
    """Analyze results and provide feedback."""
    print(f"\n--- REFLECTOR: Analyzing execution results ---")
    print_thinking("REFLECTOR", "Reviewing tool outputs and evaluating task completion...")
    
    chain = reflect_prompt | structured_reflector
    reflection = chain.invoke({
        "messages": state["messages"],
        "task": state["task_description"]
    })
    
    print(f"--- REFLECTOR: Analysis complete ---")
    print(f"  Analysis: {truncate_output(reflection.analysis, 300)}")
    if reflection.issues and reflection.issues != "None":
        print(f"  Issues: {truncate_output(reflection.issues, 200)}")
    if reflection.suggestions and reflection.suggestions != "None":
        print(f"  Suggestions: {truncate_output(reflection.suggestions, 200)}")
    print(f"  Task Complete: {reflection.is_complete}")
    print_event("reflect")
    
    feedback = f"""
Reflection Analysis:
{reflection.analysis}

Issues Found: {reflection.issues}

Suggestions: {reflection.suggestions}

Task Complete: {reflection.is_complete}
"""
    
    return {
        "messages": [HumanMessage(content=f"Feedback from reviewer:\n{feedback}")],
        "reflection": reflection.analysis,
        "errors": reflection.issues,
        "is_complete": reflection.is_complete,
        "next_action": "complete" if reflection.is_complete else "revise"
    }

# --- Revise Node ---
revise_prompt = ChatPromptTemplate.from_messages([
    ("system", """You are a code revision agent.
Based on the feedback provided, make improvements to address the issues.
Use the available tools to fix problems and improve the solution.

Available tools: read_file, write_file, list_directory, execute_terminal_command, tavily_search_results_json

Focus on addressing the specific issues mentioned in the feedback."""),
    MessagesPlaceholder(variable_name="messages"),
    ("human", "Address the feedback and improve the solution.")
])

reviser_llm = llm.bind_tools(tools)

def revise_node(state: DevelopmentState) -> dict:
    """Revise code based on reflection feedback."""
    print(f"\n--- REVISER: Addressing feedback and making improvements ---")
    print_thinking("REVISER", "Analyzing feedback and determining necessary fixes...")
    
    chain = revise_prompt | reviser_llm
    response = chain.invoke({"messages": state["messages"]})
    
    # Show what action was taken
    if hasattr(response, 'tool_calls') and response.tool_calls:
        for tool_call in response.tool_calls:
            print(f"💭 REVISER: Using tool '{tool_call['name']}' to fix issues")
    elif response.content:
        print_result("REVISER", response.content)
    
    print_event("revise")
    
    return {
        "messages": [response],
        "next_action": "execute"
    }

# --- Final Output Node ---
def final_output_node(state: DevelopmentState) -> dict:
    """Generate final summary of the work done."""
    print(f"\n--- FINAL: Task execution complete ---")
    
    # Get the last AI message content for final response
    last_content = ""
    for msg in reversed(state.get("messages", [])):
        if hasattr(msg, 'content') and msg.content and isinstance(msg, AIMessage):
            last_content = msg.content
            break
    
    summary = f"""
============================================================
✅ FINAL RESPONSE:
============================================================
Task: {state['task_description']}

Iterations: {state.get('iteration_count', 0)}

Final Reflection: {truncate_output(state.get('reflection', 'N/A'), 500)}
"""
    print(summary)
    print_event("complete")
    
    return {
        "messages": [AIMessage(content=summary)]
    }

# %% [markdown]
# ## 5. Build Graph with Conditional Edges

# %%
# Create the graph
workflow = StateGraph(DevelopmentState)

# Add nodes
workflow.add_node("plan", plan_node)
workflow.add_node("generate", generate_node)
workflow.add_node("tools", tool_node)
workflow.add_node("reflect", reflect_node)
workflow.add_node("revise", revise_node)
workflow.add_node("final", final_output_node)

# Set entry point
workflow.add_edge(START, "plan")
workflow.add_edge("plan", "generate")

# Conditional edge after generate - check for tool calls
def check_tool_calls(state: DevelopmentState) -> Literal["tools", "reflect"]:
    """Check if the last message has tool calls."""
    messages = state.get("messages", [])
    if messages:
        last_msg = messages[-1]
        if hasattr(last_msg, 'tool_calls') and last_msg.tool_calls:
            return "tools"
    return "reflect"

workflow.add_conditional_edges("generate", check_tool_calls, ["tools", "reflect"])

# After tools, go back to generate to continue
workflow.add_edge("tools", "generate")

# Conditional edge after reflect - check if complete or need revision
def should_continue(state: DevelopmentState) -> Literal["revise", "final"]:
    """Determine if we should continue iterating or finish."""
    iteration = state.get("iteration_count", 0)
    is_complete = state.get("is_complete", False)
    
    # End if complete or max iterations reached
    if is_complete or iteration >= 5:
        if iteration >= 5 and not is_complete:
            print(f"⚠️ Max iterations ({iteration}) reached. Stopping.")
        return "final"
    
    return "revise"

workflow.add_conditional_edges("reflect", should_continue, ["revise", "final"])

# After revise, check for tool calls
def check_revise_tool_calls(state: DevelopmentState) -> Literal["tools", "reflect"]:
    """Check if revise has tool calls."""
    messages = state.get("messages", [])
    if messages:
        last_msg = messages[-1]
        if hasattr(last_msg, 'tool_calls') and last_msg.tool_calls:
            return "tools"
    return "reflect"

workflow.add_conditional_edges("revise", check_revise_tool_calls, ["tools", "reflect"])

# Final node goes to END
workflow.add_edge("final", END)

# Compile with memory
memory = MemorySaver()
agent = workflow.compile(checkpointer=memory)

# Visualize (optional)
try:
    from IPython.display import Image, display
    display(Image(agent.get_graph().draw_mermaid_png()))
except:
    print("Graph visualization requires IPython and mermaid support.")

# %% [markdown]
# ## 6. Run the Agent

# %%
# Example task
task = "use my aws credentials and please list my lambda functions"

print(f"\n🚀 Starting Reflective Development Agent...")
print(f"Task: {task}\n")
print("=" * 60)

# Initial state
initial_state = {
    "messages": [HumanMessage(content=task)],
    "task_description": task,
    "code": "",
    "execution_output": "",
    "errors": [],
    "reflection": "",
    "iteration_count": 0,
    "next_action": "plan",
    "is_complete": False
}

# Run the agent
config = {"configurable": {"thread_id": "dev-session-" + datetime.datetime.now().strftime("%Y%m%d-%H%M%S")}}

try:
    final_state = agent.invoke(initial_state, config)
    print("\n" + "=" * 60)
    print("✅ Agent execution completed!")
    print(f"Total iterations: {final_state.get('iteration_count', 0)}")
except Exception as e:
    print(f"\n❌ Agent execution failed: {e}")
    import traceback
    traceback.print_exc()


