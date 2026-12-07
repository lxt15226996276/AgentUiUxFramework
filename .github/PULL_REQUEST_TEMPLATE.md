## Summary
- **Target Layer**: `Stage-A Spec Linter` / `R1 Adapter` / `R3 Parity CLI` / `Template & Handbook` / `Skill Bundle`
- **Problem Solved**:

## Fault-Injection & Verification Evidence
- [ ] `python uux.py selftest` exits `0`
- [ ] `python uux.py verify-spec framework/templates/frozen-ui-spec.md` exits `0`
- [ ] `python -m unittest discover -s tests -v` exits `0`
- [ ] Added a positive + negative test case (alarm rings on injected defect, stays silent on clean input)
- [ ] Verified zero personal filesystem paths, private project names, or credentials in diff
