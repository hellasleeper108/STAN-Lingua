# Contributing to STAN-Lingua

Thank you for your interest in contributing to STAN-Lingua! This document provides guidelines and instructions for contributing.

## Getting Started

1. Fork the repository
2. Clone your fork: `git clone https://github.com/YOUR_USERNAME/STAN-Lingua.git`
3. Create a branch: `git checkout -b feature/your-feature-name`
4. Make your changes
5. Run tests: `pytest tests/ -v`
6. Commit your changes: `git commit -am "Add some feature"`
7. Push to the branch: `git push origin feature/your-feature-name`
8. Create a Pull Request

## Development Setup

```bash
# Create virtual environment
python -m venv venv
source venv/bin/activate  # or `venv\Scripts\activate` on Windows

# Install dependencies
pip install -r requirements.txt

# Run tests
pytest tests/ -v

# Run e2e test
python e2e_test.py
```

## Code Style

- Follow PEP 8 style guidelines
- Use meaningful variable and function names
- Add docstrings to all functions and classes
- Keep functions focused and small
- Add type hints where appropriate

## Testing

- Write unit tests for all new features
- Ensure all tests pass before submitting PR
- Add integration tests for complex features
- Update e2e tests if API changes

```bash
# Run all tests
pytest tests/ -v

# Run specific test file
pytest tests/test_translate.py -v

# Run with coverage
pytest tests/ --cov=app --cov-report=html
```

## Adding New Languages

To add support for a new language:

1. Add the language mapping in `app/translate.py`:
```python
LANG_CODE_MAP = {
    "new": "new_lang_code",  # Add your language
    ...
}
```

2. Add tests in `tests/test_translate.py`
3. Update README.md with the new language

## Pull Request Guidelines

- Keep PRs focused on a single feature or bug fix
- Update documentation for any API changes
- Add tests for new functionality
- Ensure all tests pass
- Follow the existing code style
- Reference any related issues

## Reporting Bugs

Use GitHub Issues to report bugs. Include:
- Clear description of the issue
- Steps to reproduce
- Expected vs actual behavior
- Environment details (OS, Python version, etc.)
- Error messages and logs

## Feature Requests

We welcome feature requests! Please:
- Check existing issues first
- Provide clear use case and benefits
- Be open to discussion and feedback

## License

By contributing, you agree that your contributions will be licensed under the MIT License.
