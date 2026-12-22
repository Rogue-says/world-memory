# Contributing

Thanks for considering a contribution.

## Principles

1. Separate observations from inferences.
2. Preserve uncertainty; never treat absence as proof of deletion.
3. Keep the core local-first and model-agnostic.
4. Add tests for behavioral changes.
5. Document coordinate-frame and identity assumptions.

## Development

```bash
pip install -e ".[dev]"
pytest
ruff check .
```

Please open an issue before large architectural changes. Bug reports should include a minimal
reproduction, expected behavior, and actual behavior.
