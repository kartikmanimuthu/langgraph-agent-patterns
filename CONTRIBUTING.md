# Contributing to LangGraph Agent Patterns

Thank you for your interest in contributing! This document provides guidelines and instructions for contributing to this project.

## 🎯 Ways to Contribute

- 🐛 **Report bugs** - Help us identify and fix issues
- 💡 **Suggest features** - Share ideas for new patterns or improvements
- 📖 **Improve documentation** - Fix typos, clarify explanations, add examples
- 🔧 **Submit code** - Fix bugs, add features, create new agent patterns
- 🧪 **Add tests** - Improve test coverage
- 💬 **Answer questions** - Help others in discussions

## 🐛 Reporting Bugs

Before submitting a bug report:
1. Check existing [Issues](https://github.com/yourusername/langgraph-agent-patterns/issues) to avoid duplicates
2. Gather relevant information (Python version, OS, error messages)

Use our [Bug Report template](.github/ISSUE_TEMPLATE/bug_report.md) and include:
- Clear description of the issue
- Steps to reproduce
- Expected vs actual behavior
- Environment details
- Error messages/stack traces
- Minimal reproducible example

## 💡 Suggesting Features

We welcome feature suggestions! Use our [Feature Request template](.github/ISSUE_TEMPLATE/feature_request.md) and include:
- Clear description of the feature
- Use case and motivation
- Proposed implementation (if applicable)
- Examples or mockups

## 🔧 Development Setup

### 1. Fork and Clone

```bash
# Fork the repository on GitHub, then:
git clone https://github.com/YOUR_USERNAME/langgraph-agent-patterns.git
cd langgraph-agent-patterns
```

### 2. Create Virtual Environment

```bash
python -m venv venv
source venv/bin/activate  # On Windows: venv\Scripts\activate
```

### 3. Install Dependencies

```bash
# Install main dependencies
pip install -r requirements.txt

# Install development dependencies (optional but recommended)
pip install black isort ruff pytest pytest-cov mypy
```

### 4. Configure Environment

```bash
cp .env.example .env
# Edit .env with your AWS credentials and API keys
```

### 5. Verify Setup

```bash
# Run a simple test
cd langgraph-reactive-agent
python langgraph_reactive_agent.py
```

## 📝 Code Standards

### Python Style Guide

We follow [PEP 8](https://peps.python.org/pep-0008/) with these tools:

- **Black** for code formatting (line length: 100)
- **isort** for import sorting
- **Ruff** for linting
- **mypy** for type checking (optional but encouraged)

### Code Formatting

Before submitting, format your code:

```bash
# Format with Black
black .

# Sort imports
isort .

# Lint with Ruff
ruff check .

# Type check (optional)
mypy src/
```

### Coding Best Practices

1. **Type Hints**: Add type hints to function signatures
   ```python
   def create_agent(model: str, tools: List[Tool]) -> CompiledGraph:
       pass
   ```

2. **Docstrings**: Use Google-style docstrings
   ```python
   def process_data(data: List[str]) -> Dict[str, int]:
       """Process input data and return counts.
       
       Args:
           data: List of strings to process
           
       Returns:
           Dictionary mapping strings to their counts
       """
       pass
   ```

3. **Error Handling**: Handle errors gracefully
   ```python
   try:
       result = agent.invoke(task)
   except Exception as e:
       logger.error(f"Agent execution failed: {e}")
       raise
   ```

4. **Naming Conventions**:
   - Functions/variables: `snake_case`
   - Classes: `PascalCase`
   - Constants: `UPPER_SNAKE_CASE`
   - Private methods: `_leading_underscore`

5. **Keep Functions Focused**: Each function should do one thing well

6. **Avoid Hardcoding**: Use environment variables or configuration files

## 🧪 Testing Guidelines

### Writing Tests

1. Add tests for new features in the `tests/` directory
2. Maintain or improve test coverage
3. Use descriptive test names

Example test:

```python
def test_reactive_agent_basic_task():
    """Test reactive agent handles simple task correctly."""
    agent = create_reactive_agent(tools=[...])
    result = agent.invoke({"task": "List files in current directory"})
    assert result["is_complete"] is True
    assert len(result["errors"]) == 0
```

### Running Tests

```bash
# Run all tests
pytest

# Run with coverage
pytest --cov=src --cov-report=term-missing

# Run specific test file
pytest tests/test_reactive_agent.py
```

## 🔀 Pull Request Process

### 1. Create a Feature Branch

```bash
git checkout -b feature/your-feature-name
# or
git checkout -b fix/your-bug-fix
```

Branch naming conventions:
- `feature/description` - New features
- `fix/description` - Bug fixes
- `docs/description` - Documentation changes
- `refactor/description` - Code refactoring
- `test/description` - Test additions/changes

### 2. Make Your Changes

- Write clean, well-documented code
- Follow the code standards above
- Add/update tests as needed
- Update documentation (README, docstrings, etc.)

### 3. Commit Your Changes

Write clear, descriptive commit messages:

```bash
git add .
git commit -m "feat: add supervisor agent pattern"

# Or for bug fixes:
git commit -m "fix: resolve checkpoint loading issue in reactive agent"
```

Follow [Conventional Commits](https://www.conventionalcommits.org/):
- `feat:` - New feature
- `fix:` - Bug fix
- `docs:` - Documentation only
- `style:` - Code style changes (formatting, no logic change)
- `refactor:` - Code refactoring
- `test:` - Adding/updating tests
- `chore:` - Maintenance tasks

### 4. Push and Create Pull Request

```bash
git push origin feature/your-feature-name
```

Then create a Pull Request on GitHub with:
- Clear title describing the change
- Description of what changed and why
- Reference to related issues (e.g., "Fixes #123")
- Screenshots/examples if applicable

### 5. Code Review

- Respond to review feedback promptly
- Make requested changes in new commits
- Don't force-push after review has started

### 6. Merge

Once approved, a maintainer will merge your PR. We typically use:
- **Squash and merge** for feature branches
- **Rebase and merge** for small fixes

## 📖 Documentation Guidelines

### Code Documentation

- Add docstrings to all public functions and classes
- Include examples in docstrings when helpful
- Keep comments concise and relevant

### README Updates

When adding new patterns:
1. Update main README.md with pattern description
2. Create pattern-specific README in the pattern directory
3. Add to the patterns comparison table

### Documentation Structure

Each pattern README should include:
1. Overview and description
2. Architecture diagram
3. Use cases
4. Prerequisites
5. Installation
6. Usage examples
7. Configuration options
8. How it works (detailed)
9. Limitations
10. Troubleshooting

## 🔒 Security

- **Never commit credentials** (AWS keys, API tokens, passwords)
- Use `.env` files for local credentials
- Add sensitive patterns to `.gitignore`
- Report security vulnerabilities privately (see [SECURITY.md](SECURITY.md))

## 💬 Code of Conduct

By participating, you agree to abide by our [Code of Conduct](CODE_OF_CONDUCT.md). We are committed to providing a welcoming and inclusive environment for all contributors.

## ❓ Questions?

- 💬 **GitHub Discussions** - Ask questions and discuss ideas
- 🐛 **GitHub Issues** - Report bugs or request features
- 📖 **Documentation** - Check existing docs first

## 🙏 Recognition

Contributors will be recognized in:
- GitHub contributors page
- Release notes for significant contributions
- Project README (for major contributions)

Thank you for contributing to LangGraph Agent Patterns! 🎉
