# B3 evidence tags

The B3 preflight verifies that each tag resolves to the recorded commit, so the
input checks also work on squashed history.

| Tag | Commit | Purpose |
| --- | --- | --- |
| `evidence/b3-rtl-pin` | `94e31ee88eba671ce90f81879515f04d375ecdb0` | RTL originally qualified by B3 |
| `evidence/integrated-rtl-pin` | `4da1d20c12e3284a5757608cc72ddfe12b1c003c` | Integrated window-generator and pool-and-pack RTL, assertions, and workbook |
| `evidence/b3-dv-pin` | `53e91deadffd44bef7869e45433a40fc8613c575` | B3 verification inputs at Gate 4 approval |

The tags are local to the evidence repository. From an old checkout or a clone
made with `--no-tags`, replace `<evidence-repo>` with the path or URL of a
repository that holds all three tags. Use the same command in a shallow clone
to fetch the evidence without unshallowing the checkout's branch. Explicit
refspecs select the required tags. `--no-tags` disables automatic tag fetching.

```text
git fetch --no-tags <evidence-repo> refs/tags/evidence/b3-rtl-pin:refs/tags/evidence/b3-rtl-pin refs/tags/evidence/integrated-rtl-pin:refs/tags/evidence/integrated-rtl-pin refs/tags/evidence/b3-dv-pin:refs/tags/evidence/b3-dv-pin
python -B p3/10_integration/run_b3.py
```

Before deleting the branches that hold the pin commits, retain the evidence tags
in the source repository. Deleting those branches removes their protection. If
no other refs retain the commits, a later `git gc` may prune them.

A dry run with exit code 0 confirms preflight only. Simulation requires an
explicit stage and output directory.
