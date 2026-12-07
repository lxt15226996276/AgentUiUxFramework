# AGENTS.md — Agent Operating Contract for `AgentUiUxFramework`

1. **Zero External Runtime Dependencies**: Everything in `uiux/` MUST run on standard-library Python `>= 3.10`. Third-party packages such as `Pillow` may only be imported inside optional `try / except ImportError` upgrade paths.
2. **Fault-Injection First ("An alarm that has never rung is untested")**: Every new spec linter rule, profile check, or parity gate MUST add both a passing case and a mutated failing case in `uiux/selftest.py` and `tests/test_uiux.py`.
3. **Zero Personal / Studio Path Leakage**: Never commit personal filesystem paths, user account names, private project codenames, or credentials. Always run `python uux.py selftest` before committing.
4. **Mandatory Verification Gate**: Before declaring any change complete, run and report exit codes for:
   - `python uux.py selftest`
   - `python uux.py verify-spec framework/templates/frozen-ui-spec.md`
   - `python -W error::ResourceWarning -W error::DeprecationWarning -m unittest discover -s tests -v`
