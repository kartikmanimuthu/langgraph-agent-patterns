# LangChain Deep Agent POC with AWS Bedrock

A Proof of Concept demonstrating how to build intelligent agents using LangChain with AWS Bedrock as the LLM provider.

## Overview

This project showcases:

- **ReAct Agents**: Agents that use the Reasoning and Acting paradigm to solve complex tasks
- **Custom Tools**: Defining tools that agents can use (calculator, weather, knowledge base)
- **Multi-Agent Systems**: Orchestrating multiple specialized agents
- **AWS Bedrock Integration**: Using Claude and other models via AWS Bedrock

## Prerequisites

1. **AWS Account** with Bedrock access enabled
2. **AWS Credentials** configured via:
   - Environment variables (`AWS_ACCESS_KEY_ID`, `AWS_SECRET_ACCESS_KEY`)
   - AWS CLI configuration (`~/.aws/credentials`)
   - IAM role (if running on AWS infrastructure)
3. **Python 3.9+**

## Quick Start

### 1. Install Dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure AWS Credentials

Option A - Environment variables:

```bash
export AWS_REGION=us-east-1
export AWS_ACCESS_KEY_ID=your_access_key
export AWS_SECRET_ACCESS_KEY=your_secret_key
```

Option B - Create a `.env` file:

```
AWS_REGION=us-east-1
AWS_ACCESS_KEY_ID=your_access_key
AWS_SECRET_ACCESS_KEY=your_secret_key
```

### 3. Run the Notebook

```bash
jupyter notebook langchain_deep_agent_bedrock_poc.ipynb
```

## Notebook Contents

1. **Installation** - Required packages setup
2. **Configuration** - AWS credentials and Bedrock setup
3. **Model Initialization** - ChatBedrock setup with Claude
4. **Custom Tools** - Calculator, weather, knowledge base tools
5. **Agent Creation** - ReAct agent with LangGraph
6. **Testing** - Various agent queries and multi-step reasoning
7. **Multi-Agent System** - Orchestrator with specialized sub-agents
8. **Streaming** - Real-time response streaming

## Available Models

You can use any model available in AWS Bedrock:

- `anthropic.claude-3-5-sonnet-20240620-v1:0` (recommended)
- `anthropic.claude-3-haiku-20240307-v1:0` (faster, cheaper)
- `amazon.titan-text-express-v1`
- `meta.llama3-70b-instruct-v1:0`

## Architecture

```
┌─────────────────────────────────────────────────────┐
│                  Orchestrator Agent                  │
│                                                     │
│  ┌─────────────┐  ┌─────────────┐  ┌─────────────┐ │
│  │  Research   │  │    Math     │  │   Weather   │ │
│  │   Agent     │  │   Agent     │  │    Tool     │ │
│  └─────────────┘  └─────────────┘  └─────────────┘ │
└─────────────────────────────────────────────────────┘
                          │
                          ▼
              ┌───────────────────────┐
              │    AWS Bedrock        │
              │   (Claude 3 Sonnet)   │
              └───────────────────────┘
```

## Extending the POC

### Adding New Tools

```python
from langchain.tools import tool

@tool
def my_custom_tool(param: str) -> str:
    """Description of what this tool does."""
    # Your implementation here
    return result

# Add to agent
tools = [my_custom_tool, ...]
agent = create_react_agent(model=model, tools=tools)
```

### Using Different Models

```python
from langchain_aws import ChatBedrock

model = ChatBedrock(
    model_id="anthropic.claude-3-haiku-20240307-v1:0",
    region_name="us-east-1",
)
```

## License

MIT License
