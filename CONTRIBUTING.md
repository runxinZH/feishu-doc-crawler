# Contributing to Feishu Doc Crawler

Thank you for your interest in contributing! 🎉

## How to Contribute

### Reporting Bugs

1. Check if the issue already exists.
2. Open a new issue with:
   - The exact command you ran
   - The target URL (or a similar public URL that reproduces the problem)
   - Expected output vs actual output
   - Your environment (Python version, OS, Playwright version)

### Suggesting Features

Open an issue and describe:
- The problem you're trying to solve
- The proposed solution
- Any alternative approaches you've considered

### Pull Requests

1. Fork the repository
2. Create a feature branch (`git checkout -b feature/amazing-feature`)
3. Make your changes
4. Ensure code follows the existing style (PEP 8, descriptive variable names)
5. Add or update docstrings/comments for non-obvious logic
6. Commit with clear messages
7. Open a Pull Request

## Development Setup

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
```

## Code Style

- Follow PEP 8
- Use type hints where practical
- Keep functions focused and under ~60 lines when possible
- Add inline comments for Feishu-specific DOM tricks

## Questions?

Feel free to open a Discussion or Issue — we're happy to help!
