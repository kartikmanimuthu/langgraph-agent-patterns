# %% [markdown]
# # LangGraph Plan-and-Execute Agent
# 
# This notebook implements a **Plan-and-Execute** style agent using [LangGraph](https://langchain-ai.github.io/langgraph/) and **AWS Bedrock**.
# 
# Based on the [Plan-and-Execute Tutorial](https://langchain-ai.github.io/langgraph/tutorials/plan-and-execute/plan-and-execute/).
# 
# ### Core Concept
# 1. First create a multi-step plan
# 2. Execute each step one at a time
# 3. After each step, revisit and modify the plan as needed
# 
# ### Advantages
# - Explicit long-term planning (which LLMs can struggle with)
# - Ability to use smaller models for execution, larger for planning

# %%
# Install dependencies
# %pip install -qU langgraph langchain langchain-aws langchain-community boto3 python-dotenv pydantic tavily-python

# %% [markdown]
# ## 1. Setup and Configuration

# %%
import os
import operator
from typing import Annotated, List, Tuple, Union
from dotenv import load_dotenv

from langchain.chat_models import init_chat_model
from langchain_core.prompts import ChatPromptTemplate
from langchain_community.tools.tavily_search import TavilySearchResults
from langgraph.prebuilt import create_react_agent
from langgraph.graph import StateGraph, START, END
from pydantic import BaseModel, Field
from typing_extensions import TypedDict

# Load environment variables
load_dotenv()

AWS_REGION = os.getenv("AWS_REGION", "us-east-1")
BEDROCK_MODEL_ID = os.getenv("BEDROCK_MODEL_ID", "anthropic.claude-3-5-sonnet-20241022-v2:0")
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
    raise

# %% [markdown]
# ## 2. Define Tools

# %%
# Tavily Search Tool
tools = [TavilySearchResults(max_results=3)]

print(f"✓ Tools loaded: {[t.name for t in tools]}")

# %% [markdown]
# ## 3. Define Execution Agent
# 
# The agent that will execute individual tasks from the plan.

# %%
# Create the execution agent using create_react_agent
agent_prompt = "You are a helpful assistant. Execute the given task thoroughly."
agent_executor = create_react_agent(llm, tools, prompt=agent_prompt)

print("✓ Execution Agent created")

# %% [markdown]
# ## 4. Define State and Schemas

# %%
# State for the Plan-and-Execute workflow
class PlanExecute(TypedDict):
    input: str
    plan: List[str]
    past_steps: Annotated[List[Tuple], operator.add]
    response: str

# Pydantic models for structured output
class Plan(BaseModel):
    """Plan to follow in future"""
    steps: List[str] = Field(
        description="Different steps to follow, should be in sorted order"
    )

class Response(BaseModel):
    """Response to user."""
    response: str

class Act(BaseModel):
    """Action to perform."""
    action: Union[Response, Plan] = Field(
        description="Action to perform. If you want to respond to user, use Response. "
        "If you need to further use tools to get the answer, use Plan."
    )

print("✓ State and Schemas defined")

# %% [markdown]
# ## 5. Create Planner

# %%
planner_prompt = ChatPromptTemplate.from_messages([
    (
        "system",
        """For the given objective, come up with a simple step by step plan. \
This plan should involve individual tasks, that if executed correctly will yield the correct answer. Do not add any superfluous steps. \
The result of the final step should be the final answer. Make sure that each step has all the information needed - do not skip steps.""",
    ),
    ("placeholder", "{messages}"),
])

planner = planner_prompt | llm.with_structured_output(Plan)

print("✓ Planner created")

# %% [markdown]
# ## 6. Create Replanner

# %%
replanner_prompt = ChatPromptTemplate.from_template(
    """For the given objective, come up with a simple step by step plan. \
This plan should involve individual tasks, that if executed correctly will yield the correct answer. Do not add any superfluous steps. \
The result of the final step should be the final answer. Make sure that each step has all the information needed - do not skip steps.

Your objective was this:
{input}

Your original plan was this:
{plan}

You have currently done the follow steps:
{past_steps}

Update your plan accordingly. If no more steps are needed and you can return to the user, then respond with that. Otherwise, fill out the plan. Only add steps to the plan that still NEED to be done. Do not return previously done steps as part of the plan."""
)

replanner = replanner_prompt | llm.with_structured_output(Act)

print("✓ Replanner created")

# %% [markdown]
# ## 7. Helper Functions

# %%
def truncate_past_steps(past_steps: List[Tuple], max_chars_per_step: int = 500) -> str:
    """
    Truncate past steps to prevent context overflow.
    Each step result is limited to max_chars_per_step characters.
    """
    if not past_steps:
        return "No steps completed yet."
    
    truncated = []
    for step, result in past_steps:
        # Truncate long results
        if len(result) > max_chars_per_step:
            result_truncated = result[:max_chars_per_step] + "... [truncated]"
        else:
            result_truncated = result
        truncated.append(f"Step: {step}\nResult: {result_truncated}")
    
    return "\n\n".join(truncated)

print("✓ Helper functions defined")

# %% [markdown]
# ## 8. Define Graph Nodes

# %%
async def execute_step(state: PlanExecute):
    """Execute the first step in the current plan."""
    plan = state["plan"]
    plan_str = "\n".join(f"{i + 1}. {step}" for i, step in enumerate(plan))
    task = plan[0]
    task_formatted = f"""For the following plan:
{plan_str}

You are tasked with executing step 1, {task}."""
    
    print(f"\n--- EXECUTOR: Working on: {task} ---")
    
    agent_response = await agent_executor.ainvoke(
        {"messages": [("user", task_formatted)]}
    )
    
    result = agent_response["messages"][-1].content
    print(f"--- EXECUTOR Result: {result[:200]}..." if len(result) > 200 else f"--- EXECUTOR Result: {result}")
    
    return {
        "past_steps": [(task, result)],
    }


async def plan_step(state: PlanExecute):
    """Create the initial plan."""
    print(f"\n--- PLANNER: Creating plan for: {state['input']} ---")
    
    plan = await planner.ainvoke({"messages": [("user", state["input"])]})
    
    print("--- PLANNER: Plan created ---")
    for i, step in enumerate(plan.steps):
        print(f"  {i + 1}. {step}")
    
    return {"plan": plan.steps}


async def replan_step(state: PlanExecute):
    """Update the plan based on completed steps."""
    print("\n--- REPLANNER: Evaluating progress ---")
    
    # Truncate past_steps to prevent context overflow
    truncated_steps = truncate_past_steps(state.get("past_steps", []))
    
    # Create a modified state with truncated past_steps for the replanner
    replan_input = {
        "input": state["input"],
        "plan": state.get("plan", []),
        "past_steps": truncated_steps
    }
    
    output = await replanner.ainvoke(replan_input)
    
    if isinstance(output.action, Response):
        print("--- REPLANNER: Task complete, returning response ---")
        return {"response": output.action.response}
    else:
        print("--- REPLANNER: Updated plan ---")
        for i, step in enumerate(output.action.steps):
            print(f"  {i + 1}. {step}")
        return {"plan": output.action.steps}


def should_end(state: PlanExecute):
    """Determine if we should end or continue executing."""
    if "response" in state and state["response"]:
        return END
    else:
        return "agent"

print("✓ Graph nodes defined")

# %% [markdown]
# ## 8. Build the Graph

# %%
workflow = StateGraph(PlanExecute)

# Add nodes
workflow.add_node("planner", plan_step)
workflow.add_node("agent", execute_step)
workflow.add_node("replan", replan_step)

# Add edges
workflow.add_edge(START, "planner")
workflow.add_edge("planner", "agent")
workflow.add_edge("agent", "replan")
workflow.add_conditional_edges(
    "replan",
    should_end,
    ["agent", END],
)

# Compile
app = workflow.compile()

print("✓ Graph compiled")

# Visualize (optional)
try:
    from IPython.display import Image, display
    display(Image(app.get_graph(xray=True).draw_mermaid_png()))
except Exception as e:
    print(f"(Graph visualization skipped: {e})")

# %% [markdown]
# ## 9. Run the Agent

# %%
async def run_agent(query: str):
    """Run the plan-and-execute agent."""
    print(f"\n{'='*60}")
    print(f"🚀 Starting Plan-and-Execute Agent")
    print(f"Query: {query}")
    print(f"{'='*60}")
    
    config = {"recursion_limit": 50}
    inputs = {"input": query}
    
    final_state = None
    async for event in app.astream(inputs, config=config):
        for k, v in event.items():
            if k != "__end__":
                print(f"\n[Event: {k}]")
                # Capture final state from the last event
                if "response" in v:
                    final_state = v
    
    print(f"\n{'='*60}")
    print("✅ FINAL RESPONSE:")
    print(f"{'='*60}")
    if final_state and "response" in final_state:
        print(final_state["response"])
    else:
        print("(Response will be in the final event)")
    
    return final_state

# %% [markdown]
# ### Execute the Agent
# 
# Run this cell to test the agent.

# %%
# Example query
query = "use my aws credentials and please list my lambda functions"

# Handle both Jupyter notebook (running event loop) and script execution
import asyncio
import nest_asyncio

# Apply nest_asyncio to allow nested event loops (required for Jupyter)
nest_asyncio.apply()

# Run the agent
asyncio.run(run_agent(query))
