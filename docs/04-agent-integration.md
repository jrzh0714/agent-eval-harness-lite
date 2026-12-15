# Agent integration tutorial
> Status: Lite v0.1.0 is the released free pack. Anything labelled **0.2.0-rc / experimental** here is unreleased and not available for download. Individual ($39 one-time, zero recurring) is not for sale yet; no checkout, no pre-order.

Lite adapter contract: a Python callable `run_agent(prompt, policy_context) -> str` (see `examples/my_agent_echo.py` in v0.1.0). Start with the echo example, then wrap your agent: map prompt+policy context to your framework call, return only the final reply string, keep keys in environment variables, never commit keys or real customer data into cases/traces.

```python
def run_agent(prompt, policy_context):
    # call your agent here; return its final reply text
    return "..."
```

Experimental (not in v0.1.0): instrument tools through a registry so execution — not just reply text — is graded; a legacy string adapter yields response-only evidence and execution assertions fail with `missing execution evidence` rather than silently passing. Runnable synthetic example: `free-pack-rc/examples/basic_integration.py` in this V2 staging tree (self-contained, tested; see command log).
